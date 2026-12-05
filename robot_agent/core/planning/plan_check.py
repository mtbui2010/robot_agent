"""The check of a structured plan before it runs (``POST /plan/check``, docs/plan_check.md). Read only.

The plan starts with empty hands on a fresh :class:`~.base.WorldState` and is simulated with the one action model
(``action_model.check`` / ``apply``, the robot's capabilities and declared pack rules); no rule is written here. A step the
model has no rules for, or whose arguments it cannot compare, is listed in ``unchecked`` and nothing is guessed: once such a
step may have changed something (``Sim.lose``), later findings are unchecked too and what the hand holds is unknown until a
judged pick or place settles it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from ..pack import action_rules, actions as action_data
from .. import model_steps
from ..skill_registry import CORE_SKILLS
from . import action_model, concrete
from .base import WorldState
from .plan_read import Step, read_plan

_PLACE_CLASSES = ('move', 'release', 'open', 'close')      # pack classes whose argument names a place
_HAND_ACTIONS = ('Pick', 'Place', 'PutIn')                 # after one of these the hand is known again
_NOT_A_NAME = re.compile(r'[,|]')                          # a list, a suffix or coordinates, not one place
_NOT_AN_OBJECT = re.compile(r'[,|@>]')


@dataclass
class CheckRobot:
    """What the check needs of the running robot; all of it is only read."""
    view: Any                                   # RobotView, None when the manifest cannot be loaded
    find_skill: Callable[[str], Any]            # SkillRegistry.get
    env: dict = field(default_factory=dict)     # the places of the active site
    devices: frozenset = frozenset()            # device agents a run may call directly


@dataclass
class Sim:
    world: WorldState = field(default_factory=WorldState)
    lost_at: Optional[int] = None               # line of the last step with unknown effects
    hand_unknown: bool = False
    stopped_at: Optional[int] = None            # line of a forced failure: nothing after it runs
    held_since: Optional[Step] = None           # the step that took what is in the hand

    def lose(self, line: int) -> None:
        self.lost_at, self.hand_unknown = line, True


@dataclass
class Report:
    problems: list = field(default_factory=list)
    unchecked: list = field(default_factory=list)
    skills: dict = field(default_factory=dict)  # used as ordered sets
    missing: dict = field(default_factory=dict)
    places: dict = field(default_factory=dict)

    def problem(self, line: int, step: str, code: str, message: str) -> None:
        self.problems.append({'line': line, 'step': step, 'code': code, 'message': message})

    def skip(self, step: Step, message: str) -> None:
        self.unchecked.append({'line': step.line, 'step': step.shown, 'message': message})


@dataclass
class Judged:
    """A step the action model can judge."""
    step: Step
    model: dict                                 # {action, object, skill}


class PlanCheck:
    def __init__(self, robot: CheckRobot):
        self.robot, self.sim, self.report = robot, Sim(), Report()
        view = robot.view
        self.rules = action_rules.of_robot(view) if view is not None else action_rules.EMPTY
        self.caps = view.model_capabilities() if view is not None else None
        self.released = set(self.caps.release_actions) if self.caps is not None else set()
        self.moves = view is not None and 'MoveTo' in view.plan_actions
        self.by_skill = concrete.skill_actions(view) if view is not None else {}
        self.place_actions = set(action_data.names(action_data.default_table(), cls=_PLACE_CLASSES))

    # ── the plan ────────────────────────────────────────────────────────
    def run(self, plan: str) -> dict:
        lines = read_plan(plan)
        for line in lines:
            for message in line.problems:
                self.report.problem(line.no, '', 'syntax', message)
            self.group(line.steps)
        if not lines:
            self.report.problem(1, '', 'syntax', 'the plan has no steps')
        return self.answer()

    def answer(self) -> dict:
        held = self.sim.world.holding
        holding = [held] if held and not self.sim.hand_unknown else []
        if holding:
            step = self.sim.held_since
            self.report.problem(step.line, step.shown, 'holding_at_end', f"the plan ends holding '{held}'")
        r = self.report
        return {'ok': not r.problems and not r.missing, 'checked': not r.unchecked, 'problems': r.problems,
                'unchecked': r.unchecked, 'skills': list(r.skills), 'missing_skills': list(r.missing),
                'places': list(r.places), 'holding_at_end': holding}

    def group(self, steps: list) -> None:
        """The steps of one line run together: each must hold before the line and after its siblings."""
        before = self.sim.world.copy()
        stops = None
        for step in steps:
            judged = self.read(step)
            if judged is not None:
                self.judge(judged, before)
            if '~' in step.flags:
                stops = step.line
        self.sim.stopped_at = self.sim.stopped_at or stops

    # ── one step ────────────────────────────────────────────────────────
    def read(self, step: Step) -> Optional[Judged]:
        """The step as the model sees it; None when it is not judged (and the report says why)."""
        self.report.skills[step.skill] = None
        skill = self.robot.find_skill(step.skill)
        if skill is None and model_steps.is_action(step.skill):        # 'open::drawer.top': a learned policy
            return self.model_step(step)
        if skill is None and step.skill not in self.robot.devices:
            self.report.missing[step.skill] = None
            self.report.problem(step.line, step.shown, 'unknown_skill', f'the robot has no skill "{step.skill}"')
            return None
        spec, action = self.spec_of(skill)
        obj = self.object_of(step, action)
        self.note_places(step, action, obj)
        if self.sim.stopped_at:
            self.report.skip(step, f'never runs: the "~" step of line {self.sim.stopped_at} ends the run')
            return None
        why, changes = self.unjudgeable(step, skill, spec, action, obj)
        if why:
            self.unjudged(step, why, changes)
            return None
        model = {'action': action, 'object': obj, 'skill': skill.name}
        concrete.into_containers([model], self.robot.view, self.robot.env)
        return Judged(step, model)

    def model_step(self, step: Step) -> None:
        """A model step is only looked up in the robot's table: what it changes is not modelled."""
        refusal = (model_steps.resolve(step.skill, step.params) or (None, None, None))[2]
        if refusal:
            self.report.problem(step.line, step.shown, 'unknown_skill', refusal['msg'])
        self.unjudged(step, 'a learned policy step: no action rules', True)

    def spec_of(self, skill) -> tuple:
        """(the manifest's SkillSpec or None, the plan action or '') of a registry skill."""
        view = self.robot.view
        if view is None or skill is None or skill.type == 'plan':
            return None, ''
        spec = view.manifest.skill(skill.name)
        return spec, (spec.action if spec is not None else self.by_skill.get(skill.name, ''))

    def unjudgeable(self, step: Step, skill, spec, action: str, obj: str) -> tuple:
        """('' or why the step is not judged, may it change what is believed)."""
        if '~' in step.flags:
            return '"~" counts this step as failed: the run stops here', False
        if self.robot.view is None:
            return "the robot's manifest cannot be loaded", True
        if skill is None:
            return 'a device command: no action rules', True
        if skill.type == 'plan':
            return 'a plan skill: its steps are not checked', True
        if skill is CORE_SKILLS.get(skill.name):
            return 'a core skill: no action rules', False
        if action not in {*action_model.ROBOT_ACTIONS, *self.released, *self.rules.declared}:
            # a manifest skill that declares no effects changes nothing the model tracks
            return 'no action rules for this skill', spec is None or bool(spec.effects)
        if step.refs:
            return 'takes a value from an earlier step', True
        if step.unread:
            return 'the arguments cannot be read as key=value', True
        vague = _NOT_A_NAME if action in self.place_actions else _NOT_AN_OBJECT
        if obj not in self.robot.env and vague.search(obj):
            return 'the argument is not one plain name', True
        return '', False

    def unjudged(self, step: Step, why: str, changes: bool) -> None:
        held = self.sim.world.holding
        if changes:
            why += '; what the robot holds afterwards is unknown' + (f" (before it: '{held}')" if held else '')
            self.sim.lose(step.line)
        self.report.skip(step, why)

    def object_of(self, step: Step, action: str) -> str:
        value = step.params.get('inputs')
        obj = '' if value is None else str(value).strip()
        if action in self.place_actions and '>>' in obj:        # 'object>>destination'
            obj = obj.rpartition('>>')[2].strip()
        return obj

    def note_places(self, step: Step, action: str, obj: str) -> None:
        """The places the plan names: any argument that is a place of the site, and the destination of a move."""
        for value in step.params.values():
            if isinstance(value, str) and value in self.robot.env:
                self.report.places[value] = None
        a_place = action in self.place_actions and (self.moves or obj in self.robot.env)
        if a_place and obj and not _NOT_A_NAME.search(obj):
            self.report.places[obj] = None

    # ── the action model ────────────────────────────────────────────────
    def judge(self, judged: Judged, before: WorldState) -> None:
        step, model = judged.step, judged.model
        found = self.findings(model, before) or self.findings(model, self.sim.world)
        if any(v.code == 'empty_object' for v in found):
            return self.unjudged(step, 'no `inputs` argument to judge', True)
        real = [v for v in found if not self.cannot_satisfy(v.code)]
        if found and '!' in step.flags:
            return self.unjudged(step, f'its failure is ignored ("!") and it may fail: {found[0].reason}', True)
        if real and self.sim.lost_at:
            self.report.skip(step, f'after the unjudged step of line {self.sim.lost_at}: {real[0].reason}')
        elif real:
            self.report.problem(step.line, step.shown, 'precondition', real[0].reason)
        elif found:
            self.report.skip(step, f'needs a MoveTo, which this robot has no skill for: {found[0].reason}')
        self.apply(judged)

    def findings(self, model: dict, world: WorldState) -> list:
        view, env = self.robot.view, self.robot.env
        known = {*action_model.ROBOT_ACTIONS, *self.released, *self.rules.declared}
        out = action_model.check(
            model, world, rules=self.rules, capabilities=self.caps, actions=known,
            openable=lambda key: key not in env or view.openable(key, env[key]),    # an unknown place: cannot tell
            containers=lambda key: view.openable(key, env.get(key)))
        return [v for v in out if getattr(v, 'is_error', True)]

    def cannot_satisfy(self, code: str) -> bool:
        """A finding only a MoveTo could remove, on a robot that has none."""
        if self.moves:
            return False
        return code == 'place_wrong_location' or code == 'interact_without_find' and not self.caps.find_reaches

    def apply(self, judged: Judged) -> None:
        sim, held = self.sim, self.sim.world.holding
        action_model.apply(judged.model, sim.world, rules=self.rules, inplace=True, capabilities=self.caps)
        if judged.model['action'] in {*_HAND_ACTIONS, *self.released}:
            sim.hand_unknown = False
        if sim.world.holding and sim.world.holding != held:
            sim.held_since = judged.step


def check_plan(plan: str, robot: CheckRobot) -> dict:
    """The answer of ``POST /plan/check`` for a structured plan text. Nothing runs and nothing is changed."""
    return PlanCheck(robot).run(plan)


__all__ = ['CheckRobot', 'check_plan']

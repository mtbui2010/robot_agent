"""What the hand holds after a skill of a structured (direct) run, for a pack with no ``apply_skill_effect`` hook.

A direct run calls raw skills, so no planner applies their effects. A pack with the hook mirrors them itself
(``unified_agent._emit_world``, ``plan_skill``); for the others only the holding effect of a skill that reported success is
applied, by the one action model. A failed skill, or one the model cannot judge, leaves the belief as it was. A skill that
answers nothing (None: its step fails, but what it did is unknown) errs toward holding: a take is applied, a release is not.
Planner runs and single skill calls are outside ``skills.direct_run_scope`` and are not touched, except a skill that a
Stop cut or ended (:func:`cut_answer`): on every path its effects count as those of one that never answered. Only one
that takes or releases something is also answered as failed; a read or a motion keeps the answer it gave.
"""

from __future__ import annotations

import copy
import logging
import threading
import time

from ..contract import NoAnswer, skill_verdict
from ..skills import in_direct_run
from ..spoken import split_params
from . import stopped_work
from .hook_effect import run_effect_hook
from .pack import action_rules
from .planning import action_model, concrete

log = logging.getLogger(__name__)
_LOCK = threading.Lock()                # steps joined by && finish on their own threads
_SOMETHING = '(something)'              # a full hand, for asking whether a skill would empty or change it


def note_result(skill: str, params: dict, result) -> None:
    """Called by the registry with what a skill itself answered (before the ``!`` / ``~`` markers). Never breaks a run."""
    if not in_direct_run():
        return
    unanswered = result is None                     # unknown, not a reported failure
    if not unanswered and not skill_verdict(result).ok:
        return
    try:
        from ..state import current
        from .planning.loop import has_effect_hook
        from .planning.robot import current_robot
        if has_effect_hook():
            return                      # the pack's own hook decides, as before
        view = current_robot()
        if view is not None:
            with _LOCK:
                apply_holding(current().world, view, skill, params, unanswered)
    except Exception as e:
        log.warning('the holding belief was not updated after %s: %s', skill, type(e).__name__)


def cut_answer(skill: str, params: dict, raw):
    """What a call that a Stop cut or ended answers. A take or release: failed, and the operator is told. Anything else:
    its own yes or no (a hand sensor read must never turn into "empty"), only marked as never answered."""
    if _changes_hand(skill, params):
        return stopped_work.unanswered(raw, note_cut(skill, params))
    return NoAnswer(raw) if isinstance(raw, dict) else raw


def _changes_hand(skill: str, params: dict) -> bool:
    """Would ``skill`` take or release something? The action model and the pack's hook are asked on copies of the world,
    with an empty and with a full hand. The hand sensor never does."""
    try:
        from ..state import current
        from .planning.loop import effect_hook
        from .planning.robot import current_robot
        world, hook, view = current().world, effect_hook(), current_robot()
        if view is not None and skill == view.holding_sensor():
            return False
    except Exception as e:
        log.warning('cannot tell whether %s uses the hand: %s', skill, type(e).__name__)
        return False
    asks = [] if view is None else [lambda trial: apply_holding(trial, view, skill, params)]
    if hook is not None:
        asks.append(lambda trial: hook(trial, skill, params, None, None))
    return any(_would_change(ask, world, held) for ask in asks for held in (None, _SOMETHING))


def _would_change(ask, world, held) -> bool:
    """Does ``ask`` change the hand of a copy of ``world`` that holds ``held``?"""
    try:
        trial = copy.deepcopy(world)
        trial.holding = held
        ask(trial)
        return trial.holding != held
    except Exception:
        return False                    # this one cannot judge the skill; the other may


def note_cut(skill: str, params: dict) -> str:
    """A Stop cut or ended a take or release: a take is applied (the hand errs toward holding), a release never is, and
    the operator is told. Returns the words said. Never breaks the stop."""
    words = (f'stopped during {skill}: check the hand before the next command; if the belief is wrong, correct it '
             'with PUT /agent/world (the world edit of the dashboard)')
    try:
        from ..state import current
        from .planning.loop import effect_hook
        from .planning.robot import current_robot
        from .run_control import current_run
        run = current_run()
        if run is not None:                 # origin run_manager: the run's own socket forwards it
            run.publish({'event': 'check_hand', 'skill': skill, 'msg': words, 'origin': 'run_manager'})
        state, hook, view = current(), effect_hook(), current_robot()
        with _LOCK:
            if hook is not None:
                run_effect_hook(hook, state.world, skill, params, None, None)      # keeps only a hand it fills
            elif view is not None:
                apply_holding(state.world, view, skill, params, only_take=True)
        state.save_world()
    except Exception as e:
        log.warning('the holding belief was not updated after stopped %s: %s', skill, type(e).__name__)
    return words


def apply_holding(world, view, skill: str, params: dict, only_take: bool = False) -> None:
    """Set ``world.holding`` to what the action model says after *skill* succeeded; nothing else is changed.

    ``only_take``: the hand is never emptied (the skill did not say whether it let go)."""
    spec = view.manifest.skill(skill)
    action = spec.action if spec is not None else concrete.skill_actions(view).get(skill, '')
    if not action:
        return
    value = split_params(params)[0].get('inputs')
    step = {'action': action, 'object': '' if value is None else str(value).strip()}
    after = action_model.apply(step, world, capabilities=view.model_capabilities(), rules=action_rules.of_robot(view))
    if after.holding == world.holding or (only_take and not after.holding):
        return
    world.holding = after.holding
    world.holding_since = time.time() if after.holding else None
    world.holding_pose = None           # a record of an earlier grasp


__all__ = ['note_result', 'note_cut', 'cut_answer', 'apply_holding']

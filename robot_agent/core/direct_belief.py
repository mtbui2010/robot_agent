"""What the hand holds after a skill of a structured (direct) run, for a pack with no ``apply_skill_effect`` hook.

A direct run calls raw skills, so no planner applies their effects. A pack with the hook mirrors them itself
(``unified_agent._emit_world``, ``plan_skill``); for the others only the holding effect of a skill that reported success is
applied, by the one action model. A failed skill, or one the model cannot judge, leaves the belief as it was. A skill that
answers nothing (None: its step fails, but what it did is unknown) errs toward holding: a take is applied, a release is not.
Planner runs and single skill calls are outside ``skills.direct_run_scope`` and are not touched, except a skill that a
Stop cut or ended (:func:`note_cut`): on every path it counts as one that never answered.
"""

from __future__ import annotations

import logging
import threading
import time

from ..contract import skill_verdict
from ..skills import in_direct_run
from ..spoken import split_params
from .hook_effect import run_effect_hook
from .pack import action_rules
from .planning import action_model, concrete

log = logging.getLogger(__name__)
_LOCK = threading.Lock()                # steps joined by && finish on their own threads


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


def note_cut(skill: str, params: dict) -> str:
    """A Stop cut or ended ``skill``: a take is applied (the hand errs toward holding), a release never is, and the
    operator is told. Returns the words said. Never breaks the stop."""
    words = f'stopped during {skill}: check the hand before the next command'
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


__all__ = ['note_result', 'note_cut', 'apply_holding']

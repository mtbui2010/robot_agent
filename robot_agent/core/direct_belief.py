"""What the hand holds after a skill of a structured (direct) run, for a pack with no ``apply_skill_effect`` hook.

A direct run calls raw skills, so no planner applies their effects. A pack with the hook mirrors them itself
(``unified_agent._emit_world``, ``plan_skill``); for the others only the holding effect of a skill that reported success is
applied, by the one action model. A failed skill, or one the model cannot judge, leaves the belief as it was. A skill that
answers nothing (None: its step fails, but what it did is unknown) errs toward holding: a take is applied, a release is not.
Planner runs and single skill calls are outside ``skills.direct_run_scope`` and are not touched.
"""

from __future__ import annotations

import logging
import threading
import time

from ..contract import skill_verdict
from ..skills import in_direct_run
from ..spoken import split_params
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


__all__ = ['note_result', 'apply_holding']

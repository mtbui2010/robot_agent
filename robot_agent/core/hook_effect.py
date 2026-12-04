"""What a pack's ``apply_skill_effect`` hook is told after a step of a run, and what of its doing is kept.

A ``&&`` group tells the hook the first skill's own answer. An answer that never came (``contract.NoAnswer``, None) is
told as ``result=None``, which a hook reads as success, so everything it changed is undone; only a hand that was empty
and is now full stays full (the belief errs toward holding). What a skill releases in a group that failed stays held.
"""
from __future__ import annotations

import copy
import threading
from typing import Any

from ..contract import NoAnswer

_HAND = ('holding', 'holding_since', 'holding_pose')
_LOCK = threading.RLock()       # an undo must not take back what a parallel step's hook did meanwhile


def run_effect_hook(fn, world, skill: str, params: Any, result: Any, node: Any, group: bool = False) -> None:
    """Call the hook *fn* for *skill*; ``group``: *result* is the ``{isdone, rets}`` of a ``&&`` group."""
    group_failed = False
    if group and isinstance(result, dict) and result.get('rets'):
        group_failed = not result.get('isdone')
        result = result['rets'][0]
    unanswered = result is None or isinstance(result, NoAnswer)
    with _LOCK:
        before = copy.deepcopy(vars(world))
        try:
            fn(world, skill, params, None if unanswered else result, node)
        finally:
            if unanswered:
                _undo_all_but_a_filled_hand(world, before)
            elif group_failed and before.get('holding') and not world.holding:
                _restore(world, {name: before.get(name) for name in _HAND})


def _undo_all_but_a_filled_hand(world, before: dict) -> None:
    if not before.get('holding') and getattr(world, 'holding', None):
        before = {name: value for name, value in before.items() if name not in _HAND}
    _restore(world, before)


def _restore(world, values: dict) -> None:
    for name, value in values.items():
        setattr(world, name, value)


__all__ = ['run_effect_hook']

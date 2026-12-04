"""What a pack's ``apply_skill_effect`` hook is told after a step of a run, and when it may not empty the hand.

The belief errs toward holding. A ``&&`` group tells the hook the first skill's own answer. An answer that never came
(``contract.NoAnswer``, None) is told as ``result=None`` and what it releases stays held; so does what a skill releases
in a group that failed.
"""
from __future__ import annotations

from typing import Any

from ..contract import NoAnswer

_HAND = ('holding', 'holding_since', 'holding_pose')


def run_effect_hook(fn, world, skill: str, params: Any, result: Any, node: Any, group: bool = False) -> None:
    """Call the hook *fn* for *skill*; ``group``: *result* is the ``{isdone, rets}`` of a ``&&`` group."""
    may_empty = True
    if group and isinstance(result, dict) and result.get('rets'):
        may_empty = bool(result.get('isdone'))
        result = result['rets'][0]
    if result is None or isinstance(result, NoAnswer):
        result, may_empty = None, False
    hand = {name: getattr(world, name, None) for name in _HAND}
    try:
        fn(world, skill, params, result, node)
    finally:
        if not may_empty and hand['holding'] and not getattr(world, 'holding', None):
            for name, value in hand.items():
                setattr(world, name, value)


__all__ = ['run_effect_hook']

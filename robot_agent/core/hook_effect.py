"""What a pack's ``apply_skill_effect`` hook is told after a step of a run, and what of its doing is kept.

A ``&&`` group tells the hook the first skill's own answer. An answer that never came (``contract.NoAnswer``, None) is
told as ``result=None``, which a hook reads as success, so the hook gets a copy of the world and only a hand that was
empty and that it filled is taken over (the belief errs toward holding). What a skill releases in a group that failed
stays held. A value written from outside while the hook ran (operator PUT, reconcile) is not overwritten.
"""
from __future__ import annotations

import copy
import threading
from typing import Any

from ..contract import NoAnswer

_HAND = ('holding', 'holding_since', 'holding_pose')
_LOCK = threading.RLock()       # one hook at a time: a restore must not take back a parallel step's effect


def run_effect_hook(fn, world, skill: str, params: Any, result: Any, node: Any, group: bool = False) -> None:
    """Call the hook *fn* for *skill*; ``group``: *result* is the ``{isdone, rets}`` of a ``&&`` group."""
    group_failed = False
    if group and isinstance(result, dict) and result.get('rets'):
        group_failed = not result.get('isdone')
        result = result['rets'][0]
    with _LOCK:
        if result is None or isinstance(result, NoAnswer):
            _run_on_a_copy(fn, world, skill, params, node)
            return
        before = copy.deepcopy(vars(world))
        try:
            fn(world, skill, params, result, node)
        finally:
            if group_failed and before.get('holding') and not world.holding and not _operator_emptied(world, before):
                for name in _HAND:
                    setattr(world, name, before.get(name))


def _run_on_a_copy(fn, world, skill: str, params: Any, node: Any) -> None:
    """No answer came: the hook changes a copy, so *world* keeps every write made from outside meanwhile."""
    before, scratch = _hand_state(world), copy.deepcopy(world)
    try:
        fn(scratch, skill, params, None, node)
    finally:
        # take over only a hand the hook filled, and only if nobody wrote the hand while it ran
        if not before[0] and getattr(scratch, 'holding', None) and _hand_state(world) == before:
            for name in _HAND:
                setattr(world, name, getattr(scratch, name, None))


def _hand_state(world) -> list:
    """A snapshot of the hand fields (``holding`` first) and of who last wrote ``holding``."""
    values = [getattr(world, name, None) for name in _HAND]
    return copy.deepcopy(values + [getattr(world, 'provenance', {}).get('holding')])


def _operator_emptied(world, before: dict) -> bool:
    """Did an operator edit that emptied the hand arrive while the hook ran?"""
    entry = getattr(world, 'provenance', {}).get('holding') or {}
    if entry.get('value') is not None:          # e.g. only holding_since edited: the operator did not empty it
        return False
    return entry.get('source') == 'operator' and entry != (before.get('provenance') or {}).get('holding')


__all__ = ['run_effect_hook']

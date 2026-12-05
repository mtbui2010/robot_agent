"""Did a skill succeed? The ONE reading of a skill's answer for whoever runs skills (docs/contract.md).

The planner reads answers with ``SkillResult.from_legacy(strict=True)`` (no flag = no verdict = failure); everyone else
uses the functions here.
"""
from __future__ import annotations

from typing import Any, Optional

from .types import FailureCode, SkillResult


class NoAnswer(dict):
    """The failed answer that stands for one that never came (None, a call that raised): what was done is unknown."""


def skill_verdict(raw: Any) -> SkillResult:
    """``SkillResult.from_legacy``, except that no answer at all (None) is a failure: the robot stops."""
    return SkillResult.from_legacy(raw, strict=raw is None)


def confirmed(raw: Any) -> bool:
    """A sensor's answer says yes: a truthy ``isdone``, or without that key an ``ok`` that is exactly True."""
    if not isinstance(raw, dict):
        return False
    return bool(raw["isdone"]) if "isdone" in raw else raw.get("ok") is True


# the codes a sensor's "no" may carry and still be a look into the hand
_EMPTY_CODES = (FailureCode.GRASP_FAILED, FailureCode.DROPPED)


def sensor_reading(raw: Any) -> Optional[bool]:
    """What a sensor read: True (yes), False (no) or None (unknown: it failed, said nothing or could not look).

    A "no" counts only when it is bare (no code, no message) or says the grasp is empty (``grasp_failed``,
    ``dropped``), or says ``holding: False`` beside it: a failed call explains itself, so it is never read as an empty
    hand. A ``NoAnswer`` (cut by a stop, never answered) is unknown whatever code it kept."""
    if isinstance(raw, NoAnswer):
        return None
    if isinstance(raw, SkillResult):
        verdict = raw
    elif isinstance(raw, dict) and raw.get("isdone", raw.get("ok")) is not None:
        if confirmed(raw):
            return True
        verdict = SkillResult.from_legacy({**raw, "isdone": False})
    else:
        return None                                       # no answer, or one without a yes or no
    if verdict.ok:
        return True
    # no code of its own: a bare "no", or one that says in data that nothing is held
    plain = verdict.code is FailureCode.UNKNOWN and (not verdict.msg or verdict.data.get("holding") is False)
    return False if plain or verdict.code in _EMPTY_CODES else None


def stop_confirmed(raw: Any) -> bool:
    """A stop or cancel hook says it stopped: ``True``, a successful ``SkillResult`` or a :func:`confirmed` dict.
    Saying nothing (None, '', a dict with neither flag, ...) confirms nothing."""
    if isinstance(raw, SkillResult):
        return raw.ok
    return raw is True or confirmed(raw)


def group_answer(raw: Any) -> Any:
    """An open-loop ``&&`` member's answer: an empty one that is not a dict ('', 0, [], ()) fails, as unanswered."""
    empty = isinstance(raw, (str, bytes, int, float, list, tuple, set)) and not isinstance(raw, bool) and not raw
    return NoAnswer(isdone=False, msg=f'the step answered {raw!r}') if empty else raw


def step_answer(raw: Any) -> dict:
    """The answer as the dict a plan reads: a failure always says ``isdone: False``.

    A successful dict is returned as it is; a failed one keeps its keys; anything else takes the contract's shape."""
    verdict = skill_verdict(raw)
    if raw is None:
        return NoAnswer(verdict.to_legacy())
    if not isinstance(raw, dict):
        return verdict.to_legacy()
    if verdict.ok or raw.get("isdone") is False:
        return raw
    return {"msg": verdict.msg, **raw, "isdone": False}

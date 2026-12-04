"""Did a skill succeed? The ONE reading of a skill's answer for whoever runs skills (docs/contract.md).

The planner reads answers with ``SkillResult.from_legacy(strict=True)`` (no flag = no verdict = failure); everyone else
uses the functions here.
"""
from __future__ import annotations

from typing import Any

from .types import SkillResult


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

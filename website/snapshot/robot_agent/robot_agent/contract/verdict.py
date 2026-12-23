




































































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

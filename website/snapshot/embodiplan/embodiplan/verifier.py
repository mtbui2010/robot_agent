













































def verify_step(
    step: dict,
    state: SymbolicState,
    containers: set[str] | None = None,
    *,
    capabilities: Capabilities | dict | None = None,
) -> tuple[bool, str | None, str | None]:
    """Check whether `step` is admissible in `state` (legacy shape of
    ``action_model.check``: the first error only, warnings ignored).

    Returns (ok, code, reason).
        ok=True  → step is valid; reason is None
        ok=False → reason describes the violation, code is a short tag
    """
    for v in check(step, state, containers=containers, capabilities=capabilities):
        if v.is_error:
            return False, v.code, v.reason
    return True, None, None


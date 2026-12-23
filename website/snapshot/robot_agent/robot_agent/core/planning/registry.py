






























_BUILTIN = {
    "sage": ".backends.pyplanner_sage:SageBackend",
    "llm_direct": ".backends.llm_direct:LlmDirectBackend",
}
# Names advertised to users on an unknown-backend error.
_AVAILABLE = tuple(_BUILTIN)
ENTRY_POINT_GROUP = "robot_agent.planners"



































def resolve_planner(name: str):
    """``(factory, builtin)``: the planner class (or factory) behind ``name``.

    Raises ValueError for an unknown name (the message lists the choices)."""
    key = backend_name((name or "").strip())
    low = key.lower()
    if low in _BUILTIN:
        return _load_ref(_BUILTIN[low], __package__), True
    if ":" in key:
        return _load_ref(key), False
    eps = _entry_points()
    ep = eps.get(low)
    if ep is not None:
        try:
            return ep.load(), False
        except Exception as e:
            raise ValueError(f"planner {name!r}: entry point {ep.value!r} failed to load ({e})") from e
    available = ", ".join(_AVAILABLE + tuple(sorted(eps)))
    raise ValueError(
        f"unknown planner {name!r}; available planners: {available} "
        f"(or 'package.module:Class', or an entry point in group {ENTRY_POINT_GROUP!r})"
    )





























































    factory, builtin = resolve_planner(name)

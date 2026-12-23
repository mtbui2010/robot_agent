



















ASSIST = "assist"               # the request name of the AssistLoop (understanding / clarification / guard, any planner)
PLAIN = "sage_plain"            # the request name of the plain ClosedLoop around the SAGE backend
BACKEND = "sage"                # the registry key of the SAGE backend
_REQUEST_BACKEND = {ASSIST: BACKEND, PLAIN: BACKEND, "direct": "llm_direct"}
_OLD_BACKEND = {"grace": BACKEND}       # bridge B1 (lower case)
_OLD_REQUEST = {"grace": PLAIN}         # bridge B4 (lower case)










































def loop_choice(planner, env_planner=None) -> Tuple[Optional[str], bool]:
    """``(backend, assist)`` for a request: the ClosedLoop backend (None: not chosen, or not a planner name)
    and whether the AssistLoop runs it (``assist``, or no backend chosen and ``ROBOT_AGENT_PLANNER=assist``)."""
    name = request_name(planner) if planner else None
    backend = _REQUEST_BACKEND.get(name) if name else None
    if backend is None and name:
        from .registry import is_planner_name
        backend = name if is_planner_name(name) else None
    return backend, name == ASSIST or (backend is None and request_name(env_planner) == ASSIST)


def loop_backend(name):
    """The backend a ClosedLoop config names (a request name or an old name is accepted too)."""
    return backend_name({ASSIST: BACKEND, PLAIN: BACKEND}.get(name, name))

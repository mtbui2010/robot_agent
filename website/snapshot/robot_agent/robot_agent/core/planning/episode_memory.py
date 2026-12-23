































def record_mode(value: Optional[str] = None) -> str:
    """The recording policy: ``value`` (a loop option), else ``$ROBOT_AGENT_MEMORY_RECORD``,
    else ``observed``. An unknown value is ``observed``."""
    v = (value or os.environ.get("ROBOT_AGENT_MEMORY_RECORD") or "observed").strip().lower()
    return v if v in RECORD_MODES else "observed"



























def record(planner: Any, task: str, completed: list, meta: Optional[dict] = None) -> bool:
    """``planner.record_episode(task, completed[, meta=])`` when the planner has it (best-effort:
    a memory error never fails a run). True when the planner recorded it."""
    fn = getattr(planner, "record_episode", None)
    if not callable(fn):
        return False
    try:
        try:
            takes_meta = "meta" in inspect.signature(fn).parameters
        except (TypeError, ValueError):
            takes_meta = False
        out = fn(task, completed, meta=meta) if takes_meta and meta else fn(task, completed)
        return out is not False
    except Exception as e:                      # never fail a finished run on its memory
        log.warning("episode not recorded (%s): %r", e, task)
        return False

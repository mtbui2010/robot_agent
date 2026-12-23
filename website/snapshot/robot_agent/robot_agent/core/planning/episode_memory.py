































def record_mode(value: Optional[str] = None) -> str:
    """The recording policy: ``value`` (a loop option), else ``$ROBOT_AGENT_MEMORY_RECORD``,
    else ``observed``. An unknown value is ``observed``."""
    v = (value or os.environ.get("ROBOT_AGENT_MEMORY_RECORD") or "observed").strip().lower()
    return v if v in RECORD_MODES else "observed"



























def record(planner: Any, task: str, completed: list, meta: Optional[dict] = None) -> bool:
    """``planner.record_episode(task, completed[, meta=])`` when the planner has it (best-effort:

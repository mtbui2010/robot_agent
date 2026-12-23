


















# embodiplan is imported on first use, not at import time: importing the package loads
# all its planners (and `requests`), and `import robot_agent.core.planning` stays light.


@functools.lru_cache(maxsize=None)
def _model():
    try:
        from embodiplan import action_model as am
    except ImportError as e:  # pragma: no cover - depends on install
        raise ImportError(
            "robot_agent needs embodiplan>=0.2.1,<0.3 with embodiplan.action_model "
            "(pip install -e ../embodiplan)"
        ) from e
    return am





























    # ACTION_MODEL_VERSION, Capabilities, Violation, ROBOT_ACTIONS (the model's vocabulary), and
    # ROBOT_CAPABILITIES: the core's default body, one hand and Find only looks (a found place
    # still needs a MoveTo). The loops use the robot's own (``RobotView.model_capabilities``).
    if name == "ROBOT_CAPABILITIES":
        return _model().Capabilities(hands=1, find_reaches=False)
    if name in ("ACTION_MODEL_VERSION", "Capabilities", "Violation", "ROBOT_ACTIONS"):
        return getattr(_model(), name)

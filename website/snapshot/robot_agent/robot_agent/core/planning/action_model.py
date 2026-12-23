





























































    # ACTION_MODEL_VERSION, Capabilities, Violation, ROBOT_ACTIONS (the model's vocabulary), and
    # ROBOT_CAPABILITIES: the core's default body, one hand and Find only looks (a found place
    # still needs a MoveTo). The loops use the robot's own (``RobotView.model_capabilities``).
    if name == "ROBOT_CAPABILITIES":
        return _model().Capabilities(hands=1, find_reaches=False)
    if name in ("ACTION_MODEL_VERSION", "Capabilities", "Violation", "ROBOT_ACTIONS"):
        return getattr(_model(), name)

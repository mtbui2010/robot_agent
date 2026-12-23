









































class FakeDriver(Driver, JointsSetpoint, ArmKinematics, LineGoalCheck, GripperSetpoint,
                 BaseSetpoint, MapSource, CameraSource, LidarSource, GoalControl, SimControls):
    """Moves every part toward its target at the declared speed. It never judges success."""

    # the `device` of results
    device = "fake"

    def __init__(self, declaration, style="goal", realtime=False, step=0.02, without=(),
                 stubborn=()):
        self._declared = declaration.capabilities
        self._backend = declaration.backend.name if declaration.backend else "fake"
        self._styles = style  # "goal" | "setpoint" | {capability: style}
        self._without = set(without)  # capabilities or "cap/command" this fake pretends to lack
        self._stubborn = set(stubborn)  # "cap/command" that stop() cannot end
        self._realtime, self._step = realtime, step
        self._lock = threading.RLock()  # the API calls from several threads
        self.stop_count = 0  # how often stop() was called (tests look)

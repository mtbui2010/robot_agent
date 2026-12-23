











class HardwareBackend(HardwareBase):
    """Starts disarmed; clips every target; a silent link disarms; estop is latched."""

    capabilities = frozenset()  # no camera unless a later transport offers frames

    def __init__(self, profile, transport, watchdog_s):
        check_watchdog_s(watchdog_s)  # nan or <= 0 would disable the watchdog
        for spec in profile.joints:  # limits are re-checked here, never trusted from the loader
            check_joint_limits(spec)
        self._profile = profile  # joint limits come only from here
        self._joints = {j.name: j for j in profile.joints}  # lookup by name
        self._transport = transport  # injected link (fake in tests)
        self._watchdog_s = watchdog_s  # silence allowed before disarm
        # only a real True loosens the limits: the string "false" must not
        self._allow_assumed = getattr(profile, "allow_assumed_limits", False) is True
        self._watchdog = None  # created at connect (needs the clock)
        self._armed = False  # commands refused until arm()
        self._estopped = False  # latched until clear_estop()
        self._connected = False
        self._closed = False
        self._held = {}  # last finite positions read from the robot
        self._window_start = 0.0  # transport time of arming or the last send































    def arm(self):
        """Allow commands; refused while the estop is latched."""
        self._check_connected()
        if self._estopped:
            raise refusal("arm: estop is latched, call clear_estop() first")
        self._read_state()  # the held positions are what a hold sends
        self._armed = True
        self._watchdog.feed()  # the silence timer starts at arming
        self._window_start = self._transport.now()  # first step window starts now

    def disarm(self):
        """Refuse commands again and hold the robot where it is."""
        was_armed = self._armed
        self._armed = False
        if was_armed and self._connected and not self._closed:
            self._send_hold()

    def estop(self):
        """Disarm at once, latch until clear_estop(), and tell the robot to hold."""
        self._armed = False  # flags first: they hold even if the transport fails below
        self._estopped = True
        if self._connected and not self._closed:
            self._send_hold()

    def clear_estop(self):
        """Explicit first step of re-arming after an estop."""
        self._estopped = False












    def set_joint_targets(self, targets):
        """Validate, clip and send; any refusal sends nothing."""
        self._check_connected()
        self._enforce_watchdog()
        if self._estopped:
            raise refusal("estop is latched")
        if not self._armed:
            raise refusal("disarmed: call arm() first")
        clean = validate_targets(self._joints, targets)
        clipped = self._clip_all(clean)
        self._transport.send(clipped)  # only now does anything leave the process
        self._window_start = self._transport.now()
        self._watchdog.feed()  # a sent command is a sign of life

    # ----- helpers -----
    def _clip_all(self, clean):
        """Clip every target from the REAL position read now; refuse when it is unknown."""
        now = self._transport.now()
        dt = now - self._window_start  # time since arming or the last send bounds the move
        real = self._read_state(feed=False)  # this read must not feed the watchdog
        out = {}
        for name, value in clean.items():
            if name not in real:  # never guess a position from the last command
                raise refusal(f"joint {name!r}: no state, the real position is unknown")
            out[name] = clip_target(self._joints[name], value, real[name], dt, self._allow_assumed)
        return out




















    def _send_hold(self):
        """Send the last read positions so the robot stops where it is; reset the step reference."""
        self._read_state()  # best effort: the freshest reading is the best hold point
        if self._held:  # nothing known: the real transport must stop the robot by itself
            self._transport.send(dict(self._held))

    def _enforce_watchdog(self):
        """On silence: hold the last read positions, disarm, and refuse the call."""
        if not self._armed or not self._watchdog.expired():
            return  # silence only matters while commands are allowed
        self._armed = False
        if self._held:  # hold where the robot last was
            self._transport.send(dict(self._held))
        raise refusal(f"watchdog: no command or state within {self._watchdog_s} s, disarmed")

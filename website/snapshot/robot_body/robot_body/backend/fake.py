




















class FakeBackend(SimBackend):
    """Joints jump to the clipped target at the next step; every call is recorded in `calls`."""

    def __init__(self, with_camera=False, fixed_dt=None):
        if fixed_dt is not None and not (math.isfinite(fixed_dt) and fixed_dt > 0):
            raise ValueError(f"fixed_dt must be finite and > 0, got {fixed_dt!r}")
        self._fixed_dt = fixed_dt  # None = any dt; a number = an engine with one physics step size
        self.capabilities = frozenset({"physics", "camera"} if with_camera else {"physics"})
        self.calls = []  # ("load_world" | ("targets", d) | "step" | "reset" | "close")
        # nothing is loaded until load_world: no profile, no joint state, time 0
        self._profile = None
        self._state, self._pending, self._time = {}, {}, 0.0
        self._closed = False

    @classmethod
    def minimal(cls):
        """The smallest fake: physics only, no camera."""
        return cls(with_camera=False)

    def _check_ready(self):
        """Raise if closed or not loaded yet."""
        if self._closed:  # use after close is a caller bug
            raise BackendError("backend is closed")
        if self._profile is None:  # a world must be loaded before any state call
            raise NotLoaded("call load_world first")

    def load_world(self, profile, world=None):
        self._check_closed()
        self.require_profile_needs(profile)  # Unsupported when the profile needs more than we offer
        # loading again starts from scratch: home pose, time 0
        self.calls.append("load_world")
        self._profile = profile
        self._home()










    def joint_state(self):
        self._check_ready()
        return dict(self._state)  # a copy: the caller cannot change the backend

    def set_joint_targets(self, targets):
        self._check_ready()
        clean = validate_targets(self._state, targets)  # all or nothing
        self.calls.append(("targets", dict(clean)))  # the raw request, for tests
        self._pending.update(clip_to_limits(self._profile, clean))  # applied at the next step

    def step(self, dt):
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:  # time never runs backwards
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        self.calls.append("step")
        self._state.update(self._pending)  # ideal joints reach their target
        self._pending = {}
        # a fixed-step engine moves whole physics steps only, and reports what it really moved
        advanced = dt if self._fixed_dt is None else round(dt / self._fixed_dt) * self._fixed_dt
        self._time += advanced
        return advanced

    def sim_time(self):
        self._check_ready()
        return self._time

    def reset(self):
        self._check_ready()
        self.calls.append("reset")
        self._home()  # same world, home pose, time 0

    def camera_frame(self, name):
        self.require("camera")  # Unsupported even before load_world
        self._check_ready()
        for camera in self._profile.cameras:
            if camera.name == name:
                size = camera.size_wh.value
                if size is None:  # the profile says "unknown": never guess a frame size
                    raise Unsupported(f"camera {name!r}: size_wh is unknown in the profile")
                return self._grid(*size)
        raise refusal(f"unknown camera {name!r}")

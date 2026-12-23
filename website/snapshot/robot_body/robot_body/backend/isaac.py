



















class IsaacBackend(SimBackend):
    """Physics from Isaac Lab; time moves in whole physics steps (the real advance is returned)."""

    capabilities = frozenset({"physics"})  # plus "camera" per instance when mounts are given

    def __init__(self, urdf, out_dir, headless=True, runtime=None, cameras=None):
        # the world (a URDF path), where the converted USD goes, and whether a window opens
        self._urdf, self._out_dir, self._headless = urdf, out_dir, headless
        self._cameras = dict(cameras or {})  # {camera name: CameraMount}; none = no camera
        if self._cameras:  # the capability exists only when something is mounted
            self.capabilities = frozenset({"physics", "camera"})
        self._runtime = runtime  # None until load_world: the engine is only touched then
        # nothing is loaded, started or closed yet
        self._profile = None
        self._built = False  # the Isaac world can be built once; later loads reset it
        self._app_started = False
        self._closed = False
        # sim seconds so far; dt asked for but not yet a whole step
        self._time, self._owed = 0.0, 0.0
        # what was changed or differs, for the caller and the logs
        self.notes, self.parity_notes = [], []



























    def load_world(self, profile, world=None):
        """Build the world for the profile (`world` may name another URDF); a second call resets."""
        self._check_open()
        # Unsupported when the profile asks for more than physics
        self.require_profile_needs(profile)
        if self._built:  # Isaac cannot rebuild a stage: back to home instead
            self._profile = profile
            self.reset()
            return
        runtime = self.start_app()  # the app must run before the world is built
        urdf = world if world is not None else self._urdf  # the URDF is the world
        pose, groups = self._plan(profile, runtime.read_limits(urdf))
        if self._cameras:  # the cameras are spawned with the robot
            runtime.build_world(urdf, self._out_dir, pose, groups, cameras=self._cameras)
        else:
            runtime.build_world(urdf, self._out_dir, pose, groups)
        self._built = True  # the stage exists now, even if a joint check below refuses
        self._require_joints(profile, runtime)
        # loaded: joints at home, time 0
        self._profile = profile
        self._time, self._owed = 0.0, 0.0

    def _plan(self, profile, urdf_limits):
        """(home pose, actuator groups) from the profile; notes and parity lines are kept and
        logged."""
        # Isaac refuses a home outside its limits
        pose, notes = isaac_pose.home_pose(profile, urdf_limits)
        # PD gains from the profile joints
        table, gain_notes = isaac_gains.gains_from_profile(profile)
        self.notes = notes + gain_notes
        # a check only, never a clip
        self.parity_notes = isaac_pose.limit_mismatches(profile, urdf_limits)
        for line in self.notes + self.parity_notes:  # every difference leaves a trace
            LOG.warning("isaac: %s", line)
        names = [joint.name for joint in profile.joints]  # profile order
        return pose, isaac_gains.actuator_groups(table, names)















    def set_joint_targets(self, targets):
        """Validate (all or nothing), clip by the profile limits, hold as PD position targets."""
        self._check_ready()
        names = [joint.name for joint in self._profile.joints]  # the only joints a caller may name
        clean = validate_targets(names, targets)  # a bad entry changes nothing
        # the profile clips
        self._runtime.set_position_targets(clip_to_limits(self._profile, clean))

    def step(self, dt):
        """Advance whole physics steps; returns the seconds really advanced (a small dt is carried
        over)."""
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:  # time never runs backwards
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        physics_dt = self._runtime.physics_dt()
        self._owed += dt  # time asked for and not yet simulated
        count = int(self._owed / physics_dt + EPS)  # whole steps that fit
        for _ in range(count):
            self._runtime.step_once()
        # the remainder waits for the next call; sim time grows by exactly what is returned
        advanced = count * physics_dt
        self._owed = max(self._owed - advanced, 0.0)
        self._time += advanced
        return advanced

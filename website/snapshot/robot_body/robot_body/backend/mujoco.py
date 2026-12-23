
















































class MuJoCoBackend(SimBackend):
    """Joints follow their position actuators; step(dt) runs whole physics steps."""

    def __init__(self, with_camera=False):
        # the camera needs an OpenGL context, so it is opt-in
        self.capabilities = frozenset({"physics", "camera"} if with_camera else {"physics"})
        self._model = self._data = None  # the engine objects, set by load_world
        self._profile = None
        self._camera_names = {}  # profile camera name -> MJCF camera name
        self._renderers = {}  # (width, height) -> mujoco.Renderer, created on first frame
        self._qpos_adr = {}  # joint name -> index in data.qpos
        self._actuator = {}  # joint name -> index in data.ctrl (only driven joints)
        self._time = 0.0
        self._closed = False
        self._attached = False  # True when a host program owns the model, the data and the stepping
        self._lock = contextlib.nullcontext()  # the host's lock (attach), held on access
        self._on_target = None  # host hook called with the joint names before targets are written

    # ----- loading -----
    def load_world(self, profile, world=None):
        self._check_closed()
        self.require_profile_needs(profile)  # Unsupported when the profile asks for more
        path, camera_names = resolve_world(profile, world)
        mujoco = _engine()
        if not path.is_file():  # a clear refusal instead of an engine traceback
            raise refusal(f"load_world: mjcf file not found: {path}")
        model = mujoco.MjModel.from_xml_path(str(path))
        self._close_renderers()  # a previous world's renderers are for the old model
        self._model, self._data, self._profile = model, mujoco.MjData(model), profile
        self._camera_names = camera_names
        self._map_joints(mujoco)
        self.reset()

    def attach(self, profile, model, data, lock=None, on_target=None):
        """Wrap a model and data that a host already steps (its physics thread keeps the clock).

        `lock` is the host's lock (held for every read and write); `on_target(names)` is called
        before targets are written, so the host can cancel its own trajectories for those joints.
        step() then advances nothing, and reset() belongs to the host."""
        self._check_closed()
        self._model, self._data, self._profile = model, data, profile  # the host owns these
        self._attached = True  # step and reset no longer own the world
        self._lock = lock if lock is not None else contextlib.nullcontext()  # no lock: no waiting
        self._on_target = on_target  # may stay None
        self._map_joints(_engine())  # the profile and the model must agree on the joints

    def _map_joints(self, mujoco):
        """Find each profile joint in the model and the position actuator that drives it."""
        missing = [j.name for j in self._profile.joints
                   if mujoco.mj_name2id(self._model, mujoco.mjtObj.mjOBJ_JOINT, j.name) < 0]
        if missing:  # the profile and the MJCF disagree: name every missing joint
            raise refusal(f"load_world: joints not in the mjcf: {missing}")
        ids = {j.name: self._model.joint(j.name).id for j in self._profile.joints}
        self._qpos_adr = {name: int(self._model.jnt_qposadr[jid]) for name, jid in ids.items()}
        by_joint = {int(self._model.actuator_trnid[a][0]): a for a in range(self._model.nu)}
        self._actuator = {name: by_joint[jid] for name, jid in ids.items() if jid in by_joint}



















    def set_joint_targets(self, targets):
        self._check_ready()
        clean = validate_targets(self._qpos_adr, targets)  # all or nothing
        undriven = [name for name in clean if name not in self._actuator]
        if undriven:  # a joint with no position actuator cannot be commanded
            raise refusal(f"joints with no position actuator in the mjcf: {undriven}")
        clipped = clip_to_limits(self._profile, clean)  # profile limits first
        with self._lock:  # one consistent write against the host's physics thread
            if self._on_target is not None:  # the host drops its own motion for these joints
                self._on_target(list(clipped))
            for name, value in clipped.items():  # the actuator holds each value from now on
                self._data.ctrl[self._actuator[name]] = self._clip_to_ctrl_range(name, value)

    def _clip_to_ctrl_range(self, name, value):
        """The actuator's own range too, when the engine limits it (the tighter one wins)."""
        index = self._actuator[name]  # the actuator that drives this joint
        if not self._model.actuator_ctrllimited[index]:  # no active range: the profile clip stands
            return value
        low, high = self._model.actuator_ctrlrange[index]  # the engine's range for this actuator
        return float(min(max(value, low), high))

    # ----- time -----
    def step(self, dt):
        self._check_ready()
        if self._attached:  # the host steps the engine; asking for time here moves nothing
            return 0.0
        if not math.isfinite(dt) or dt < 0:  # time never runs backwards
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        physics_dt = float(self._model.opt.timestep)
        count = round(dt / physics_dt)  # whole physics steps only
        mujoco = _engine()
        for _ in range(count):
            mujoco.mj_step(self._model, self._data)
        advanced = count * physics_dt  # what really passed, returned to the caller
        self._time += advanced
        return advanced

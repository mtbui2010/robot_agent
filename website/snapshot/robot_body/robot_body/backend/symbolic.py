












class SymbolicWorld(Protocol):
    """What the backend needs from a symbolic world (symbolic_robot's robot fits it)."""

    def call(self, skill: str, **args) -> Any:
        """Run a skill; returns an object with ok, msg and duration_s."""

    def snapshot(self) -> dict:
        """The world as JSON-able data."""

    def reset(self) -> None:
        """Back to the start state."""


class SymbolicBackend(SimBackend):
    """Ideal joints plus skills and symbolic state; time moves by step() and skill durations."""

    capabilities = frozenset({"skills", "symbolic_state"})  # never physics or camera















    def load_world(self, profile, world=None):
        """`world` is a SymbolicWorld or a callable that returns one; joints go to home."""
        if self._closed:
            raise BackendError("backend is closed")
        self.require_profile_needs(profile)  # Unsupported when the profile needs more than we offer
        if world is None:  # the symbolic world is the whole point of this backend
            raise refusal("symbolic backend needs a world")
        if inspect.isclass(world) or inspect.isroutine(world):
            world = world()  # a factory: build the world now
        self._profile, self._world = profile, world  # keep both for every later call
        self._world.reset()  # a second load_world starts fresh
        self._home()































    def call_skill(self, name, **args):
        """Run a skill in the world; its duration_s advances sim time; returns the result."""
        self._check_ready()
        result = self._world.call(name, **args)  # an unknown skill is a result, not an exception
        self._time += float(getattr(result, "duration_s", 0.0) or 0.0)  # skills take sim time
        return result

    def symbolic_state(self):
        """{"world": snapshot}; JSON-able and unchanged by step() (time is sim_time())."""
        self._check_ready()
        return {"world": self._world.snapshot()}  # plain data, same bytes for the same world

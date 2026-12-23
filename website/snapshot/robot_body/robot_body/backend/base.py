






















def validate_targets(joint_names, targets):
    """Refuse a non-dict, an empty dict, unknown names and non-finite or non-number values.

    Returns {name: float}. Nothing is coerced: a str such as '0.1' or a bool is refused.
    """
    if not isinstance(targets, Mapping):  # None, list, str, number: no raw TypeError later
        raise refusal(f"targets must be a dict of name to number, got {type(targets).__name__}")
    if not targets:  # an empty command is not a command (and never a sign of life)
        raise refusal("empty command: no joint targets given")
    clean = {}  # validated copy; the caller's dict is never touched
    for name, value in targets.items():
        if name not in joint_names:  # a typo must not silently do nothing
            raise refusal(f"unknown joint {name!r}")
        if not _is_real_number(value):  # str, bool, None, dict, list are never coerced
            raise refusal(f"joint {name!r}: target must be a real number, got {value!r}")
        number = float(value)  # numpy scalars and ints become float
        if not math.isfinite(number):  # nan/inf would poison every later clip
            raise refusal(f"joint {name!r}: non-finite target {value!r}")
        clean[name] = number
    return clean


def clip_to_limits(profile, targets):
    """Clip each target to its profile joint limits (the body is the last line of defence)."""
    by_name = {joint.name: joint for joint in profile.joints}  # limits come only from the profile
    return {name: min(max(value, by_name[name].lower.value), by_name[name].upper.value)
            for name, value in targets.items()}








class Backend(ABC):
    """What every backend offers: state, targets, optional camera, close."""

    capabilities: frozenset = frozenset()  # subclasses declare what they can do

    def require(self, capability):
        """Raise Unsupported unless this backend declares the capability."""
        if capability not in self.capabilities:  # never fake a feature the backend does not declare
            raise Unsupported(f"backend lacks capability {capability!r}")

    def require_profile_needs(self, profile):
        """Raise Unsupported when the profile asks for a capability this backend lacks."""
        for capability in sorted(getattr(profile, "capabilities", ()) or ()):
            self.require(capability)  # the profile names what the robot needs from a backend

    @abstractmethod
    def joint_state(self) -> dict:
        """{joint name: position} for EVERY profile joint, in profile order."""

    @abstractmethod
    def set_joint_targets(self, targets: Mapping) -> None:
        """Apply targets by name; unknown name or non-finite value raises Refused."""

    def camera_frame(self, name):
        """One camera frame; Unsupported unless the backend has the `camera` capability."""
        self.require("camera")
        raise Unsupported(f"camera {name!r}: not implemented by this backend")

    @abstractmethod
    def close(self) -> None:
        """Release resources; calling it twice is fine."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()  # always release, even after an error
        return False


class SimBackend(Backend):
    """A simulator: it loads a world, advances time by step(dt) and can reset."""

    @abstractmethod
    def load_world(self, profile, world=None) -> None:
        """Build the world for the profile; joints start at home, time at 0."""

    @abstractmethod
    def step(self, dt: float) -> float:
        """Advance about dt seconds; return the simulated seconds REALLY advanced.

        A fixed-step engine advances whole physics steps (it may advance less, or 0), so the caller
        must use the return value. sim_time() grows by exactly the return value."""

    @abstractmethod
    def sim_time(self) -> float:
        """Simulated seconds since load_world or reset."""

    @abstractmethod
    def reset(self) -> None:
        """Back to the home pose and time 0 in the same world."""


class HardwareBackend(Backend):
    """The real robot: starts disarmed; the safety layer lives in the concrete class."""

    @abstractmethod
    def connect(self) -> None:
        """Open the injected transport (never a real link in tests)."""

    @abstractmethod
    def arm(self) -> None:
        """Allow commands (refused while estopped)."""

    @abstractmethod
    def disarm(self) -> None:
        """Refuse commands again."""

    @abstractmethod
    def estop(self) -> None:
        """Disarm at once; latched until an explicit re-arm."""

    @property
    @abstractmethod
    def is_armed(self) -> bool:
        """True while commands are accepted."""

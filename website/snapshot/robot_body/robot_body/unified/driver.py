



















# short driver names of this package; anything else is "module:factory"
BUILTIN_DRIVERS = {"fake": "robot_body.unified.fake:FakeDriver",
                   "mujoco": "robot_body.unified.mujoco.driver:build",
                   "isaac": "robot_body.unified.isaac.driver:build"}
MODES = ("sim", "real", "fake")  # reported as `mode` by GET /health


class DriverError(RuntimeError):
    """The driver could not do what was asked."""


class ConnectionLost(DriverError):
    """The robot, the engine or a sensor does not answer."""













































































class Driver(ABC):
    """The smallest thing every backend offers. Methods may be called from several threads.

    Two methods are optional and not declared here (the API looks for them):
        commanded_widths() -> {gripper: m}  what each finger is told to hold; GET /state adds it
            as `commanded_width` while the gripper rests
        holding_joints(arm) -> (joint, ...)  joints a straight line of that arm holds still
    """

    device: str = ""  # the `device` of results
    # status the process must end with, for a driver whose close() ends it (Isaac): set on failure
    exit_code: int = 0

    @abstractmethod
    def describe(self) -> DriverInfo:
        """Capabilities, styles and the behaviour on a lost connection."""

    @abstractmethod
    def now(self) -> float:
        """The driver's clock in s: simulated time for a sim, monotonic time for a robot.
        State times, timeouts and settle times are counted on it."""

    @abstractmethod
    def sleep(self, seconds: float) -> None:
        """Let about `seconds` pass on the driver's clock (a sim may step itself here)."""

    @abstractmethod
    def state(self) -> State:
        """The newest measurement (old when updates are lost); ConnectionLost when none."""

    @abstractmethod
    def stop(self) -> None:
        """Stop all motion now and hold; safe to call at any time and more than once."""

    @abstractmethod
    def health(self) -> Health:
        """Never raises: a broken connection is ok=False."""

    def close(self) -> None:
        """Release resources; calling it twice is fine."""


class SimControls(ABC):
    """Extra methods of a sim driver (not reachable from a skill)."""

    resets = 0  # reset() counts up: the API then forgets where held joints belonged (held.py)

    @abstractmethod
    def load(self, scene) -> None:
        """Build the world of the backend's `scene`."""

    @abstractmethod
    def reset(self) -> None:
        """Back to the start of the scene."""

    @abstractmethod
    def step(self, dt: float) -> float:
        """Advance the physics; returns the simulated seconds really advanced."""


class HardwareControls(ABC):
    """Extra methods of a real robot driver."""

    @abstractmethod
    def arm(self) -> None:
        """Allow motion."""

    @abstractmethod
    def disarm(self) -> None:
        """Refuse motion."""

    @abstractmethod
    def estop(self) -> None:
        """The robot's own software stop (never a replacement for the hard button)."""


































def load_driver(declaration) -> Driver:
    """Build the driver the chosen backend names: factory(declaration) -> Driver."""
    if declaration.backend is None:  # the caller chose no backend: there is nothing to build
        raise DriverError("load the declaration with a backend")
    name = declaration.backend.driver
    # a builtin short name stands for its module:factory
    module_name, _, factory = BUILTIN_DRIVERS.get(name, name).partition(":")
    if not factory:  # neither a builtin name nor module:factory
        raise DriverError(f"unknown driver {name!r}: use 'module:factory' or one of "
                          f"{sorted(BUILTIN_DRIVERS)}")
    return getattr(importlib.import_module(module_name), factory)(declaration)

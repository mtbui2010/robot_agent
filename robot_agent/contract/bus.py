"""The neutral robot bus: what skills and the core use instead of rclpy and ROS message types. See docs/bus.md.

Pure Python, standard library only at import time (numpy is only a type here). Units: SI (rad, rad/s, N*m, m, quaternion
xyzw, time in float seconds). Image arrays: (H, W, 3) uint8, always RGB, read-only (a caller that edits must `.copy()`).
Every method may be called from any thread; `latest()` / `snapshot()` never block; `close()` is idempotent.
Errors are exceptions that derive from `BusError` (a `RuntimeError`); the two non-failures are `latest()` -> None
(nothing received yet) and `wait_ready()` -> False (timeout).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional, Protocol, Sequence, Tuple, Union, runtime_checkable

if TYPE_CHECKING:  # numpy is only a type here: importing this module needs nothing
    import numpy as np

BUS_API_VERSION = "1.0"


# ---- errors ----------------------------------------------------------------------------------------------------------
class BusError(RuntimeError):
    """Base of every bus failure. `.where` names the channel / service / controller group the failure is about."""

    def __init__(self, message: str = "", where: str = "") -> None:
        super().__init__(message)
        self.where = where


class BusUnavailable(BusError):
    """The peer is not there: service did not appear in time, no such camera stream, ROS not importable."""


class BusTimeout(BusError, TimeoutError):
    """The peer was there but did not answer within `timeout_s`."""


class BusRejected(BusError):
    """The peer answered and said no (a controller switch with ok=False, an action that was aborted)."""


class BusEstopped(BusRejected):
    """Not sent: the agent's emergency stop is latched (docs/safety.md). Nothing left this process."""


class BusConfigError(BusError, ValueError):
    """The caller named something the bus was not configured with (unknown camera / channel / group), or a bad spec."""


# ---- data (frozen: safe to share between threads) --------------------------------------------------------------------
@dataclass(frozen=True)
class CameraSpec:
    """A named camera. `topic` is the channel name in the robot's graph. `compressed=None`: decide by the name (ends with
    'compressed' = compressed image, else raw). `size_wh` = (w, h): the adapter resizes before it stores the frame;
    None = native size. `queue` = how many frames the transport may queue."""
    name: str
    topic: str
    compressed: Optional[bool] = None
    size_wh: Optional[Tuple[int, int]] = None
    queue: int = 1


@dataclass(frozen=True)
class CameraFrame:
    camera: str                 # CameraSpec.name
    rgb: "np.ndarray"           # (H, W, 3) uint8 RGB, read-only
    stamp_s: float
    seq: int                    # 1, 2, 3 ... per stream, counts the frames STORED by the adapter


@dataclass(frozen=True)
class JointStateSpec:
    topic: str = "/joint_states"
    queue: int = 10


@dataclass(frozen=True)
class JointState:
    names: Tuple[str, ...]
    position: Tuple[float, ...]            # rad (m for prismatic); same length as names, or empty
    velocity: Tuple[float, ...] = ()
    effort: Tuple[float, ...] = ()
    stamp_s: float = 0.0


@dataclass(frozen=True)
class CommandChannelSpec:
    """A named command channel that takes a flat float vector (layout 'float_array': the only one today; the adapter maps
    layout -> message type through the profile `message_types`)."""
    name: str
    topic: str
    layout: str = "float_array"
    queue: int = 10


@dataclass(frozen=True)
class ControllerGroupSpec:
    """One controller manager. `name` is its namespace. `service=None`: the profile's `controller_switch.service_template`
    formatted with `group=name`."""
    name: str
    service: Optional[str] = None


@dataclass(frozen=True)
class SwitchRequest:
    activate: Tuple[str, ...] = ()
    deactivate: Tuple[str, ...] = ()
    strict: bool = True                    # True = the profile's STRICT constant, False = BEST_EFFORT
    activate_asap: bool = True
    wait_service_s: float = 3.0            # how long to wait for the service to appear
    timeout_s: float = 5.0                 # how long to wait for the answer


@dataclass(frozen=True)
class Transform:
    target: str
    source: str
    translation: Tuple[float, float, float]            # m
    rotation_xyzw: Tuple[float, float, float, float]
    stamp_s: float = 0.0


@dataclass(frozen=True)
class ActionResult:
    status: str                            # "succeeded" | "aborted" | "canceled"  (never raises for these three)
    result: Mapping[str, Any] = field(default_factory=dict)
    message: str = ""


# ---- role ports ------------------------------------------------------------------------------------------------------
@runtime_checkable
class CameraStream(Protocol):
    spec: CameraSpec

    def latest(self, max_age_s: Optional[float] = None) -> Optional[CameraFrame]:
        """The newest frame, or None (nothing yet, or older than `max_age_s` by the bus clock). Never blocks."""

    def wait_ready(self, timeout_s: float = 5.0) -> bool:
        """True as soon as one frame is stored; False on timeout (not an error)."""


@runtime_checkable
class JointStateStream(Protocol):
    spec: JointStateSpec

    def latest(self) -> Optional[JointState]:
        """The newest message as received, or None."""

    def snapshot(self) -> Mapping[str, float]:
        """Last KNOWN position of every joint ever seen, merged over messages. A copy. Empty before the first message."""

    def wait_ready(self, names: Sequence[str] = (), timeout_s: float = 5.0) -> bool:
        """True when a message arrived and every name in `names` has a position; False on timeout."""


@runtime_checkable
class JointCommand(Protocol):
    spec: CommandChannelSpec

    def publish(self, values: Sequence[float]) -> None:
        """Send one vector, best effort, non-blocking; values are converted with float(), not validated.
        BusEstopped while the emergency stop is latched (as every send of the bus; reads are not affected)."""


@runtime_checkable
class ControllerSwitch(Protocol):
    group: ControllerGroupSpec

    def switch(self, request: SwitchRequest) -> None:
        """Returns when the manager accepted. BusUnavailable (service not there in time) or BusRejected (no / negative
        answer within `timeout_s`)."""


# ---- the bus ---------------------------------------------------------------------------------------------------------
@runtime_checkable
class RobotBus(Protocol):
    name: str                              # "ros2:humble" | "ros2:jazzy" | "fake"
    api_version: str                       # BUS_API_VERSION the adapter implements

    # role ports: idempotent per spec (same spec value -> the SAME object)
    def camera(self, spec: CameraSpec) -> CameraStream: ...
    def joint_states(self, spec: JointStateSpec = JointStateSpec()) -> JointStateStream: ...
    def command(self, spec: CommandChannelSpec) -> JointCommand: ...
    def controllers(self, group: ControllerGroupSpec) -> ControllerSwitch: ...

    # generic request / response; the heavy streams never use these
    def call_service(self, name: str, request: Union[Mapping[str, Any], Callable[[], Mapping[str, Any]]], *, srv_type: str,
                     wait_service_s: float = 1.0, timeout_s: float = 5.0) -> Mapping[str, Any]:
        """`srv_type` is a type NAME ('pkg/srv/Name'), resolved by the adapter through the profile. `request` and the answer
        are nested plain dicts / lists / numbers / strings; `request` may also be a zero-argument callable returning the
        dict, called only once the service is known to be there (for a request that needs a read the caller must not
        make when the service is absent). BusUnavailable: the service did not appear within
        `wait_service_s`; BusTimeout: no answer within `timeout_s`."""

    def send_action(self, name: str, goal: Mapping[str, Any], *, action_type: str, timeout_s: Optional[float] = None,
                    on_feedback: Optional[Callable[[Mapping[str, Any]], None]] = None) -> ActionResult:
        """Blocks until the action ends (experimental)."""

    def get_transform(self, target: str, source: str, *, timeout_s: float = 1.0) -> Transform:
        """BusUnavailable when the tf tree has no such pair after `timeout_s`."""

    def now_s(self) -> float:
        """The bus clock in seconds (wall clock for ros2, scripted clock for the fake)."""

    def close(self) -> None: ...

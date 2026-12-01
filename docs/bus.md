# The robot bus: skills never import rclpy

`robot_agent.contract.bus` is the neutral port a skill uses to read cameras and joints, send joint commands, switch
controllers and call a service. The ROS release (and the Python that goes with it) appears only in an adapter under
`robot_agent/connect/` and in a profile file. Lint (`tools/lint_arch.py`) fails any `rclpy` or ROS message import outside
`robot_agent/connect/` (allowlist `tools/ros_import_allowlist.txt`: at most 3 justified lines, empty today).

```python
from robot_agent.connect import get_bus
from robot_agent.contract.bus import CameraSpec, JointStateSpec, CommandChannelSpec, ControllerGroupSpec, SwitchRequest
bus = get_bus()                                     # ros2 in-process adapter, or the FakeBus (ROBOT_AGENT_BUS=fake)
cam = bus.camera(CameraSpec('head', '/cam/image_raw', size_wh=(224, 224)))   # frame.rgb: (H, W, 3) uint8 RGB, read-only
q = bus.joint_states().snapshot()                   # {joint name: last position}
bus.command(CommandChannelSpec('arm', '/arm/cmd')).publish([0.0] * 7)
bus.controllers(ControllerGroupSpec('arm')).switch(SwitchRequest(activate=('fwd',), deactivate=('traj',)))
```

## Rules of the port
- Pure Python, no ROS types. Units SI; time is float seconds (`stamp_s`). Same spec gives the same port object.
- Errors derive from `BusError` (a `RuntimeError`): `BusUnavailable`, `BusTimeout`, `BusRejected`, `BusConfigError`.
  `latest()` returns None and `wait_ready()` returns False when nothing came: those are not errors.
- A controller switch that times out or answers `ok=False` raises `BusRejected` with the old single message
  (`switch <group>: activate [...] / deactivate [...] failed`), so callers that join the messages see identical text.
  `BusTimeout` is raised only by `call_service` / `send_action`. Changing this later is a SemVer-minor with a new golden.
- `send_action` is experimental (no robot code used it before; tested on the stub only).

## Adapters
| adapter | where | use |
|---|---|---|
| `FakeBus` | `connect/fake.py` | tests; logs every call as a JSON row; `FakeBus.from_log(rows)` replays a recorded trace (strict) |
| `Ros2Bus.standalone()` | `connect/ros/bus.py` | its own node + executor thread, created on first use |
| `Ros2Bus.attached(node)` | same | uses the backend's node (no thread; waits poll the future) |

`FakeRos` (`connect/fake_ros.py`) is a stub `rclpy` that records the rclpy-level calls: it proves an adapter issues the
calls the old code issued (`tests/test_ros2_adapter_stub.py`).

## ROS profiles
`connect/ros/profiles/<distro>.yaml`: message type names, QoS presets, controller-switch constants, known differences, and a
`provenance` map (`sourced` / `assumed` / `verified`). `humble` is sourced from code that runs on a robot. `jazzy` is all
`assumed` until a jazzy container showed it (kcare_sim `make verify-ros-contract`); rows are flipped only from that report.
Adding a release = adding one file. An unknown `ROS_DISTRO` falls back to humble with one warning.

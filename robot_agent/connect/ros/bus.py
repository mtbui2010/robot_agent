"""Ros2Bus: the in-process ROS 2 adapter of the RobotBus. The only code that knows a ROS release (through a profile).

Two constructors, one class:
  Ros2Bus.standalone()  its own rclpy node + MultiThreadedExecutor thread, created lazily on first use (what the VLA
                        skills' private node did); Ros2Bus.attached(node) uses a node the backend already spins (no thread,
                        waits poll `future.done()`).
It does, behind the port, exactly what kcare_robot `skills/_vla_io.py` and `align_shoes._ik` did with rclpy. rclpy and the
message packages are imported inside functions only, so importing this module needs no ROS. See docs/bus.md.
"""
from __future__ import annotations

import importlib
import threading
import time
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

from robot_agent.contract.bus import (ActionResult, BUS_API_VERSION, BusConfigError, BusRejected, BusTimeout,
                                      BusUnavailable, CameraFrame, CameraSpec, CommandChannelSpec, ControllerGroupSpec,
                                      JointState, JointStateSpec, SwitchRequest, Transform)
from .. import stop_gate
from . import imaging
from .profile import Profile, load_profile


def _resolve(type_name: str) -> Any:
    """'pkg/srv/Name' -> the class (the one place a message type is imported)."""
    try:
        pkg, kind, name = type_name.split('/')
        return getattr(importlib.import_module(f'{pkg}.{kind}'), name)
    except (ValueError, ImportError, AttributeError) as e:
        raise BusUnavailable(f'message type {type_name!r} not importable: {e}', where=type_name) from e


def _stamp(m: Any) -> float:
    try:
        return float(m.header.stamp.sec) + float(m.header.stamp.nanosec) * 1e-9
    except (AttributeError, TypeError, ValueError):
        return 0.0


def _assign(msg: Any, values: Mapping[str, Any]) -> None:
    """A request dict -> message fields, recursively (used when rosidl_runtime_py is not importable)."""
    for k, v in values.items():
        if isinstance(v, Mapping):
            _assign(getattr(msg, k), v)
        else:
            setattr(msg, k, v)


def _plain(v: Any) -> Any:
    """Nested message / ordered dict / numpy -> plain dicts, lists, numbers, strings."""
    if isinstance(v, Mapping):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if hasattr(v, '__dict__') and not isinstance(v, (str, bytes)):          # a stub message (real ones are slotted)
        return {k: _plain(x) for k, x in vars(v).items() if not k.startswith('_')}
    if hasattr(v, 'tolist'):
        return v.tolist()
    return v


def _to_dict(msg: Any) -> Dict[str, Any]:
    try:
        from rosidl_runtime_py.convert import message_to_ordereddict
        return _plain(message_to_ordereddict(msg))
    except ImportError:
        return _plain(msg)


class _Camera:
    def __init__(self, bus: 'Ros2Bus', spec: CameraSpec) -> None:
        self._bus, self.spec, self._lock, self._frame, self._seq = bus, spec, threading.Lock(), None, 0
        prof = bus.profile
        compressed = spec.compressed if spec.compressed is not None else spec.topic.endswith(prof.get('camera.compressed_suffix'))
        self._compressed = bool(compressed)
        typ = _resolve(prof.get('message_types.compressed_image' if compressed else 'message_types.image'))
        bus._subscribe(typ, spec.topic, self._on, spec.queue)

    def _on(self, m: Any) -> None:
        im = (imaging.compressed_to_rgb(m.data, self.spec.size_wh) if self._compressed
              else imaging.ros_image_to_rgb(m, self.spec.size_wh))
        im.flags.writeable = False
        with self._lock:
            self._seq += 1
            self._frame = CameraFrame(self.spec.name, im, _stamp(m), self._seq)

    def latest(self, max_age_s: Optional[float] = None) -> Optional[CameraFrame]:
        with self._lock:
            f = self._frame
        if f is not None and max_age_s is not None and self._bus.now_s() - f.stamp_s > max_age_s:
            return None
        return f

    def wait_ready(self, timeout_s: float = 5.0) -> bool:
        t = time.time()
        while time.time() - t < timeout_s:
            if self.latest() is not None:
                return True
            time.sleep(0.1)
        return self.latest() is not None


class _Joints:
    def __init__(self, bus: 'Ros2Bus', spec: JointStateSpec) -> None:
        self.spec, self._lock, self._q, self._last = spec, threading.Lock(), {}, None
        bus._subscribe(_resolve(bus.profile.get('message_types.joint_state')), spec.topic, self._on, spec.queue)

    def _on(self, m: Any) -> None:
        with self._lock:
            self._q.update(zip(m.name, m.position))
            self._last = JointState(tuple(m.name), tuple(float(x) for x in m.position),
                                    tuple(float(x) for x in getattr(m, 'velocity', ()) or ()),
                                    tuple(float(x) for x in getattr(m, 'effort', ()) or ()), _stamp(m))

    def latest(self) -> Optional[JointState]:
        with self._lock:
            return self._last

    def snapshot(self) -> Mapping[str, float]:
        with self._lock:
            return dict(self._q)

    def wait_ready(self, names: Sequence[str] = (), timeout_s: float = 5.0) -> bool:
        t = time.time()
        while time.time() - t < timeout_s:
            with self._lock:
                if self._last is not None and all(n in self._q for n in names):
                    return True
            time.sleep(0.1)
        return False


class _Command:
    def __init__(self, bus: 'Ros2Bus', spec: CommandChannelSpec) -> None:
        self._bus, self.spec = bus, spec
        self._type = _resolve(bus.profile.get(f'message_types.{spec.layout}'))
        self._pub = bus._publisher(self._type, spec.topic, spec.queue)

    def publish(self, values: Sequence[float]) -> None:
        self._bus._check_open()
        msg = self._type(data=[float(x) for x in values])
        with stop_gate.passing(self.spec.topic):
            self._pub.publish(msg)


class _Switch:
    def __init__(self, bus: 'Ros2Bus', group: ControllerGroupSpec) -> None:
        self._bus, self.group = bus, group
        cs = bus.profile.get('controller_switch')
        self._cs, self._srv = cs, _resolve(bus.profile.get('message_types.switch_controller'))
        self._service = group.service or cs['service_template'].format(group=group.name)
        self._cli = bus._client(self._srv, self._service)

    def switch(self, request: SwitchRequest) -> None:
        self._bus._check_open()
        cs = self._cs
        if not self._cli.wait_for_service(timeout_sec=request.wait_service_s):
            raise BusUnavailable(f'{self._service} not available', where=self.group.name)
        req, f = self._srv.Request(), cs['request_fields']
        setattr(req, f['activate'], list(request.activate))
        setattr(req, f['deactivate'], list(request.deactivate))
        key = 'strict' if request.strict else 'best_effort'
        setattr(req, f['strictness'], getattr(self._srv.Request, cs['strictness_names'][key], cs['strictness_values'][key]))
        setattr(req, f['activate_asap'], request.activate_asap)
        with stop_gate.passing(self._service, stops=not request.activate):    # a pure disable always goes out
            future = self._cli.call_async(req)
        r = self._bus._wait(future, request.timeout_s)
        if r is None or not getattr(r, cs['response_ok_field']):     # timeout and ok=False keep the old single message
            raise BusRejected(f'switch {self.group.name}: activate {list(request.activate)} / deactivate '
                              f'{list(request.deactivate)} failed', where=self.group.name)


class Ros2Bus:
    api_version = BUS_API_VERSION

    def __init__(self, profile: Optional[Profile] = None, node: Any = None, node_name: str = 'kcare_vla_io') -> None:
        self.profile = profile or load_profile()
        self.name = f'ros2:{self.profile.distro}'
        self._node, self._node_name, self._attached = node, node_name, node is not None
        self._ports: Dict[Any, Any] = {}
        self._clients: Dict[str, Any] = {}
        self._lock, self._closed = threading.RLock(), False
        self._cg = self._executor = None

    @classmethod
    def standalone(cls, node_name: str = 'kcare_vla_io', profile: Optional[Profile] = None) -> 'Ros2Bus':
        return cls(profile, None, node_name)

    @classmethod
    def attached(cls, node: Any, profile: Optional[Profile] = None) -> 'Ros2Bus':
        return cls(profile, node)

    # -- node ----------------------------------------------------------------------------------------------------------
    def _check_open(self) -> None:
        if self._closed:
            raise BusUnavailable('the bus is closed')

    def _ensure_node(self) -> Any:
        self._check_open()
        with self._lock:
            if self._node is None:
                try:
                    import rclpy
                    from rclpy.callback_groups import ReentrantCallbackGroup
                    from rclpy.executors import MultiThreadedExecutor
                except ImportError as e:
                    raise BusUnavailable(f'ROS 2 is not importable: {e}') from e
                if not rclpy.ok():
                    rclpy.init()
                self._node = rclpy.create_node(self._node_name)
                self._cg = ReentrantCallbackGroup()
                self._executor = MultiThreadedExecutor(num_threads=4)
                self._executor.add_node(self._node)
                threading.Thread(target=self._executor.spin, daemon=True).start()
            return self._node

    def _subscribe(self, typ: Any, topic: str, cb: Callable, queue: int) -> None:
        n = self._ensure_node()
        n.create_subscription(typ, topic, cb, queue, **({} if self._attached else {'callback_group': self._cg}))

    def _publisher(self, typ: Any, topic: str, queue: int) -> Any:
        return self._ensure_node().create_publisher(typ, topic, queue)

    def _client(self, srv: Any, name: str) -> Any:
        n = self._ensure_node()
        with self._lock:
            if name not in self._clients:
                self._clients[name] = n.create_client(srv, name, **({} if self._attached else {'callback_group': self._cg}))
            return self._clients[name]

    def _wait(self, fut: Any, timeout_s: float) -> Any:
        """The future's result, or None when it did not finish in time. Attached: poll (the node is spun elsewhere)."""
        if self._attached:
            t0 = time.time()
            while not fut.done() and time.time() - t0 < timeout_s:
                time.sleep(0.01)
            return fut.result() if fut.done() else None
        ev, box = threading.Event(), {}
        fut.add_done_callback(lambda f: (box.update(r=f.result()), ev.set()))
        return box.get('r') if ev.wait(timeout_s) else None

    def _port(self, key: Any, make: Callable) -> Any:
        self._check_open()
        with self._lock:
            if key not in self._ports:
                self._ports[key] = make()
            return self._ports[key]

    # -- ports ---------------------------------------------------------------------------------------------------------
    def camera(self, spec: CameraSpec) -> _Camera:
        return self._port(('camera', spec), lambda: _Camera(self, spec))

    def joint_states(self, spec: JointStateSpec = JointStateSpec()) -> _Joints:
        return self._port(('joints', spec), lambda: _Joints(self, spec))

    def command(self, spec: CommandChannelSpec) -> _Command:
        return self._port(('command', spec), lambda: _Command(self, spec))

    def controllers(self, group: ControllerGroupSpec) -> _Switch:
        return self._port(('switch', group), lambda: _Switch(self, group))

    # -- generic -------------------------------------------------------------------------------------------------------
    def call_service(self, name: str, request: Mapping[str, Any], *, srv_type: str, wait_service_s: float = 1.0,
                     timeout_s: float = 5.0) -> Mapping[str, Any]:
        srv = _resolve(srv_type)
        cli = self._client(srv, name)
        if not cli.wait_for_service(timeout_sec=wait_service_s):
            raise BusUnavailable(f'service {name} not available', where=name)
        if callable(request):                       # built only once the service is known to be there
            request = request()
        req = srv.Request()
        try:
            from rosidl_runtime_py.set_message import set_message_fields
            set_message_fields(req, dict(request))
        except ImportError:
            _assign(req, request)
        with stop_gate.passing(name, stops=stop_gate.is_cancel(name)):
            future = cli.call_async(req)
        r = self._wait(future, timeout_s)
        if r is None:
            raise BusTimeout(f'service {name} did not answer within {timeout_s} s', where=name)
        return _to_dict(r)

    def send_action(self, name: str, goal: Mapping[str, Any], *, action_type: str, timeout_s: Optional[float] = None,
                    on_feedback: Optional[Callable[[Mapping[str, Any]], None]] = None) -> ActionResult:
        """EXPERIMENTAL: no old code to copy; tested on the stub only."""
        from rclpy.action import ActionClient
        typ, node = _resolve(action_type), self._ensure_node()
        cli = ActionClient(node, typ, name)
        if not cli.wait_for_server(timeout_sec=1.0):
            raise BusUnavailable(f'action {name} not available', where=name)
        g = typ.Goal()
        _assign(g, goal)
        fb = (lambda m: on_feedback(_to_dict(m.feedback))) if on_feedback else None
        with stop_gate.passing(name):
            sending = cli.send_goal_async(g, feedback_callback=fb)
        handle = self._wait(sending, timeout_s or 10.0)
        if handle is None or not handle.accepted:
            return ActionResult('aborted', {}, 'goal rejected')
        res = self._wait(handle.get_result_async(), timeout_s if timeout_s is not None else 3600.0)
        if res is None:
            raise BusTimeout(f'action {name} did not finish within {timeout_s} s', where=name)
        status = {4: 'succeeded', 5: 'canceled', 6: 'aborted'}.get(int(res.status), 'aborted')
        return ActionResult(status, _to_dict(res.result))

    def get_transform(self, target: str, source: str, *, timeout_s: float = 1.0) -> Transform:
        import tf2_ros
        from rclpy.duration import Duration
        from rclpy.time import Time
        node = self._ensure_node()
        with self._lock:
            if not hasattr(self, '_tf'):
                self._tf = tf2_ros.Buffer()
                self._tfl = tf2_ros.TransformListener(self._tf, node)
        try:
            t = self._tf.lookup_transform(target, source, Time(), Duration(seconds=timeout_s))
        except Exception as e:
            raise BusUnavailable(f'no transform {source} -> {target}: {e}', where=f'{target}<-{source}') from e
        v, q = t.transform.translation, t.transform.rotation
        return Transform(target, source, (v.x, v.y, v.z), (q.x, q.y, q.z, q.w), _stamp(t))

    def now_s(self) -> float:
        return time.time()

    def close(self) -> None:
        self._closed = True

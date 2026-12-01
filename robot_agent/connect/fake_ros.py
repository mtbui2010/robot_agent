"""FakeRos: a stub ``rclpy`` and the few message packages the ROS adapter and the old VLA code touch, installed in
``sys.modules``. Every rclpy-level call is appended to ``FakeRos.calls`` as ``(api, name, args)`` (type NAMES, topics, qos),
so a test can say "the adapter issued exactly the calls the old code issued". Data is scripted:
``feed_image`` / ``feed_joint_state`` push a message into the subscription of a topic, ``answer_service`` makes a client
reachable. No threads except the idle executor thread; no ROS needed.

    with FakeRos() as ros:
        ros.answer_service('/arm/controller_manager/switch_controller', lambda req: ros.msg(ok=True))
        ...
"""
from __future__ import annotations

import sys
import threading
import types
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple


class _Auto:
    """A message that grows nested attributes on demand (``req.ik_request.pose_stamped.pose.position.x = 1``)."""

    def __init__(self, **kw: Any) -> None:
        self.__dict__.update(kw)

    def __getattr__(self, name: str) -> Any:
        if name.startswith('__'):
            raise AttributeError(name)
        child = _Auto()
        self.__dict__[name] = child
        return child

    def __repr__(self) -> str:
        return f'{type(self).__name__}({self.__dict__})'


def _msg_class(class_name: str, **defaults: Any) -> type:
    def init(self, **kw: Any) -> None:
        _Auto.__init__(self, **{**{k: (list(v) if isinstance(v, list) else v) for k, v in defaults.items()}, **kw})
    return type(class_name, (_Auto,), {'__init__': init})


class _Future:
    def __init__(self, result: Any = None, done: bool = True) -> None:
        self._result, self._done, self._cbs = result, done, []

    def done(self) -> bool:
        return self._done

    def result(self) -> Any:
        return self._result

    def add_done_callback(self, cb: Callable) -> None:
        if self._done:
            cb(self)
        else:
            self._cbs.append(cb)


class _Client:
    def __init__(self, ros: 'FakeRos', srv: type, name: str) -> None:
        self.ros, self.srv, self.name = ros, srv, name

    def wait_for_service(self, timeout_sec: float = 0.0) -> bool:
        self.ros.calls.append(('client.wait_for_service', self.name, (timeout_sec,)))
        return self.name in self.ros.services

    def call_async(self, req: Any) -> _Future:
        self.ros.calls.append(('client.call_async', self.name, (self.srv.__name__,)))
        self.ros.requests.append((self.name, req))
        fn = self.ros.services[self.name]
        return _Future(fn(req)) if fn is not None else _Future(None, done=False)   # fn None: never answers


class _Pub:
    def __init__(self, ros: 'FakeRos', typ: type, topic: str) -> None:
        self.ros, self.typ, self.topic = ros, typ, topic

    def publish(self, m: Any) -> None:
        self.ros.published.append((self.topic, m))
        self.ros.calls.append(('publisher.publish', self.topic, (self.typ.__name__,)))


class _Node:
    def __init__(self, ros: 'FakeRos', name: str) -> None:
        self.ros, self.name = ros, name

    def create_subscription(self, typ: type, topic: str, cb: Callable, qos: Any, callback_group: Any = None) -> object:
        self.ros.calls.append(('create_subscription', topic, (typ.__name__, qos)))
        self.ros.subs.setdefault(topic, []).append(cb)
        return object()

    def create_publisher(self, typ: type, topic: str, qos: Any) -> _Pub:
        self.ros.calls.append(('create_publisher', topic, (typ.__name__, qos)))
        return _Pub(self.ros, typ, topic)

    def create_client(self, srv: type, name: str, callback_group: Any = None) -> _Client:
        self.ros.calls.append(('create_client', name, (srv.__name__,)))
        return _Client(self.ros, srv, name)


class FakeRos:
    """Installs the stub modules; ``install()`` / ``uninstall()`` or ``with FakeRos() as ros``."""
    MODULES = ('rclpy', 'rclpy.node', 'rclpy.executors', 'rclpy.callback_groups', 'rclpy.qos', 'rclpy.action',
               'sensor_msgs', 'sensor_msgs.msg', 'std_msgs', 'std_msgs.msg', 'geometry_msgs', 'geometry_msgs.msg',
               'builtin_interfaces', 'builtin_interfaces.msg', 'controller_manager_msgs', 'controller_manager_msgs.srv',
               'moveit_msgs', 'moveit_msgs.srv')

    def __init__(self) -> None:
        self.calls: List[Tuple[str, str, tuple]] = []
        self.subs: Dict[str, List[Callable]] = {}
        self.services: Dict[str, Optional[Callable]] = {}
        self.requests: List[Tuple[str, Any]] = []
        self.published: List[Tuple[str, Any]] = []
        self.nodes: List[_Node] = []
        self.executors: List[Any] = []
        self._ok, self._saved, self._stop = False, {}, threading.Event()

    # -- scripting -----------------------------------------------------------------------------------------------------
    @staticmethod
    def msg(**kw: Any) -> _Auto:
        return _Auto(**kw)

    def answer_service(self, name: str, fn: Optional[Callable]) -> None:
        """Make service `name` reachable; `fn(request) -> response`; fn None = reachable but never answers."""
        self.services[name] = fn

    def feed_image(self, topic: str, m: Any) -> None:
        for cb in list(self.subs.get(topic, [])):
            cb(m)

    feed_compressed = feed_image

    def feed_joint_state(self, topic: str, m: Any) -> None:
        for field in ('velocity', 'effort'):         # a JointState always has these (possibly empty)
            m.__dict__.setdefault(field, [])
        self.feed_image(topic, m)

    def calls_of(self, api: str) -> List[Tuple[str, tuple]]:
        return [(n, a) for (x, n, a) in self.calls if x == api]

    # -- the stub modules ----------------------------------------------------------------------------------------------
    def _build(self) -> Dict[str, types.ModuleType]:
        ros, mods = self, {n: types.ModuleType(n) for n in self.MODULES}
        r = mods['rclpy']
        r.ok = lambda: ros._ok
        r.init = lambda *a, **k: (ros.calls.append(('rclpy.init', '', ())), setattr(ros, '_ok', True))[0]
        r.shutdown = lambda *a, **k: (ros.calls.append(('rclpy.shutdown', '', ())), setattr(ros, '_ok', False),
                                      ros._stop.set())[0]

        def create_node(name: str, **kw: Any) -> _Node:
            ros.calls.append(('create_node', name, ()))
            n = _Node(ros, name)
            ros.nodes.append(n)
            return n
        r.create_node = create_node
        r.node, r.executors = mods['rclpy.node'], mods['rclpy.executors']
        r.node.Node = _Node
        r.callback_groups, r.qos, r.action = mods['rclpy.callback_groups'], mods['rclpy.qos'], mods['rclpy.action']

        class ReentrantCallbackGroup:
            pass
        r.callback_groups.ReentrantCallbackGroup = ReentrantCallbackGroup

        class MultiThreadedExecutor:
            def __init__(self, num_threads: int = 1) -> None:
                self.num_threads = num_threads
                ros.executors.append(self)
                ros.calls.append(('executor.create', 'MultiThreadedExecutor', (num_threads,)))

            def add_node(self, n: Any) -> None:
                ros.calls.append(('executor.add_node', n.name, ()))

            def spin(self) -> None:
                ros.calls.append(('executor.spin', '', ()))
                ros._stop.wait()
        r.executors.MultiThreadedExecutor = MultiThreadedExecutor

        class DurabilityPolicy(Enum):
            VOLATILE, TRANSIENT_LOCAL = 'volatile', 'transient_local'

        class ReliabilityPolicy(Enum):
            RELIABLE, BEST_EFFORT = 'reliable', 'best_effort'

        class QoSProfile:
            def __init__(self, depth: int = 10, durability: Any = None, reliability: Any = None) -> None:
                self.depth, self.durability, self.reliability = depth, durability, reliability

            def __repr__(self) -> str:
                return f'QoS(depth={self.depth},{getattr(self.durability, "value", None)},{getattr(self.reliability, "value", None)})'
        r.qos.QoSProfile, r.qos.DurabilityPolicy, r.qos.ReliabilityPolicy = QoSProfile, DurabilityPolicy, ReliabilityPolicy
        r.action.ActionClient = type('ActionClient', (), {'__init__': lambda self, *a, **k: None})

        mods['sensor_msgs.msg'].Image = _msg_class('Image', encoding='rgb8', height=0, width=0, data=b'')
        mods['sensor_msgs.msg'].CompressedImage = _msg_class('CompressedImage', format='jpeg', data=b'')
        mods['sensor_msgs.msg'].JointState = _msg_class('JointState', name=[], position=[], velocity=[], effort=[])
        mods['std_msgs.msg'].Float64MultiArray = _msg_class('Float64MultiArray', data=[])
        mods['std_msgs.msg'].String = _msg_class('String', data='')
        mods['geometry_msgs.msg'].Pose = _msg_class('Pose')
        mods['builtin_interfaces.msg'].Time = _msg_class('Time', sec=0, nanosec=0)
        sw = type('SwitchController', (), {})
        sw.Request = _msg_class('Request', activate_controllers=[], deactivate_controllers=[], strictness=0,
                                activate_asap=False)
        sw.Request.STRICT, sw.Request.BEST_EFFORT = 2, 1
        mods['controller_manager_msgs.srv'].SwitchController = sw
        ik = type('GetPositionIK', (), {})
        ik.Request = _msg_class('Request')
        mods['moveit_msgs.srv'].GetPositionIK = ik
        for name, m in mods.items():                       # package.attr = submodule, so `from pkg import sub` works
            if '.' in name:
                setattr(mods[name.rsplit('.', 1)[0]], name.rsplit('.', 1)[1], m)
        return mods

    def install(self) -> 'FakeRos':
        self._saved = {n: sys.modules.get(n) for n in self.MODULES}
        sys.modules.update(self._build())
        self._ok, self._stop = False, threading.Event()
        return self

    def uninstall(self) -> None:
        self._stop.set()
        for n, old in self._saved.items():
            if old is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = old

    def __enter__(self) -> 'FakeRos':
        return self.install()

    def __exit__(self, *exc: Any) -> None:
        self.uninstall()

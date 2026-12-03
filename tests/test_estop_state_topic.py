"""The agent says its latch on ``/estop/state`` for controllers outside it (robot_teleop): std_msgs/String JSON
``{"estopped": bool}``, reliable + transient_local, depth 1; true on every press, false only after a clear, nothing at
startup, and never in the way of the stop. Fake ROS: no ROS install."""
import json
import threading
import time
import types

import pytest

from robot_agent.connect.fake_ros import FakeRos
from robot_agent.core import device_manager, estop, run_control
from robot_agent.core.planning import robot as robot_mod
from robot_agent.interact.run_manager import reset_manager


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    def wipe():
        reset_manager()
        estop.reset()
        estop.announce_on(None)
        run_control._CANCEL.clear()
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: None)
    wipe()
    yield
    wipe()


@pytest.fixture
def ros():
    with FakeRos() as fake:
        yield fake


class Node:
    """Keeps what each publisher was created with and what it published."""

    def __init__(self, publish=None):
        self.made, self.sent, self.on_publish = [], [], publish

    def create_publisher(self, typ, topic, qos):
        self.made.append((typ.__name__, topic, qos.depth, qos.durability.value, qos.reliability.value))

        def publish(msg):
            if self.on_publish:
                self.on_publish()
            self.sent.append(msg.data)
        return types.SimpleNamespace(publish=publish)


def said(node, count, timeout=2.0):
    """The ``estopped`` values published, once ``count`` of them are there."""
    end = time.monotonic() + timeout
    while len(node.sent) < count and time.monotonic() < end:
        time.sleep(0.005)
    time.sleep(0.03)                                    # anything extra has arrived too
    return [json.loads(text)['estopped'] for text in node.sent]


def test_the_publisher_is_what_the_subscriber_expects_and_says_nothing_at_startup(ros):
    node = Node()
    estop.announce_on(node)
    assert node.made == [('String', '/estop/state', 1, 'transient_local', 'reliable')]
    assert said(node, 0) == []


def test_true_on_every_press_and_false_after_the_clear(ros):
    node = Node()
    estop.announce_on(node)
    estop.press()
    estop.press()
    estop.clear()
    assert said(node, 3) == [True, True, False]
    assert node.sent[0] == '{"estopped": true}'


def test_a_refused_clear_says_no_false(ros, monkeypatch):
    pack = types.SimpleNamespace(estop=lambda node=None: {'isdone': True},
                                 estop_clear=lambda node=None: {'isdone': False, 'msg': 'button still down'})
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: types.SimpleNamespace(adapter=pack))
    node = Node()
    estop.announce_on(node)
    estop.press()
    assert estop.clear()['estopped'] is True
    assert said(node, 1) == [True]


def test_a_node_that_comes_up_while_latched_is_told_true(ros):
    estop.press()
    node = Node()
    estop.announce_on(node)
    assert said(node, 1) == [True]


def test_a_publisher_that_hangs_or_fails_does_not_hold_up_the_stop(ros):
    release = threading.Event()
    hanging = Node(publish=lambda: release.wait(5.0))
    estop.announce_on(hanging)
    started = time.monotonic()
    estop.press()
    assert estop.latched() and time.monotonic() - started < 1.0
    release.set()

    def broken():
        raise RuntimeError('context is gone')
    estop.announce_on(Node(publish=broken))
    estop.press()
    assert estop.latched()


def test_a_node_without_a_publisher_does_not_break_anything(ros):
    estop.announce_on(object())                         # create_publisher is missing: logged, no raise
    estop.press()
    assert estop.latched()


def test_the_publisher_is_made_when_the_agents_ros_node_starts(ros, monkeypatch):
    made = []
    fake_module = types.ModuleType('robot_agent.connect.ros.node')
    fake_module.CustomNode = lambda **kw: types.SimpleNamespace(spin=lambda **k: None)
    monkeypatch.setitem(__import__('sys').modules, 'robot_agent.connect.ros.node', fake_module)
    monkeypatch.setattr(estop, 'announce_on', made.append)
    manager = device_manager.DeviceManager.__new__(device_manager.DeviceManager)
    manager._ros_node, manager._node_name = None, 'agent'
    node = manager._get_ros_node()
    manager._get_ros_node()
    assert made == [node]


def test_a_pack_that_stops_but_cannot_clear_says_no_false(ros, monkeypatch):
    pack = types.SimpleNamespace(estop=lambda node=None: {'isdone': True})
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: types.SimpleNamespace(adapter=pack))
    node = Node()
    estop.announce_on(node)
    estop.press()
    assert estop.clear()['ok'] is False
    assert said(node, 1) == [True]

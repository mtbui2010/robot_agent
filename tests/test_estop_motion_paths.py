"""While the emergency stop is latched nothing enables a controller, by any path, and the stop's "disable" reaches a teleop
node even when its publisher did not exist before the press (docs/safety.md). Fake ROS node and transport: no ROS, no network."""
import json
import sys
import time
import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import recorder as recorder_api
from robot_agent.api import skills as skills_api
from robot_agent.connect.ros import teleop_topics
from robot_agent.core import estop, run_control
from robot_agent.core import recorder as R
from robot_agent.core import teleop as T
from robot_agent.interact.run_manager import reset_manager

ENABLE, DISABLE = ('/teleop/arm/command', {'cmd': 'enable'}), ('/teleop/arm/command', {'cmd': 'disable'})


@pytest.fixture(autouse=True)
def clean_latch():
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
    wipe()
    yield
    wipe()


class FakeTransport:
    def __init__(self, on_publish=None):
        self.subs, self.sent, self.on_publish = {}, [], on_publish

    def subscribe(self, topic, cb):
        self.subs[topic] = cb

    def publish(self, topic, text):
        self.sent.append((topic, json.loads(text)))
        if self.on_publish:
            self.on_publish(json.loads(text))


def teleop(tr, functions=({'name': 'arm'},)):
    return T.TeleopBridge(lambda: {'functions': list(functions)}, lambda: tr)


def recorder_client(monkeypatch, teleop_fn='arm'):
    """The recorder routes on a recorder that is up and idle."""
    tr = FakeTransport()
    rb = R.RecorderBridge(lambda: {'teleop': teleop_fn} if teleop_fn else {'dir': 'x'}, lambda: tr)
    tb = teleop(tr)
    monkeypatch.setattr(recorder_api, 'bridge', lambda: rb)
    monkeypatch.setattr(T, 'bridge', lambda: tb)
    monkeypatch.setattr(recorder_api.run_control, 'manager', lambda: types.SimpleNamespace(active=lambda: None))
    tb.listing()
    rb.status()
    tr.subs[R.STATE_TOPIC](json.dumps({'state': 'idle'}))
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'inactive'}))
    app = FastAPI()
    app.include_router(recorder_api.router)
    return TestClient(app), tr


# ── enabling while latched ───────────────────────────────────────────────────
def test_recorder_start_that_would_enable_teleop_is_refused_while_latched(monkeypatch):
    client, tr = recorder_client(monkeypatch)
    estop.press()
    tr.sent.clear()
    answer = client.post('/recorder/start', json={'prompt': 'open drawer'})
    assert answer.status_code == 409 and 'emergency stop' in answer.json()['detail']
    assert tr.sent == []


def test_recording_without_a_teleop_function_stays_allowed_while_latched(monkeypatch):
    client, tr = recorder_client(monkeypatch, teleop_fn=None)
    estop.press()
    tr.sent.clear()
    assert client.post('/recorder/start', json={'prompt': 'watch'}).status_code == 200
    assert [topic for topic, _ in tr.sent] == [R.COMMAND_TOPIC]


def test_recorder_stop_is_never_blocked_by_the_latch(monkeypatch):
    client, tr = recorder_client(monkeypatch)
    estop.press()
    tr.sent.clear()
    assert client.post('/recorder/stop', json={'label': 'success'}).status_code == 200
    assert tr.sent[0] == DISABLE


def test_the_bridge_itself_refuses_enable_while_latched_but_never_disable():
    tr = FakeTransport()
    bridge = teleop(tr)
    estop.press()
    tr.sent.clear()
    assert bridge.command('arm', 'enable') is False and tr.sent == []
    assert bridge.command('arm', 'disable') is True and tr.sent == [DISABLE]
    assert bridge.command('arm', 'speed', 0.2) is True


def test_a_press_that_arrives_while_enable_is_being_sent_ends_with_disable():
    tr = FakeTransport(on_publish=lambda cmd: estop.press() if cmd['cmd'] == 'enable' else None)
    bridge = teleop(tr)
    assert bridge.command('arm', 'enable') is False
    assert tr.sent[-1] == DISABLE


def test_one_failing_function_does_not_keep_the_others_from_being_switched_off():
    def fail_first(cmd):
        if len(tr.sent) == 1:
            raise RuntimeError('publisher broke')
    tr = FakeTransport(on_publish=fail_first)
    teleop(tr, ({'name': 'arm'}, {'name': 'base'})).stop_all()
    assert tr.sent[-1] == ('/teleop/base/command', {'cmd': 'disable'})


def device_client(monkeypatch, conn_type):
    asked = []
    agent = types.SimpleNamespace(conn_type=conn_type, get=lambda: asked.append(1) or {'isdone': True})
    node = types.SimpleNamespace(agents={'dev': agent})
    state = types.SimpleNamespace(dm=types.SimpleNamespace(_ros_node=node))
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    app = FastAPI()
    app.include_router(skills_api.router)
    return TestClient(app), asked


@pytest.mark.parametrize('conn_type', ['service_client', 'action_client'])
def test_get_on_a_client_device_agent_sends_a_request_so_it_is_refused_while_latched(monkeypatch, conn_type):
    client, asked = device_client(monkeypatch, conn_type)
    estop.press()
    assert client.get('/agent/dev/get').status_code == 409 and asked == []


def test_reading_a_subscription_stays_allowed_while_latched(monkeypatch):
    client, asked = device_client(monkeypatch, 'sub')
    estop.press()
    assert client.get('/agent/dev/get').status_code == 200 and asked == [1]


# ── the disable of the stop is not lost ──────────────────────────────────────
class LatePublisher:
    """Like a volatile DDS writer: what is published before a reader is matched is lost."""

    def __init__(self):
        self.matched, self.received = False, []

    def get_subscription_count(self):
        return int(self.matched)

    def publish(self, msg):
        if self.matched:
            self.received.append(json.loads(msg.data))


class FakeNode:
    def __init__(self):
        self.pubs = {}

    def create_publisher(self, typ, topic, qos):
        return self.pubs.setdefault(topic, LatePublisher())

    def create_subscription(self, *args, **kwargs):
        return None


@pytest.fixture
def ros(monkeypatch):
    string = types.ModuleType('std_msgs.msg')
    string.String = lambda data='': types.SimpleNamespace(data=data)
    monkeypatch.setitem(sys.modules, 'std_msgs', types.ModuleType('std_msgs'))
    monkeypatch.setitem(sys.modules, 'std_msgs.msg', string)
    monkeypatch.setattr(teleop_topics.RosTransport, 'subscribe', lambda self, topic, cb: None)
    monkeypatch.setattr(teleop_topics, 'RESEND_STEP_S', 0.005)
    monkeypatch.setattr(teleop_topics, 'REPEAT_AFTER_MATCH_S', (0.0, 0.01))
    node = FakeNode()
    return node, teleop(T.RosTransport(node))


def wait_for(check, timeout=2.0):
    end = time.monotonic() + timeout
    while not check() and time.monotonic() < end:
        time.sleep(0.005)
    return check()


def test_the_disable_sent_through_a_brand_new_publisher_arrives_once_the_reader_is_matched(ros):
    node, bridge = ros
    started = time.monotonic()
    bridge.stop_all()                                       # the first command ever: what the e-stop does
    assert time.monotonic() - started < 0.5                 # the stop does not wait for a reader
    pub = node.pubs['/teleop/arm/command']
    assert pub.received == []
    pub.matched = True
    assert wait_for(lambda: {'cmd': 'disable'} in pub.received)


def test_a_later_command_ends_the_repeating_of_an_older_disable(ros):
    node, bridge = ros
    bridge.command('arm', 'disable')
    pub = node.pubs['/teleop/arm/command']
    bridge.command('arm', 'enable')                         # newer: the old disable must not come after it
    pub.matched = True
    time.sleep(0.1)
    assert pub.received == []


def test_the_command_publisher_exists_from_the_first_listing(ros):
    node, bridge = ros
    bridge.listing()
    assert '/teleop/arm/command' in node.pubs

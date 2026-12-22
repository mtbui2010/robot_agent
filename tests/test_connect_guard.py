"""The per-connection guard: a robot pack registers a named guard, a connection selects it with the ``guard`` key, and
TopicAgent.send runs it right after the stop gate. ROS modules are stand-ins (as in test_estop_topic_gate.py)."""
import importlib
import json
import sys
import types
from unittest.mock import MagicMock

import pytest

from robot_agent.connect import guard as guard_mod
from robot_agent.connect.guard import allow, make_guard, refuse, register_guard
from robot_agent.connect import stop_gate
from robot_agent.core import estop, run_control
from robot_agent.interact.run_manager import reset_manager

NODE_MODULE = 'robot_agent.connect.ros.node'
ROS_MODULES = ('rclpy', 'rclpy.action', 'rclpy.callback_groups', 'rclpy.executors', 'rclpy.node', 'rclpy.qos',
               'std_msgs', 'std_msgs.msg', 'action_msgs', 'action_msgs.msg', 'action_msgs.srv')


@pytest.fixture(autouse=True)
def clean_state():
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
        guard_mod._REGISTRY.clear()
    wipe()
    yield
    wipe()


@pytest.fixture
def node_module(monkeypatch):
    for name in ROS_MODULES:
        monkeypatch.setitem(sys.modules, name, MagicMock())
    sys.modules['rclpy.node'].Node = object
    before = sys.modules.pop(NODE_MODULE, None)
    yield importlib.import_module(NODE_MODULE)
    sys.modules.pop(NODE_MODULE, None)
    if before is not None:
        sys.modules[NODE_MODULE] = before


def topic_agent(module, guard=None):
    agent = module.TopicAgent.__new__(module.TopicAgent)
    sent = []
    agent.id, agent.do_log_msg = 'vel', False
    agent.data_interface = types.SimpleNamespace
    agent.encode_func = lambda data, msg: data
    agent.executor = types.SimpleNamespace(publish=sent.append)
    if guard is not None:
        agent.guard = guard
    return agent, sent


# ---- registry --------------------------------------------------------------------------------------------------

def test_registry_builds_a_guard_from_the_config():
    register_guard('limit', lambda config: (lambda data, agent: allow(data)))
    assert make_guard('limit', {'conn_name': 'x'})({'a': 1}, None).data == {'a': 1}


@pytest.mark.parametrize('name', [None, '', 'none', 'None'])
def test_no_name_means_no_guard(name):
    assert make_guard(name, {}) is None


def test_unknown_name_is_an_error_not_a_pass():
    with pytest.raises(ValueError, match='nope'):
        make_guard('nope', {})


def test_the_factory_gets_the_connection_config():
    seen = []
    register_guard('spy', lambda config: seen.append(config) or (lambda d, a: allow(d)))
    make_guard('spy', {'conn_name': 'c'})
    assert seen == [{'conn_name': 'c'}]


# ---- send ------------------------------------------------------------------------------------------------------

def test_allow_publishes_the_data(node_module):
    agent, sent = topic_agent(node_module, lambda d, a: allow(d))
    agent.send({'x': 1})
    assert sent == [{'x': 1}]


def test_allow_can_clip_the_data(node_module):
    agent, sent = topic_agent(node_module, lambda d, a: allow({'x': min(d['x'], 5)}))
    agent.send({'x': 9})
    assert sent == [{'x': 5}]


def test_refuse_publishes_nothing_and_says_why(node_module):
    agent, sent = topic_agent(node_module, lambda d, a: refuse('too_fast', 'speed 9 over 5'))
    out = agent.send({'x': 9})
    assert sent == []
    assert out == {'isdone': False, 'code': 'guard', 'msg': 'vel: speed 9 over 5', 'guard_code': 'too_fast'}


def test_a_raising_guard_refuses_fail_closed(node_module):
    def broken(data, agent):
        raise RuntimeError('boom')
    agent, sent = topic_agent(node_module, broken)
    out = agent.send({'x': 1})
    assert sent == [] and out['code'] == 'guard' and 'boom' in out['msg']


def test_a_bad_return_value_refuses(node_module):
    agent, sent = topic_agent(node_module, lambda d, a: True)
    out = agent.send({'x': 1})
    assert sent == [] and out['code'] == 'guard'


def test_no_guard_is_the_old_behaviour(node_module):
    agent, sent = topic_agent(node_module)
    assert agent.send({'x': 1}) is None
    assert sent == [{'x': 1}]


# ---- order with the stop gate ----------------------------------------------------------------------------------

def test_the_stop_gate_comes_first_and_the_guard_is_not_asked(node_module):
    calls = []
    agent, sent = topic_agent(node_module, lambda d, a: calls.append(d) or allow(d))
    estop.press()
    out = agent.send({'x': 1})
    assert out['code'] == 'estop' and sent == [] and calls == []


def test_a_stop_path_send_skips_the_guard(node_module):
    calls = []
    agent, sent = topic_agent(node_module, lambda d, a: calls.append(d) or refuse('no', 'never'))
    with stop_gate.stop_path():
        agent.send({'x': 0})
    assert sent == [{'x': 0}] and calls == []


def test_a_stop_path_send_passes_while_latched_and_skips_the_guard(node_module):
    agent, sent = topic_agent(node_module, lambda d, a: refuse('no', 'never'))
    estop.press()
    with stop_gate.stop_path():
        agent.send({'x': 0})
    assert sent == [{'x': 0}]


# ---- periodic publish --------------------------------------------------------------------------------------------

def test_periodic_publish_carries_no_data_so_the_guard_is_not_asked(node_module):
    calls = []
    agent, sent = topic_agent(node_module, lambda d, a: calls.append(d) or refuse('no', 'never'))
    agent.publish()
    assert calls == [] and len(sent) == 1


# ---- creation from the connection config -------------------------------------------------------------------------

def test_the_agent_resolves_its_guard_from_the_config(node_module):
    register_guard('limit', lambda config: (lambda data, agent: refuse('x', 'y')))
    agent = node_module.TopicAgent(conn_name='vel', conn_type='pub', guard='limit')
    assert agent.guard is not None
    assert node_module.TopicAgent(conn_name='vel', conn_type='pub').guard is None
    assert node_module.TopicAgent(conn_name='vel', conn_type='pub', guard='none').guard is None


def test_an_unknown_guard_name_fails_at_connection_creation(node_module):
    with pytest.raises(ValueError, match='nope'):
        node_module.TopicAgent(conn_name='vel', conn_type='pub', guard='nope')


# ---- connections.json round trip ---------------------------------------------------------------------------------

def test_guard_key_survives_save_and_load(tmp_path, monkeypatch):
    from robot_agent.core import device_manager as dm
    seen = []
    monkeypatch.setattr(dm.DeviceManager, 'add_connect',
                        lambda self, conn_type, name, config: seen.append((conn_type, name, config)) or ('id', ''))
    (tmp_path / 'connections.json').write_text(json.dumps([
        {'type': 'ros_topic', 'name': 'cmd', 'config': {'conn_name': 'cmd', 'is_client': False, 'guard': 'limit'}},
        {'type': 'ros_topic', 'name': 'old', 'config': {'conn_name': 'old', 'is_client': False}}]))
    manager = dm.DeviceManager(tmp_path)
    manager.load_saved()
    assert seen[0][2]['guard'] == 'limit' and 'guard' not in seen[1][2]


def test_add_connect_passes_the_guard_key_to_the_agent_config(tmp_path, monkeypatch):
    from robot_agent.core import device_manager as dm
    made = {}
    node = types.SimpleNamespace(agents={}, add_agent=lambda **cfg: made.update(cfg) or node.agents.update({cfg['agent_name']: object()}))
    manager = dm.DeviceManager(tmp_path)
    monkeypatch.setattr(manager, '_get_ros_node', lambda: node)
    for name in ROS_MODULES:
        monkeypatch.setitem(sys.modules, name, MagicMock())
    _, error = manager.add_connect('ros_topic', 'cmd', {'conn_name': 'cmd', 'is_client': False, 'guard': 'limit'})
    assert error == '' and made['guard'] == 'limit'
    made.clear()
    manager.add_connect('ros_topic', 'old', {'conn_name': 'old', 'is_client': False})
    assert 'guard' not in made
    saved = json.loads((tmp_path / 'connections.json').read_text())
    assert [c['config'].get('guard') for c in saved] == ['limit', None]

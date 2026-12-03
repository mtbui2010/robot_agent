"""While the emergency stop is latched a skill that is still running publishes nothing through a topic agent; only what the
stop path itself sends (the pack's estop hooks, the node's cancel hooks) goes out. ROS modules are stand-ins."""
import importlib
import sys
import threading
import types
from unittest.mock import MagicMock

import pytest

from robot_agent.connect.parallel import run_parallel
from robot_agent.core import estop, run_control
from robot_agent.core.planning import robot as robot_mod
from robot_agent.interact.run_manager import reset_manager

NODE_MODULE = 'robot_agent.connect.ros.node'
ROS_MODULES = ('rclpy', 'rclpy.action', 'rclpy.callback_groups', 'rclpy.executors', 'rclpy.node', 'rclpy.qos',
               'std_msgs', 'std_msgs.msg', 'action_msgs', 'action_msgs.msg', 'action_msgs.srv')


@pytest.fixture(autouse=True)
def clean_latch():
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
    wipe()
    yield
    wipe()


@pytest.fixture
def node_module(monkeypatch):
    """connect/ros/node.py imported against stand-in ROS modules, and forgotten again afterwards."""
    for name in ROS_MODULES:
        monkeypatch.setitem(sys.modules, name, MagicMock())
    sys.modules['rclpy.node'].Node = object
    before = sys.modules.pop(NODE_MODULE, None)
    yield importlib.import_module(NODE_MODULE)
    sys.modules.pop(NODE_MODULE, None)
    if before is not None:
        sys.modules[NODE_MODULE] = before


def topic_agent(module):
    """A publishing TopicAgent; ``sent`` collects what reaches the publisher."""
    agent = module.TopicAgent.__new__(module.TopicAgent)
    sent = []
    agent.id, agent.do_log_msg = 'vel', False
    agent.data_interface = types.SimpleNamespace
    agent.encode_func = lambda data, msg: data
    agent.executor = types.SimpleNamespace(publish=sent.append)
    return agent, sent


def cancel_node(module, hooks):
    node = module.CustomNode.__new__(module.CustomNode)
    node.agents, node._cancel_hooks, node._cancel_event = {}, list(hooks), threading.Event()
    return node


def use_pack(monkeypatch, **hooks):
    view = types.SimpleNamespace(adapter=types.SimpleNamespace(**hooks))
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: view)


def test_a_running_skill_publishes_nothing_while_latched(node_module):
    agent, sent = topic_agent(node_module)
    agent.send({'x': 1})
    estop.press()
    out = agent.send({'x': 2})
    agent.publish()                                     # the periodic (timer) publisher
    assert sent == [{'x': 1}]
    assert out['isdone'] is False and out['code'] == 'estop'


def test_publishing_works_again_after_the_clear(node_module):
    agent, sent = topic_agent(node_module)
    estop.press()
    estop.clear()
    agent.send({'x': 3})
    assert sent == [{'x': 3}]


def test_the_packs_estop_hook_publishes_its_stop_also_from_parallel_threads(monkeypatch, node_module):
    agent, sent = topic_agent(node_module)

    def hook(node=None):
        agent.send({'stop': 'base'})
        run_parallel([lambda: agent.send({'stop': 'arm'})])
        return {'isdone': True}
    use_pack(monkeypatch, estop=hook)
    assert estop.press()['ok']
    assert sent == [{'stop': 'base'}, {'stop': 'arm'}]


def test_a_cancel_hook_publishes_its_stop_but_the_skill_thread_does_not(node_module):
    agent, sent = topic_agent(node_module)
    node = cancel_node(node_module, [lambda: agent.send({'stop': True})])
    estop.press(node)
    agent.send({'x': 1})                                # outside the stop path again
    assert sent == [{'stop': True}]


def test_a_stop_hook_may_call_a_service_while_the_node_is_cancelled(node_module):
    seen = []
    node = cancel_node(node_module, [])
    client = node_module.ServiceClientAgent.__new__(node_module.ServiceClientAgent)
    client.node = node
    node._cancel_hooks.append(lambda: seen.append(client._node_cancelled()))
    node.cancel_all()
    assert seen == [False] and client._node_cancelled() is True


@pytest.mark.parametrize('kind', ['ServiceClientAgent', 'ActionClientAgent'])
def test_a_latch_from_before_the_node_existed_stops_service_and_action_sends(node_module, kind):
    """``restore()`` presses before the node exists: the node was never cancelled, the latch alone must refuse."""
    estop.press(None)
    agent = getattr(node_module, kind).__new__(getattr(node_module, kind))
    agent.id, agent.node, agent.executor = 'x', cancel_node(node_module, []), MagicMock()
    agent.encode_func = agent.decode_func = lambda data, msg=None: data
    agent.do_log_msg, agent.connected, agent.wait_until_done, agent.timeout = False, True, False, None
    agent.data_interface, agent._futures, agent._future_lock = MagicMock(), [], threading.Lock()
    out = agent.send(data={})
    assert out['isdone'] is False and agent.executor.method_calls == []

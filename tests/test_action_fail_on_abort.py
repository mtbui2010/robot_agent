"""An action connection with ``fail_on_abort`` reports an ABORTED goal as a failure (no ROS: stub modules).

Without the flag an ABORTED goal still decodes as before (a gripper stalls on a normal grasp and aborts).
"""
import sys
import types

import pytest

from robot_agent.core.device_manager import DeviceManager

ABORTED, SUCCEEDED, CANCELED = 6, 4, 5     # action_msgs/GoalStatus values (the module's fallback)


def _stub(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


@pytest.fixture
def node_mod(monkeypatch):
    """robot_agent.connect.ros.node imported fresh on stub rclpy modules, restored afterwards."""
    pytest.importorskip('cv2')
    stubs = {
        'rclpy': _stub('rclpy', ok=lambda: True, init=lambda *a, **k: None),
        'rclpy.action': _stub('rclpy.action', ActionClient=object, ActionServer=object),
        'rclpy.callback_groups': _stub('rclpy.callback_groups', ReentrantCallbackGroup=object),
        'rclpy.executors': _stub('rclpy.executors', MultiThreadedExecutor=object),
        'rclpy.node': _stub('rclpy.node', Node=object),
        'std_msgs': _stub('std_msgs'),
        'std_msgs.msg': _stub('std_msgs.msg', String=object),
        'action_msgs': None,                      # forces the numeric GoalStatus fallback
        'action_msgs.msg': None,
    }
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.delitem(sys.modules, 'robot_agent.connect.ros.node', raising=False)
    import robot_agent.connect.ros.node as mod
    return mod


class _Future:
    """What get_result_async() hands result_callback: .result() -> (status, result)."""
    def __init__(self, status, result, handle):
        self._out = types.SimpleNamespace(status=status, result=result)
        self._goal_handle = handle

    def result(self):
        return self._out


def _agent(node_mod, **kw):
    # decode_func reads an empty result as success, like a nav2 NavigateToPose connection
    return node_mod.ActionClientAgent(agent_name='base_go', conn_name='/go_somewhere', conn_type='action_client',
                                      encode_func=lambda d, g: g, decode_func=lambda res: {'isdone': True}, **kw)


def _finish(agent, status):
    handle = object()
    agent._goal_handles.append(handle)
    agent.result_callback(_Future(status, result=None, handle=handle))
    return handle


def test_fail_on_abort_off_keeps_decoding_an_aborted_goal(node_mod):
    agent = _agent(node_mod)                                 # default: the flag is off
    _finish(agent, ABORTED)
    assert agent.rev_data == {'isdone': True}


def test_fail_on_abort_reports_an_aborted_goal_as_failure_and_forgets_it(node_mod):
    agent = _agent(node_mod, fail_on_abort=True)
    handle = _finish(agent, ABORTED)
    assert agent.rev_data == {'isdone': False, 'msg': f'{agent.id}: goal aborted'}
    assert handle not in agent._goal_handles                 # cancel() no longer touches it


def test_fail_on_abort_still_decodes_a_succeeded_goal(node_mod):
    agent = _agent(node_mod, fail_on_abort=True)
    _finish(agent, SUCCEEDED)
    assert agent.rev_data == {'isdone': True}


def test_cancelled_goal_is_a_failure_either_way(node_mod):
    for kw in ({}, {'fail_on_abort': True}):
        agent = _agent(node_mod, **kw)
        _finish(agent, CANCELED)
        assert agent.rev_data['isdone'] is False and 'cancelled' in agent.rev_data['msg']


def test_add_connect_forwards_fail_on_abort_to_the_action_client(tmp_path, monkeypatch):
    from robot_agent.connect.ros import configs
    seen = {}

    def fake_configs(**kw):
        seen.update(kw)
        return kw

    fake_node = types.SimpleNamespace(agents={}, add_agent=lambda **cfg: fake_node.agents.update({cfg['agent_name']: cfg}))
    monkeypatch.setattr(configs, 'get_action_client_configs', fake_configs)
    dm = DeviceManager(tmp_path)
    monkeypatch.setattr(dm, '_get_ros_node', lambda: fake_node)
    _, error = dm.add_connect('ros_action', 'base_go', {'conn_name': '/go_somewhere', 'agent_name': 'base_go',
                                                        'fail_on_abort': True})
    assert error == '' and seen.get('fail_on_abort') is True


def test_add_connect_without_the_key_passes_nothing(tmp_path, monkeypatch):
    from robot_agent.connect.ros import configs
    seen = {}
    fake_node = types.SimpleNamespace(agents={}, add_agent=lambda **cfg: fake_node.agents.update({cfg['agent_name']: cfg}))
    monkeypatch.setattr(configs, 'get_action_client_configs', lambda **kw: (seen.update(kw), kw)[1])
    dm = DeviceManager(tmp_path)
    monkeypatch.setattr(dm, '_get_ros_node', lambda: fake_node)
    dm.add_connect('ros_action', 'grip', {'conn_name': '/grip', 'agent_name': 'grip'})
    assert 'fail_on_abort' not in seen                       # a gripper connection keeps today's behaviour

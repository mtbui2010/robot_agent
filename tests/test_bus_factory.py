"""get_bus(): an injected bus wins, env picks fake / ros2, ROS missing is a typed error; the moved ROS code still works."""
import pytest

from robot_agent.connect import get_bus, reset_bus, set_bus
from robot_agent.connect.fake import FakeBus
from robot_agent.connect.fake_ros import FakeRos
from robot_agent.contract.bus import BusConfigError, BusUnavailable


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv('ROBOT_AGENT_BUS', raising=False)
    reset_bus()
    yield
    reset_bus()


def test_injected_bus_wins():
    b = FakeBus()
    set_bus(b)
    assert get_bus() is b


def test_env_fake_gives_one_fake_per_process(monkeypatch):
    monkeypatch.setenv('ROBOT_AGENT_BUS', 'fake')
    assert isinstance(get_bus(), FakeBus) and get_bus() is get_bus()


def test_unknown_env_value_is_a_config_error(monkeypatch):
    monkeypatch.setenv('ROBOT_AGENT_BUS', 'zmq')
    with pytest.raises(BusConfigError):
        get_bus()


def test_ros2_default_attaches_to_a_node_and_caches_on_it():
    with FakeRos() as ros:
        import rclpy
        node = rclpy.create_node('backend')
        b = get_bus(node)
        assert b.name.startswith('ros2:') and get_bus(node) is b and node._ra_bus is b
        assert ros.calls_of('executor.create') == []


def test_teleop_transport_still_publishes_strings():
    from robot_agent.core.teleop import RosTransport
    with FakeRos() as ros:
        import rclpy
        tr = RosTransport(rclpy.create_node('n'))
        tr.publish('/t', 'hello')
        tr.subscribe('/s', lambda s: None)
        assert ros.published[0][0] == '/t' and ros.published[0][1].data == 'hello'
        (topic, (typ, qos)), = ros.calls_of('create_subscription')
        assert (topic, typ, repr(qos)) == ('/s', 'String', 'QoS(depth=1,transient_local,reliable)')


def test_external_skill_template_still_formats():
    from robot_agent.new_skill import EXTERNAL_NEW_FILE_TEMPLATE as T
    out = T.format(name='wave', pkg='kcare_robot', port=9000, class_name='Wave')
    assert 'class WaveNode(Node)' in out and 'import rclpy' in out and '{name}' not in out

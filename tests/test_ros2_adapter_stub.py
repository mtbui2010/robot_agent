"""The in-process ros2 adapter on the FakeRos stub: it issues the rclpy calls the old VLA code issued (no ROS needed)."""
import ast
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest

from robot_agent.connect.fake_ros import FakeRos
from robot_agent.connect.ros import imaging
from robot_agent.connect.ros.bus import Ros2Bus
from robot_agent.connect.ros.profile import load_profile
from robot_agent.contract.bus import (BusRejected, BusTimeout, BusUnavailable, CameraSpec, CommandChannelSpec,
                                      ControllerGroupSpec, JointStateSpec, RobotBus, SwitchRequest)

ROOT = Path(__file__).resolve().parents[1]
SWITCH = '/arm/controller_manager/switch_controller'


@pytest.fixture
def ros():
    with FakeRos() as r:
        yield r


def _rgb_msg(w=4, h=2, enc='rgb8', first=(10, 20, 30)):
    px = np.zeros((h, w, 3), np.uint8)
    px[...] = first
    return FakeRos.msg(encoding=enc, height=h, width=w, data=px.tobytes())


def test_adapter_is_a_robotbus_and_named_after_the_profile(ros):
    b = Ros2Bus.standalone(profile=load_profile('jazzy'))
    assert isinstance(b, RobotBus) and b.name == 'ros2:jazzy'


def test_module_imports_without_ros():
    code = "import sys; sys.modules['rclpy'] = None; import robot_agent.connect.ros.bus as b; print(b.Ros2Bus.api_version)"
    r = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True,
                       env={'PYTHONPATH': str(ROOT), 'PATH': '/usr/bin:/bin'})
    assert r.returncode == 0, r.stderr


def test_standalone_builds_node_and_executor_lazily_attached_does_not(ros):
    b = Ros2Bus.standalone(profile=load_profile('humble'))
    assert ros.calls == []                                         # construction is cheap
    b.joint_states()
    assert ('create_node', 'kcare_vla_io', ()) in [(a, n, x) for a, n, x in ros.calls]
    assert ros.calls_of('executor.create') == [('MultiThreadedExecutor', (4,))]
    ros2 = FakeRos().install()
    try:
        node = ros2._build and __import__('rclpy').create_node('backend')
        a = Ros2Bus.attached(node, profile=load_profile('humble'))
        a.joint_states()
        assert ros2.calls_of('executor.create') == [] and ros2.calls_of('rclpy.init') == []
    finally:
        ros2.uninstall()
        ros.install()


def test_camera_subscription_type_topic_qos_and_rgb_frame(ros):
    b = Ros2Bus.standalone(profile=load_profile('humble'))
    cam = b.camera(CameraSpec('head', '/cam/image_raw', size_wh=None))
    comp = b.camera(CameraSpec('wrist', '/cam/wrist/compressed'))
    assert ros.calls_of('create_subscription') == [('/cam/image_raw', ('Image', 1)),
                                                   ('/cam/wrist/compressed', ('CompressedImage', 1))]
    assert cam.latest() is None and comp.latest() is None
    ros.feed_image('/cam/image_raw', _rgb_msg(enc='bgr8', first=(1, 2, 3)))
    f = cam.latest()
    assert tuple(f.rgb[0, 0]) == (3, 2, 1) and f.rgb.dtype == np.uint8 and f.rgb.flags.writeable is False and f.seq == 1


def test_camera_resizes_to_the_spec_size(ros):
    cam = Ros2Bus.standalone(profile=load_profile('humble')).camera(CameraSpec('h', '/c', size_wh=(2, 1)))
    ros.feed_image('/c', _rgb_msg(w=4, h=2))
    assert cam.latest().rgb.shape == (1, 2, 3)


def test_joint_snapshot_merges_and_subscribes_with_qos_10(ros):
    js = Ros2Bus.standalone(profile=load_profile('humble')).joint_states(JointStateSpec('/joint_states'))
    assert ros.calls_of('create_subscription') == [('/joint_states', ('JointState', 10))]
    ros.feed_joint_state('/joint_states', FakeRos.msg(name=['a', 'b'], position=[1.0, 2.0]))
    ros.feed_joint_state('/joint_states', FakeRos.msg(name=['b', 'c'], position=[5.0, 3.0]))
    assert js.snapshot() == {'a': 1.0, 'b': 5.0, 'c': 3.0}
    assert js.latest().names == ('b', 'c') and js.wait_ready(['a', 'c'], 0.2) and not js.wait_ready(['zz'], 0.2)


def test_command_publisher_type_qos_and_float_payload(ros):
    ch = Ros2Bus.standalone(profile=load_profile('humble')).command(CommandChannelSpec('arm', '/arm/cmd'))
    assert ros.calls_of('create_publisher') == [('/arm/cmd', ('Float64MultiArray', 10))]
    ch.publish((1, 2.5))
    assert ros.published[0][0] == '/arm/cmd' and ros.published[0][1].data == [1.0, 2.5]


def test_switch_service_name_request_fields_and_strict(ros):
    ros.answer_service(SWITCH, lambda req: FakeRos.msg(ok=True))
    sw = Ros2Bus.standalone(profile=load_profile('humble')).controllers(ControllerGroupSpec('arm'))
    assert ros.calls_of('create_client') == [(SWITCH, ('SwitchController',))]
    sw.switch(SwitchRequest(activate=('fwd',), deactivate=('traj',)))
    req = ros.requests[0][1]
    assert req.activate_controllers == ['fwd'] and req.deactivate_controllers == ['traj']
    assert req.strictness == 2 and req.activate_asap is True
    assert ros.calls_of('client.wait_for_service') == [(SWITCH, (3.0,))]


def test_switch_failure_messages_are_the_old_ones(ros):
    sw = Ros2Bus.standalone(profile=load_profile('humble')).controllers(ControllerGroupSpec('arm'))
    with pytest.raises(BusUnavailable, match='^/arm/controller_manager/switch_controller not available$'):
        sw.switch(SwitchRequest(('f',), ('t',)))
    ros.answer_service(SWITCH, lambda req: FakeRos.msg(ok=False))
    with pytest.raises(BusRejected, match=r"^switch arm: activate \['f'\] / deactivate \['t'\] failed$"):
        sw.switch(SwitchRequest(('f',), ('t',)))
    ros.answer_service(SWITCH, None)                                   # never answers: same message, as the old code
    with pytest.raises(BusRejected, match='failed$'):
        sw.switch(SwitchRequest(('f',), ('t',), timeout_s=0.05))


def test_call_service_roundtrip_unavailable_and_timeout(ros):
    b = Ros2Bus.attached(__import__('rclpy').create_node('n'), profile=load_profile('humble'))
    typ = 'moveit_msgs/srv/GetPositionIK'

    def answer(req):
        assert req.ik_request.group_name == 'arm' and req.ik_request.pose_stamped.pose.position.x == 0.5
        return FakeRos.msg(error_code=FakeRos.msg(val=1), solution=FakeRos.msg(joint_state=FakeRos.msg(name=['j1'], position=[0.1])))
    with pytest.raises(BusUnavailable):
        b.call_service('/compute_ik', {}, srv_type=typ)
    ros.answer_service('/compute_ik', answer)
    out = b.call_service('/compute_ik', {'ik_request': {'group_name': 'arm', 'pose_stamped': {'pose': {'position': {'x': 0.5}}}}},
                         srv_type=typ, wait_service_s=3.0)
    assert out['error_code']['val'] == 1 and out['solution']['joint_state']['name'] == ['j1']
    ros.answer_service('/compute_ik', None)
    with pytest.raises(BusTimeout):
        b.call_service('/compute_ik', {}, srv_type=typ, timeout_s=0.05)


def test_same_spec_same_port_and_closed_bus_refuses(ros):
    b = Ros2Bus.standalone(profile=load_profile('humble'))
    assert b.camera(CameraSpec('a', '/a')) is b.camera(CameraSpec('a', '/a'))
    assert len(ros.calls_of('create_subscription')) == 1
    b.close()
    with pytest.raises(BusUnavailable):
        b.joint_states()


def test_imaging_matches_the_profile_and_the_old_helpers(ros):
    assert imaging._CHANNELS == load_profile('humble').get('camera.raw_encodings')
    assert imaging.split_command([1, 2, 3], 2) == ([1.0, 2.0], [3.0])
    with pytest.raises(ValueError, match='not supported'):
        imaging.ros_image_to_rgb(_rgb_msg(enc='mono8'), (4, 2))


def test_new_files_parse_as_python_310():
    for rel in ['connect/ros/bus.py', 'connect/ros/imaging.py', 'connect/ros/lifecycle.py', 'connect/ros/profile.py',
                'connect/fake_ros.py']:
        ast.parse((ROOT / 'robot_agent' / rel).read_text(), feature_version=(3, 10))


def test_a_callable_request_is_not_built_while_the_service_is_absent(ros):
    b = Ros2Bus.attached(__import__('rclpy').create_node('n'), profile=load_profile('humble'))
    built = []

    def build():
        built.append(1)
        return {}
    with pytest.raises(BusUnavailable):
        b.call_service('/compute_ik', build, srv_type='moveit_msgs/srv/GetPositionIK')
    assert built == []
    ros.answer_service('/compute_ik', lambda req: FakeRos.msg(error_code=FakeRos.msg(val=1), solution=FakeRos.msg(joint_state=FakeRos.msg(name=[], position=[]))))
    b.call_service('/compute_ik', build, srv_type='moveit_msgs/srv/GetPositionIK', wait_service_s=3.0)
    assert built == [1]

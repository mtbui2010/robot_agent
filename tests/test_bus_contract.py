"""The RobotBus port and its FakeBus: no ROS anywhere (docs/bus.md)."""
import ast
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from robot_agent.connect.fake import FakeBus, ScriptedClock
from robot_agent.contract import bus as B
from robot_agent.contract.bus import (BusError, BusRejected, BusTimeout, BusUnavailable, CameraSpec, CommandChannelSpec,
                                      ControllerGroupSpec, JointState, JointStateSpec, RobotBus, SwitchRequest)

ROOT = Path(__file__).resolve().parents[1]
NEW_FILES = ["robot_agent/contract/bus.py", "robot_agent/connect/fake.py", "robot_agent/connect/bus_factory.py"]


def test_bus_imports_no_ros():
    code = ("import sys; sys.modules['rclpy'] = None; sys.modules['numpy'] = None; "
            "import robot_agent.contract.bus as b; print(b.BUS_API_VERSION)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                       env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == B.BUS_API_VERSION


def test_frozen_specs_hashable():
    specs = [CameraSpec("head", "/cam"), JointStateSpec(), CommandChannelSpec("arm", "/arm/cmd"), ControllerGroupSpec("arm")]
    assert len({hash(s) for s in specs}) == len(specs)
    with pytest.raises(dataclasses.FrozenInstanceError):
        specs[0].name = "x"


def test_fake_is_robotbus():
    assert isinstance(FakeBus(), RobotBus)


def test_camera_latest_none_before_first_frame():
    cam = FakeBus().camera(CameraSpec("head", "/cam"))
    assert cam.latest() is None
    assert cam.wait_ready(0.1) is False


def test_camera_frame_is_rgb_uint8_readonly():
    img = np.zeros((2, 3, 3), np.uint8)
    img[..., 0] = 200
    bus = FakeBus(cameras={"head": [img]})
    f = bus.camera(CameraSpec("head", "/cam")).latest()
    assert f.rgb.shape == (2, 3, 3) and f.rgb.dtype == np.uint8 and f.rgb[0, 0, 0] == 200
    assert f.rgb.flags.writeable is False and f.seq == 1 and f.camera == "head"


def test_camera_max_age_uses_the_bus_clock():
    clock = ScriptedClock(start=10.0)
    bus = FakeBus(clock=clock, cameras={"head": [np.zeros((1, 1, 3), np.uint8)]}, exhaust="repeat_last")
    cam = bus.camera(CameraSpec("head", "/cam"))
    clock.advance(30.0)
    assert cam.latest(max_age_s=1.0) is None
    assert cam.latest(max_age_s=100.0) is not None


def test_joint_snapshot_merges_messages():
    bus = FakeBus(joint_states=[JointState(("a", "b"), (1.0, 2.0)), JointState(("b", "c"), (5.0, 3.0))])
    js = bus.joint_states()
    assert js.snapshot() == {}
    assert js.latest().names == ("a", "b")
    js.latest()
    snap = js.snapshot()
    assert snap == {"a": 1.0, "b": 5.0, "c": 3.0}
    snap["a"] = 99.0
    assert js.snapshot()["a"] == 1.0
    assert js.wait_ready(["a", "c"], 0.1) is True and js.wait_ready(["zzz"], 0.1) is False


def test_command_publish_logged_in_order():
    bus = FakeBus()
    ch = bus.command(CommandChannelSpec("arm", "/arm/cmd"))
    ch.publish((0.1, 0.2))
    ch.publish([1, 2, 3])
    rows = bus.calls(role="command", op="publish")
    assert [r.args["values"] for r in rows] == [[0.1, 0.2], [1.0, 2.0, 3.0]]
    assert [r.seq for r in rows] == sorted(r.seq for r in rows)


def test_switch_unavailable_timeout_rejected_raise_typed_errors():
    g = ControllerGroupSpec("arm")
    req = SwitchRequest(activate=("fwd",), deactivate=("traj",))
    FakeBus().controllers(g).switch(req)
    with pytest.raises(BusRejected, match="switch arm: activate \\['fwd'\\] / deactivate \\['traj'\\] failed"):
        FakeBus(switch=False).controllers(g).switch(req)
    with pytest.raises(BusUnavailable):
        FakeBus(missing=["switch:arm"]).controllers(g).switch(req)
    with pytest.raises(BusTimeout):
        FakeBus(switch=BusTimeout("slow")).controllers(g).switch(req)


def test_call_service_roundtrip_and_timeout():
    bus = FakeBus(services={"/ik": lambda r: {"error_code": {"val": 1}, "echo": r["x"]}, "/slow": BusTimeout("t")})
    out = bus.call_service("/ik", {"x": 3}, srv_type="moveit_msgs/srv/GetPositionIK")
    assert out == {"error_code": {"val": 1}, "echo": 3}
    with pytest.raises(BusTimeout):
        bus.call_service("/slow", {}, srv_type="a/srv/B")
    with pytest.raises(BusUnavailable):
        bus.call_service("/none", {}, srv_type="a/srv/B")


def test_same_spec_same_port():
    bus = FakeBus()
    assert bus.camera(CameraSpec("a", "/a")) is bus.camera(CameraSpec("a", "/a"))
    assert bus.camera(CameraSpec("a", "/a")) is not bus.camera(CameraSpec("b", "/b"))
    assert len(bus.calls(op="open")) == 2


def test_errors_are_runtimeerror():
    for cls in (BusUnavailable, BusTimeout, BusRejected, B.BusConfigError):
        assert issubclass(cls, BusError) and issubclass(cls, RuntimeError)
    assert str(BusRejected("text", where="w")) == "text" and BusRejected("t", where="w").where == "w"
    assert issubclass(BusTimeout, TimeoutError) and issubclass(B.BusConfigError, ValueError)


def test_closed_bus_refuses_and_close_is_idempotent():
    bus = FakeBus()
    ch = bus.command(CommandChannelSpec("arm", "/c"))
    bus.close()
    bus.close()
    with pytest.raises(BusUnavailable):
        ch.publish([1.0])
    assert len(bus.calls(op="close")) == 1


def test_log_replays_on_a_fresh_bus_and_diverges_loudly():
    bus = FakeBus(joint_states=[JointState(("a",), (1.0,))], services={"/s": {"ok": True}})
    bus.joint_states().latest()
    bus.call_service("/s", {"q": 1}, srv_type="a/srv/B")
    rows = [json.loads(l) for l in bus.dump_log().splitlines()]
    again = FakeBus.from_log(rows)
    assert again.joint_states().latest().position == (1.0,)
    assert again.call_service("/s", {"q": 1}, srv_type="a/srv/B") == {"ok": True}
    assert again.dump_log() == bus.dump_log()
    third = FakeBus.from_log(rows)
    third.joint_states().latest()
    with pytest.raises(AssertionError, match="replay diverged at seq 3"):
        third.call_service("/s", {"q": 2}, srv_type="a/srv/B")


def test_py310_syntax_of_new_files():
    for rel in NEW_FILES + ["tests/test_bus_contract.py"]:
        ast.parse((ROOT / rel).read_text(), feature_version=(3, 10))


def test_a_callable_request_is_built_only_when_the_service_is_there():
    built = []

    def build():
        built.append(1)
        return {"x": 4}
    bus = FakeBus(services={"/ik": lambda r: {"echo": r["x"]}})
    assert bus.call_service("/ik", build, srv_type="a/srv/B") == {"echo": 4} and built == [1]
    with pytest.raises(BusUnavailable):
        bus.call_service("/none", build, srv_type="a/srv/B")
    assert built == [1]

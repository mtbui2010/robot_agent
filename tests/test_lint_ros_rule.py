"""lint_arch: rclpy and ROS message modules are imported only under robot_agent/connect/ (CLAUDE.md rule 16)."""
import importlib.util
import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lint_arch", ROOT / "tools" / "lint_arch.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)
RULES = lint.load_rules()


def tree(tmp_path, files, allow=None):
    for rel, src in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(src), encoding="utf-8")
    for d in {x.parent for x in (tmp_path / "robot_agent").rglob("*.py")}:
        (d / "__init__.py").touch()
    if allow is not None:
        (tmp_path / "tools").mkdir(exist_ok=True)
        (tmp_path / "tools" / "ros_import_allowlist.txt").write_text(allow, encoding="utf-8")
    return str(tmp_path)


def test_rules_name_the_ros_modules_and_the_one_allowed_folder():
    assert {"rclpy", "std_msgs", "sensor_msgs", "cv_bridge"} <= set(RULES["ros_modules"])
    assert RULES["ros_allowed_in"] == ["robot_agent/connect/"] and RULES["ros_allowlist_max"] == 3


def test_ros_import_in_the_core_fails_and_the_same_in_connect_passes(tmp_path):
    root = tree(tmp_path, {"robot_agent/core/x.py": "import rclpy\n",
                           "robot_agent/core/y.py": "def f():\n    from std_msgs.msg import String\n",
                           "robot_agent/connect/ros/z.py": "import rclpy\nfrom sensor_msgs.msg import Image\n"})
    f = lint.check_layers(root, RULES)
    assert "ros: robot_agent/core/x.py -> rclpy" in f
    assert "ros: robot_agent/core/y.py -> std_msgs.msg" in f                 # also inside a function
    assert [k for k in f if k.startswith("ros:") and "connect" in k] == []


def test_an_allowlisted_file_with_a_reason_passes(tmp_path):
    root = tree(tmp_path, {"robot_agent/core/x.py": "import rclpy\n"},
                allow="# comment\nrobot_agent/core/x.py: the node factory needs rclpy until the next step\n")
    assert [k for k in lint.check_layers(root, RULES) if k.startswith("ros:")] == []
    assert lint.check_ros_allowlist(root, RULES) == {}


def test_an_allowlist_entry_with_a_short_reason_fails(tmp_path):
    root = tree(tmp_path, {"robot_agent/core/x.py": "import rclpy\n"}, allow="robot_agent/core/x.py: nope\n")
    assert any("justification" in m for m in lint.check_ros_allowlist(root, RULES).values())


def test_a_fourth_allowlist_entry_fails(tmp_path):
    files = {f"robot_agent/core/m{i}.py": "import rclpy\n" for i in range(4)}
    allow = "".join(f"robot_agent/core/m{i}.py: a long enough reason number {i}\n" for i in range(4))
    root = tree(tmp_path, files, allow=allow)
    assert any("at most 3" in m for m in lint.check_ros_allowlist(root, RULES).values())


def test_a_stale_allowlist_entry_fails(tmp_path):
    root = tree(tmp_path, {"robot_agent/core/x.py": "X = 1\n"},
                allow="robot_agent/core/x.py: it used to import rclpy, shrink the list\n"
                      "robot_agent/core/gone.py: the file was deleted long ago\n"
                      "robot_agent/connect/a.py: connect/ needs no exception at all\n")
    msgs = " ".join(lint.check_ros_allowlist(root, RULES).values())
    assert "no longer imports" in msgs and "does not exist" in msgs and "connect/" in msgs


def test_the_repository_baseline_holds_no_ros_finding_and_the_allowlist_is_valid():
    base = json.loads((ROOT / "tools" / "arch_baseline.json").read_text())
    assert [k for k in base["layers"] if k.startswith("ros:")] == []
    assert lint.check_ros_allowlist(str(ROOT), RULES) == {}

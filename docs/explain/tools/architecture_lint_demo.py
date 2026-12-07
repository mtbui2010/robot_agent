"""Real run for docs/explain/51_architecture_lint.md: make the architecture lint go red on a scratch copy.

Usage: python docs/explain/tools/architecture_lint_demo.py
No ROS, server or network. The repo is never changed: every bad edit is made in a scratch copy under a temp folder.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # this repo
spec = importlib.util.spec_from_file_location("lint_arch", ROOT / "tools" / "lint_arch.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)  # the real lint, loaded from its file


def show(title, root, baseline):
    """Run the lint on `root` with `baseline`; print new findings, stale entries and the verdict."""
    new, stale, _state = lint.run(str(root), str(ROOT / "tools" / "arch_rules.json"), str(baseline), names=[])
    print(f"--- {title}")
    for message in sorted(new.values()):
        print("  VIOLATION", message)
    for entry in stale:
        print("  STALE    ", entry)
    print(f"  => {len(new)} new, {len(stale)} stale, exit code {1 if new or stale else 0}")


def make_scratch(tmp):
    """A copy of the package and the lint's helper files: the only place we edit."""
    scratch = Path(tmp) / "scratch"
    shutil.copytree(ROOT / "robot_agent", scratch / "robot_agent", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "tools", scratch / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    return scratch


def append(path, text):
    """Add `text` at the end of a scratch file."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def main():
    base = ROOT / "tools" / "arch_baseline.json"
    with tempfile.TemporaryDirectory() as tmp:
        scratch = make_scratch(tmp)
        show("1. the clean copy, real baseline", scratch, base)

        # 2. a new bad import: the engine reaches up into an option
        bad = scratch / "robot_agent" / "core" / "bad_import.py"
        bad.write_text("from robot_agent.options import ask_next  # engine must not import an option\n", encoding="utf-8")
        show("2. engine imports an option", scratch, base)

        # 3. the same edit written as a RELATIVE import inside a function
        bad.write_text("def late():\n    from ..options import ask_focus\n    return ask_focus\n", encoding="utf-8")
        show("3. relative import hidden inside a function", scratch, base)
        bad.write_text("x = 1\n", encoding="utf-8")  # undo the edit

        # 4. an option importing another option, and a ROS module outside connect/
        (scratch / "robot_agent" / "options" / "bad_option.py").write_text(
            "from robot_agent.options import ask_next\nimport rclpy\n", encoding="utf-8")
        show("4. option imports an option; ROS outside connect/", scratch, base)
        (scratch / "robot_agent" / "options" / "bad_option.py").write_text("x = 1\n", encoding="utf-8")

        # 5. the ratchet, shrinking side: the baseline names a finding that no longer exists
        stale_base = Path(tmp) / "stale_baseline.json"
        data = json.loads(base.read_text(encoding="utf-8"))
        data["layers"]["layer: robot_agent/api/old.py -> robot_agent.options.x"] = "fixed long ago"
        stale_base.write_text(json.dumps(data), encoding="utf-8")
        show("5. baseline lists a fixed finding (stale)", scratch, stale_base)

        # 6. the ratchet, growing side: one function gets longer than the baseline allows
        name = "fn: robot_agent/core/plan_skill.py::run_plan_skill#0"
        grown = Path(tmp) / "grown_baseline.json"
        data = json.loads(base.read_text(encoding="utf-8"))
        print(f"--- 6. baseline says {name} = {data['size'][name]} lines; we pretend it was 5 lines shorter")
        data["size"][name] -= 5
        grown.write_text(json.dumps(data), encoding="utf-8")
        show("6. a known long function grew", scratch, grown)

        # 7. a new 90-line function in the engine (limit 80)
        body = "def long_one():\n" + "    pass\n" * 89
        (scratch / "robot_agent" / "core" / "long_one.py").write_text(body, encoding="utf-8")
        show("7. a new function of 90 lines in the engine", scratch, base)

        # 8. the escape hatch: --update accepts today's state, so it also accepts the bad import (a reviewer must see the diff)
        bad.write_text("from robot_agent.options import ask_next\n", encoding="utf-8")
        (scratch / "robot_agent" / "core" / "long_one.py").write_text("x = 1\n", encoding="utf-8")
        new_base = scratch / "tools" / "arch_baseline.json"
        before = len(json.loads(new_base.read_text(encoding="utf-8"))["layers"])
        subprocess.run([sys.executable, "-I", str(scratch / "tools" / "lint_arch.py"), "--update"],
                       capture_output=True, text=True, cwd=scratch)
        after = len(json.loads(new_base.read_text(encoding="utf-8"))["layers"])
        print(f"--- 8. --update on the scratch copy: layer entries {before} -> {after}")
        show("8. same bad import, baseline rewritten by --update", scratch, new_base)

        # 9. a folder that is in no layer of arch_rules.json (connect/): the engine may import it unseen
        bad.write_text("from robot_agent.connect import fake_bus  # connect/ has no layer in arch_rules.json\n", encoding="utf-8")
        show("9. engine imports connect/ (a folder with no layer)", scratch, base)


if __name__ == "__main__":
    main()

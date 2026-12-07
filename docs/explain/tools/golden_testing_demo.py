"""Real run for docs/explain/52_golden_and_testing.md: change ONE line in a scratch copy and watch the golden traces.

Usage: python docs/explain/tools/golden_testing_demo.py [PATH_TO_EMBODIPLAN]
Needs pytest in the python that runs it. No ROS, no server, no network. The repo itself is never edited: the demo copies
robot_agent/, tests/ and tools/ into a temporary folder and edits the copy.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]                       # the checkout this file lives in
EMBODIPLAN = sys.argv[1] if len(sys.argv) > 1 else str(REPO.parent / "embodiplan")
GOLDEN_TESTS = ["tests/golden", "tests/test_default_path_golden.py"]

LOOP = "robot_agent/core/planning/loop.py"                       # the plain loop (AssistLoop builds on it)
CONFIG = "robot_agent/core/planning/loop_config.py"              # where AssistLoop sets its own replan budget
OLD6 = 'env("ROBOT_AGENT_MAX_REPLANS", "6")'                      # the live replan budget of AssistLoop

# name -> (file, old text, new text, what the change means)
CHANGES = {
    "none": (None, None, None, "no change at all"),
    "same behaviour": (LOOP, "            r.replans += 1\n", "            r.replans = r.replans + 1\n",
                       "the same thing written another way"),
    "shadowed default 3 -> 0": (LOOP, 'env("ROBOT_AGENT_MAX_REPLANS", "3")', 'env("ROBOT_AGENT_MAX_REPLANS", "0")',
                                "the plain loop's replan budget (AssistLoop sets its own)"),
    "replan budget 6 -> 5": (CONFIG, OLD6, OLD6.replace('"6"', '"5"'), "AssistLoop may replan one time fewer"),
    "replan budget 6 -> 0": (CONFIG, OLD6, OLD6.replace('"6"', '"0"'), "AssistLoop may never ask for a new plan"),
}


def scratch_copy(dest):
    """Copy the code and the tests (no caches) to dest; the real repo stays untouched."""
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "*.egg-info")
    for part in ("robot_agent", "tests", "tools"):
        shutil.copytree(REPO / part, dest / part, ignore=skip)    # one folder at a time


def change_one_line(dest, target, old, new):
    """Replace exactly one occurrence of old by new in the copy of the file target."""
    path = dest / target
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"expected exactly one place to change, found {text.count(old)}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def run_goldens(dest):
    """Run the golden tests in the copy; return (summary line, failed test ids, diff lines)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=f"{dest}{os.pathsep}{EMBODIPLAN}")
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=", "-W", "ignore",
           "-rf", "--tb=short", *GOLDEN_TESTS]
    out = subprocess.run(cmd, cwd=dest, env=env, capture_output=True, text=True).stdout
    summary = out.strip().splitlines()[-1]
    failed = re.findall(r"^FAILED \S+::(\S+)", out, flags=re.M)
    diff = [ln[4:] for ln in out.splitlines() if ln.startswith("E   ")]   # the harness diff, as pytest prints it
    return summary, failed, diff


def main():
    for name, (target, old, new, meaning) in CHANGES.items():
        with tempfile.TemporaryDirectory(prefix="golden_demo_") as tmp:
            dest = Path(tmp)
            scratch_copy(dest)
            if old:
                change_one_line(dest, target, old, new)
            summary, failed, diff = run_goldens(dest)
        print(f"--- {name}: {meaning}")
        print(f"    {summary}")
        for test in failed:
            print(f"    red: {test}")
        if failed:
            print("    first lines of the diff the harness prints:")
            for line in diff[:12]:
                print("      " + line[:150])


if __name__ == "__main__":
    main()

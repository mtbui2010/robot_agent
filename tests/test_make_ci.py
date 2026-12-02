"""`make ci` is the one command before a commit: lint-core, then test (checked with make -n, nothing runs)."""
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _dry_run(target):
    # make -n prints the recipe lines without running them
    out = subprocess.run(["make", "-n", "-C", str(ROOT), target], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_ci_runs_lint_core_then_test():
    ci = _dry_run("ci")
    lint_at = ci.find("lint_arch.py")      # a command that only lint-core runs
    test_at = ci.find("-m pytest")         # the command that only test runs
    assert lint_at != -1, "ci does not run the lint-core commands"
    assert test_at != -1, "ci does not run the test commands"
    assert lint_at < test_at, "lint-core must run before test"


def test_ci_runs_each_step_once():
    ci = _dry_run("ci")
    assert ci.count("lint_arch.py") == 1
    assert ci.count("-m pytest") == 1


def test_ci_is_phony_and_in_help():
    # a file called ci must not turn the target into "up to date"
    assert "ci" in subprocess.run(["make", "-pn", "-C", str(ROOT)], capture_output=True, text=True).stdout.split(".PHONY:")[1].split("\n")[0].split()
    assert "make ci" in subprocess.run(["make", "-C", str(ROOT), "help"], capture_output=True, text=True).stdout

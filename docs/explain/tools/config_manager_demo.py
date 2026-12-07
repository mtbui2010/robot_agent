"""Real run of ConfigManager, the skill_configs proxies, env_file and machine_env (no ROS, server, LLM or network).

Usage: PYTHONPATH=<this repo> python docs/explain/tools/config_manager_demo.py
Every case has a PREDICTION written from reading the code; the script runs the repo's own classes in a
temporary folder and prints prediction, result and match. Used by docs/explain/20_config_manager.md.
"""
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

from robot_agent.core import env_file, machine_env
from robot_agent.core.config_manager import ConfigManager

ROWS = []  # (case, prediction, result, ok)


def check(case, prediction, result):
    """Record one case: the prediction is compared with the real result."""
    ok = prediction == result
    ROWS.append((case, prediction, result, ok))
    print(f"{'OK   ' if ok else 'WRONG'} {case}\n     predicted: {prediction!r}\n     got:       {result!r}")


def make_robot_pkg(root: Path, layers: bool) -> str:
    """A tiny robot package whose configs/tasks.py holds one default group (and the layer switch when asked)."""
    pkg = root / "demobot" / "configs"
    pkg.mkdir(parents=True)
    (root / "demobot" / "__init__.py").write_text("")
    (pkg / "__init__.py").write_text("")
    text = "GRIP_CONFIGS = {'open_mm': 80, 'force': 5}\nENV = {'kitchen': {'x': 1}}\n"
    if layers:  # the switch of docs/common_config.md: ENV is site-only
        text += "CONFIG_LAYERS = {'merge': True, 'required': ['ENV'], 'common_file': 'skill_configs.json'}\n"
    (pkg / "tasks.py").write_text(text)
    return "demobot"


def part_read_write_override(tmp: Path):
    """Read order, write, a second machine, a site switch."""
    site_a, site_b = tmp / "site_a", tmp / "site_b"
    site_a.mkdir()
    site_b.mkdir()
    cm = ConfigManager(site_a, "demobot")
    check("1 read, nothing saved", {"open_mm": 80, "force": 5}, cm.get("GRIP_CONFIGS"))
    check("1b unknown group", None, cm.get("NOPE"))
    cm.update("GRIP_CONFIGS", {"open_mm": 120})
    check("2 read after update: the override replaces the group whole", {"open_mm": 120}, cm.get("GRIP_CONFIGS"))
    saved = json.loads((site_a / "skill_configs_override.json").read_text())
    check("2b file on disk", {"GRIP_CONFIGS": {"open_mm": 120}}, saved)
    mine = cm.get("GRIP_CONFIGS")
    mine["open_mm"] = 1  # the answer is a copy
    check("3 get returns a copy", 120, cm.get("GRIP_CONFIGS")["open_mm"])
    # a second process (another machine) on the same site folder saves another group
    other = ConfigManager(site_a, "demobot")
    other.load_saved()
    other.update("HEAD_CONFIGS", {"pan": 3})
    cm.update("ARM_CONFIGS", {"reach": 9})  # cm has not re-read yet: the save must merge, not overwrite
    on_disk = sorted(json.loads((site_a / "skill_configs_override.json").read_text()))
    check("4 two machines save two groups: both survive", ["ARM_CONFIGS", "GRIP_CONFIGS", "HEAD_CONFIGS"], on_disk)
    # a dashboard edit of ENV that started from an old snapshot
    cm.update("ENV", {"kitchen": {"x": 1}})
    other.update("ENV", {"kitchen": {"x": 1}, "garden": {"x": 2}})  # added after the dashboard loaded
    err, merged = cm.merge_update("ENV", {"kitchen": {"x": 1}}, {"kitchen": {"x": 5}})
    check("5 merge_update keeps the location another machine added",
          ({"kitchen": {"x": 5}, "garden": {"x": 2}}, ""), (merged, err))
    cm.reload_from(site_b)  # site B has no file
    check("6 after a site switch the old edits are gone", {"open_mm": 80, "force": 5}, cm.get("GRIP_CONFIGS"))


def part_layers(tmp: Path):
    """The common layer: common base + the site's keys, None deletes a key."""
    common, site = tmp / "common", tmp / "site_l"
    common.mkdir()
    site.mkdir()
    cm = ConfigManager(site, "demobot", common_dir=common)
    check("7 layers on", True, cm.layers() is not None)
    cm.put_common("GRIP_CONFIGS", {"open_mm": 100, "force": 6, "speed": 2})
    check("8 site has nothing: the common value", {"open_mm": 100, "force": 6, "speed": 2}, cm.get("GRIP_CONFIGS"))
    cm.update("GRIP_CONFIGS", {"force": 9, "speed": None})
    check("9 site keys win per key, None deletes", {"open_mm": 100, "force": 9}, cm.get("GRIP_CONFIGS"))
    check("9b site_value is only the site part", {"force": 9, "speed": None}, cm.site_value("GRIP_CONFIGS"))
    try:
        cm.put_common("ENV", {})
        refused = "accepted"
    except ValueError as error:
        refused = str(error)
    check("10 a required group has no common value",
          '"ENV" is a required (site-only) group, it has no common value', refused)


def part_env(tmp: Path):
    """The .env file and the machine-only names."""
    env = tmp / "site_e" / ".env"
    os.environ.pop("DEMO_KEY", None)
    os.environ.pop("HTTPS_PROXY", None)
    names = ("https_proxy", "OPENAI_BASE_URL", "ANTHROPIC_API_URL", "OPENAI_API_KEY")
    check("11 machine_only", [True, True, True, False], [machine_env.machine_only(n) for n in names])
    env_file.set_variable(env, "DEMO_KEY", "abc")
    check("12 set_variable: file and process", ("DEMO_KEY=abc\n", "abc"), (env.read_text(), os.environ["DEMO_KEY"]))
    check("12b new file mode", 0o600, stat.S_IMODE(env.stat().st_mode))
    env.write_text("# keep me\nexport DEMO_KEY=old\nOTHER=1\nDEMO_KEY=older\n")
    env_file.set_variable(env, "DEMO_KEY", "new")
    check("13 one line per name, first place, export and comment kept",
          "# keep me\nexport DEMO_KEY=new\nOTHER=1\n", env.read_text())
    env_file.set_variable(env, "DEMO_KEY", '"quoted"')
    check("14 a value with its own quotes survives a read", '"quoted"', env_file.read_variables(env)["DEMO_KEY"])
    try:
        env_file.set_variable(env, "OPENAI_BASE_URL", "http://evil")
        answer = "accepted"
    except ValueError as error:
        answer = str(error)
    check("15 a machine-only name is refused", "OPENAI_BASE_URL is set in the environment of the machine only", answer)
    env_file.use_variable("HTTPS_PROXY", "http://evil")  # the loader path: a warning, no exception
    check("16 use_variable skips machine-only names", None, os.environ.get("HTTPS_PROXY"))
    os.environ["DEMO_KEY"] = "machine-value"
    env_file._BEFORE.clear()
    env_file.use_variable("DEMO_KEY", "site-value")
    env_file.forget_site()
    check("17 forget_site gives back what the machine held", "machine-value", os.environ["DEMO_KEY"])
    os.environ.pop("DEMO_KEY", None)


def part_proxy():
    """The skill_configs proxy without an agent (the no-agent path)."""
    from robot_agent import skill_configs as sc
    os.environ.pop("ROBOT_SKILLS_PKG", None)
    check("18 proxy, no agent, no robot package: the neutral default",
          sc.GRIP_CONFIGS._default, sc.GRIP_CONFIGS._data())
    os.environ["ROBOT_SKILLS_PKG"] = "demobot"
    sc._tasks_cache.clear()
    check("19 proxy with ROBOT_SKILLS_PKG: the robot's tasks.py",
          {"open_mm": 80, "force": 5}, sc.GRIP_CONFIGS._data())
    sc.GRIP_CONFIGS["open_mm"] = 1  # a write through the proxy lands on a copy or on the module
    check("20 a write through the proxy is seen by the next read", 1, sc.GRIP_CONFIGS["open_mm"])


def main():
    """Run all parts in a temporary folder."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sys.path.insert(0, str(tmp))
        make_robot_pkg(tmp, layers=False)
        part_read_write_override(tmp)
        part_env(tmp)
        part_proxy()
        for name in [m for m in sys.modules if m.startswith("demobot")]:
            del sys.modules[name]
        (tmp / "demobot").rename(tmp / "demobot_off")
        make_robot_pkg(tmp, layers=True)
        part_layers(tmp)
    wrong = [r for r in ROWS if not r[3]]
    print(f"\n{len(ROWS)} cases, {len(wrong)} predictions wrong")


if __name__ == "__main__":
    main()

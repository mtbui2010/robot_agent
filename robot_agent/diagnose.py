"""Pre-flight diagnostic for robot_agent.

Run before starting a robot agent server:

    python -m robot_agent.diagnose <robot_pkg> [<data_dir>]

Example:
    python -m robot_agent.diagnose kcare_robot \
        ../robot_skills_and_configs/kcare_robot/kcare_robot/data

Checks performed:
    1. Python version >= 3.10
    2. rclpy importable (ROS2 sourced)
    2b. std_msgs / sensor_msgs / cv_bridge / rosinterfaces importable
    3. robot_agent.connect importable (+ optional extras as warnings)
    4. <robot_pkg>.configs.skills_config imports + has SKILL_CONFIGS
    5. Each entry in SKILL_CONFIGS can be imported
    6. <data_dir>/connections.json parses (if present)

Exit code 0 if all checks pass, 1 otherwise.
"""

import argparse
import importlib
import json
import os
import sys
from pathlib import Path

_OK   = '[OK]   '
_FAIL = '[FAIL] '
_WARN = '[WARN] '
_INFO = '[INFO] '

_failures = 0


def _ok(msg):    print(_OK + msg)
def _info(msg):  print(_INFO + msg)
def _warn(msg):  print(_WARN + msg)
def _fail(msg):
    global _failures
    _failures += 1
    print(_FAIL + msg)


def main() -> int:
    parser = argparse.ArgumentParser(prog='python -m robot_agent.diagnose')
    parser.add_argument('robot_pkg', help='importable robot package, e.g. kcare_robot')
    parser.add_argument('data_dir', nargs='?', default=None,
                        help='data dir (defaults to <robot_pkg>/data inside the package)')
    parser.add_argument('-v', '--verbose', action='store_true')
    args = parser.parse_args()

    # Skill modules that read a config at import time resolve through
    # _ConfigProxy, which has no AgentState here — tell it which package's
    # configs/tasks.py to fall back to. Must happen before any skill import.
    os.environ.setdefault('ROBOT_SKILLS_PKG', args.robot_pkg)

    print('=' * 64)
    print(f' robot_agent diagnostics ({args.robot_pkg})')
    print('=' * 64)

    # ── 1. Python ──────────────────────────────────────────────────────
    ver = '.'.join(map(str, sys.version_info[:3]))
    if sys.version_info >= (3, 10):
        _ok(f'Python {ver}')
    else:
        _fail(f'Python {ver}  (need >= 3.10)')

    # ── 2. rclpy ───────────────────────────────────────────────────────
    from robot_agent.connect.ros.doctor import rclpy_status
    importable, what = rclpy_status()
    if importable:
        _ok(f'rclpy importable  (ROS_DISTRO={what})')
    else:
        _fail(f'rclpy NOT importable: {what}')
        _info('  Hint: source /opt/ros/<distro>/setup.bash (humble, jazzy, ...)')

    # ── 2b. ROS message packages ───────────────────────────────────────
    for mod, hint in (
        ('std_msgs.msg', 'part of the ROS desktop install'),
        ('sensor_msgs.msg', 'part of the ROS desktop install'),
        ('cv_bridge', 'apt install ros-$ROS_DISTRO-cv-bridge'),
    ):
        try:
            importlib.import_module(mod)
            _ok(f'{mod} importable')
        except Exception as e:
            _fail(f'{mod} NOT importable: {type(e).__name__}: {e}')
            _info(f'  Hint: {hint}')

    # Optional: only service/action connections without their own
    # data_interface (dict-as-string RPC) need it.
    try:
        importlib.import_module('rosinterfaces.srv')
        _ok('rosinterfaces.srv importable')
    except Exception as e:
        _warn(f'rosinterfaces NOT importable ({type(e).__name__}) — only connections '
              f'without a data_interface need it')
        _info('  Hint: colcon build --packages-select rosinterfaces, '
              'then source <ws>/install/setup.bash')

    # ── 3. connect layer ───────────────────────────────────────────────
    try:
        import robot_agent.connect  # noqa: F401
        _ok('robot_agent.connect importable')
    except Exception as e:
        _fail(f'robot_agent.connect NOT importable: {type(e).__name__}: {e}')
        _info('  Hint: pip install -e <path-to-robot_agent>')

    # ── 3b. optional third-party extras ────────────────────────────────
    # Missing ones degrade a feature rather than break the agent, so they are
    # warnings: no TTS, no ZMQ transport, no OpenAI backend, …
    for mod, feature in (
        ('numpy', 'core'),
        ('cv2', 'image decoding / vision skills'),
        ('visionserve', 'detection / grasp skills (find, pick, place)'),
        ('msgpack', 'fast wire serialisation (falls back to pickle)'),
        ('zmq', 'zmq transport'),
        ('websockets', 'websocket transport'),
        ('aiortc', 'webrtc camera transport'),
        ('gtts', 'text-to-speech'),
        ('sounddevice', 'text-to-speech playback'),
    ):
        try:
            importlib.import_module(mod)
        except ImportError:
            _warn(f'{mod} not installed -- {feature} unavailable')
        except Exception as e:
            # Installed but unusable, e.g. sounddevice without libportaudio.
            _warn(f'{mod} installed but not usable ({type(e).__name__}: {e}) '
                  f'-- {feature} unavailable')

    # ── 4. SKILL_CONFIGS module ────────────────────────────────────────
    mod_name = f'{args.robot_pkg}.configs.skills_config'
    skill_configs = {}
    try:
        skills_mod = importlib.import_module(mod_name)
        skill_configs = getattr(skills_mod, 'SKILL_CONFIGS', None)
        if skill_configs is None:
            _fail(f'{mod_name} has no SKILL_CONFIGS attribute')
            skill_configs = {}
        else:
            _ok(f'{mod_name}  -- {len(skill_configs)} entries')
    except Exception as e:
        _fail(f'Cannot import {mod_name}: {type(e).__name__}: {e}')
        _info(f'  Hint: pip install -e <path-to-{args.robot_pkg}>')

    # ── 5. Each skill module ───────────────────────────────────────────
    if skill_configs:
        ok_count = fail_count = 0
        for name, entry in skill_configs.items():
            if isinstance(entry, tuple):
                mp, fn = entry
            else:
                mp, fn = entry, name
            try:
                mod = importlib.import_module(mp)
                if hasattr(mod, fn):
                    ok_count += 1
                    if args.verbose:
                        _ok(f'  {name:24s}  <-  {mp}:{fn}')
                else:
                    fail_count += 1
                    _fail(f'  {name:24s}  <-  {mp}:{fn}  (no such function)')
            except Exception as e:
                fail_count += 1
                _fail(f'  {name:24s}  <-  {mp}:{fn}  ({type(e).__name__}: {e})')
        if fail_count == 0:
            _ok(f'All {ok_count} skill module(s) importable')
        else:
            _info(f'{ok_count} ok, {fail_count} failed')

    # ── 6. connections.json ─────────────────────────────────────────────
    # Split layout: configs/locations/<active|default>/connections.json.
    # Legacy layout: <pkg>/data/connections.json. Explicit --data_dir wins.
    connections_file = None
    if args.data_dir:
        connections_file = Path(args.data_dir).resolve() / 'connections.json'
    else:
        try:
            pkg_mod = importlib.import_module(args.robot_pkg)
            pkg_dir = Path(pkg_mod.__file__).parent
            locations = pkg_dir / 'configs' / 'locations'
            if locations.is_dir():
                # The same choice as the backend on this machine (per-host marker).
                from .state import read_active_location
                active = read_active_location(pkg_dir / 'configs' / 'common', locations) or 'default'
                connections_file = locations / active / 'connections.json'
            else:
                connections_file = pkg_dir / 'data' / 'connections.json'
        except Exception:
            connections_file = None

    if connections_file is not None:
        if connections_file.exists():
            try:
                connections = json.loads(connections_file.read_text())
                _ok(f'connections.json parses  -- {len(connections)} entries')
                for d in connections:
                    print(f'         - {d.get("name","?"):20s}  ({d.get("type","?")})')
            except Exception as e:
                _fail(f'connections.json invalid: {type(e).__name__}: {e}')
                _info(f'  Path: {connections_file}')
        else:
            _info(f'connections.json not present at {connections_file}')

    # ── summary ────────────────────────────────────────────────────────
    print('=' * 64)
    if _failures == 0:
        _ok('All checks passed.')
        return 0
    _fail(f'{_failures} check(s) failed.')
    return 1


if __name__ == '__main__':
    sys.exit(main())

"""Headless bootstrap for robot_agent.

Both `create_app()` (FastAPI/UI mode) and `cli.main()` (CLI mode) call
`bootstrap()` to do the heavy init: rclpy, AgentState, skills, configs,
devices. The same singleton state is reused — calling `bootstrap()` twice
is a no-op after the first time.

Python-API users do not call `bootstrap()` directly. The `@skill_entry`
decorator (in `robot_agent.skills`) triggers it lazily on first skill call.

Env vars honored:
    ROBOT_AGENT_LOG_LEVEL      INFO | DEBUG | ...
    ROBOT_AGENT_DEBUG_RESPONSE 1 to include tracebacks in skill error returns
"""

from __future__ import annotations

import importlib
import os
import sys
import threading
import traceback
from pathlib import Path
from typing import Optional

_BOOTED = False
_LOCK = threading.Lock()
_BOOT_ROBOT_PKG: Optional[str] = None


def _default_data_dir(robot_pkg: str) -> Path:
    mod = importlib.import_module(robot_pkg)
    return Path(mod.__file__).parent / 'data'


def _resolve_layout(robot_pkg: str,
                    data_dir: Optional[Path],
                    config_dir: Optional[Path],
                    location: Optional[str],
                    log_dir: Optional[Path]) -> tuple[Path, Path, str, Path]:
    """Resolve the on-disk config layout to (common_dir, locations_dir,
    location, log_dir).

    Two layouts are supported:

    * **New (split)** — pass ``config_dir`` (the ``configs/`` root). Shared
      state lives in ``configs/common`` and per-site state in
      ``configs/locations/<location>``. The active site, when ``location`` is
      not forced, comes from ``configs/common/active_location`` (falling back
      to ``default``).
    * **Legacy (single dir)** — pass ``data_dir``. Everything lives in that one
      folder; ``common_dir == locations_dir`` and ``location == ''``.

    When neither is given, auto-detect: use ``<pkg>/configs`` if it already has
    a ``locations``/``common`` subdir, otherwise the legacy ``<pkg>/data``.
    """
    from .state import DEFAULT_LOCATION, host_id

    if config_dir is None and data_dir is None:
        pkg_dir = Path(importlib.import_module(robot_pkg).__file__).parent
        cand = pkg_dir / 'configs'
        if (cand / 'locations').is_dir() or (cand / 'common').is_dir():
            config_dir = cand
        else:
            data_dir = pkg_dir / 'data'

    if config_dir is not None:
        config_dir = Path(config_dir).resolve()
        common_dir = config_dir / 'common'
        locations_dir = config_dir / 'locations'
        # Logs per machine (data/logs/<host>/): the data folder is shared too, and
        # two robots appending to one kcare_robot.log / ros session dir mixed them.
        resolved_log = Path(log_dir).resolve() if log_dir else config_dir.parent / 'data' / 'logs' / host_id()
        if location is None:
            # Per machine: $ROBOT_LOCATION, active_location.<host>, then the
            # shared active_location (see state.read_active_location).
            from .state import read_active_location
            location = read_active_location(common_dir, locations_dir) or DEFAULT_LOCATION
        return common_dir, locations_dir, location, resolved_log

    # Legacy single-dir layout.
    data_dir = Path(data_dir).resolve()
    resolved_log = Path(log_dir).resolve() if log_dir else data_dir / 'logs' / host_id()
    return data_dir, data_dir, '', resolved_log


def bootstrap(robot_pkg: str,
              data_dir: Optional[Path] = None,
              config_dir: Optional[Path] = None,
              location: Optional[str] = None,
              log_dir: Optional[Path] = None,
              load_devices: bool = True,
              node_name: Optional[str] = None,
              verbose: bool = True):
    """Init ROS + AgentState + skills/configs/devices. Idempotent.

    Args:
        robot_pkg: importable package name that exposes
            ``<robot_pkg>.configs.skills_config.SKILL_CONFIGS``.
        data_dir: legacy single-folder layout — skills.json, connections.json,
            etc. all in this one dir. Mutually exclusive with ``config_dir``.
        config_dir: new split layout — the ``configs/`` root containing
            ``common/`` (skills.json, buttons.json) and ``locations/<site>/``
            (connections.json, skill_configs_override.json, .env). Defaults are
            auto-detected from the package when neither is given.
        location: active site under ``locations/``. Defaults to the persisted
            ``active_location`` (else ``default``). Ignored in legacy layout.
        log_dir: where rotating logs are written. Defaults to ``<data>/logs/<host>``
            (legacy) or ``configs/../data/logs/<host>`` (split) — per machine.
        load_devices: if True, blocks until all devices in connections.json
            have been (re)connected. CLI and Python-API normally want this;
            the FastAPI app loads devices in a background thread for snappy
            startup and passes False.
        node_name: ROS2 node name. Defaults to ``robot_pkg``. CLI sets
            ``<robot_pkg>_cli_<pid>`` to avoid clashing with a running UI.
        verbose: print boot errors to stderr (useful in CLI/Python mode where
            there is no /diagnostics endpoint).

    Returns:
        The active ``AgentState``.
    """
    global _BOOTED, _BOOT_ROBOT_PKG
    with _LOCK:
        if _BOOTED:
            from .state import current
            if _BOOT_ROBOT_PKG != robot_pkg:
                raise RuntimeError(
                    f'bootstrap already ran for {_BOOT_ROBOT_PKG!r}; '
                    f'cannot re-bootstrap for {robot_pkg!r} in the same process'
                )
            return current()

        # Skill modules imported before/around the AgentState exists resolve
        # configs through _ConfigProxy; this tells it whose configs/tasks.py to
        # read when no agent is live yet (see robot_agent.skill_configs).
        os.environ.setdefault('ROBOT_SKILLS_PKG', robot_pkg)

        common_dir, locations_dir, location, log_dir = _resolve_layout(
            robot_pkg, data_dir, config_dir, location, log_dir)

        # ROBOT_AGENT_ROS=off: a simulated robot package needs no ROS 2 (no rclpy import, no node).
        # Default stays on, so real robots behave as before.
        if os.environ.get('ROBOT_AGENT_ROS', 'on').strip().lower() not in ('0', 'off', 'false', 'no'):
            try:
                from .connect.ros.lifecycle import init_ros
                init_ros()
            except ImportError:
                print('ERROR: ROS2 not found. Source /opt/ros/*/setup.bash before running '
                      '(or set ROBOT_AGENT_ROS=off for a simulated robot).', file=sys.stderr)
                raise

        from .logging_config import setup_logging
        setup_logging(log_dir=log_dir, log_name=robot_pkg)

        from .state import AgentState, set_current
        state = AgentState(
            robot_pkg=robot_pkg,
            common_dir=common_dir,
            locations_dir=locations_dir,
            location=location,
            log_dir=log_dir,
            node_name=node_name or robot_pkg,
        )
        set_current(state)

        _load_skills(state, robot_pkg)
        _load_configs(state)
        _load_buttons(state)
        if load_devices:
            _load_devices_sync(state)
        else:
            _load_devices_async(state)

        if verbose and state.boot_errors:
            for err in state.boot_errors:
                print(f"[bootstrap WARN {err['phase']}] {err['msg']}",
                      file=sys.stderr)

        _BOOTED = True
        _BOOT_ROBOT_PKG = robot_pkg
        return state


def _record(state, phase: str, exc: Exception):
    import time
    state.boot_errors.append({
        'phase': phase,
        'msg': str(exc),
        'traceback': traceback.format_exc(),
        'timestamp': time.time(),
    })


def _load_skills(state, robot_pkg: str):
    sr = state.sr
    saved = sr.load_saved()
    robot_skills = None                       # the robot's SKILL_CONFIGS; None: could not be read
    try:
        robot_skills = importlib.import_module(f'{robot_pkg}.configs.skills_config').SKILL_CONFIGS
        if not saved:
            sr.load_from_skill_configs(robot_skills)
    except Exception as e:
        if not saved:                         # with a skills.json the robot's skills are already there
            _record(state, 'skills_load', e)
            robot_skills = None
    try:
        changed = sr.add_core_skills(robot_skills or {})
        # no skills.json and no SKILL_CONFIGS: do not save, or the next start never reads the robot's skills
        if (saved and changed) or (not saved and robot_skills is not None):
            sr._save()
    except Exception as e:
        _record(state, 'skills_load', e)


def _load_configs(state):
    try:
        state.cm.load_saved()
    except Exception as e:
        _record(state, 'configs_load', e)


def _load_buttons(state):
    try:
        state.bm.load_saved()
    except Exception as e:
        _record(state, 'buttons_load', e)


def _load_devices_sync(state):
    try:
        state.dm.load_saved()
    except Exception as e:
        _record(state, 'devices_load', e)


def _load_devices_async(state):
    def _run():
        try:
            state.dm.load_saved()
        except Exception as e:
            _record(state, 'devices_load', e)
    threading.Thread(target=_run, daemon=True).start()


def shutdown():
    """Best-effort teardown for CLI/script use. UI mode uses FastAPI lifespan."""
    global _BOOTED, _BOOT_ROBOT_PKG
    try:
        from .state import current
        state = current()
        if state.dm._ros_node is not None:
            try:
                state.dm._ros_node.stop()
            except Exception:
                pass
    except Exception:
        pass
    try:
        from .connect.ros.lifecycle import shutdown_ros
        shutdown_ros()
    except Exception:
        pass
    _BOOTED = False
    _BOOT_ROBOT_PKG = None

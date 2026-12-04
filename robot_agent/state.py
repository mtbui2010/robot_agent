"""Per-app state container.

`AgentState` bundles the four singletons that used to live as module-level
globals (dm / sr / cm / ua) so that each FastAPI app instance owns its own.

`create_app()` builds one `AgentState` per app and:
  - attaches it to `app.state.agent_state` (the FastAPI-idiomatic way; API
    routers read it via `request.app.state.agent_state`),
  - and stores it in `_CURRENT` as a per-process reference for code that runs
    outside the request scope (e.g. skill functions calling `utils.voice2text`,
    `skill_configs` proxies).

E1 = one robot per Python process, so a single process-global is sufficient.
Running multiple robots in parallel means multiple processes (different ports),
each with its own `_CURRENT`.

Config layout (see runtime._resolve_layout)
-------------------------------------------
A robot's configs are split into:

  * ``common_dir``   — shared across all deployment sites AND all machines
    using this configs folder: skills.json, buttons.json (saved
    as merges, see core/shared_json.py), plus per-machine files named after
    :func:`host_id`: ``active_location.<host>``, ``world_state.<host>.json``,
    ``task_runs/<host>/``, ``hosts/<host>.json`` (presence.py). Owned by
    SkillRegistry + ButtonManager. (An old ``guides.json`` there is
    never read: the direct planner's prompt is built from the robot, docs/direct_prompt.md.)
  * ``locations_dir/<location>`` — per-site config: connections.json (device
    endpoints), skill_configs_override.json (global config), .env (API keys).
    Owned by DeviceManager + ConfigManager. The active site can be switched at
    runtime via :meth:`AgentState.switch_location`.

The legacy single-``data_dir`` layout (everything in one folder) still works:
runtime passes ``common_dir == locations_dir`` and ``location == ''`` so every
manager reads the same folder, exactly as before.
"""

import os
import re
import shutil
from pathlib import Path

from .core import env_file as site_env
from .core.device_manager import DeviceManager
from .core.skill_registry import SkillRegistry
from .core.unified_agent import UnifiedAgent
from .core.config_manager import ConfigManager
from .core.button_manager import ButtonManager
from .core.poses import PoseManager
from .core.planning.base import WorldState

DEFAULT_LOCATION = 'default'

# .env keys we mirror into os.environ when a location is (re)loaded.
_ENV_INLINE_RE = re.compile(r'^\s*([^#=\s][^=]*)=(.*)$')


def _safe_location_name(name: str) -> str:
    """Validate a location name so it can only ever be a single path segment.

    Rejects empty names, path separators, '.'/'..', and leading dots so a
    request can never escape ``locations_dir`` or shadow ``.env``-style files.
    """
    name = (name or '').strip()
    if not name or name in ('.', '..') or name.startswith('.'):
        raise ValueError(f'invalid location name: {name!r}')
    if '/' in name or '\\' in name or os.sep in name:
        raise ValueError(f'location name may not contain path separators: {name!r}')
    if not re.fullmatch(r'[A-Za-z0-9._\- ]+', name):
        raise ValueError(f'location name has illegal characters: {name!r}')
    return name



# ── Active location, per machine ─────────────────────────────────────────────
# The configs folder is often shared (the same /remote_dir on several robots /
# PCs). One `common/active_location` file made them fight: switching site on one
# machine rewrote it, and the other — running uvicorn --reload over the same
# tree — restarted into that site. Each machine now keeps its own marker,
# `active_location.<host>`; the shared file is only a fallback for a machine
# that never switched. ROBOT_LOCATION in the environment overrides both.

def host_id() -> str:
    """This machine's name in per-machine file names: $ROBOT_AGENT_HOST, else
    the hostname. Two machines with the same hostname (cloned Jetson images)
    must set ROBOT_AGENT_HOST — the presence check below warns when they don't."""
    import socket
    host = os.environ.get('ROBOT_AGENT_HOST') or socket.gethostname() or 'host'
    return re.sub(r'[^A-Za-z0-9_.-]', '_', host)


_host_id = host_id


def active_location_file(common_dir: Path) -> Path:
    """Where this machine records its active location."""
    return Path(common_dir) / f'active_location.{host_id()}'


def read_active_location(common_dir: Path, locations_dir: Path) -> str | None:
    """This machine's active location: $ROBOT_LOCATION, else its own marker,
    else the shared `active_location` — the first naming an existing site."""
    cands = [os.environ.get('ROBOT_LOCATION', '')]
    for f in (active_location_file(common_dir), Path(common_dir) / 'active_location'):
        try:
            if f.exists():
                cands.append(f.read_text().strip())
        except Exception:
            pass
    for name in cands:
        if name and (Path(locations_dir) / name).is_dir():
            return name
    return None


class AgentState:
    def __init__(self, robot_pkg: str, common_dir: Path, locations_dir: Path,
                 location: str = DEFAULT_LOCATION, log_dir: Path | None = None,
                 node_name: str = 'robot_agent'):
        self.robot_pkg = robot_pkg
        self.common_dir = Path(common_dir)
        self.locations_dir = Path(locations_dir)
        self.location = location
        self.log_dir = Path(log_dir) if log_dir is not None else self.common_dir / 'logs' / host_id()
        self.node_name = node_name

        self.common_dir.mkdir(parents=True, exist_ok=True)
        self.location_dir.mkdir(parents=True, exist_ok=True)

        self.dm = DeviceManager(data_dir=self.location_dir, node_name=node_name, robot_pkg=robot_pkg)
        self.sr = SkillRegistry(data_dir=self.common_dir)
        self.cm = ConfigManager(data_dir=self.location_dir, robot_pkg=robot_pkg)
        self.bm = ButtonManager(data_dir=self.common_dir)
        self.pm = PoseManager(data_dir=self.common_dir, get_cfg=lambda: self.cm.get('POSES'), get_group=lambda n: self.cm.get(n) if n else None)
        self.ua = UnifiedAgent(skill_registry=self.sr, device_manager=self.dm)
        # Symbolic world state that PERSISTS across plan runs (holding / arrived /
        # opened / on). The closed-loop driver reads & mutates this same object,
        # so a plan sees what the previous one left behind, and an operator can
        # edit it live via PUT /agent/world. E1 = one robot per process, so a
        # single instance here is sufficient.
        self.world = WorldState()
        self.load_world()   # restore persisted belief (arrived re-reconciled later)
        # Heartbeat record of this machine (common/hosts/<host>.json), started
        # by the server's lifespan — see presence.py.
        self.presence = None
        # Populated during create_app lifespan. Each item:
        #   {'phase': str, 'msg': str, 'traceback': str, 'timestamp': float}
        # Exposed via GET /diagnostics/boot.
        self.boot_errors: list[dict] = []

    # ------------------------------------------------------------------
    # World-state persistence (survives a process restart)
    # ------------------------------------------------------------------
    @property
    def _world_file(self) -> Path:
        # Per machine: the belief is about THIS robot (what it holds, where it
        # is). One shared world_state.json let a second robot inherit it.
        # common_dir/world_state.<host>.json unless ROBOT_AGENT_DATA_DIR is set
        # (robot_agent.observe.paths; the old file is read when the new one is missing).
        from .observe.paths import data_dir
        return data_dir('world_state', self.common_dir, host_id())

    def save_world(self) -> None:
        """Persist the symbolic world belief (best-effort). ``arrived`` is saved
        but NOT trusted on reload — it is re-reconciled from the localizer at the
        next plan. ``found_pose`` is kept for display but flagged stale once the
        base has moved (see :meth:`WorldState.found_pose_is_stale`)."""
        import json
        try:
            f = self._world_file
            tmp = f.with_name(f'.{f.name}.tmp.{os.getpid()}')
            tmp.write_text(json.dumps(self.world.to_dict()))
            os.replace(tmp, f)
        except Exception as e:
            print(f'[AgentState] could not persist world state: {e}')

    def load_world(self) -> None:
        """Reload the persisted belief into ``self.world`` (best-effort)."""
        import json
        try:
            if self._world_file.exists():
                d = json.loads(self._world_file.read_text())
                if isinstance(d, dict):
                    d.pop('arrived', None)           # re-reconciled from sensors
                    d.pop('found_pose_stale', None)  # transient display flag
                    self.world.update_from_dict(d)
        except Exception as e:
            print(f'[AgentState] could not load world state: {e}')

    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------
    @property
    def location_dir(self) -> Path:
        # location == '' is the legacy single-dir mode → locations_dir itself.
        return self.locations_dir / self.location if self.location else self.locations_dir

    @property
    def data_dir(self) -> Path:
        """Backwards-compatible alias. Points at the active location dir, where
        connections.json / skill_configs_override.json / .env live."""
        return self.location_dir

    @property
    def _active_file(self) -> Path:
        """This machine's active-location marker (see active_location_file)."""
        return active_location_file(self.common_dir)

    # ------------------------------------------------------------------
    # Location discovery / persistence
    # ------------------------------------------------------------------
    def list_locations(self) -> list[str]:
        try:
            return sorted(p.name for p in self.locations_dir.iterdir() if p.is_dir())
        except FileNotFoundError:
            return []

    def read_active_location(self) -> str | None:
        """The persisted active location of this machine, if it still exists."""
        return read_active_location(self.common_dir, self.locations_dir)

    def _write_active_location(self, name: str) -> None:
        try:
            self.common_dir.mkdir(parents=True, exist_ok=True)
            self._active_file.write_text(name + '\n')
        except Exception as e:
            print(f'[AgentState] could not persist active location: {e}')

    # ------------------------------------------------------------------
    # Location CRUD (used by api/locations.py)
    # ------------------------------------------------------------------
    def create_location(self, name: str, copy_from: str | None = None) -> str:
        name = _safe_location_name(name)
        target = self.locations_dir / name
        if target.exists():
            raise ValueError(f'location {name!r} already exists')
        target.mkdir(parents=True)
        if copy_from:
            src = self.locations_dir / _safe_location_name(copy_from)
            if not src.is_dir():
                raise ValueError(f'source location {copy_from!r} does not exist')
            for fn in ('connections.json', 'skill_configs_override.json', '.env', 'ai_cards.json'):
                s = src / fn
                if s.exists():
                    shutil.copy2(s, target / fn)
        return name

    def _guard_in_use(self, name: str, what: str) -> None:
        """Refuse to rename / delete a site another live machine is on."""
        users = self.presence.users_of(name) if self.presence is not None else []
        if users:
            raise ValueError(f'cannot {what} location {name!r}: in use on {", ".join(users)}')

    def rename_location(self, old: str, new: str) -> str:
        new = _safe_location_name(new)
        self._guard_in_use(old, 'rename')
        src = self.locations_dir / old
        dst = self.locations_dir / new
        if not src.is_dir():
            raise ValueError(f'location {old!r} does not exist')
        if dst.exists():
            raise ValueError(f'location {new!r} already exists')
        src.rename(dst)
        # If we renamed the active location, repoint the managers in place —
        # the files are identical, so no teardown/reconnect is needed.
        if self.location == old:
            self.location = new
            self.dm.set_data_dir(dst)
            self.cm.set_data_dir(dst)
            self._write_active_location(new)
            if self.presence is not None:
                self.presence.beat()
        return new

    def delete_location(self, name: str) -> None:
        if name == self.location:
            raise ValueError('cannot delete the active location; switch first')
        if name == DEFAULT_LOCATION:
            raise ValueError('cannot delete the default location')
        self._guard_in_use(name, 'delete')
        target = self.locations_dir / name
        if not target.is_dir():
            raise ValueError(f'location {name!r} does not exist')
        shutil.rmtree(target)

    def switch_location(self, name: str) -> str:
        """Hot-switch to a different location: tear down current device
        connections (keeping the shared ROS node alive), then reload
        connections / global configs / .env from the new site and reconnect."""
        target = self.locations_dir / name
        if not target.is_dir():
            raise ValueError(f'location {name!r} does not exist')
        if name == self.location:
            return self.location
        self.location = name
        if self.dm.cards_on:
            site_env.forget_site()          # a card must not send the key of the site just left
        self.dm.reload_from(target)
        self.cm.reload_from(target)
        self._reload_env(target)
        self._write_active_location(name)
        if self.presence is not None:
            self.presence.beat()            # the others see the new site at once
        return name

    def _reload_env(self, location_dir: Path) -> None:
        """Mirror the location's .env into os.environ (API keys etc.)."""
        env_file = location_dir / '.env'
        if not env_file.exists():
            return
        try:
            for line in env_file.read_text().splitlines():
                m = _ENV_INLINE_RE.match(line)
                if m:
                    site_env.use_variable(m.group(1).strip(), m.group(2).strip())
        except Exception as e:
            print(f'[AgentState] could not reload .env: {e}')


_CURRENT: AgentState | None = None


def set_current(state: AgentState) -> None:
    global _CURRENT
    _CURRENT = state


def current() -> AgentState:
    if _CURRENT is None:
        raise RuntimeError(
            'No active AgentState. robot_agent.create_app() must be called '
            'before code that depends on state.current().'
        )
    return _CURRENT

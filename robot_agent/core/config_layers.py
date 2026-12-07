"""Common config layer: pure resolution rules plus the common file (docs/common_config.md).

No ROS, no FastAPI: ``ConfigManager`` calls these when the robot package turns the switch on.
"""
import copy
import json
import os
from pathlib import Path

from .shared_json import SharedJson

SITE_FILE = 'skill_configs_override.json'


def read_switch(tasks) -> dict | None:
    """The robot's ``CONFIG_LAYERS`` when merging is on, else None (today's behaviour)."""
    spec = getattr(tasks, 'CONFIG_LAYERS', None)
    if not isinstance(spec, dict) or not spec.get('merge'):
        return None
    return {'merge': True,
            'required': [str(g) for g in spec.get('required') or []],
            'common_file': str(spec.get('common_file') or 'skill_configs.json')}


def merge_keys(base: dict, site: dict) -> dict:
    """*base* copied; per key of *site*: None deletes it, any other value replaces it whole."""
    out = copy.deepcopy(base)
    for key, value in site.items():
        if value is None:
            out.pop(key, None)
        else:
            out[key] = copy.deepcopy(value)
    return out


def resolve(name: str, switch: dict, common: dict, site: dict, tasks_value):
    """The group *name* as skills see it (None when nothing defines it)."""
    if name in switch['required']:
        return copy.deepcopy(site[name]) if name in site else copy.deepcopy(tasks_value)
    base = common[name] if name in common else tasks_value
    if name not in site:
        return copy.deepcopy(base)
    if isinstance(base, dict) and isinstance(site[name], dict):
        return merge_keys(base, site[name])
    return copy.deepcopy(site[name])


def missing_required(switch: dict, site: dict) -> list:
    """The required groups the site has not saved."""
    return [g for g in switch['required'] if g not in site]


def shadowed_keys(switch: dict, common: dict, site: dict, tasks_has) -> dict:
    """``{group: [keys the site overrides]}`` for the groups that merge per key."""
    out = {}
    for name, value in site.items():
        if name in switch['required'] or not isinstance(value, dict):
            continue
        if name in common or tasks_has(name):
            out[name] = list(value)
    return out


def site_groups(site_dir: Path) -> dict:
    """The groups a site folder saved ({} when no file or unreadable)."""
    try:
        data = json.loads((Path(site_dir) / SITE_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def site_dirs(active_dir: Path) -> list:
    """The site folders next to (and including) *active_dir*, by name."""
    parent = Path(active_dir).parent
    dirs = parent.iterdir() if parent.is_dir() else []
    return sorted((d for d in dirs if d.is_dir() and not d.name.startswith('.')), key=lambda p: p.name)


def sites_for(group: str, active_dir: Path) -> tuple[list, list]:
    """(inheriting, overriding) site names among the folders next to *active_dir*."""
    inheriting, overriding = [], []
    for d in site_dirs(active_dir):
        (overriding if group in site_groups(d) else inheriting).append(d.name)
    return inheriting, overriding


def common_is_readonly(path) -> bool:
    """True when this process cannot write the common file at *path* (docs/common_config.md)."""
    path = Path(path)
    if os.path.lexists(path) and not path.exists():       # a dangling symlink: its target is not here
        return True
    if path.exists():
        return not os.access(path, os.W_OK)               # follows a symlink to the real target
    return not os.access(path.parent, os.W_OK | os.X_OK)  # a new file needs a writable folder


class CommonStore:
    """The common file of one robot: read when changed, written atomically."""

    def __init__(self, common_dir: Path | None, file_name: str):
        self.groups: dict = {}
        self._loaded = False
        self.file_name = file_name
        self._path = Path(common_dir) / file_name if common_dir is not None else None
        self._store = (SharedJson(Path(common_dir) / file_name, check_sec=2.0)
                       if common_dir is not None else None)

    @property
    def path(self) -> Path | None:
        """The common file's path (None when the robot has no common folder)."""
        return self._path

    def readonly(self) -> bool:
        """True when the common file cannot be written here (no folder counts as read-only)."""
        return self._path is None or common_is_readonly(self._path)

    def refresh(self, force: bool = False) -> None:
        """Re-read the file when it changed since the last read."""
        if self._store is None or not (force or not self._loaded or self._store.changed()):
            return
        self._loaded = True
        data = self._store.read()
        self.groups = data if isinstance(data, dict) else {}

    def put(self, name: str, value) -> None:
        """Write group *name* into the file (merged with other machines' saves)."""
        if self._store is None:
            raise ValueError('no common folder for this robot')
        self.refresh(force=True)
        self.groups = self._store.save({**self.groups, name: value})

import copy, importlib, threading
from pathlib import Path

from . import config_groups as groups
from . import config_layers as layers
from . import config_readers as readers
from .secret_keep import keep
from .shared_json import SharedJson

DELETE_WORD = 'DELETE'      # what the caller must send to delete a protected group (docs/common_config.md)

# CALIB_PARAMS, HOME_LOC, LLM_SERVERS, KR2EN, EN2KR were dropped on 2026-10-26 (unused)
KNOWN_CONFIGS = [
    'GRIP_CONFIGS', 'LIFT_CONFIGS', 'HEAD_CONFIGS', 'ARM_CONFIGS',
    'MOBILE_CONFIGS', 'FIND_CONFIGS', 'ENV', 'QA_CONFIGS', 'HRI_CONFIGS',
]


class ConfigManager:
    def __init__(self, data_dir: Path, robot_pkg: str, common_dir: Path | None = None):
        self._robot_pkg = robot_pkg
        self._common_dir = Path(common_dir) if common_dir is not None else None
        self._common = layers.CommonStore(None, '')           # replaced when the switch is on
        self._overrides: dict = {}
        self._lock = threading.RLock()
        self.set_data_dir(data_dir)

    def set_data_dir(self, new_data_dir: Path):
        """Repoint persistence at a new directory, keeping current overrides
        (used by rename, where the file moves with the dir)."""
        self._data_dir = Path(new_data_dir)
        self._persist_file = self._data_dir / 'skill_configs_override.json'
        # A site may be used by more than one machine: a save merges this
        # process's groups into the file (one group = one item, see
        # shared_json.py) and reads pick up the other machines' saves.
        base = getattr(getattr(self, '_store', None), 'base', None)
        self._store = SharedJson(self._persist_file, check_sec=2.0)
        self._store.base = copy.deepcopy(base) if base is not None else None

    def reload_from(self, new_data_dir: Path):
        """Hot-switch to a different location's skill_configs_override.json:
        drop the current overrides and load the new site's instead. Skills
        read live via the proxies, so the change is visible immediately.

        The swap is clean: `update` never writes into the robot's `tasks`
        module, so nothing of the previous site survives here.
        """
        self._overrides = {}
        self.set_data_dir(new_data_dir)
        self.load_saved()

    def _tasks(self):
        """Return the robot's tasks config module, or None if it can't be
        imported. Overrides and proxy defaults work without it."""
        try:
            return importlib.import_module(f'{self._robot_pkg}.configs.tasks')
        except ImportError:
            return None

    def layers(self) -> dict | None:
        """The robot's CONFIG_LAYERS switch when on (docs/common_config.md), else None."""
        switch = layers.read_switch(self._tasks())
        if switch is not None and self._common.file_name != switch['common_file']:
            self._common = layers.CommonStore(self._common_dir, switch['common_file'])
        return switch

    def _layered_get(self, switch: dict, name: str):
        """Switch on: common base + the site's keys (see config_layers.resolve)."""
        self._common.refresh()
        tasks = self._tasks()
        return layers.resolve(name, switch, self._common.groups, self._overrides,
                              getattr(tasks, name, None))

    def get(self, name: str):
        # Overrides always take precedence over module defaults.
        self.refresh()
        switch = self.layers()
        if switch is not None:
            return self._layered_get(switch, name)
        if name in self._overrides:
            return copy.deepcopy(self._overrides[name])
        tasks = self._tasks()
        if tasks is not None:
            val = getattr(tasks, name, None)
            if val is not None:
                return copy.deepcopy(val)
        return None

    def site_value(self, name: str):
        """What a dashboard edit of *name* changes: the group as skills see it, or, with the
        common layer on, only the site's own part (None when the site has none)."""
        if self.layers() is None:
            return self.get(name)
        self.refresh()
        return copy.deepcopy(self._overrides.get(name))

    def get_all(self) -> dict:
        # The known groups, plus any other group this site has saved (MAP, written
        # by the Map tab's "Update map"; a sim's own groups …) — those used to be
        # stored and served by name but missing from the Global Configs list.
        result = {}
        extra = [k for k in self._overrides if k not in KNOWN_CONFIGS]
        if self.layers() is not None:                 # groups only the common file has
            extra += [k for k in self._common.groups if k not in KNOWN_CONFIGS and k not in extra]
        for name in [*KNOWN_CONFIGS, *extra]:
            val = self.get(name)
            if val is not None:
                result[name] = val
        return result

    def merge_update(self, name: str, base: dict, value: dict):
        """Save a dashboard edit of group *name* as a change, not a snapshot:
        *base* is the group as the dashboard loaded it, *value* as it is now.
        Every top-level entry the dashboard added, edited or removed takes
        *value*'s; every other one stays as the group is NOW — an ENV location
        another machine added after the dashboard loaded is kept, where a plain
        PUT of the old snapshot dropped it (2026-10-26). Returns (error, saved)."""
        from .shared_json import merge_map
        with self._lock:
            self.refresh(force=True)
            cur = self.site_value(name)
            if isinstance(cur, dict):                 # both were read without secrets (docs/secrets.md)
                base, value = keep(base, cur), keep(value, cur)
            merged = merge_map(base, value, cur) if isinstance(cur, dict) else value
            error = self.update(name, merged)
            return error, (None if error else merged)

    def update(self, name: str, new_value: dict) -> str:
        # Overrides are the only place an edit is recorded. `get` consults them
        # first, so a running skill sees the new value on its next read without
        # a restart — there is nothing else to poke.
        #
        # This deliberately does NOT also deep-merge into the robot's `tasks`
        # module. That used to be a harmless no-op back when robot packages kept
        # `tasks` empty, but a robot that declares real dicts there would have
        # them mutated in place, and `reload_from` only clears `_overrides` — so
        # the next site would silently inherit this site's edits for every group
        # it does not override itself.
        if name == 'ENV':
            # Refuse a location name / alias that would point at two places.
            from ..env_names import validate_env
            error = validate_env(new_value)
            if error:
                return error
        with self._lock:
            self.refresh(force=True)
            self._overrides[name] = new_value
            self._save()
        return ''

    def _save(self):
        with self._lock:
            try:
                merged = self._store.save(self._overrides)
                if isinstance(merged, dict):
                    self._overrides = merged
            except Exception as e:
                print(f'[ConfigManager] Could not save: {e}')

    def refresh(self, force: bool = False) -> bool:
        """Reload the site's overrides when another machine saved them since
        (at most one stat per 2 s; skipped while this process has unsaved
        edits). True when reloaded."""
        if not self._store.changed(force):
            return False
        with self._lock:
            if self._overrides != (self._store.base or {}):
                return False
            data = self._store.read()
            if not isinstance(data, dict):
                return False
            self._overrides = data
            print(f'[ConfigManager] {self._persist_file.name} changed on disk: reloaded')
            return True

    def load_saved(self):
        # The overrides only live here — `get` consults them first. They are no
        # longer also deep-merged into the robot's `tasks` module: that was the
        # fallback `get` uses for groups a site does not override, so after a
        # site switch the next site inherited the previous one's values there.
        with self._lock:
            data = self._store.read()
            if not isinstance(data, dict):
                if data is not None:
                    print('[ConfigManager] Could not load overrides: not an object')
                return
            self._overrides.update(data)
        print(f'[ConfigManager] Applied {len(data)} config overrides')
        self._report_missing()

    def _report_missing(self):
        """With the switch on, one log line per required group this site lacks."""
        switch = self.layers()
        for group in (layers.missing_required(switch, self._overrides) if switch else []):
            print(f'[ConfigManager] site {self._data_dir.name}: required config group {group} is missing')

    # ---- common layer (switch on) ------------------------------------------------------------
    def _need_switch(self) -> dict:
        switch = self.layers()
        if switch is None:
            raise ValueError('config layers are off for this robot')
        self.refresh()
        self._common.refresh()
        return switch

    def layers_view(self) -> dict:
        """The raw layers for the panel: common, site, missing required groups, shadowed keys."""
        switch = self._need_switch()
        common, site, tasks = self._common.groups, self._overrides, self._tasks()
        has_default = lambda g: getattr(tasks, g, None) is not None      # noqa: E731
        return {'merge': True, 'required': switch['required'],
                'common': copy.deepcopy(common), 'site': copy.deepcopy(site),
                'missing': layers.missing_required(switch, site),
                'shadowed': layers.shadowed_keys(switch, common, site, has_default),
                'common_readonly': self._common.readonly()}

    def delete_site(self, name: str):
        """Remove group *name* from this site's file; returns the group as skills see it now."""
        self._need_switch()
        with self._lock:
            self.refresh(force=True)                  # base = the file, so the removal is a change
            if name in self._overrides:
                del self._overrides[name]
                self._save()
        return self.get(name)

    def protected(self, reserved=()) -> list:
        """The groups robot code reads by name (``config_readers``), plus required and card groups.

        They cannot be renamed; a delete needs the typed confirmation (keys inside stay editable)."""
        from .ai_cards.declared import declared_names
        self._need_switch()
        return groups.protected_groups(self.layers(), declared_names(self._robot_pkg),
                                       set(reserved) | readers.reader_names())

    def _site_docs(self) -> dict:
        """``{site name: the groups its file holds}`` for every site folder (the active one included)."""
        return {d.name: layers.site_groups(d) for d in layers.site_dirs(self._data_dir)}

    def _known_names(self, site_docs: dict) -> set:
        """Every group name some layer defines: the common file, the tasks module, any site file."""
        tasks_names = {n for n in vars(self._tasks() or object) if n.isupper()}
        return set(self._common.groups) | tasks_names | {g for doc in site_docs.values() for g in doc}

    def common_impact(self, name: str, to: str | None = None, reserved=(), refuse: bool = False,
                      confirm: str | None = None) -> dict:
        """Which sites take the common value of *name* and which override some of its keys.

        Also ``sites`` (each site holding part of the group, with its key names), ``in_common`` and ``protected``.
        An unknown group answers an empty impact; with *to* (a rename dry run) or *refuse* the refusals of the real
        call (*confirm* is the delete's typed word, needed for a protected group)."""
        switch = self._need_switch()
        if name in switch['required']:
            raise ValueError(f'"{name}" is a required (site-only) group, it has no common value')
        docs = self._site_docs()
        known, protected = name in self._known_names(docs), name in self.protected(reserved)
        if refuse or to is not None:
            self._check_whole_group(name, known, protected, to, docs, confirm)
        inheriting, overriding = layers.sites_for(name, self._data_dir)
        return {'inheriting_sites': inheriting, 'overriding_sites': overriding,
                'sites': groups.sites_with(name, docs), 'in_common': name in self._common.groups,
                'protected': protected, **({'to': to.strip()} if to is not None else {})}

    def _check_whole_group(self, name: str, known: bool, protected: bool, to, docs: dict, confirm=None) -> None:
        """Refuse a rename / delete of *name*: KeyError when unknown, ValueError when protected or *to* is bad.

        A protected group is never renamed; its delete is accepted only with *confirm* == ``DELETE_WORD``."""
        if not known:
            raise KeyError(f'config group "{name}" is not known')
        if protected and to is not None:                       # a rename: refused for good
            raise ValueError(f'"{name}" is read by the robot, it cannot be renamed '
                             '(its keys can still be edited)')
        if protected and confirm != DELETE_WORD:               # a delete: the typed word is checked here, not in the UI
            raise ValueError(f'"{name}" is read by the robot: deleting it makes its skills lose their values at every '
                             f'site; to delete it anyway send DELETE /skill-configs/common/{name}?confirm={DELETE_WORD}')
        if to is not None:
            groups.check_new_name(to, self._known_names(docs))

    def rename_common(self, name: str, to: str, reserved=()) -> dict:
        """Rename group *name* to *to* in the common file and in every site file that holds it (all or nothing)."""
        return self._whole_group(name, to, reserved)

    def delete_common(self, name: str, reserved=(), confirm: str | None = None) -> dict:
        """Delete group *name* from the common file and from every site file (all or nothing).

        A protected group (robot code reads it) is deleted only when *confirm* is ``DELETE``."""
        return self._whole_group(name, None, reserved, confirm)

    def _whole_group(self, name: str, to, reserved, confirm=None) -> dict:
        """Plan the new file contents of a rename (*to* given) or delete, write them all or none."""
        with self._lock:
            self._common.refresh(force=True)
            self.refresh(force=True)
            impact = self.common_impact(name, to, reserved, refuse=True, confirm=confirm)    # the dry run's refusals
            fix = (lambda doc: groups.renamed(doc, name, impact['to'])) if to is not None \
                else (lambda doc: groups.without(doc, name))
            docs = self._site_docs()
            changes = [(self._data_dir.parent / s['site'] / layers.SITE_FILE, docs[s['site']], fix(docs[s['site']]))
                       for s in impact['sites']]
            if name in self._common.groups:
                changes.insert(0, (self._common.path, self._common.groups, fix(self._common.groups)))
            groups.write_all(changes)
            self._common.refresh(force=True)
            self.refresh(force=True)                           # the active site's file changed too
        return impact

    def put_common(self, name: str, value) -> dict:
        """Write group *name* into the common file; returns the impact lists."""
        switch = self._need_switch()
        if name in switch['required']:
            raise ValueError(f'"{name}" is a required (site-only) group, it has no common value')
        with self._lock:
            self._common.put(name, value)
        impact = self.common_impact(name)
        return {k: impact[k] for k in ('inheriting_sites', 'overriding_sites')}

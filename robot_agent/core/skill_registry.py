import importlib, logging, threading, traceback
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Literal

from ..logging_config import debug_response_enabled
from .shared_json import SharedJson, merge_list

logger = logging.getLogger(__name__)


@dataclass
class SkillDef:
    name: str
    type: Literal['internal', 'external', 'plan']
    description: str = ''
    module_path: str = ''
    func_name: str = ''
    url: str = ''
    timeout: float = 30.0
    method: str = 'POST'
    headers: dict = field(default_factory=dict)
    plan: str = ''               # type 'plan': the steps (see core/plan_skill.py)
    # Other names the skill answers to (라면가져와 …): every caller —
    # Agent panel, POST /skill/<alias>, CLI, plan skills, planners — resolves
    # them through SkillRegistry.resolve. Checked on save by check_aliases.
    aliases: list = field(default_factory=list)


# Characters the plan / direct-mode parser gives a meaning to.
_ALIAS_BAD = set(':&!~%#$' + '{},=' + '\'"' + '\n\r\t()')     # %: a step prefix (not narrated)


# Skills every robot has without declaring them: name -> (module, function, description). A robot's own
# skill of that name wins (SkillRegistry.add_core_skills).
CORE_SKILLS = {
    'warmup_servers': ('robot_agent.core.warmup', 'warmup_servers',
                       'Load the models on the AI servers (core)'),
}


def _norm(name) -> str:
    from ..env_names import normalize
    return normalize(name)


class SkillRegistry:
    def __init__(self, data_dir: Path):
        self._data_dir = Path(data_dir)
        self._persist_file = self._data_dir / 'skills.json'
        self._skills: dict[str, SkillDef] = {}
        # skills.json is shared by every machine using this configs folder: a
        # save merges this process's changes into the file (shared_json.py),
        # and reads pick up the other machines' saves (refresh). Hold `lock`
        # around a multi-step edit of `_skills` (api/skills.py).
        self._store = SharedJson(self._persist_file, merge=merge_list(lambda it: it.get('name')))
        self.lock = threading.RLock()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def register_internal(self, name: str, module_path: str,
                          func_name: str = '', description: str = ''):
        self._skills[name] = SkillDef(
            name=name, type='internal',
            module_path=module_path,
            func_name=func_name or name,
            description=description,
        )

    def register_external(self, name: str, url: str, description: str = '',
                          timeout: float = 30.0, method: str = 'POST',
                          headers: dict | None = None):
        self._skills[name] = SkillDef(
            name=name, type='external',
            url=url, description=description,
            timeout=timeout, method=method,
            headers=headers or {},
        )

    def register_plan(self, name: str, plan: str, description: str = ''):
        self._skills[name] = SkillDef(name=name, type='plan', plan=plan,
                                      description=description)

    def _is_core(self, skill: SkillDef) -> bool:
        core = CORE_SKILLS.get(skill.name)
        return core is not None and (skill.type, skill.module_path) == ('internal', core[0])

    def core_entries(self) -> list:
        """The registered skills that are the core's own."""
        return [s for s in self._skills.values() if self._is_core(s)]

    def _answers_elsewhere(self, name: str) -> bool:
        """Does a skill under another name answer to ``name`` (an alias, or written otherwise)?"""
        wanted = _norm(name)
        return any(wanted in [_norm(n) for n in (s.name, *(s.aliases or []))]
                   for s in self._skills.values() if s.name != name)

    def add_core_skills(self, robot_skills: dict) -> bool:
        """Register CORE_SKILLS in memory; ``robot_skills`` is the robot's SKILL_CONFIGS. Called at every
        start, so an old skills.json gets them and a skill the robot declares later replaces the saved core
        entry. A skill the robot or the operator already has under the name is kept. True when changed."""
        with self.lock:
            before = dict(self._skills)
            for name, (module_path, func_name, description) in CORE_SKILLS.items():
                saved = self._skills.get(name)
                if saved is not None and not self._is_core(saved):
                    continue                                    # not ours: leave it
                if name in robot_skills:                        # the robot's own wins
                    self.load_from_skill_configs({name: robot_skills[name]})
                    self._skills[name].aliases = list(saved.aliases) if saved else []
                elif self._answers_elsewhere(name):
                    self._skills.pop(name, None)
                elif saved is None:
                    self.register_internal(name, module_path, func_name, description)
            return self._skills != before

    def rename(self, old: str, new: str):
        """Re-key skill *old* as *new*, keeping its place in the list."""
        items = []
        for k, s in self._skills.items():
            if k == old:
                s.name = new
                k = new
            items.append((k, s))
        self._skills = dict(items)

    # ------------------------------------------------------------------
    # Aliases
    # ------------------------------------------------------------------
    def resolve(self, name: str):
        """Canonical skill name for *name* — the name itself, an alias, or
        either ignoring case / spacing / Unicode form — or None."""
        self.refresh()
        if name in self._skills:
            return name
        for s in self._skills.values():
            if name in (s.aliases or []):
                return s.name
        n = _norm(name)
        for s in self._skills.values():
            if n == _norm(s.name) or any(n == _norm(a) for a in (s.aliases or [])):
                return s.name
        return None

    def get(self, name: str):
        key = self.resolve(name)
        return self._skills.get(key) if key else None

    def check_aliases(self, name: str, aliases) -> str:
        """'' when *aliases* can be saved for skill *name*, else why not: an
        alias must be non-empty, free of the parser's characters, and not the
        name or an alias of another skill (compared normalised)."""
        if not isinstance(aliases, (list, tuple)):
            return 'aliases must be a list of names'
        seen = {}
        for a in aliases:
            a = str(a).strip()
            if not a:
                return 'an alias is empty'
            bad = sorted(set(a) & _ALIAS_BAD)
            if bad:
                return f'alias "{a}" contains {" ".join(repr(c) for c in bad)}'
            n = _norm(a)
            if n in seen:
                return f'alias "{a}" is listed twice'
            seen[n] = a
            if n == _norm(name):
                continue                              # same as its own name: harmless
            for s in self._skills.values():
                if s.name == name:
                    continue
                if n == _norm(s.name):
                    return f'alias "{a}" is the name of skill "{s.name}"'
                if any(n == _norm(x) for x in (s.aliases or [])):
                    return f'alias "{a}" is already an alias of "{s.name}"'
        return ''

    def plan_skills(self) -> list:
        self.refresh()
        return [s for s in self._skills.values() if s.type == 'plan']

    def remove(self, name: str):
        with self.lock:
            self._skills.pop(name, None)
            self._save()

    def update(self, name: str, **kwargs) -> bool:
        with self.lock:
            skill = self._skills.get(name)
            if skill is None:
                return False
            for k, v in kwargs.items():
                if hasattr(skill, k) and v is not None:
                    setattr(skill, k, v)
            self._save()
            return True

    def all(self) -> list[dict]:
        self.refresh()
        return [
            {
                'name': s.name,
                'type': s.type,
                'description': s.description,
                'module_path': s.module_path,
                'func_name': s.func_name,
                'url': s.url,
                'timeout': s.timeout,
                'method': s.method,
                'headers': s.headers,
                'plan': s.plan,
                'aliases': list(s.aliases or []),
            }
            for s in self._skills.values()
        ]

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def execute(self, name: str, params: dict, node: Any = None,
                log_fn=None) -> dict:
        # recorded on the current run's RunRecord (robot_agent.observe)
        from ..observe.record import observed_skill
        return observed_skill(name, params, lambda: self._execute(name, params, node, log_fn))

    def _execute(self, name: str, params: dict, node: Any = None,
                 log_fn=None) -> dict:
        from ..spoken import SpokenError, split_params, split_skill
        from . import estop
        if estop.latched():                         # nothing runs until the emergency stop is cleared
            return estop.refusal(name)
        try:
            said_name, name = split_skill(name)     # '이동->move' runs move
        except SpokenError as e:
            return {'isdone': False, 'msg': str(e)}
        skill = self.get(name)                      # a name or an alias
        if skill is None:
            return {'isdone': False, 'msg': f'Skill "{name}" not registered'}

        if skill.type == 'plan':
            from .plan_skill import run_plan_skill
            try:
                return run_plan_skill(self, skill, params, node=node, log_fn=log_fn)
            except Exception as e:
                logger.error(f"Plan skill '{name}' failed: {e}\n{traceback.format_exc()}")
                return {'isdone': False, 'msg': str(e)}

        # 'said->real' values: the skill gets the real side, and reads the said
        # side through robot_agent.skills.spoken(). Plan skills (above) get them
        # unsplit, so the step inside still has both names.
        from ..skills import _spoken_scope
        try:
            params, said = split_params(params)
        except SpokenError as e:
            return {'isdone': False, 'msg': f'{name}: {e}'}
        if said_name:
            said['skill'] = (said_name, skill.name)
        with _spoken_scope(said):
            out = self._run_code(skill, name, params, node, log_fn)
        from .skill_errors import checked
        return checked(skill.name, out)             # its code against the manifest's `errors`

    def _run_code(self, skill, name: str, params: dict, node: Any, log_fn) -> dict:
        if skill.type == 'internal':
            from ..skills import _set_emitter, _clear_emitter
            try:
                mod = importlib.import_module(skill.module_path)
                func = getattr(mod, skill.func_name)
                if log_fn is not None:
                    _set_emitter(log_fn)
                try:
                    return func(node=node, **params)
                finally:
                    if log_fn is not None:
                        _clear_emitter()
            except Exception as e:
                tb = traceback.format_exc()
                logger.error(
                    f"Internal skill '{name}' ({skill.module_path}:{skill.func_name}) "
                    f"failed: {e}\n{tb}"
                )
                result = {'isdone': False, 'msg': str(e)}
                if debug_response_enabled():
                    result.update({
                        'skill': name,
                        'module_path': skill.module_path,
                        'func_name': skill.func_name,
                        'traceback': tb,
                    })
                return result
        else:
            try:
                method = (skill.method or 'POST').upper()
                import requests            # lazy: only HTTP skills need it
                resp = requests.request(
                    method=method,
                    url=skill.url,
                    json=params if method in ('POST', 'PUT', 'PATCH') else None,
                    params=params if method == 'GET' else None,
                    headers=skill.headers or {},
                    timeout=skill.timeout or 30.0,
                )
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                tb = traceback.format_exc()
                logger.error(
                    f"External skill '{name}' ({skill.method} {skill.url}) "
                    f"failed: {e}\n{tb}"
                )
                result = {'isdone': False, 'msg': str(e)}
                if debug_response_enabled():
                    result.update({
                        'skill': name,
                        'url': skill.url,
                        'method': skill.method,
                        'timeout': skill.timeout,
                        'traceback': tb,
                    })
                return result

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    @staticmethod
    def _defs(data) -> dict:
        known = set(SkillDef.__dataclass_fields__)
        return {item['name']: SkillDef(**{k: v for k, v in item.items() if k in known})
                for item in data or [] if isinstance(item, dict) and item.get('name')}

    def _save(self):
        """Merge this process's skills into skills.json and adopt the result
        (it also carries what other machines saved meanwhile)."""
        with self.lock:
            try:
                merged = self._store.save([asdict(s) for s in self._skills.values()])
                self._skills = self._defs(merged)
            except Exception as e:
                print(f'[SkillRegistry] Could not save skills: {e}')

    def refresh(self, force: bool = False) -> bool:
        """Reload skills.json when another machine saved it since (at most one
        stat a second). Skipped while this process has unsaved edits — its
        next save merges them. True when reloaded."""
        if not self._store.changed(force):
            return False
        with self.lock:
            if [asdict(s) for s in self._skills.values()] != [asdict(s) for s in self._defs(self._store.base).values()]:
                return False
            data = self._store.read()
            if not isinstance(data, list):
                return False
            self._skills = self._defs(data)
            logger.info(f'skills.json changed on disk: reloaded {len(self._skills)} skills')
            return True

    def revert(self) -> None:
        """Drop unsaved in-memory edits: back to skills.json as it is now."""
        with self.lock:
            data = self._store.read()
            if isinstance(data, list):
                self._skills = self._defs(data)

    def load_saved(self) -> bool:
        """Load from skills.json. Returns True if file existed and was loaded."""
        with self.lock:
            data = self._store.read()
            if not isinstance(data, list):
                if data is not None:
                    print('[SkillRegistry] Could not load skills.json: not a list')
                return False
            self._skills.update(self._defs(data))
            print(f'[SkillRegistry] Loaded {len(data)} skills from skills.json')
            return True

    # ------------------------------------------------------------------
    # Bulk load from config dict: {skill_name: (module_path, func_name)}
    # ------------------------------------------------------------------
    def load_from_skill_configs(self, skill_configs: dict):
        for skill_name, entry in skill_configs.items():
            if isinstance(entry, tuple):
                module_path, func_name = entry
            else:
                module_path, func_name = entry, skill_name
            self.register_internal(
                name=skill_name,
                module_path=module_path,
                func_name=func_name,
                description=f'from {module_path}:{func_name}',
            )

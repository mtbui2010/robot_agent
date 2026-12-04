"""Skill-side public API.

Two responsibilities:

1. ``log_data``: per-step data emitter used by skills to push intermediate
   data (e.g. ``log_image``) up to the execution panel. The unified_agent
   installs an emitter via ``_set_emitter`` / ``_clear_emitter``; outside
   that window ``log_data`` is a no-op so skills can be unit-tested.

2. ``skill_entry`` / ``auto_wrap_skills``: lazy-bootstrap wrapper for the
   Python-API mode. When a user does ``from kcare_robot.skills.recognition
   import find; find(inputs='apple')``, the wrapper transparently runs
   ``bootstrap(robot_pkg)`` on first call and injects ``node``.

   Robot packages opt in by calling ``auto_wrap_skills(SKILL_CONFIGS,
   pkg='<robot_pkg>')`` from their ``<robot_pkg>/skills/__init__.py``.
   Already-wrapped functions are detected via the ``_skill_entry_wrapped``
   attribute so re-import is a no-op.
"""
import contextlib
import functools
import importlib
import threading

_local = threading.local()


def capture_context() -> dict:
    """The calling thread's skill context: log emitter, spoken names, dataset targets (everything kept in ``_local``)."""
    return dict(_local.__dict__)


def apply_context(ctx: dict) -> None:
    """Install a captured context in this thread (run_parallel's threads, so ``log_data`` / ``spoken`` / ``dataset_dir`` work there)."""
    _local.__dict__.update(ctx)


def release_context(ctx: dict) -> None:
    """Remove what ``apply_context(ctx)`` installed from this thread."""
    for k in ctx:
        _local.__dict__.pop(k, None)


# ── a structured (direct) run ────────────────────────────────────────────────
@contextlib.contextmanager
def direct_run_scope():
    """Mark this thread (and the parallel threads of its skills) as running a step of a structured run."""
    before = getattr(_local, 'direct', False)
    _local.direct = True
    try:
        yield
    finally:
        _local.direct = before


def in_direct_run() -> bool:
    return getattr(_local, 'direct', False)


def log_data(data: dict) -> None:
    fn = getattr(_local, 'emit', None)
    if fn is not None:
        fn(data)


def _set_emitter(fn) -> None:
    _local.emit = fn


def _clear_emitter() -> None:
    _local.emit = None


# ── spoken names (``said->real`` in a plan, see robot_agent.spoken) ──────────
_ANY = object()


def spoken(key: str, value=_ANY, default=None):
    """What the plan said for parameter *key* of the running skill
    (``'skill'`` for the skill's own name), or *default*.

    ``move::식탁 앞->table_top`` runs ``move`` with ``inputs='table_top'`` and
    ``spoken('inputs')`` gives ``'식탁 앞'``. Pass the value the skill actually
    holds as *value*: the spoken name is returned only while it still belongs
    to that value, so a skill calling another skill directly (``move`` →
    ``lift(inputs='home')``) does not read the outer step's name.
    """
    pair = (getattr(_local, 'spoken', None) or {}).get(key)
    if pair is None:
        return default
    said, real = pair
    if value is not _ANY and value != real:
        return default
    return said


class _spoken_scope:
    """Install ``{key: (said, real)}`` for the duration of one skill call,
    restoring the caller's afterwards (plan skills nest)."""

    def __init__(self, said: dict):
        self.said = said

    def __enter__(self):
        self.prev = getattr(_local, 'spoken', None)
        _local.spoken = self.said
        return self

    def __exit__(self, *exc):
        _local.spoken = self.prev
        return False


def has_emitter() -> bool:
    """True while an agent run is attached to this thread.

    A skill that must reach the dashboard (asking it to listen through the
    browser mic, say) checks this first: outside an agent run ``log_data`` is a
    silent no-op, and a request sent through it would simply never arrive.
    """
    return getattr(_local, 'emit', None) is not None


# ── optional per-run dataset capture (rgb/depth/results of vision detection) ──
# When set (by UnifiedAgent for a run with `log_data` on), vision skills save
# their inputs/outputs under this directory. None → no capture (default).
def set_dataset_dir(path) -> None:
    _local.dataset_dir = path


def clear_dataset_dir() -> None:
    _local.dataset_dir = None


def dataset_dir():
    return getattr(_local, 'dataset_dir', None)


# ── optional dataset streaming (frontend log target) ─────────────────────────
# When on, vision skills push their rgb/depth/results through ``log_data`` so
# the dashboard can save them client-side instead of the backend writing to
# disk. Independent of ``dataset_dir`` (backend target).
def set_stream_dataset(on: bool = True) -> None:
    _local.stream_dataset = bool(on)


def clear_stream_dataset() -> None:
    _local.stream_dataset = False


def stream_dataset() -> bool:
    return bool(getattr(_local, 'stream_dataset', False))


def skill_entry(fn, pkg: str):
    """Wrap a skill function so it can be called from user code without
    explicit ``node`` or prior ``bootstrap()``.

    Semantics:
      - ``node`` keyword: if absent or None, the wrapper boots robot_agent for
        ``pkg`` (idempotent) and injects ``state.dm._ros_node``.
      - First positional argument (if any) is treated as ``inputs`` to match
        the CLI convention (``find::apple`` → ``find(inputs='apple')``).
      - Remaining args/kwargs are forwarded.

    Designed to be the outermost decorator — sits above ``@exception_handler``
    so exceptions inside the skill are still wrapped into ``{'isdone': False,
    'msg': ...}``.
    """
    if getattr(fn, '_skill_entry_wrapped', False):
        return fn

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        node = kwargs.pop('node', None)

        if args and 'inputs' not in kwargs:
            kwargs['inputs'] = args[0]
            args = args[1:]
        if args:
            raise TypeError(
                f"{fn.__name__}: unexpected positional args {args!r} "
                f"(use keyword arguments after the first positional 'inputs')"
            )

        if node is None:
            from ..runtime import bootstrap
            from ..state import current
            bootstrap(pkg)
            node = current().dm._ros_node

        # move(inputs='식탁 앞->table_top') from user code: split like
        # SkillRegistry.execute does. Values that came through execute are
        # already split, so the spoken names it installed are kept.
        from ..spoken import KEEP_PAIRS, has_arrow, split_params
        if any(has_arrow(v) for k, v in kwargs.items() if k not in KEEP_PAIRS):
            kwargs, said = split_params(kwargs)
            with _spoken_scope({**(getattr(_local, 'spoken', None) or {}), **said}):
                return fn(node=node, **kwargs)
        return fn(node=node, **kwargs)

    wrapper._skill_entry_wrapped = True
    wrapper._skill_inner = fn
    return wrapper


def auto_wrap_skills(skill_configs: dict, pkg: str) -> None:
    """Wrap every function listed in ``skill_configs`` with ``skill_entry``.

    ``skill_configs`` mirrors ``robot_agent.SkillRegistry`` input:
        {skill_name: (module_path, func_name)}  or  {skill_name: module_path}

    Modules are imported lazily; failures are swallowed and printed so a
    broken submodule doesn't prevent the rest from being importable.
    """
    seen = set()
    for entry in skill_configs.values():
        if isinstance(entry, tuple):
            module_path, func_name = entry
        else:
            module_path, func_name = entry, None
        try:
            mod = importlib.import_module(module_path)
        except Exception as e:
            print(f'[auto_wrap_skills] skip {module_path}: {e}')
            continue

        names = [func_name] if func_name else [n for n in dir(mod) if not n.startswith('_')]
        for name in names:
            key = (module_path, name)
            if key in seen:
                continue
            seen.add(key)
            fn = getattr(mod, name, None)
            if fn is None or not callable(fn):
                continue
            if isinstance(fn, type):
                continue
            setattr(mod, name, skill_entry(fn, pkg=pkg))

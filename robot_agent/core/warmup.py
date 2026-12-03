"""The core skill ``warmup_servers``: load the models on the AI servers, so the first answer is not slow
(docs/server_warmup.md). It moves nothing and says nothing.

What is warmed: every enabled server of the ``vlms`` and ``voices`` connections, and every ``SERVER_CONFIGS`` entry
(its model on its connection). A ``visions`` connection loads only the models declared there. It is the fallback of a
robot without a saved ``warmup_servers`` of its own (core/skill_registry.py CORE_SKILLS).

Result: ``{isdone, level, kinds: {kind: {level, servers: [{connection, idx, label, primary, ok, sec, error}]}},
skipped: {kind: why}, msg}``. A chosen kind with nothing to load has no entry in ``kinds`` and is listed in ``skipped``.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

from ..connect.pool import make_pool, provider_of
from ..skills import log_data
from ..utils import exception_handler
from . import server_configs

KINDS = ('vlms', 'visions', 'voices', 'vlas')
DEFAULT_KINDS = ('vlms', 'visions', 'voices')       # a VLA load is heavy: only when asked
CONNECTION_KINDS = ('vlms', 'voices')               # warmed from the connection itself, nothing to declare
KIND_NAME = {'vlms': 'VLMs', 'visions': 'Visions', 'voices': 'Voices', 'vlas': 'VLAs'}
MESSAGE_ORDER = ('voices', 'vlms', 'visions', 'vlas')
LEVEL_RANK = {'ok': 0, 'warn': 1, 'error': 2}
NOTHING_DECLARED = 'no model declared'
LOAD_TIMEOUT = 300                                  # s; the first load of a large checkpoint takes minutes


def parse_kinds(raw: Any) -> tuple:
    """``kinds`` of the call (a list or 'a, b' text; None / empty = DEFAULT_KINDS) as a tuple in KINDS order."""
    if raw is None or raw == '' or raw == []:
        return DEFAULT_KINDS
    if not isinstance(raw, (str, list, tuple)):
        raise ValueError(f"kinds must be a list or 'a, b' text, got {raw!r}")
    items = raw.split(',') if isinstance(raw, str) else raw
    items = [str(x).strip() for x in items]
    unknown = [x for x in items if x and x not in KINDS]
    if unknown:
        raise ValueError(f"unknown kind {', '.join(unknown)} (use {', '.join(KINDS)})")
    return tuple(k for k in KINDS if k in items) or DEFAULT_KINDS


# ── what to load (reads the configuration, calls no server) ──────────────────
@dataclass
class _Server:
    """What to load on one server of a pool: it gives one row of the result."""
    kind: str
    pool: Any
    idx: int
    own: bool = False                               # the connection's own model (vlms / voices)
    roles: dict = field(default_factory=dict)       # declared model -> the first role that names it


@dataclass
class _Work:
    servers: dict = field(default_factory=dict)     # (kind, connection, idx) -> _Server
    vlas: dict = field(default_factory=dict)        # (url, model) -> ServerRole
    refused: dict = field(default_factory=dict)     # kind -> rows of entries that cannot be used

    def server(self, kind: str, pool: Any, idx: int) -> _Server:
        return self.servers.setdefault((kind, pool.cid, idx), _Server(kind, pool, idx))

    def add_role(self, role: server_configs.ServerRole) -> None:
        if role.kind == 'vlas':
            self.vlas.setdefault((role.url, role.model), role)          # one load per model and server
            return
        pool = role.pool
        main = provider_of(pool.servers[pool.primary()])
        for i in pool.enabled():
            if role.kind == 'vlms':
                # a model name belongs to one provider; the connection's own model is loaded anyway
                if provider_of(pool.servers[i]) != main or pool.servers[i].get('model') == role.model:
                    continue
            self.server(role.kind, pool, i).roles.setdefault(role.model, role.role)

    def refuse(self, kind: str, role: str, connection: str, why: str) -> None:
        rows = self.refused.setdefault(kind, [])
        rows.append({'connection': connection or 'SERVER_CONFIGS', 'idx': -1 - len(rows),   # < 0: no server's number
                     'label': f'role {role}' if role else 'SERVER_CONFIGS', 'primary': True, 'ok': False,
                     'sec': 0.0, 'error': why})


def _add_connections(work: _Work, want: tuple, devices: Any) -> None:
    for kind, _, pool in devices.pools():
        if kind in CONNECTION_KINDS and kind in want:
            for i in pool.enabled():
                work.server(kind, pool, i).own = True


def _error_card(want: tuple, kind: Any) -> str:
    """The kind an unusable entry is shown under: its own, else the first chosen kind a role may have."""
    if kind in server_configs.KINDS:
        return kind
    return next(k for k in want if k in server_configs.KINDS)


def _add_roles(work: _Work, want: tuple, devices: Any) -> None:
    if not any(k in server_configs.KINDS for k in want):
        return                                              # no chosen kind holds a role: not read
    try:
        roles = server_configs.declared_roles()
    except server_configs.ServerRoleError as e:
        work.refuse(_error_card(want, None), '', '', str(e))
        return
    for name, entry in roles.items():
        kind = entry.get('kind') if isinstance(entry, dict) else None
        if kind in server_configs.KINDS and kind not in want:
            continue                                        # not asked for
        try:
            work.add_role(server_configs.resolve_role(name, entry, devices))
        except server_configs.ServerRoleError as e:
            cid = str(entry.get('connection') or '') if isinstance(entry, dict) else ''
            work.refuse(_error_card(want, kind), name, cid, str(e))


# ── loading ──────────────────────────────────────────────────────────────────
def _load(pool: Any, idx: int, vision_models=()) -> str:
    """Load on one server: '' or why it failed."""
    try:
        pool.warm(idx, vision_models)
        return ''
    except Exception as e:
        return pool.state[idx].error or str(e)[:120]


def _load_declared(server: _Server, model: str) -> str:
    pool, i = server.pool, server.idx
    if server.kind == 'visions':
        return _load(pool, i, [model])
    # a vlms server warms the model it names: ask a copy of it that names the declared one
    return _load(make_pool(pool.cid, 'vlms', [dict(pool.servers[i], model=model)]), 0)


def _warm_server(server: _Server) -> dict:
    pool, i, started = server.pool, server.idx, time.time()
    errors = [_load(pool, i)] if server.own else []
    for model, role in server.roles.items():                # every model is tried, also after a failure
        why = _load_declared(server, model)
        errors.append(f"role '{role}' ({model}): {why}" if why else '')
    error = '; '.join(e for e in errors if e)
    if error and server.kind == 'visions':
        pool.mark(i, 'down', error)                         # a later model that loaded must not turn it green
    label = ' '.join([pool.label(i), ', '.join(server.roles)]).strip()
    return {'connection': pool.cid, 'idx': i, 'label': label, 'primary': i == pool.primary(), 'ok': not error,
            'sec': round(time.time() - started, 1), 'error': error}


def _warm_vlas(roles: list) -> list:
    """Load each VLA on its server (POST <url>/v1/models/load), one after the other."""
    import requests                                         # lazy: only HTTP calls need it
    rows = []
    for n, role in enumerate(roles):
        started, error = time.time(), ''
        try:
            reply = requests.post(f'{role.url}/v1/models/load', json={'model': role.model}, timeout=LOAD_TIMEOUT)
            reply.raise_for_status()
        except Exception as e:                              # the server is down or does not know the model
            error = f"role '{role.role}' ({role.model}): {str(e)[:120]}"
        rows.append({'connection': role.connection, 'idx': n, 'label': f'{role.model} @ {role.url}',
                     'primary': True, 'ok': not error, 'sec': round(time.time() - started, 1), 'error': error})
    return rows


def _warm(work: _Work) -> dict:
    """Load everything at once: {kind: rows}."""
    with ThreadPoolExecutor(max_workers=min(16, len(work.servers) + 1)) as executor:
        vlas = executor.submit(_warm_vlas, list(work.vlas.values()))  # loads while the other servers warm
        done = list(executor.map(_warm_server, work.servers.values()))
        rows = {'vlas': vlas.result()}
    for server, row in zip(work.servers.values(), done):
        rows.setdefault(server.kind, []).append(row)
    for kind, refused in work.refused.items():
        rows[kind] = rows.get(kind, []) + refused
    return rows


# ── the result ───────────────────────────────────────────────────────────────
def _level(rows: list) -> str:
    """error: nothing worked; warn: a main server (or an entry) failed, another works; ok: every main one works."""
    if not any(r['ok'] for r in rows):
        return 'error'
    return 'warn' if any(r['primary'] and not r['ok'] for r in rows) else 'ok'


def _part(kind: str, result: dict) -> str:
    rows = result['servers']
    bad = [r for r in rows if not r['ok']]
    word = {'ok': '✓', 'warn': 'fallback', 'error': 'FAILED'}[result['level']]
    text = f'{KIND_NAME[kind]} {word} ({len(rows) - len(bad)}/{len(rows)})'
    if bad:
        text += ': ' + '; '.join(f"{r['connection']} {r['label']}: {r['error']}" for r in bad)
    return text


def _result(want: tuple, rows: dict) -> dict:
    kinds = {k: {'level': _level(rows[k]), 'servers': rows[k]} for k in KINDS if rows.get(k)}
    skipped = {k: NOTHING_DECLARED for k in want if k not in kinds}
    # something chosen was not loaded: never green
    levels = [k['level'] for k in kinds.values()] + (['warn'] if skipped else [])
    level = max(levels, key=LEVEL_RANK.get)
    msg = ' · '.join(_part(k, kinds[k]) if k in kinds else f'{KIND_NAME[k]} skipped: {skipped[k]}'
                     for k in MESSAGE_ORDER if k in want or k in kinds)
    return {'isdone': level != 'error', 'level': level, 'kinds': kinds, 'skipped': skipped, 'msg': msg}


@exception_handler
def warmup_servers(node=None, kinds=None, **kwargs):
    """Warm every server of the chosen kinds at once. ``kinds``: a list or 'a, b' text of vlms / visions / voices /
    vlas; not given = vlms, visions, voices. isdone False only when every server of some kind failed."""
    from ..state import current
    try:
        want = parse_kinds(kinds)
    except ValueError as e:
        return {'isdone': False, 'level': 'error', 'kinds': {}, 'skipped': {}, 'msg': f'warmup_servers: {e}'}
    devices, work = current().dm, _Work()
    _add_connections(work, want, devices)
    _add_roles(work, want, devices)
    result = _result(want, _warm(work))
    for kind in result['kinds'].values():
        for row in kind['servers']:
            outcome = f"ready ({row['sec']} s)" if row['ok'] else f"FAILED — {row['error']}"
            log_data({'msg': f"warmup: {row['connection']} {row['label']} {outcome}"})
    log_data({'msg': f"warmup: {result['level']} — {result['msg']}"})
    return result

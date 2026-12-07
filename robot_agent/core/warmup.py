"""The core skill ``warmup_servers``: load the models of the AI role cards, so the first answer is not slow
(docs/server_warmup.md). It moves nothing and says nothing.

Without AI role cards (a robot that declares no ``AI_CARDS``): every enabled server of the ``vlms`` and ``voices``
connections; ``cards`` and ``all_lines`` are not read.

With them, what is warmed: line 1 (the first enabled line) of every CARD of the chosen kinds (an older connection beside them is not one); ``all_lines`` adds the reserve lines,
``cards`` picks cards by name. A ``visions`` or ``vlas`` line with no model has nothing to load. It is the fallback of a
robot without a saved ``warmup_servers`` of its own (core/skill_registry.py CORE_SKILLS).

Result: ``{isdone, level, kinds: {kind: {level, servers: [{connection, idx, label, primary, ok, sec, error}]}},
skipped: {kind: why}, msg}``. A chosen kind with nothing to load has no entry in ``kinds`` and is listed in ``skipped``.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from ..skills import log_data
from ..utils import exception_handler

KINDS = ('vlms', 'visions', 'voices', 'vlas')
DEFAULT_KINDS = ('vlms', 'visions', 'voices')       # a VLA load is heavy: only when asked
MODEL_KINDS = ('vlms', 'visions', 'vlas')           # kinds whose card line loads only a named model
CONNECTION_KINDS = ('vlms', 'voices')               # without cards: what a connection alone says how to warm
KIND_NAME = {'vlms': 'VLMs', 'visions': 'Visions', 'voices': 'Voices', 'vlas': 'VLAs'}
MESSAGE_ORDER = ('voices', 'vlms', 'visions', 'vlas')
LEVEL_RANK = {'ok': 0, 'warn': 1, 'error': 2}
NOTHING_DECLARED = 'no model declared'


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


def _names(raw: Any) -> list:
    """``cards`` of the call (a list or 'a, b' text) as names; empty = every card."""
    if raw is None or raw == '' or raw == []:
        return []
    if not isinstance(raw, (str, list, tuple)):
        raise ValueError(f"cards must be a list or 'a, b' text, got {raw!r}")
    items = raw.split(',') if isinstance(raw, str) else raw
    return [str(x).strip() for x in items if str(x).strip()]


# ── what to load (reads the configuration, calls no server) ──────────────────
def _card_pools(devices: Any) -> list:
    """``devices.pools()`` of the cards only: an older connection (``visionserve``, ``llm``, ...) that is left in the
    location is not a card and is not warmed."""
    ids = {e.id for e in devices.card_entries()} if hasattr(devices, 'card_entries') else None
    return [row for row in devices.pools() if ids is None or row[1] in ids]


def _chosen(devices: Any, kinds: Any, cards: Any) -> tuple:
    """(kinds asked for, [(kind, card name, pool)]) of the call; ValueError says what cannot be read."""
    pools, names = _card_pools(devices), _names(cards)
    if not names:
        want = parse_kinds(kinds)
        return want, [row for row in pools if row[0] in want]
    resolve = getattr(devices, 'resolve_id', lambda name: name)     # an old id is an alias of its card
    ids = [resolve(name) for name in names]
    unknown = [name for name, cid in zip(names, ids) if not any(row[1] == cid for row in pools)]
    if unknown:
        raise ValueError(f"no card {', '.join(repr(n) for n in unknown)}")
    picked = [row for row in pools if row[1] in ids]
    asked = kinds not in (None, '', [])
    want = parse_kinds(kinds) if asked else tuple(k for k in KINDS if any(row[0] == k for row in picked))
    return want, [row for row in picked if row[0] in want]


def _lines(kind: str, pool: Any, all_lines: bool, models: Any = ()) -> list:
    """The line numbers of one card that have something to load (a ``visions`` line with no model has, when the robot
    names the *models* its skills ask for)."""
    wanted = pool.enabled() if all_lines else pool.enabled()[:1]
    nameless = kind == 'visions' and models
    return [i for i in wanted if kind not in MODEL_KINDS or pool.servers[i].get('model') or nameless]


# ── loading ──────────────────────────────────────────────────────────────────
def _warm_line(job: tuple) -> dict:
    """Load one line of a connection: its row of the result."""
    kind, pool, i, named, models = job
    model, started, error = str(pool.servers[i].get('model') or ''), time.time(), ''
    try:
        pool.warm(i, ([model] if model else list(models)) if kind == 'visions' else ())
    except Exception as e:                                  # down, or it does not know the model
        error = pool.state[i].error or str(e)[:120]
    label = pool.label(i)
    label = f'{label} {model}' if named and model not in label else label
    return {'connection': pool.cid, 'idx': i, 'label': label, 'primary': i == pool.primary(), 'ok': not error,
            'sec': round(time.time() - started, 1), 'error': error}


def _warm(jobs: list) -> dict:
    """Load everything at once, the VLAs one after the other (each load fills a GPU): {kind: rows}."""
    vlas = [job for job in jobs if job[0] == 'vlas']
    others = [job for job in jobs if job[0] != 'vlas']
    with ThreadPoolExecutor(max_workers=min(16, len(others) + 1)) as executor:
        loading = executor.submit(lambda: [_warm_line(job) for job in vlas])
        done = list(executor.map(_warm_line, others))
        rows = {'vlas': loading.result()}
    for job, row in zip(others, done):
        rows.setdefault(job[0], []).append(row)
    return rows


# ── the result ───────────────────────────────────────────────────────────────
def _level(rows: list) -> str:
    """error: nothing worked; warn: a main server failed, another works; ok: every main one works."""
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


def _jobs(devices: Any, kinds: Any, cards: Any, all_lines: Any, models: Any = ()) -> tuple:
    """(kinds asked for, [(kind, pool, line, name the model in the row)]); ValueError says what cannot be read."""
    if not getattr(devices, 'cards_on', False):
        want = parse_kinds(kinds)
        return want, [(kind, pool, i, False, ()) for kind, _, pool in devices.pools()
                      if kind in CONNECTION_KINDS and kind in want for i in pool.enabled()]
    want, chosen = _chosen(devices, kinds, cards)
    every = str(all_lines).strip().lower() in ('1', 'true', 'yes', 'on')    # a plan passes text
    return want, [(kind, pool, i, True, models) for kind, _, pool in chosen for i in _lines(kind, pool, every, models)]


def _result(want: tuple, rows: dict) -> dict:
    kinds = {k: {'level': _level(rows[k]), 'servers': rows[k]} for k in KINDS if rows.get(k)}
    skipped = {k: NOTHING_DECLARED for k in want if k not in kinds}
    # something chosen was not loaded: never green
    levels = [k['level'] for k in kinds.values()] + (['warn'] if skipped else [])
    level = max(levels, key=LEVEL_RANK.get, default='warn')
    msg = ' · '.join(_part(k, kinds[k]) if k in kinds else f'{KIND_NAME[k]} skipped: {skipped[k]}'
                     for k in MESSAGE_ORDER if k in want or k in kinds)
    return {'isdone': level != 'error', 'level': level, 'kinds': kinds, 'skipped': skipped, 'msg': msg}


@exception_handler
def warmup_servers(node=None, kinds=None, cards=None, all_lines=False, vision_models=(), **kwargs):
    """Warm the AI servers at once (with AI role cards: the cards). ``kinds``: a list or 'a, b' text of vlms / visions / voices / vlas (not given =
    vlms, visions, voices); ``cards``: card names; ``all_lines``: the reserve lines too; ``vision_models``: what a robot
    package passes for the ``visions`` lines that name no model (its skills name one per use). isdone False only when every
    server of some kind failed, or the call cannot be read."""
    from ..state import current
    try:
        want, jobs = _jobs(current().dm, kinds, cards, all_lines, vision_models)
    except ValueError as e:
        return {'isdone': False, 'level': 'error', 'kinds': {}, 'skipped': {}, 'msg': f'warmup_servers: {e}'}
    result = _result(want, _warm(jobs))
    for kind in result['kinds'].values():
        for row in kind['servers']:
            outcome = f"ready ({row['sec']} s)" if row['ok'] else f"FAILED — {row['error']}"
            log_data({'msg': f"warmup: {row['connection']} {row['label']} {outcome}"})
    log_data({'msg': f"warmup: {result['level']} — {result['msg']}"})
    return result

"""Listing and editing the cards of the location (what ``/ai/cards`` serves). Refusals are sentences."""
from __future__ import annotations

import functools
import os
import re
from typing import Any, Optional

from ...connect import pool as _pool
from .. import secret_keep, secret_views
from . import declared as D
from . import keys as K
from . import models
from . import problems
from .names import KINDS, LEGACY_MAIN, LOCKED_CARDS, MAIN_LLM, RESERVED_KINDS, valid_name

LINE_KEYS = ('url', 'model', 'provider', 'api_key_env', 'enabled', 'num_ctx', 'keep_alive', 'timeout', 'think')
VIEW_KEYS = ('status', 'error', 'last_sec', 'key_set')  # runtime state: shown, never saved
NUMBERS = {'num_ctx': int, 'timeout': float, 'slow_sec': float}
ENV_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
# steps whose model an env variable or the manifest's planner.* key may name (it wins over the card)
OVERRIDE_KEYS = {step: f'{step}_model' for step in ('understand', 'translate', 'dialog', 'repair')}
LANGUAGE_STEPS = ('understand', 'dialog')               # these also take a model per language


# ── reading ──────────────────────────────────────────────────────────────────
def _line_view(line: dict, state: Optional[Any] = None, kind: str = '') -> dict:
    enabled = bool(line.get('enabled', True))
    status = (state.status if state else 'unknown') if enabled else 'off'
    view = {key: line.get(key) for key in LINE_KEYS}
    # every other stored setting goes out too (slow_sec, ...), so that a save of what was read keeps it
    view.update(_pool.without_secrets([line])[0])
    view = secret_views.hide(view)[0]
    error = (state.error if state else '') or _pool.key_refusal(kind, line)       # why its key is not sent
    view.update(enabled=enabled, provider=_pool.provider_of(line) if kind == 'vlms' else None, status=status,
                error=secret_views.scrub(error, secret_views.secret_values(line)),
                last_sec=state.last_sec if state else None, key_set=K.key_set(kind, line))
    return view


def _level(pool: Any) -> str:
    """The pool's level, but ``warn`` whenever a line after the first one serves (the first one disabled too)."""
    level = pool.level()
    if level in ('error', 'unknown'):
        return level
    serving = pool.last_used if pool.last_used is not None else pool.primary()
    return 'warn' if serving else level


def _manifest_planner(robot_pkg: str) -> dict:
    try:
        from ..planning.robot import RobotView
        return dict(getattr(RobotView.load(robot_pkg).manifest, 'planner', None) or {})
    except Exception:                                       # noqa: BLE001 - no robot / manifest: no override
        return {}


def _named_by(key: str, planner: dict) -> Optional[str]:
    env = 'ROBOT_AGENT_' + key.upper()
    if os.environ.get(env):
        return f'{env}={os.environ[env]}'
    return f'manifest planner.{key}={planner[key]}' if planner.get(key) else None


def overridden_by(name: str, planner: dict, llm_set: bool) -> Optional[str]:
    """What names this step's model instead of the card, or None."""
    if name in (*LOCKED_CARDS, 'plan'):
        return 'the LLM set with /agent/llm-config' if llm_set else None
    key = OVERRIDE_KEYS.get(name)
    if key is None:
        return None
    keys = [key, f'{key}_lang'] if name in LANGUAGE_STEPS else [key]
    return '; '.join(filter(None, (_named_by(k, planner) for k in keys))) or None


def _card_view(name: str, kind: str, declared: dict, over: Optional[str], entry: Any = None) -> dict:
    pool = entry.pool if entry else None
    config = entry.config if entry else {}
    states = pool.state if pool else []
    lines = [_line_view(s, states[i] if i < len(states) else None, kind)
             for i, s in enumerate(config.get('servers') or [])]
    return {'name': name, 'kind': kind, 'locked': name in LOCKED_CARDS,
            'skills': list((declared.get(name) or {}).get('skills') or []),
            'aliases': list(config.get('aliases') or []), 'level': _level(pool) if pool else 'error',
            'using': pool.last_used if pool else None, 'overridden_by': over, 'servers': lines}


def list_cards(dm: Any, llm_set: bool = False) -> dict:
    """``{cards: [Card], missing: [{name, kind, skills, servers}], problems: [str]}``."""
    declared, planner = dm.declared_cards(), _manifest_planner(dm.robot_pkg)
    entries = dm.card_entries()
    cards = [_card_view(e.id, e.type, declared, overridden_by(e.id, planner, llm_set), e) for e in entries]
    have = {e.id for e in entries} | {a for e in entries for a in (e.config.get('aliases') or [])}   # an alias is a card too
    main = dm.main_card
    if main not in have:                                    # the mandatory card is shown before it exists
        cards.insert(0, _card_view(main, 'vlms', declared, overridden_by(main, planner, llm_set)))
    missing = [{'name': name, 'kind': card['kind'], 'skills': list(card['skills']),
                'servers': [_line_view(s, None, card['kind']) for s in card['servers']]}
               for name, card in declared.items() if name not in have]
    return {'cards': cards, 'missing': missing, 'problems': problems.card_problems(dm)}


# ── writing ──────────────────────────────────────────────────────────────────
def _locked_edit(edit):
    """One edit at a time: each checks the cards and then writes."""
    @functools.wraps(edit)
    def one(dm, *args, **kwargs):
        with dm.card_lock:
            return edit(dm, *args, **kwargs)
    return one


def _done(name: str, error: str = '', warning: str = '') -> dict:
    return {'ok': not error, 'name': name, 'error': error, 'warning': warning}


def _clean_line(kind: str, raw: Any) -> dict:
    """The saved keys of one line of a request; ValueError says what is wrong with it."""
    if not isinstance(raw, dict):
        raise ValueError('every server must be an object')
    line = {k: v for k, v in _pool.without_secrets([raw])[0].items() if k not in VIEW_KEYS and v not in (None, '')}
    if line.get('api_key_env') and not ENV_NAME.fullmatch(str(line['api_key_env'])):
        raise ValueError('api_key_env is the name of an environment variable (letters, digits, _), not the key')
    for key, number in NUMBERS.items():
        if key in line:
            try:
                line[key] = number(line[key])
            except (TypeError, ValueError):
                # the value is not echoed: a key may have been typed into this field
                raise ValueError(f'{key} must be a number') from None
    for key in ('enabled', 'think', 'full_llm_config'):
        if key in line and not isinstance(line[key], bool):
            raise ValueError(f'{key} must be true or false')
    if line.get('url') and models.url_error(line['url']):
        raise ValueError(models.url_error(line['url']))
    if why := _pool.unsafe_key_use(kind, line):
        raise ValueError(why)
    if kind != 'vlms':
        line.pop('provider', None)                      # only an LLM line has one
    return line


def _name_error(dm: Any, name: str, new_name: str, kind: str) -> str:
    entry = dm.card_entry(name)
    exists = entry is not None and entry.id == name
    if new_name != name and dm.resolve_id(name) in LOCKED_CARDS:
        return f"'{name}' is locked: it cannot be renamed"
    if (new_name != name or not exists) and not valid_name(new_name):
        return 'the name must be 1 to 40 characters of a-z, 0-9, _ and -'
    other = dm.get_all_ids().get(new_name)
    if other is not None and other not in KINDS:
        return 'name: a connection that is not a card already has it'
    if new_name != name and other is not None:
        return 'name: a card of that name already exists'
    if RESERVED_KINDS.get(new_name, kind) != kind:
        return f'name: a card of this name must be of kind {RESERVED_KINDS[new_name]}'
    return ''


def _save(dm: Any, name: str, kind: str, config: dict) -> dict:
    _, error = dm.add_connect(conn_type=kind, name=name, config=config)
    warnings = [_line_warning(kind, s) for s in config['servers']] if not error else []
    return _done(name, error, '; '.join(dict.fromkeys(w for w in warnings if w)))


def _line_warning(kind: str, line: dict) -> str:
    """A saved line whose key is not sent says so; else what its server answers."""
    return _pool.key_refusal(kind, line) or models.line_warning(kind, line)


@_locked_edit
def put_card(dm: Any, name: str, kind: str, servers: list, new_name: Optional[str] = None) -> dict:
    """Create or replace card *name*; with *new_name* it is renamed. ``{ok, name, error, warning}``."""
    target = new_name or name
    if kind not in KINDS:
        return _done(name, f"kind must be one of {', '.join(KINDS)}")
    error = _name_error(dm, name, target, kind)
    if error:
        return _done(name, error)
    old = dm.card_entry(name)
    old = old if old is not None and old.id == name else None
    if old is not None:             # what the listing hid or the editor left out comes from the stored line
        stored = {'servers': old.config.get('servers') or []}
        servers = secret_keep.keep({'servers': servers or []}, stored)['servers']
    try:
        keyless, keys = K.take_keys(kind, servers or [])        # stored only once the card is saved
        lines = _pool.normalize_servers(kind, [_clean_line(kind, s) for s in keyless])
    except ValueError as e:
        return _done(name, str(e))
    config = {'agent_name': target, 'servers': lines}
    for key in ('aliases', 'cooldown_sec'):
        if old is not None and old.config.get(key):
            config[key] = old.config[key]
    result = _save(dm, target, kind, config)
    if result['ok'] and old is not None and target != name:
        dm.remove_connect(name)                             # a declared card renamed is then dismissed
    if result['ok'] and (failed := K.store_keys(dm, keys)):     # after the rename: never two cards
        return _done(target, failed)
    return result


@_locked_edit
def delete_card(dm: Any, name: str) -> dict:
    """``{ok, error}``."""
    if dm.resolve_id(name) in LOCKED_CARDS:                 # also by its alias (`llm`)
        return {'ok': False, 'error': f"'{name}' is locked: edit its servers, it cannot be deleted"}
    entry = dm.card_entry(name)
    if entry is None or entry.id != name:
        return {'ok': False, 'error': 'name: there is no card of that name'}
    dm.remove_connect(name)
    return {'ok': True, 'error': ''}


@_locked_edit
def restore_card(dm: Any, name: str) -> dict:
    """Create the missing declared card *name* from the robot's lines."""
    name = MAIN_LLM if name == LEGACY_MAIN else name                  # the old name of the mandatory card
    card = dm.declared_cards().get(name)
    if card is None:
        return _done(name, 'name: the robot declares no card of that name')
    other = dm.get_all_ids().get(name)
    if other is not None:
        return _done(name, 'name: a connection of that name already exists')
    result = _save(dm, name, card['kind'], D.new_item(name, card)['config'])
    if result['ok']:
        D.undismiss(dm.location_dir, name)
    return result

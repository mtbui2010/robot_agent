"""The cards a robot declares (``<pkg>.configs.tasks.AI_CARDS``) and what a location remembers about them
(``ai_cards.json``): the declared cards the user removed (``dismissed``: not created again) and whether its older
connections were already turned into cards (``migrated``: once only).

Declaring ``AI_CARDS`` (a dict, ``{}`` too) is how a robot opts in; without it nothing of the cards is active."""
from __future__ import annotations

import importlib
import threading
from pathlib import Path
from typing import Optional

from ...connect import pool as _pool
from ..shared_json import SharedJson
from .names import KINDS, LEGACY_MAIN, LOCKED_CARDS, MAIN_LLM, RESERVED_KINDS, valid_name

STATE_FILE = 'ai_cards.json'
_STATE_LOCK = threading.RLock()                 # one read-change-write of ai_cards.json at a time


def _raw(robot_pkg: str) -> Optional[dict]:
    """The robot's ``AI_CARDS`` as written, None when it declares none."""
    if not robot_pkg:
        return None
    try:
        tasks = importlib.import_module(f'{robot_pkg}.configs.tasks')
    except ImportError:
        return None
    raw = getattr(tasks, 'AI_CARDS', None)
    return raw if isinstance(raw, dict) else None


def opted_in(robot_pkg: str) -> bool:
    return _raw(robot_pkg) is not None


def declared_names(robot_pkg: str) -> list:
    """The card names the robot's ``AI_CARDS`` spells, even those of an entry that is ignored (``[]`` when none)."""
    return list(_raw(robot_pkg) or {})


def uses_old_main_name(robot_pkg: str) -> bool:
    """Does the robot declare the card ``llm`` (the old name of ``vlm``) and not ``vlm``? It is still accepted."""
    names = (_raw(robot_pkg) or {}).keys()
    return LEGACY_MAIN in names and MAIN_LLM not in names


def main_card(robot_pkg: str) -> str:
    """The name of the mandatory card of every robot with cards."""
    return MAIN_LLM


def declared_cards(robot_pkg: str) -> dict:
    """``{name: {kind, skills, aliases, servers}}`` of the robot, servers cleaned; {} when it declares none. A badly
    formed entry is left out with a message (a robot must still start)."""
    out = {}
    for name, entry in _spelled_vlm(_raw(robot_pkg) or {}).items():
        try:
            out[name] = _clean(name, entry)
        except (AttributeError, TypeError, ValueError) as e:
            print(f'[ai_cards] AI_CARDS[{name!r}] of {robot_pkg} is ignored: {e}')
    return out


def _spelled_vlm(raw: dict) -> dict:
    """*raw* with the old declaration ``llm`` taken for ``vlm`` (``llm`` stays its alias); both declared: ``vlm`` wins."""
    if LEGACY_MAIN not in raw:
        return raw
    out = {(MAIN_LLM if name == LEGACY_MAIN else name): entry for name, entry in raw.items()
           if not (name == LEGACY_MAIN and MAIN_LLM in raw)}
    return out


def _clean(name: str, entry: dict) -> dict:
    kind = entry.get('kind')
    if not valid_name(name):
        raise ValueError('a card name is 1 to 40 characters of a-z, 0-9, _ and -')
    if kind not in KINDS or RESERVED_KINDS.get(name, kind) != kind:
        raise ValueError(f'kind {kind!r} does not fit this card')
    return {'kind': kind, 'skills': [str(s) for s in entry.get('skills') or []],
            'aliases': list(dict.fromkeys([str(a) for a in entry.get('aliases') or []]
                                          + ([LEGACY_MAIN] if name == MAIN_LLM else []))),   # the mandatory card answers to its old name
            'servers': _pool.normalize_servers(kind, [dict(s) for s in entry.get('servers') or []])}


def new_item(name: str, card: dict) -> dict:
    """The connection that a declared card is created as."""
    config = {'agent_name': name, 'servers': [dict(s) for s in card['servers']]}
    if card['aliases']:
        config['aliases'] = list(card['aliases'])
    return {'type': card['kind'], 'name': name, 'config': config}


# ── what a location remembers ────────────────────────────────────────────────
def read_state(location_dir: Path) -> Optional[dict]:
    """The content of ``ai_cards.json``; {} without a file, None when there is one that cannot be read."""
    path = Path(location_dir) / STATE_FILE
    state = SharedJson(path).read()                          # falls back to the .bak of a broken file
    if state is None:
        return None if path.exists() else {}
    return state if isinstance(state, dict) else None


def _change(location_dir: Path, change) -> None:
    """Apply ``change(state)`` and save, one at a time; an unreadable file is left as it is."""
    with _STATE_LOCK:
        store = SharedJson(Path(location_dir) / STATE_FILE)
        state = read_state(location_dir)
        if state is None:
            print(f'[ai_cards] {STATE_FILE} cannot be read: it is not changed')
            return
        store.read()                                         # the base of the merge with another machine's save
        new = dict(state)
        change(new)
        if new != state:
            try:
                store.save(new)
            except OSError as e:
                print(f'[ai_cards] could not save {STATE_FILE}: {e}')


def dismissed(location_dir: Path) -> list:
    return [str(n) for n in (read_state(location_dir) or {}).get('dismissed') or []]


def dismiss(location_dir: Path, robot_pkg: str, name: str) -> None:
    """Remember that the user removed the declared card *name* (the locked card cannot be removed)."""
    if name in LOCKED_CARDS or name not in declared_cards(robot_pkg):
        return

    def add(state):
        names = list(state.get('dismissed') or [])
        state['dismissed'] = names if name in names else names + [name]
    _change(location_dir, add)


def undismiss(location_dir: Path, name: str) -> None:
    def remove(state):
        if name in (state.get('dismissed') or []):
            state['dismissed'] = [n for n in state['dismissed'] if n != name]
    _change(location_dir, remove)


def mark_migrated(location_dir: Path) -> None:
    _change(location_dir, lambda state: state.update(migrated=True))

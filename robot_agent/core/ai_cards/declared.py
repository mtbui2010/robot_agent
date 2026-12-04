"""The cards a robot declares (``<pkg>.configs.tasks.AI_CARDS``) and the ones a location dismissed (``ai_cards.json``:
a declared card the user deleted or renamed is not created again)."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from ...connect import pool as _pool
from .names import KINDS, MAIN_LLM, RESERVED_KINDS, valid_name

DISMISSED_FILE = 'ai_cards.json'


def declared_cards(robot_pkg: str) -> dict:
    """``{name: {kind, skills, aliases, servers}}`` of the robot, servers cleaned; {} when it declares none. A badly
    formed entry is left out with a message (a robot must still start)."""
    if not robot_pkg:
        return {}
    try:
        tasks = importlib.import_module(f'{robot_pkg}.configs.tasks')
    except ImportError:
        return {}
    raw = getattr(tasks, 'AI_CARDS', None)
    if not isinstance(raw, dict):
        return {}
    out = {}
    for name, entry in raw.items():
        try:
            out[name] = _clean(name, entry)
        except (AttributeError, TypeError, ValueError) as e:
            print(f'[ai_cards] AI_CARDS[{name!r}] of {robot_pkg} is ignored: {e}')
    return out


def _clean(name: str, entry: dict) -> dict:
    kind = entry.get('kind')
    if not valid_name(name):
        raise ValueError('a card name is 1 to 40 characters of a-z, 0-9, _ and -')
    if kind not in KINDS or RESERVED_KINDS.get(name, kind) != kind:
        raise ValueError(f'kind {kind!r} does not fit this card')
    return {'kind': kind, 'skills': [str(s) for s in entry.get('skills') or []],
            'aliases': [str(a) for a in entry.get('aliases') or []],
            'servers': _pool.normalize_servers(kind, [dict(s) for s in entry.get('servers') or []])}


def new_item(name: str, card: dict) -> dict:
    """The connection that a declared card is created as."""
    config = {'agent_name': name, 'servers': [dict(s) for s in card['servers']]}
    if card['aliases']:
        config['aliases'] = list(card['aliases'])
    return {'type': card['kind'], 'name': name, 'config': config}


# ── the dismissed cards of a location ────────────────────────────────────────
def dismissed(location_dir: Path) -> list:
    try:
        data = json.loads((Path(location_dir) / DISMISSED_FILE).read_text(encoding='utf-8'))
        return [str(n) for n in data.get('dismissed') or []]
    except (OSError, ValueError, AttributeError):
        return []


def _write(location_dir: Path, names: list) -> None:
    path = Path(location_dir) / DISMISSED_FILE
    try:
        path.write_text(json.dumps({'dismissed': names}), encoding='utf-8')
    except OSError as e:
        print(f'[ai_cards] could not save {path.name}: {e}')


def dismiss(location_dir: Path, robot_pkg: str, name: str) -> None:
    """Remember that the user removed the declared card *name* (the locked card cannot be removed)."""
    names = dismissed(location_dir)
    if name != MAIN_LLM and name not in names and name in declared_cards(robot_pkg):
        _write(location_dir, names + [name])


def undismiss(location_dir: Path, name: str) -> None:
    names = dismissed(location_dir)
    if name in names:
        _write(location_dir, [n for n in names if n != name])

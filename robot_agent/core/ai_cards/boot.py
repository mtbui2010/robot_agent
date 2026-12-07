"""What a start (or a location switch) of a robot that declares ``AI_CARDS`` does to the connections of a location
before they are connected: once, older forms become cards; the declared cards that are missing are created."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from ..shared_json import SharedJson
from . import declared as D
from . import migrate

OVERRIDE_FILE = 'skill_configs_override.json'
OLD_GROUP = 'SERVER_CONFIGS'


def _saved_roles(location_dir: Path):
    """The location's saved ``SERVER_CONFIGS`` group, None when it has none."""
    try:
        return json.loads((Path(location_dir) / OVERRIDE_FILE).read_text(encoding='utf-8')).get(OLD_GROUP)
    except (OSError, ValueError, AttributeError):
        return None


def unreadable(connections: Path, location_dir: Path) -> str:
    """Why the connections of a location must not be written now ('' when they may): the file is broken, or it is gone
    although a backup or saved roles say there was one."""
    if connections.exists():
        try:
            return '' if isinstance(json.loads(connections.read_text(encoding='utf-8')), list) else 'it is not a list'
        except (OSError, ValueError) as e:
            return f'it cannot be read ({e})'
    if connections.with_name(connections.name + '.bak').exists():
        return 'it is missing although its backup is there'
    if _saved_roles(location_dir) is not None:
        return f'it is missing although {OLD_GROUP} names connections'
    return ''


def finish(location_dir: Path) -> None:
    """The connections are saved: the migration is done and ``SERVER_CONFIGS``, whose roles are cards now, goes."""
    D.mark_migrated(location_dir)
    if _saved_roles(location_dir) is None:
        return
    store = SharedJson(Path(location_dir) / OVERRIDE_FILE)
    document = store.read()
    document.pop(OLD_GROUP, None)
    store.save(document, merge=False)
    print(f'[ai_cards] {OLD_GROUP} of this location is now AI role cards (docs/ai_cards.md)')


def _add_declared(items: list, declared: dict, gone: set) -> list:
    out = list(items)
    for name, card in declared.items():
        if name in gone or any(migrate.ident(it) == name for it in out):
            continue
        own = migrate.own_connection(out, name, set(declared))
        if own:                                     # a declared card never takes over what the location uses
            print(f'[ai_cards] the declared card {name!r} is not created: connection {own!r} does this job')
            continue
        out.append(D.new_item(name, card))
    return out


def prepare(items: list, robot_pkg: str, location_dir: Path) -> Optional[list]:
    """The connections this location should hold (*items* is not changed); None when what the location remembers
    cannot be read: nothing is done then."""
    state = D.read_state(location_dir)
    if state is None:
        print(f'[ai_cards] {D.STATE_FILE} cannot be read: the connections are left as they are')
        return None
    declared, gone = D.declared_cards(robot_pkg), set(state.get('dismissed') or [])
    out = migrate.rename_old_main(migrate.role_cards(items, _saved_roles(location_dir), gone))
    made = {migrate.ident(it) for it in out[len(items):]}
    if not state.get('migrated'):
        keep = made | set(declared)
        out = migrate.merge_llm(out, keep)
        if migrate.SPEECH_CARD not in gone:
            out = migrate.merge_speech(out, keep)
    return _add_declared(out, declared, gone)

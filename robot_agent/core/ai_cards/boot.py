"""What a start (or a location switch) does to the connections of a location before they are connected: older forms
become cards and the robot's declared cards that are missing are created."""
from __future__ import annotations

import json
from pathlib import Path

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


def drop_old_group(location_dir: Path) -> None:
    """Remove ``SERVER_CONFIGS`` from the location's overrides, once its roles are cards."""
    if _saved_roles(location_dir) is None:
        return
    store = SharedJson(Path(location_dir) / OVERRIDE_FILE)
    document = store.read()
    document.pop(OLD_GROUP, None)
    store.save(document, merge=False)
    print(f'[ai_cards] {OLD_GROUP} of this location is now AI role cards (docs/ai_cards.md)')


def prepare(items: list, robot_pkg: str, location_dir: Path) -> list:
    """The connections this location should hold; *items* is not changed."""
    declared = D.declared_cards(robot_pkg)
    roles = _saved_roles(location_dir)
    out = migrate.role_cards(items, roles)
    made = {migrate.ident(it) for it in out[len(items):]}
    keep = made | set(declared)
    out = migrate.merge_speech(migrate.merge_llm(out, keep), keep)
    gone = set(D.dismissed(location_dir))
    for name, card in declared.items():
        if name not in gone and not any(migrate.ident(it) == name for it in out):
            out.append(D.new_item(name, card))
    return out

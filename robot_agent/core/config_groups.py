"""Whole-group operations of the common config layer: protected groups, rename, delete (docs/common_config.md).

Pure plans plus one all-or-nothing writer. No ROS, no FastAPI; ``ConfigManager`` calls these.
"""
import copy
import os
from pathlib import Path

from .shared_json import SharedJson


def protected_groups(switch: dict, tasks, card_names, known, reserved=()) -> list:
    """Groups robot code reads, so they cannot be renamed or deleted (their keys stay editable).

    Built from what the robot declares: its required (site-only) groups, its AI cards, the groups its tasks
    module defines, the core's known groups and *reserved* (e.g. the groups its skills registered)."""
    names = set(switch['required']) | set(card_names) | set(known) | set(reserved)
    for attr, value in vars(tasks).items() if tasks is not None else []:
        if attr.isupper() and isinstance(value, (dict, list)) and attr not in ('CONFIG_LAYERS', 'AI_CARDS'):
            names.add(attr)                                    # a group the robot's own definitions hold
    return sorted(names)


def part_of(doc: dict, group: str) -> dict | None:
    """``{'keys': [key names]}`` when *doc* holds *group* (no keys for a non-dict value), else None."""
    if group not in doc:
        return None
    value = doc[group]
    return {'keys': list(value) if isinstance(value, dict) else []}


def sites_with(group: str, site_docs: dict) -> list:
    """``[{'site', 'keys'}]``: the sites (name -> their file's groups) that hold part of *group*."""
    out = []
    for site, doc in site_docs.items():
        part = part_of(doc, group)
        if part is not None:
            out.append({'site': site, **part})
    return out


def check_new_name(new, taken) -> str:
    """The cleaned new group name; ValueError when empty, with a "/" or already *taken*."""
    new = new.strip() if isinstance(new, str) else ''
    if not new:
        raise ValueError('the new group name must not be empty')
    if '/' in new:
        raise ValueError('a group name must not contain "/"')
    if new in taken:
        raise ValueError(f'a group named "{new}" already exists')
    return new


def renamed(doc: dict, old: str, new: str) -> dict:
    """A copy of *doc* with key *old* called *new*, in the same place."""
    return {(new if key == old else key): copy.deepcopy(value) for key, value in doc.items()}


def without(doc: dict, group: str) -> dict:
    """A copy of *doc* without *group*."""
    return {key: copy.deepcopy(value) for key, value in doc.items() if key != group}


def _writable(path: Path) -> bool:
    """Can this process replace *path* (the file when there, else its folder)?"""
    if path.exists():
        return os.access(path, os.W_OK) and os.access(path.parent, os.W_OK | os.X_OK)
    return os.access(path.parent, os.W_OK | os.X_OK)


def write_all(changes: list) -> None:
    """Write ``[(path, old_doc, new_doc)]`` atomically each; if one cannot, nothing stays changed.

    Every file is checked writable first; a write that still fails puts the files written so far back.
    Raises ValueError (the path) when nothing could be written."""
    for path, _, _ in changes:
        if not _writable(Path(path)):
            raise ValueError(f'cannot write {path}: nothing was changed')
    done = []
    try:
        for path, old, new in changes:
            SharedJson(path).save(new, merge=False)        # tmp file + rename, the old file kept as .bak
            done.append((path, old))
    except Exception as e:
        for path, old in reversed(done):                   # undo the files already written
            SharedJson(path).save(old, merge=False)
        raise ValueError(f'could not write {changes[len(done)][0]} ({e}): nothing was changed') from e

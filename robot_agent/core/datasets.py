"""Named datasets inside the recorder's data folder: ``<data>/<name>/{raw,edits,exports,trash}``.

The selected one is written in ``<data>/.current_set`` ('' or no file = the data folder itself); the recorder reads the same file
when an episode starts. Deleting a dataset moves its folder to ``<data>/trash/sets/``: nothing is removed for good.
"""
import re
import shutil
import time
from pathlib import Path

CURRENT = '.current_set'
RESERVED = ('raw', 'edits', 'exports', 'trash', 'lerobot')  # folders of the data folder itself


class DatasetError(ValueError):
    """A request that cannot be done; the message says why."""


def _check(name: str) -> str:
    if not re.match(r'^[A-Za-z0-9_\-]{1,60}$', name or '') or name.lower() in RESERVED:
        raise DatasetError(f'name: letters, digits, _ and - only, and not one of {", ".join(RESERVED)}')
    return name


def _existing(data: Path, name: str) -> Path:
    folder = data / _check(name)
    if not (folder / 'raw').is_dir():
        raise DatasetError(f'no dataset named {name}')
    return folder


def current(data) -> str:
    """The selected dataset, '' for the data folder itself (also when the selected folder is gone)."""
    data = Path(data)
    try:
        name = (data / CURRENT).read_text().strip()
        return name if name and (data / _check(name) / 'raw').is_dir() else ''
    except (OSError, DatasetError):
        return ''


def _count(raw: Path) -> int:
    return sum(1 for _ in raw.glob('*/ep_*'))


def listing(data) -> dict:
    """{current, sets: [{name, episodes}]}; the data folder itself (name '') is listed when it has episodes or is selected."""
    data = Path(data)
    names = sorted(p.name for p in data.iterdir() if p.name not in RESERVED and not p.name.startswith('.') and (p / 'raw').is_dir()) \
        if data.is_dir() else []
    selected = current(data)
    sets = [{'name': n, 'episodes': _count(data / n / 'raw')} for n in names]
    own = _count(data / 'raw')
    if own or not selected:
        sets.insert(0, {'name': '', 'episodes': own})
    return {'current': selected, 'sets': sets}


def select(data, name: str) -> None:
    data = Path(data)
    if name:
        _existing(data, name)
    (data / CURRENT).write_text(name)


def create(data, name: str) -> None:
    """Make a new empty dataset and select it."""
    data = Path(data)
    folder = data / _check(name)
    if folder.exists():
        raise DatasetError(f'{name} already exists')
    (folder / 'raw').mkdir(parents=True)
    select(data, name)


def rename(data, name: str, new_name: str) -> None:
    data = Path(data)
    folder = _existing(data, name)
    target = data / _check(new_name)
    if target.exists():
        raise DatasetError(f'{new_name} already exists')
    selected = current(data) == name
    folder.rename(target)
    if selected:
        select(data, new_name)


def delete(data, name: str) -> str:
    """Move the dataset to <data>/trash/sets/; returns where it went."""
    data = Path(data)
    folder = _existing(data, name)
    selected = current(data) == name
    target = data / 'trash' / 'sets' / f'{name}_{time.strftime("%Y%m%d_%H%M%S")}'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(folder), str(target))
    if selected:
        select(data, '')
    return str(target)

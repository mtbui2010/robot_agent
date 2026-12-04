"""A location's ``.env`` (API keys): one variable written to the file and to this process at once, and the variables
this process took from a site, so that another site does not keep them."""
from __future__ import annotations

import contextlib
import logging
import os
import re
import stat
import tempfile
import threading
from pathlib import Path

from ..connect.key_names import NAMES_VARIABLE
from .machine_env import machine_only
from .shared_json import read_fresh

log = logging.getLogger('robot_agent.env_file')
_LOCK = threading.Lock()                # one write of a .env at a time (a write reads the whole file first)
_BEFORE: dict = {}                      # variable taken from a site's .env -> what the process held before (None: none)
# [export] NAME=value; a '#' line is a comment
_LINE = re.compile(r'^\s*(?P<export>export\s+)?(?P<name>[^#=\s][^=]*)=(?P<value>.*)$')


def _lines(env_file: Path) -> list:
    """The file's lines, [] when there is none. The site's .env may be shared with another machine: it is read fresh
    (an sshfs read can come back cut short)."""
    try:
        return read_fresh(env_file).splitlines()
    except FileNotFoundError:
        return []


def _unquoted(value: str) -> str:
    """*value* without one pair of matching quotes around it."""
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] and value[0] in '\'"' else value


def read_variables(env_file: Path) -> dict:
    """``{name: value}`` of the file; of a name written twice, the last line."""
    matches = filter(None, map(_LINE.match, _lines(Path(env_file))))
    return {m['name'].strip(): _unquoted(m['value'].strip()) for m in matches}


def _with_variable(lines: list, name: str, value: str) -> list:
    """*lines* with exactly one line of *name*, where its first one was (else at the end)."""
    matches = [_LINE.match(line) for line in lines]
    found = [i for i, m in enumerate(matches) if m and m['name'].strip() == name]
    export = 'export ' if found and matches[found[0]]['export'] else ''
    written = f'"{value}"' if _unquoted(value) != value else value        # its own quotes must survive a read
    kept = [line for i, line in enumerate(lines) if i not in found]
    kept.insert(found[0] if found else len(kept), f'{export}{name}={written}')
    return kept


def use_variable(name: str, value: str) -> None:
    """Set a variable that comes from the site's ``.env``; one that only the machine may set is left alone."""
    if name == NAMES_VARIABLE:
        return
    if machine_only(name):                  # the value is never logged
        log.warning("site .env: %s ignored (only the machine's own environment may set it)", name)
        return
    _BEFORE.setdefault(name, os.environ.get(name))
    os.environ[name] = value


def forget_site() -> None:
    """Take back every variable of the site left: the process holds what it held before it."""
    for name, before in _BEFORE.items():
        if before is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = before
    _BEFORE.clear()


def _replace(path: Path, text: str) -> None:
    """Write *path* in one step, never more readable than it was (a new file: this user only)."""
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError:
        mode = 0o600
    handle, tmp = tempfile.mkstemp(prefix='.env.tmp.', dir=path.parent)        # unique, created 0600
    try:
        with os.fdopen(handle, 'w') as out:
            out.write(text)
        with contextlib.suppress(OSError):                  # a mount without modes: it stays as created
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):        # gone already when it replaced the file
            os.unlink(tmp)


def set_variable(env_file: Path, name: str, value: str) -> None:
    """``name=value`` in the file and in this process (*value* is one line: the caller checks)."""
    if name == NAMES_VARIABLE or machine_only(name):
        raise ValueError(f'{name} is set in the environment of the machine only')
    env_file = Path(env_file)
    env_file.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        lines = _with_variable(_lines(env_file), name, value)
        _replace(env_file, '\n'.join(lines) + '\n')
        use_variable(name, value)

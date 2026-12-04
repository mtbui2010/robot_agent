"""A location's ``.env`` (API keys): one variable written to the file and to this process at once, and the variables
this process took from a site, so that another site does not keep them."""
from __future__ import annotations

import contextlib
import os
import stat
import tempfile
import threading
from pathlib import Path

from .shared_json import read_fresh

_LOCK = threading.Lock()                # one write of a .env at a time (a write reads the whole file first)
_BEFORE: dict = {}                      # variable taken from a site's .env -> what the process held before (None: none)


def _lines(env_file: Path) -> list:
    """The file's lines, [] when there is none. The site's .env may be shared with another machine: it is read fresh
    (an sshfs read can come back cut short)."""
    try:
        return read_fresh(env_file).splitlines()
    except FileNotFoundError:
        return []


def read_variables(env_file: Path) -> dict:
    """``{name: value}`` of the file."""
    pairs = (line.split('=', 1) for line in _lines(Path(env_file)) if '=' in line)
    return {name.strip(): value.strip() for name, value in pairs}


def use_variable(name: str, value: str) -> None:
    """Set a variable that comes from the site's ``.env``."""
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
    env_file = Path(env_file)
    env_file.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        lines = _lines(env_file)
        for i, line in enumerate(lines):
            if line.startswith(f'{name}='):
                lines[i] = f'{name}={value}'
                break
        else:
            lines.append(f'{name}={value}')
        _replace(env_file, '\n'.join(lines) + '\n')
        use_variable(name, value)

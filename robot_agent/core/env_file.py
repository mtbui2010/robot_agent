"""One variable of a location's ``.env`` (API keys): written to the file and to this process at once."""
from __future__ import annotations

import os
from pathlib import Path

from .shared_json import read_fresh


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


def set_variable(env_file: Path, name: str, value: str) -> None:
    """``name=value`` in this process and in the file (*value* is one line: the caller checks)."""
    os.environ[name] = value
    env_file = Path(env_file)
    env_file.parent.mkdir(parents=True, exist_ok=True)
    lines = _lines(env_file)
    for i, line in enumerate(lines):
        if line.startswith(f'{name}='):
            lines[i] = f'{name}={value}'
            break
    else:
        lines.append(f'{name}={value}')
    tmp = env_file.with_name(f'.env.tmp.{os.getpid()}')       # replaced in one step
    tmp.write_text('\n'.join(lines) + '\n')
    os.replace(tmp, env_file)

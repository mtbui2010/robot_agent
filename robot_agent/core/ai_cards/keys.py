"""Cloud keys of the card lines (docs/ai_cards.md "Cloud keys"). A line names a variable; the key itself is write-only,
kept in the location's ``.env`` and in this process, never in a card file, an answer or a message."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from ...connect import key_names
from ..env_file import read_variables, set_variable, use_variable
from ..machine_env import machine_only

# the HTTP stack (connect/pool.py) is imported inside the functions: the card package must load without it
DEFAULT_NAMES = {'openai': 'OPENAI_API_KEY', 'gemini': 'GOOGLE_API_KEY', 'anthropic': 'ANTHROPIC_API_KEY'}
VOICE_NAME = 'WHISPER_API_KEY'
KEY_VALUE = re.compile(r'[\x21-\x7e]+')                   # visible ASCII: one line of .env, a legal HTTP header


def default_name(kind: str, line: dict) -> str:
    """The variable of a line that names none, '' when such a line takes no key."""
    from ...connect.pool import provider_of
    if kind == 'voices':
        return VOICE_NAME
    return DEFAULT_NAMES.get(provider_of(line), '') if kind == 'vlms' else ''


def names_read(kind: str, line: dict) -> tuple:
    """The variables whose value this line sends to its server (() for a line that sends none)."""
    from ...connect.pool import CLOUD, KEY_ENV, provider_of
    named = line.get('api_key_env')
    if named and not key_names.allowed(str(named)):         # a card reads allowed variables only
        return ()
    if kind == 'voices':
        return (named,) if named else ()
    if kind != 'vlms' or provider_of(line) not in CLOUD:
        return ()
    return (named,) if named else KEY_ENV.get(provider_of(line), ())


def key_set(kind: str, line: dict) -> bool:
    return any(os.environ.get(name) for name in names_read(kind, line))


def _take(kind: str, line: dict) -> tuple:
    """(the line without ``api_key`` and with its variable named, name, value); a ValueError never holds the key."""
    from ...connect.pool import key_refusal
    value = line.pop('api_key')
    if not default_name(kind, line):
        raise ValueError('this server takes no key: only openai, gemini, anthropic and speech servers do')
    if not isinstance(value, str) or not KEY_VALUE.fullmatch(value):
        raise ValueError('the key must be one line of characters without spaces')
    if not value.strip('*'):                            # the dashboard's '****' must not replace a stored key
        raise ValueError('that is the mask of a key, not a key: leave the field empty to keep the stored one')
    name = str(line.get('api_key_env') or default_name(kind, line))
    line = dict(line, api_key_env=name)
    if machine_only(name):                              # such a name is never a key, listed or not
        raise ValueError('that api_key_env is set in the environment of the machine only')
    why = key_refusal(kind, line)                       # a key that could not be sent is not stored
    if why:
        raise ValueError(why)
    return line, name, value


def take_keys(kind: str, servers: list) -> tuple:
    """(the lines of a request without their keys, ``{variable: key}`` to store); ValueError: nothing may be stored."""
    lines, keys = [], {}
    for raw in servers:
        if not isinstance(raw, dict) or raw.get('api_key') in (None, ''):
            lines.append(raw)                               # no new key: the stored one stays
            continue
        line, name, value = _take(kind, dict(raw))
        if keys.setdefault(name, value) != value:
            raise ValueError('two servers give one api_key_env two different keys: name another variable '
                             'for one')
        lines.append(line)
    return lines, keys


def store_keys(dm: Any, keys: dict) -> str:
    """Write the keys and make every card that reads them use them now; '' or why it failed."""
    for name, value in keys.items():
        try:
            set_variable(Path(dm.location_dir) / '.env', name, value)
        except (OSError, ValueError) as e:
            why = getattr(e, 'strerror', None) or type(e).__name__
            return f'the card is saved, but its key could not be written to .env ({why})'
        for kind, _, pool in dm.pools():
            pool.forget([i for i, line in enumerate(pool.servers) if name in names_read(kind, line)])
    return ''


def load_keys(dm: Any) -> None:
    """At a start: the location's ``.env`` values of the variables the cards read."""
    try:
        stored = read_variables(Path(dm.location_dir) / '.env')
    except (OSError, ValueError) as e:                  # a start goes on; the lines then report no key
        print(f'[ai_cards] .env cannot be read ({type(e).__name__}): no key is loaded from it')
        return
    for kind, _, pool in dm.pools():
        for line in pool.servers:
            for name in names_read(kind, line):
                if stored.get(name):
                    use_variable(name, stored[name])

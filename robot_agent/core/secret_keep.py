"""Saving back what an answer showed keeps the stored secrets (docs/secrets.md).

A secret that is absent or '' keeps the stored one; a name in *clear* (as in ``secrets_set``) removes it; nothing
stored follows a changed server address."""
from __future__ import annotations

from ..connect.safe_url import split_userinfo
from .secret_views import HEADERS, SECRET_NAMES, URL_FIELDS, is_set

ADDRESS = ('url', 'host', 'port', 'provider')                # where a secret would be sent
# names of key variables, often written by hand: a save that leaves one out keeps it, '' removes it
VARIABLE_NAMES = ('api_key_env', 'token_env')


def _plain(value) -> str:
    return split_userinfo(str(value if value is not None else ''), bare=True)[0].strip().rstrip('/')


def address(config: dict) -> tuple:
    return tuple(_plain(config.get(key)) for key in ADDRESS)


def _keep_secret(out: dict, key: str, old: dict, cleared: bool) -> None:
    if is_set(out.get(key)) or not is_set(old.get(key)):     # a new one, or nothing stored: as sent
        return
    if cleared:
        out.pop(key, None)
    else:
        out[key] = old[key]


def keep_headers(new: dict, old: dict, clear=(), prefix: str = HEADERS) -> dict:
    """*new* with each '' replaced by the stored value of that header (any case); a '' with nothing stored goes."""
    stored = {str(name).lower(): value for name, value in old.items() if f'{prefix}.{name}' not in clear}
    out = {}
    for name, value in new.items():
        if is_set(value):
            out[name] = value
        elif str(name).lower() in stored:
            out[name] = stored[str(name).lower()]
    return out


def _connection_headers(out: dict, key: str, old: dict, clear, prefix: str) -> None:
    """Of a connection, a header the save leaves out stays too."""
    new, stored = out.get(key), old.get(key)
    if isinstance(stored, dict) and (new is None or isinstance(new, dict)):
        named = {str(name).lower() for name in (new or {})}
        wanted = dict(new or {}, **{name: '' for name in stored if str(name).lower() not in named})
        out[key] = keep_headers(wanted, stored, clear, prefix)
    elif isinstance(new, dict):
        out[key] = keep_headers(new, {}, clear, prefix)
    elif not is_set(new) and is_set(stored) and prefix not in clear:
        out[key] = stored


def _same_line(item: dict, olds: list, position: int):
    """The position of the stored server line that *item* is: same address and model, else same address."""
    here = [i for i, old in enumerate(olds) if isinstance(old, dict) and address(old) == address(item)]
    exact = [i for i in here if olds[i].get('model') == item.get('model')]
    found = exact or here
    return position if position in found else next(iter(found), None)


def _keep_list(new: list, old: list, clear, prefix: str) -> list:
    out = []
    for position, item in enumerate(new):
        found = _same_line(item, old, position) if isinstance(item, dict) else None
        out.append(item if found is None else _keep(item, old[found], clear, f'{prefix}.{found}'))
    return out


def _keep_url(value: str, stored, key: str, cleared: bool) -> str:
    """The stored url (with its user part) when the save shows the same one without it."""
    bare = key in URL_FIELDS
    if cleared or not isinstance(stored, str) or not split_userinfo(stored, bare)[1]:
        return value
    unchanged = not split_userinfo(value, bare)[1] and _plain(value) == _plain(stored)
    return stored if unchanged else value


def _keep(new: dict, old: dict, clear, prefix: str = '') -> dict:
    if address(new) != address(old):
        old = {}                                              # another server gets nothing that was stored
    out = dict(new)
    for key in dict.fromkeys([*new, *old]):
        low, name = str(key).lower(), f'{prefix}.{key}' if prefix else str(key)
        value, stored = out.get(key), old.get(key)
        if low in SECRET_NAMES:
            _keep_secret(out, key, old, name in clear)
        elif low in VARIABLE_NAMES:
            if key not in out and is_set(stored):             # the same server only: `old` is empty otherwise
                out[key] = stored
        elif low == HEADERS:
            _connection_headers(out, key, old, clear, name)
        elif isinstance(value, dict):
            out[key] = _keep(value, stored if isinstance(stored, dict) else {}, clear, name)
        elif isinstance(value, list) and isinstance(stored, (list, tuple)):
            out[key] = _keep_list(value, stored, clear, name)
        elif isinstance(value, str):
            out[key] = _keep_url(value, stored, low, f'{name}.userinfo' in clear)
    return out


def keep(new: dict, old: dict, clear=()) -> dict:
    """The configuration to save: *new*, with the secrets of *old* it does not replace or clear."""
    return _keep(new, old, frozenset(clear or ()))


def keep_skill(url, headers, old_url: str, old_headers: dict) -> tuple:
    """(url, headers) to save for a skill; None means "not sent" and stays so. A header that is left out is removed;
    a changed url drops the stored values."""
    moved = url is not None and _plain(url) != _plain(old_url)
    if url is not None:
        url = url if moved else _keep_url(url, old_url, 'url', False)
    stored = {} if moved else (old_headers or {})
    if headers is not None:
        headers = keep_headers(headers, stored)
    elif moved:
        headers = {}
    return url, headers

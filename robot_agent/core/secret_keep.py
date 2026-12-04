"""Saving back what an answer showed keeps the stored secrets (docs/secrets.md).

A secret that is absent or '' keeps the stored one (a url's user part and secret query too); a name in *clear* (as in ``secrets_set``) removes it; nothing
stored follows a changed server address."""
from __future__ import annotations

from ..connect.safe_url import query_url, shown_url, split_query, split_userinfo, url_identity
from .secret_views import HEADERS, URL_FIELDS, hide, is_secret, is_set

# fields that say where a secret would be sent: these names, and every name that ends in one of the others
ADDRESS_NAMES = ('port', 'provider')
ADDRESS_ENDINGS = ('url', 'urls', 'uri', 'uris', 'endpoint', 'endpoints', 'host', 'hosts')
# names of key variables, often written by hand: a save that leaves one out keeps it, '' removes it
VARIABLE_NAMES = ('api_key_env', 'token_env')


def _is_address(name: str) -> bool:
    return name in ADDRESS_NAMES or name.endswith(ADDRESS_ENDINGS)


def _addresses(value, name: str = ''):
    """(field, server) of every address inside *value*, at any depth; secrets and headers are not looked into."""
    if isinstance(value, dict):
        for child, held in value.items():
            low = str(child).lower()
            if low != HEADERS and not is_secret(low, held):
                yield from _addresses(held, low)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _addresses(item, name)
    elif _is_address(name) and is_set(value):
        yield name, url_identity(value)


def address(value) -> list:
    """Every server *value* names, in an order of its own: moving a line is no change."""
    return sorted(_addresses(value), key=repr)


def _own_address(config: dict) -> list:
    """The address fields of this level itself."""
    return address({k: v for k, v in config.items() if not isinstance(v, (dict, list, tuple))})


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


def _bare(value):
    """*value* without anything a listing hides or an editor may leave out, to compare two list items."""
    if isinstance(value, dict):
        return {k: _bare(v) for k, v in value.items()
                if is_set(v) and str(k).lower() not in (HEADERS, *VARIABLE_NAMES) and not is_secret(k, v)}
    if isinstance(value, (list, tuple)):
        return [_bare(item) for item in value]
    return shown_url(value) if isinstance(value, str) else value


def _has_server(item) -> bool:
    return any(name != 'port' for name, _ in _addresses(item))


def _pick(found: list, olds: list, position: int, same_length: bool):
    """Which of the stored items *found* (all look like the saved one) it is; None when it cannot be told."""
    if same_length and position in found:
        return position
    if found and all(olds[i] == olds[found[0]] for i in found):
        return found[0]
    return None


def _same_line(item: dict, olds: list, position: int):
    """The position of the stored server line that *item* is: same address and model, else same address."""
    here = [i for i, old in enumerate(olds) if isinstance(old, dict) and address(old) == address(item)]
    exact = [i for i in here if olds[i].get('model') == item.get('model')]
    found = exact or here
    return position if position in found else next(iter(found), None)


def _same_item(item, olds: list, position: int, same_length: bool):
    """The position of the stored item that *item* is, None for none."""
    if isinstance(item, dict) and _has_server(item):
        return _same_line(item, olds, position)
    if isinstance(item, str):
        found = [i for i, old in enumerate(olds)
                 if isinstance(old, str) and url_identity(old) == url_identity(item)]
    else:                                    # no address of its own: only an item that is otherwise identical
        found = [i for i, old in enumerate(olds) if _bare(old) == _bare(item)]
    return _pick(found, olds, position, same_length)


def _keep_item(item, stored, clear, name: str, key: str = ''):
    if isinstance(item, dict) and isinstance(stored, dict):
        return _keep(item, stored, clear, name)
    if isinstance(item, list) and isinstance(stored, (list, tuple)):
        return _keep_list(item, stored, clear, name, key)
    if isinstance(item, str):
        return _keep_url(item, stored, key, clear, name)
    return item


def _keep_list(new: list, old: list, clear, prefix: str, key: str = '') -> list:
    """*key*: the field holding the list; its items are read as that field (a url list without a scheme)."""
    out = []
    for position, item in enumerate(new):
        found = _same_item(item, old, position, len(new) == len(old))
        out.append(item if found is None else _keep_item(item, old[found], clear, f'{prefix}.{found}', key))
    return out


def _url_parts(url: str, key: str) -> set:
    """Which secrets the url holds: 'userinfo', 'query'."""
    parts = {'userinfo'} if split_userinfo(url, bare=key in URL_FIELDS)[1] else set()
    if query_url(url, key) and split_query(url)[1]:
        parts.add('query')
    return parts


def _keep_url(value: str, stored, key: str, clear=(), name: str = '') -> str:
    """The stored url (with its secrets that are not cleared) when the save shows the same one without them."""
    if not isinstance(stored, str) or _url_parts(value, key) or url_identity(value) != url_identity(stored):
        return value
    held = _url_parts(stored, key)
    cleared = {part for part in held if f'{name}.{part}' in clear}
    if held == cleared:
        return value
    if 'userinfo' in cleared:
        stored = split_userinfo(stored, bare=key in URL_FIELDS)[0]
    return split_query(stored)[0] if 'query' in cleared else stored


def _keep_child(value, stored, moved: bool, clear, name: str, key: str):
    """A nested section or list. One that names no server itself shares the fate of the level above."""
    if moved and not address(value) and not address(stored):
        stored = None
    if isinstance(value, dict):
        return _keep(value, stored if isinstance(stored, dict) else {}, clear, name)
    return _keep_list(value, stored if isinstance(stored, (list, tuple)) else [], clear, name, key)


def _keep(new: dict, old: dict, clear, prefix: str = '') -> dict:
    if _own_address(new) != _own_address(old):
        old = {}                                              # another server gets nothing that was stored
    moved = address(new) != address(old)                      # a server somewhere inside or beside changed
    beside = {} if moved else old                             # ... then this level's secrets are not kept
    out = dict(new)
    for key in dict.fromkeys([*new, *old]):
        low, name = str(key).lower(), f'{prefix}.{key}' if prefix else str(key)
        value, stored = out.get(key), old.get(key)
        if low != HEADERS and is_secret(low, value if is_set(value) else stored):
            _keep_secret(out, key, beside, name in clear)
        elif low in VARIABLE_NAMES:
            if key not in out and is_set(beside.get(key)):    # the same server only
                out[key] = beside[key]
        elif low == HEADERS:
            _connection_headers(out, key, beside, clear, name)
        elif isinstance(value, (dict, list)):
            out[key] = _keep_child(value, stored, moved, clear, name, low)
        elif isinstance(value, str):
            out[key] = _keep_url(value, stored, low, clear, name)
    return out


def keep(new: dict, old: dict, clear=()) -> dict:
    """The configuration to save: *new*, with the secrets of *old* it does not replace or clear."""
    return _keep(new, old, frozenset(clear or ()))


def keep_skill(url, headers, old_url: str, old_headers: dict) -> tuple:
    """(url, headers) to save for a skill; None means "not sent" and stays so. A header that is left out is removed;
    a changed url drops the stored values."""
    moved = url is not None and url_identity(url) != url_identity(old_url)
    if url is not None:
        url = url if moved else _keep_url(url, old_url, 'url')
    stored = {} if moved else (old_headers or {})
    if headers is not None:
        headers = keep_headers(headers, stored)
    elif moved:
        headers = {}
    return url, headers


def _holds(config, name: str) -> bool:
    """Is the section or item that held the secret *name* still in *config*?"""
    parts = name.split('.')
    inner = len(parts) > 1 and (parts[-1] in ('userinfo', 'query') or parts[-2].lower() == HEADERS)
    for part in parts[:-2 if inner else -1]:
        if isinstance(config, dict) and part in config:
            config = config[part]
        elif isinstance(config, (list, tuple)) and part.isdigit() and int(part) < len(config):
            config = config[int(part)]
        else:
            return False
    return True


def lost_secrets(before, after) -> list:
    """The names of the secrets of *before* that *after* no longer holds although what held them is still there."""
    kept = set(hide(after)[1])
    return [name for name in hide(before)[1] if name not in kept and _holds(after, name)]

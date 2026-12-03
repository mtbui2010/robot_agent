"""``SERVER_CONFIGS``: which model a robot uses, on which AI-server connection, by role (docs/server_warmup.md).

``{'<role>': {'kind': 'visions' | 'vlas' | 'vlms', 'connection': '<id>', 'model': '<name>'}}``. A skill names the role,
never the model or the address: :func:`server_role` gives it both. The robot declares the roles; the core has none.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .. import skill_configs

KINDS = ('visions', 'vlas', 'vlms')                   # the connection kinds a role may name
SHAPE = "{'kind': 'visions' | 'vlas' | 'vlms', 'connection': '<id>', 'model': '<name>'}"


class ServerRoleError(ValueError):
    """A declared role cannot be used; the message names the role and says why."""


@dataclass(frozen=True)
class ServerRole:
    """One usable role of ``SERVER_CONFIGS``."""
    role: str
    kind: str                       # 'visions' | 'vlas' | 'vlms'
    connection: str                 # connection id
    model: str                      # the model name to ask for
    pool: Any = None                # connect.pool.ServerPool of the connection (visions / vlms)
    url: str = ''                   # the connection's url (vlas: an 'http' connection, no pool)


def _error(role: str, why: str) -> ServerRoleError:
    return ServerRoleError(f"SERVER_CONFIGS role '{role}': {why}")


def declared_roles() -> dict:
    """The raw ``{role: entry}`` group as it is now (the site's edit, else the robot's ``configs/tasks.py``)."""
    try:
        return dict(skill_configs.SERVER_CONFIGS.items())
    except (AttributeError, TypeError, ValueError):
        raise ServerRoleError(f'SERVER_CONFIGS must be a dict {{role: {SHAPE}}}') from None


def check_entry(role: str, entry: Any) -> None:
    """Raise ServerRoleError when ``entry`` is not a well-formed role."""
    if not isinstance(entry, dict):
        raise _error(role, f'the entry must be {SHAPE}')
    if entry.get('kind') not in KINDS:
        raise _error(role, f"kind {entry.get('kind')!r} is not one of {', '.join(KINDS)}")
    for key in ('connection', 'model'):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise _error(role, f'{key} is missing (a non-empty text)')


def resolve_role(role: str, entry: Any, devices: Any) -> ServerRole:
    """``entry`` looked up in the connections of ``devices`` (the DeviceManager)."""
    check_entry(role, entry)
    kind, cid, model = entry['kind'], entry['connection'].strip(), entry['model'].strip()
    if kind == 'vlas':                                          # no pool: a plain connection with a url
        return ServerRole(role, kind, cid, model, url=_saved_url(role, cid, devices))
    return ServerRole(role, kind, cid, model, pool=_pool_of(role, kind, cid, devices))


def _saved_url(role: str, cid: str, devices: Any) -> str:
    saved = devices.saved_connect(cid)                          # as saved: connected or not
    if saved is None:
        raise _error(role, f"unknown connection '{cid}' (add it in the Connections panel)")
    url = str((saved.get('config') or {}).get('url') or '').strip().rstrip('/')
    if not url:
        raise _error(role, f"connection '{cid}' has no url")
    return url


def _pool_of(role: str, kind: str, cid: str, devices: Any) -> Any:
    found = next(((k, pool) for k, c, pool in devices.pools() if c == cid), None)
    if found is None:
        raise _error(role, f"unknown connection '{cid}' (not a {kind} connection of this location)")
    if found[0] != kind:
        raise _error(role, f"connection '{cid}' is a {found[0]} connection, not {kind}")
    if not found[1].enabled():
        raise _error(role, f"connection '{cid}' has no enabled server")
    return found[1]


def server_role(role: str, kind: Optional[str] = None) -> Optional[ServerRole]:
    """The skills' look-up: ``server_role(role, kind=None) -> ServerRole | None``.

    None: the role is not declared (the robot works as without it). ServerRoleError: it is declared but cannot be
    used, or is not of ``kind``; report it, never fall back silently. Use ``.model`` with ``.pool`` (visions:
    ``connect.pool.PoolProxy(pool).predict(model=...)``) or with ``.url`` (vlas). Of a vlms role, ``pool.chat`` asks
    each server for the model written in the CONNECTION, not for ``.model``."""
    roles = declared_roles()
    if role not in roles:
        return None
    check_entry(role, roles[role])
    if kind is not None and roles[role]['kind'] != kind:        # before the look-up: say what the skill needs
        raise _error(role, f"is of kind {roles[role]['kind']}, the skill needs {kind}")
    from ..state import current
    return resolve_role(role, roles[role], current().dm)


__all__ = ['KINDS', 'ServerRole', 'ServerRoleError', 'declared_roles', 'check_entry', 'resolve_role', 'server_role']

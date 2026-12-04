"""The secret rules of a connection save (docs/secrets.md): kept secrets, the token of an HTTP connection, what a
save warns about."""
from __future__ import annotations

import os
from typing import Any, Optional

from ..connect import key_names
from .secret_keep import keep


def with_stored(entry: Any, conn_type: str, config: dict, clear=()) -> dict:
    """*config* as it is to be saved over *entry* (None, or of another type: nothing is stored to keep)."""
    if entry is None or entry.type != conn_type:
        return config
    if conn_type == 'llm' and config.get('name') != entry.config.get('name'):
        return config                    # `name` is the backend: another vendor gets nothing that was stored
    return keep(config, entry.config, clear)


def http_token(config: dict) -> Optional[str]:
    """The bearer token of an HTTP connection: ``token``, else the variable ``token_env`` names. A vendor's key is
    sent only to that vendor (ValueError otherwise)."""
    if config.get('token'):
        return config['token']
    name = config.get('token_env')
    if not name:
        return None
    why = key_names.vendor_refusal(str(name), str(config.get('url') or ''))
    if why:
        raise ValueError(f'token_env: {why}')
    return os.getenv(name)


def key_warning(entry: Any) -> str:
    """Why a saved AI connection does not send a line's key ('' when every line may)."""
    pool = getattr(entry, 'pool', None)
    if pool is None:
        return ''
    from ..connect.pool import key_refusal         # lazy: the pool loads the HTTP stack
    refused = (key_refusal(pool.kind, line) for line in pool.servers)
    return next(filter(None, refused), '')

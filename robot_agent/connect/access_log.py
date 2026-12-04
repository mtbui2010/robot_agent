"""The web server's logs hold no secret: no query string, no header, no url secret inside a path (docs/secrets.md)."""
from __future__ import annotations

import logging
import re
from urllib.parse import unquote

from .safe_url import hide_in_text

_HIDDEN = '<hidden>'
_QUERY = re.compile(r'\?[^\s"\']+')               # a query string inside a message that has no arguments
_SECRET_HEADERS = ('authorization', 'proxy-authorization', 'cookie', 'set-cookie', 'x-api-key', 'x-goog-api-key')
_WIRE_DUMPS = ('< ', '> ', '= ')          # websockets prints request lines and headers so, at debug level
_UNLOGGED = ('headers', 'query_string', 'body', 'bytes', 'text')          # of an ASGI scope or message
# the loggers that see requests: uvicorn's access, error (websocket lines) and trace logs, urllib3's retry warnings
LOGGERS = ('uvicorn.access', 'uvicorn.error', 'uvicorn.asgi', 'urllib3.connectionpool')


def _safe_path(path: str) -> str:
    """A request path without its query string; a secret url written into the path itself is hidden too."""
    head, mark, _ = path.partition('?')
    decoded = unquote(head)
    cleaned = hide_in_text(decoded)
    head = cleaned if cleaned != decoded else head
    return f'{head}?{_HIDDEN}' if mark else head


def _safe(value):
    if isinstance(value, str):
        return _safe_path(value) if value.startswith('/') else hide_in_text(value)
    if isinstance(value, dict):                   # the ASGI scope or message of a trace line
        return {key: _HIDDEN if key in _UNLOGGED else _safe(held) for key, held in value.items()}
    if isinstance(value, bytes):
        return _safe(value.decode('latin-1')).encode('latin-1', 'replace')
    if isinstance(value, (list, tuple)):
        return type(value)(_safe_item(item) for item in value) if type(value) in (list, tuple) else value
    if isinstance(value, Exception):
        return hide_in_text(value)
    return value


def _safe_item(item):
    """An item of a list; a (header name, value) pair of a secret header loses its value."""
    if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], (str, bytes)):
        name = item[0].decode('latin-1') if isinstance(item[0], bytes) else item[0]
        if name.lower() in _SECRET_HEADERS:
            return item[0], _HIDDEN
    return _safe(item)


def _safe_message(message):
    """A message without arguments is the whole line: no url secret and no query string stays."""
    if not isinstance(message, (str, bytes, Exception, list, tuple, dict)):
        return message
    if isinstance(message, bytes):
        message = message.decode('latin-1')
    if isinstance(message, (str, Exception)):
        return _QUERY.sub(f'?{_HIDDEN}', hide_in_text(message))
    return _safe(message)


class _HideSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno <= logging.DEBUG and str(record.msg).startswith(_WIRE_DUMPS):
            return False
        if isinstance(record.args, dict):
            record.args = _safe(record.args)
        elif record.args:
            record.args = tuple(_safe(arg) for arg in record.args)
        else:
            record.msg = _safe_message(record.msg)
        return True


_FILTER = _HideSecrets()


def install() -> None:
    """Idempotent. Logger filters stay when the server sets up its handlers afterwards."""
    for name in LOGGERS:
        logging.getLogger(name).addFilter(_FILTER)

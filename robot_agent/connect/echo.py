"""A server or library may quote what it was sent. Nothing that was sent as a secret stays in an error: not in the
reply, the exception or what is made of them (docs/secrets.md)."""
from __future__ import annotations

import base64
import contextlib
import json

import requests

from .safe_url import hide_in_text, url_secrets

# headers that never hold a secret; every other header that was sent is treated as one
_PLAIN_HEADERS = frozenset(('user-agent', 'accept', 'accept-encoding', 'connection', 'content-type', 'content-length',
                            'host', 'transfer-encoding', 'referer', 'anthropic-version'))
_SHORTEST_SECRET = 4                              # shorter values would blank ordinary words


def _header_parts(name: str, value: str) -> list:
    """The header value and the parts a server may quote on their own."""
    parts = [value, *value.split()[1:]]                       # 'Bearer abc' may be echoed as 'abc'
    if name == 'cookie':
        parts += [pair.partition('=')[2].strip() for pair in value.split(';')]
    if name == 'authorization' and value.startswith('Basic '):
        with contextlib.suppress(ValueError):
            pair = base64.b64decode(value[6:]).decode('utf-8', 'replace')
            parts += [pair, pair.partition(':')[2]]
    return parts


def sent_secrets(headers, url: str = '') -> list:
    """Every secret of a request: its header values and its url's user part and query."""
    found = list(url_secrets(url or ''))
    for name, value in (headers or {}).items():
        low = str(name).lower()
        if low not in _PLAIN_HEADERS:
            found += _header_parts(low, value.decode('latin-1') if isinstance(value, bytes) else str(value))
    found += [json.dumps(text)[1:-1] for text in found]       # as a JSON body writes it
    return sorted({text for text in found if len(text) >= _SHORTEST_SECRET}, key=len, reverse=True)


def clear(value, secrets):
    """Every text inside *value* without the *secrets* and without url secrets."""
    if isinstance(value, dict):
        return {key: clear(held, secrets) for key, held in value.items()}
    if isinstance(value, list):
        return [clear(item, secrets) for item in value]
    return hide_in_text(value, secrets) if isinstance(value, str) else value


def _is_error(answer) -> bool:
    return isinstance(answer, dict) and (bool(answer.get('error'))
                                         or any(answer.get(key) is False for key in ('isdone', 'ok', 'success')))


def clear_error_answer(answer, secrets):
    """A decoded answer that reports a failure without the *secrets*; any other one as it is."""
    return clear(answer, secrets) if _is_error(answer) else answer


def clear_error_reply(reply):
    """An HTTP error reply with what the request sent as a secret taken out of its body, url, reason and headers."""
    if reply.status_code < 400 or reply.request is None:
        return reply
    secrets = sent_secrets(reply.request.headers, reply.request.url)
    body = reply.content or b''
    for secret in secrets:
        body = body.replace(secret.encode(), b'****')
    reply._content = body
    reply.url = hide_in_text(reply.url, secrets)
    if reply.reason:
        reason = reply.reason.decode('latin-1') if isinstance(reply.reason, bytes) else reply.reason
        reply.reason = hide_in_text(reason, secrets)
    for name in list(reply.headers):
        reply.headers[name] = hide_in_text(reply.headers[name], secrets)
    return reply


def error_text(error: Exception, secrets=()) -> str:
    """The message of *error* without secrets. A header that cannot be sent is quoted escaped: it is not repeated."""
    if isinstance(error, requests.exceptions.InvalidHeader):
        return 'a header value cannot be sent (check for line breaks or blanks)'
    return hide_in_text(error, secrets)


@contextlib.contextmanager
def without_key(key: str):
    """For a vendor SDK call: an error that quotes *key* or a url secret is replaced; any other passes unchanged."""
    try:
        yield
    except Exception as e:
        text = hide_in_text(e, [key] if key else [])
        if text == str(e):
            raise
        raise RuntimeError(f'{type(e).__name__}: {text}') from None

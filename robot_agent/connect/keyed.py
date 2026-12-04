"""A request that carries a key follows no redirect: another host would be sent the key."""
from __future__ import annotations

import requests


class RedirectRefused(requests.RequestException):
    """A keyed request was answered with a redirect. The message holds neither the key nor the target."""


def without_redirect(send, url: str, **kwargs):
    """``send(url, **kwargs)`` (``requests.get``, ``session.post``, ...) that refuses a redirect."""
    reply = send(url, allow_redirects=False, **kwargs)
    if 300 <= reply.status_code < 400:        # raise_for_status() lets a 3xx pass
        raise RedirectRefused(f'HTTP {reply.status_code}: redirect refused for a request with a key '
                              "(set the server's final url)")
    return reply

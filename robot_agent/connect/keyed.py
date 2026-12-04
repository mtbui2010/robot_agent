"""Requests that carry a secret. One with a cloud key follows no redirect (:func:`without_redirect`); an HTTP
connection or skill with a token or header follows one only to the same server (:class:`SameOriginSession`)."""
from __future__ import annotations

import ipaddress
import logging
from urllib.parse import urljoin, urlparse

import requests
from requests.utils import requote_uri
from urllib3.util import parse_url

from .echo import clear_error_reply
from .safe_url import split_query, split_userinfo

_PORTS = {'http': 80, 'https': 443}
logger = logging.getLogger(__name__)


class RedirectRefused(requests.RequestException):
    """A keyed request was answered with a redirect. The message holds neither the key nor the target."""


def without_redirect(send, url: str, **kwargs):
    """``send(url, **kwargs)`` (``requests.get``, ``session.post``, ...) that refuses a redirect."""
    reply = send(url, allow_redirects=False, **kwargs)
    if 300 <= reply.status_code < 400:        # raise_for_status() lets a 3xx pass
        raise RedirectRefused(f'HTTP {reply.status_code}: redirect refused for a request with a key '
                              "(set the server's final url)")
    return clear_error_reply(reply)


def _origin(url: str) -> tuple:
    """(scheme, host, port) as urllib3, which opens the connection, reads them."""
    parts = parse_url(url)
    scheme = (parts.scheme or '').lower()
    return scheme, (parts.host or '').lower(), parts.port or _PORTS.get(scheme)


def _same_origin(asked: str, target: str) -> bool:
    """Is the redirect *target* of *asked* the same scheme, host and port? Built as ``requests`` builds it."""
    try:
        if target.startswith('//'):
            target = f'{urlparse(asked).scheme}:{target}'
        parsed = urlparse(target)
        final = requote_uri(parsed.geturl())
        if not parsed.netloc:
            final = urljoin(asked, final)
        return _origin(asked) == _origin(final)
    except ValueError:
        return False


class SameOriginSession(requests.Session):
    """A session whose redirects stay on the server that was asked; an error reply holds nothing it was sent."""

    def send(self, request, **kwargs):
        return clear_error_reply(super().send(request, **kwargs))

    def get_redirect_target(self, resp):
        target = super().get_redirect_target(resp)
        if target is not None and not _same_origin(resp.url, target):
            raise RedirectRefused(f'HTTP {resp.status_code}: redirect to another server refused for a request with '
                                  'a token or header (set the final url)')
        return target


def carries_secret(url: str, headers=None, token=None) -> bool:
    return bool(token or headers or split_userinfo(url or '')[1] or split_query(url or '')[1])


def _loopback(host: str) -> bool:
    try:
        return host == 'localhost' or ipaddress.ip_address(host.strip('[]')).is_loopback
    except ValueError:
        return False


def warn_plain_http(url: str, who: str) -> None:
    """Plain http stays allowed (a local network), but a secret sent over it is said in the log (never the url)."""
    try:
        scheme, host, _ = _origin(url or '')
    except ValueError:
        return
    if scheme == 'http' and not _loopback(host):
        logger.warning('%s: a token or header is sent over plain http (not encrypted)', who)

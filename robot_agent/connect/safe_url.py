"""Urls without their ``user:password@`` part, for everything that is shown, logged or recorded."""
from __future__ import annotations

import re

# The user part, to hide it: all that stands before the last '@' ahead of '/', '?' or '#'. A backslash in it does not
# stop this (it may be part of a password); `url_identity` is what decides which server a url names.
_WHOLE = re.compile(r'^(\s*(?:[A-Za-z][A-Za-z0-9+.-]*:)?//)([^/?#]*)@')
_BARE = re.compile(r'^(\s*)([^/?#\s]*)@')                   # a 'host' field: no scheme
_UNCLEAR = re.compile(r'[\\\x00-\x20\x7f]')                  # not for a server that is sent a key
_IN_TEXT = re.compile(r'([A-Za-z][A-Za-z0-9+.-]*://)([^/?#\s\'"]*)@')


def split_userinfo(url: str, bare: bool = False) -> tuple:
    """(*url* without its user part, that part or ''). *bare*: also read an address written without a scheme."""
    match = _WHOLE.match(url) or (_BARE.match(url) if bare and '//' not in url else None)
    if match is None:
        return url, ''
    return match.group(1) + url[match.end():], match.group(2)


def hide_in_text(text: str, secrets=()) -> str:
    """*text* without the user part of any url and without any of the *secrets*."""
    text = _IN_TEXT.sub(r'\1', str(text))
    for secret in sorted(secrets, key=len, reverse=True):       # a longer one first: it may contain a shorter
        text = text.replace(secret, '****')
    return text


def is_unclear(url: str) -> bool:
    """Has *url* a character (backslash, space, control) that URL parsers do not agree on?"""
    return bool(_UNCLEAR.search(url))


def url_identity(value) -> tuple:
    """Equal for two urls (or hosts, ports) that name the same server and path; the user part and blanks at the ends do
    not count. One with a backslash (parsers disagree on it) or an unreadable one equals only itself, as typed."""
    from urllib3.util import parse_url                  # lazy: the parser the request itself uses
    typed = str(value if value is not None else '')
    if '\\' in typed:
        return 'as typed', typed
    text = typed.strip()
    try:
        parts = parse_url(text) if text else None
    except ValueError:
        return 'as typed', typed
    shown = split_userinfo(text, bare=True)[0].rstrip('/')
    server = (parts.scheme, parts.host, parts.port) if parts else (None, None, None)
    return ('read', shown, *map(str, server))


def backslash_refusal(url: str, secret: bool) -> str:
    """'' unless *url* has a backslash and is sent a secret (a token, a header, or what looks like a user part)."""
    url = str(url or '')
    if '\\' in url and (secret or '@' in url):
        return 'url: a backslash is not allowed in a url with a token, header or password'
    return ''

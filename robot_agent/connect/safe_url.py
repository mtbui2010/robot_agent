"""Urls without their ``user:password@`` part and without the secrets of their query, for everything that is shown,
logged or recorded."""
from __future__ import annotations

import re
from urllib.parse import unquote_plus

# The user part, to hide it: all that stands before the last '@' ahead of '/', '?' or '#'. A backslash in it does not
# stop this (it may be part of a password); `url_identity` is what decides which server a url names.
_WHOLE = re.compile(r'^(\s*(?:[A-Za-z][A-Za-z0-9+.-]*:)?//)([^/?#]*)@')
_BARE = re.compile(r'^(\s*)([^/?#\s]*)@')                   # a 'host' field: no scheme
_UNCLEAR = re.compile(r'[\\\x00-\x20\x7f]')                  # not for a server that is sent a key
_IN_TEXT = re.compile(r'([A-Za-z][A-Za-z0-9+.-]*://)([^/?#\s\'"]*)@')
_PAIR_IN_TEXT = re.compile(r'([?&#])([^=&#?\s\'"<>]+)=([^&#\s\'"<>]+)')
_URL_START = re.compile(r'^\s*(?:(?:[A-Za-z][A-Za-z0-9+.-]*:)?//|/)')
# a query parameter is a secret when its name (lower case, '-' as '_') ends so ...
_QUERY_ENDINGS = ('token', 'secret', 'password', 'passwd', 'pwd', 'apikey', 'secretkey', 'privatekey', 'accesskey',
                  'accesskeyid', 'signature', 'credential')
# ... or is, or ends with '_' and, one of these words
_QUERY_WORDS = ('key', 'sig', 'auth', 'authorization', 'jwt')
# a field of these names (or endings) holds an address even without '//' or '/' at its start
_ADDRESS_FIELDS = ('url', 'urls', 'uri', 'uris', 'endpoint', 'endpoints', 'host', 'hosts', 'path')


def split_userinfo(url: str, bare: bool = False) -> tuple:
    """(*url* without its user part, that part or ''). *bare*: also read an address written without a scheme."""
    match = _WHOLE.match(url) or (_BARE.match(url) if bare and '//' not in url else None)
    if match is None:
        return url, ''
    return match.group(1) + url[match.end():], match.group(2)


def is_query_secret(name: str) -> bool:
    low = unquote_plus(str(name)).strip().lower().replace('-', '_')
    return low.endswith(_QUERY_ENDINGS) or any(low == word or low.endswith(f'_{word}') for word in _QUERY_WORDS)


def split_query(url: str) -> tuple:
    """(*url* without its secret query parameters, the values of those that are set)."""
    head, mark, rest = url.partition('?')
    if not mark:
        return url, []
    query, hash_mark, fragment = rest.partition('#')
    kept, values = [], []
    for pair in query.split('&'):
        name, _, value = pair.partition('=')
        if not is_query_secret(name):
            kept.append(pair)
        elif value:
            values.append(value)
    return head + ('?' + '&'.join(kept) if kept else '') + hash_mark + fragment, values


def query_url(value: str, field: str = '') -> bool:
    """Is *value* of *field* read as a url whose query may hold a secret? (Free text, as code, is not.)"""
    address = str(field).lower().endswith(_ADDRESS_FIELDS) or bool(_URL_START.match(value))
    return address and '\n' not in value.strip()


def shown_url(url: str, bare: bool = False) -> str:
    """*url* as it may be shown or logged."""
    shown = split_userinfo(url, bare)[0]
    without, values = split_query(shown)
    return without if values else shown


def url_secrets(url: str, bare: bool = False) -> list:
    """Every secret string in *url*: the user part, the password, the query values (also decoded)."""
    user = split_userinfo(url, bare)[1]
    values = split_query(url)[1]
    return [text for text in [user, user.partition(':')[2], *values, *map(unquote_plus, values)] if text]


def _hide_pair(match) -> str:
    mark, name, _ = match.groups()
    return f'{mark}{name}=****' if is_query_secret(name) else match.group(0)


def hide_in_text(text: str, secrets=()) -> str:
    """*text* without the user part of any url, without secret query values and without any of the *secrets*."""
    text = _PAIR_IN_TEXT.sub(_hide_pair, _IN_TEXT.sub(r'\1', str(text)))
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
    shown = split_query(split_userinfo(text, bare=True)[0])[0].rstrip('/')      # a secret is not the server
    server = (parts.scheme, parts.host, parts.port) if parts else (None, None, None)
    return ('read', shown, *map(str, server))


def backslash_refusal(url: str, secret: bool) -> str:
    """'' unless *url* has a backslash and is sent a secret (a token, a header, a secret query parameter, or what looks
    like a user part)."""
    url = str(url or '')
    if '\\' in url and (secret or '@' in url or split_query(url)[1]):
        return 'url: a backslash is not allowed in a url with a token, header or password'
    return ''

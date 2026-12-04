"""Urls without their ``user:password@`` part, for everything that is shown, logged or recorded."""
from __future__ import annotations

import re

# the user part is everything of the address (before the path) up to its last '@'
_WHOLE = re.compile(r'^(\s*(?:[A-Za-z][A-Za-z0-9+.-]*:)?//)([^/?#]*)@')
_BARE = re.compile(r'^(\s*)([^/?#\s]*)@')                    # a 'host' field: no scheme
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

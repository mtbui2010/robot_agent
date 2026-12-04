"""An error message names the field, never the value that was typed into it (docs/secrets.md)."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from ..connect.safe_url import hide_in_text, shown_url, split_userinfo, url_secrets

_SHORT = 3                       # a shorter value is replaced only where it is quoted: it hides inside words


def _spellings(value: str) -> set:
    """The value and, of a url, the parts an HTTP library quotes on their own."""
    found = {value, value.rstrip('/'), split_userinfo(value)[0].rstrip('/'), shown_url(value).rstrip('/')}
    if '://' in value:
        try:
            parts = urlsplit(value)
            found.update([parts.netloc, parts.hostname or '', str(parts.port or ''), parts.path.strip('/')])
            found.update(split_userinfo(value)[1].split(':'))
            found.update(url_secrets(value))
        except ValueError:
            pass
    return {text for text in found if text}


def _typed(value, field: str):
    """Every (spelling, field name) of the values inside *value*."""
    if isinstance(value, dict):
        for key, held in value.items():
            yield from _typed(held, str(field if field == 'headers' else key))
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _typed(item, field)
    elif value is not None and not isinstance(value, bool):
        for text in _spellings(str(value)):
            yield text, field


def _pattern(value: str) -> str:
    if len(value) < _SHORT:
        return rf'(?<=[\'"]){re.escape(value)}(?=[\'"])'
    return rf'(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])'


def without_typed(text: str, typed: dict) -> str:
    """*text* with every typed value of *typed* replaced by ``<field>``."""
    found = dict(_typed(typed, ''))
    if not text or not found:
        return text
    text = hide_in_text(text)
    longest = sorted(found, key=len, reverse=True)
    one = re.compile('|'.join(f'(?:{_pattern(value)})' for value in longest))     # one pass: no <field> is reread
    return one.sub(lambda match: f'<{found.get(match.group(0), "value")}>', text)

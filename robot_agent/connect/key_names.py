"""Which environment variables may be sent as a key, and where a vendor's key may go (docs/secrets.md)."""
from __future__ import annotations

import os
import re
from urllib.parse import urlsplit

from .safe_url import is_unclear

# the machine's own list of further names; no .env of a site and no API call sets it (core/env_file.py)
NAMES_VARIABLE = 'AI_KEY_NAMES'
_VENDOR_GEMINI = 'generativelanguage.googleapis.com'
VENDOR_HOSTS = {'OPENAI_API_KEY': 'api.openai.com', 'ANTHROPIC_API_KEY': 'api.anthropic.com',
                'GEMINI_API_KEY': _VENDOR_GEMINI, 'GOOGLE_API_KEY': _VENDOR_GEMINI}
_ALWAYS = (*VENDOR_HOSTS, 'WHISPER_API_KEY')
_AI_NAME = re.compile(r'AI_(?:[A-Z0-9_]*_)?(?:KEY|TOKEN)')
# short enough to survive the 160 characters a pool keeps of an error (connect/pool.py _short)
NOT_ALLOWED = ('api_key_env: not an allowed key variable (use a vendor key, WHISPER_API_KEY, AI_*_KEY / _TOKEN, or '
               'list it in AI_KEY_NAMES on the robot)')
VENDOR_ONLY = ("a vendor's key goes only to that vendor's https address: for this server use an AI_*_KEY variable "
               '(or one in AI_KEY_NAMES)')


def listed() -> frozenset:
    """The further names this machine allows."""
    return frozenset(filter(None, re.split(r'[\s,;]+', os.environ.get(NAMES_VARIABLE, ''))))


def allowed(name: str) -> bool:
    """May the variable *name* be used as a key at all?"""
    if name == NAMES_VARIABLE:
        return False
    return name in _ALWAYS or bool(_AI_NAME.fullmatch(name)) or name in listed()


def _is_official(url: str, host: str) -> bool:
    """https to exactly *host*: no user part, other port or backslash (HTTP libraries disagree on those)."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        return False
    plain = '@' not in parts.netloc and not is_unclear(url)
    return plain and parts.scheme == 'https' and parts.hostname == host and port in (None, 443)


def vendor_refusal(name: str, url: str) -> str:
    """'' unless *name* is a vendor's key and *url* is not that vendor's address."""
    host = VENDOR_HOSTS.get(name)
    return VENDOR_ONLY if host and not _is_official(url, host) else ''


def refusal(name: str, url: str) -> str:
    """Why the key in the variable *name* may not be sent to *url*; '' when it may."""
    if is_unclear(url):
        return 'url: a server that is sent a key needs a url without backslash or spaces'
    return vendor_refusal(name, url) if allowed(name) else NOT_ALLOWED

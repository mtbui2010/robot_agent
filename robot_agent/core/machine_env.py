"""Variables only the machine's own environment may set, never a site's ``.env`` (docs/secrets.md).

They say where a request (with its key) goes and whom it trusts: a vendor's server address, a proxy, a CA bundle.
"""
from __future__ import annotations

import re

# read by HTTP libraries in lower case too: compared in upper case
_NETWORK = frozenset(('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY', 'REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE',
                      'SSL_CERT_FILE', 'SSL_CERT_DIR'))
# <vendor>[_...]_BASE_URL and its other spellings
_VENDOR_ADDRESS = re.compile(r'(?:OPENAI|ANTHROPIC|GEMINI|GOOGLE|AZURE|WHISPER)_(?:[A-Z0-9_]*_)?'
                             r'(?:BASE_URL|API_BASE|API_URL|ENDPOINT)')


def machine_only(name: str) -> bool:
    """Is *name* a variable that a site's ``.env`` may not set?"""
    upper = str(name).upper()
    return upper in _NETWORK or bool(_VENDOR_ADDRESS.fullmatch(upper))

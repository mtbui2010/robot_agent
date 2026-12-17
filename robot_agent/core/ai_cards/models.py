"""The models a server offers, for the dashboard's model picker and the warning of a save. Nothing is downloaded."""
from __future__ import annotations

from urllib.parse import urlsplit

import requests

from ...connect.pool import CLOUD

TIMEOUT = (3.0, 5.0)                                       # connect, answer: a picker must not hang
NOT_DOWNLOADED = 'not_downloaded'


def url_error(url: str) -> str:
    """'' when *url* is a server's address (``http://host[:port]``), else why not."""
    try:
        parts = urlsplit(str(url))
        parts.port                                          # raises on a port that is not a number
    except ValueError:
        return 'url is not a valid url: use http://host:port'
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.query or parts.fragment:
        return 'url must be a url like http://host:port'
    return ''


def listable(kind: str, provider: str = '') -> bool:
    """Speech servers and cloud APIs have no list: the name is typed."""
    return kind in ('visions', 'vlas') or (kind == 'vlms' and (provider or 'ollama') not in CLOUD)


def _rows(kind: str, data) -> list:
    if kind == 'vlms':                                      # Ollama /api/tags
        return [{'name': m['name']} for m in (data or {}).get('models', [])]
    if kind == 'visions':                                   # visionserve /api/models: every model and its state
        return [{'name': m['name'], **({'state': m['state']} if m.get('state') else {})} for m in data or []]
    items = data.get('data', data.get('models', [])) if isinstance(data, dict) else data
    # OpenAI-style lists name a model by `id`; Ollama-style by `name`; vlaserve (/v1/models) by `model`
    return [{'name': m if isinstance(m, str) else m.get('id') or m.get('name') or m.get('model')} for m in items or []]


def server_models(kind: str, url: str, provider: str = '') -> dict:
    """``{listable, models: [{name, state?}], error}`` of one server."""
    if not listable(kind, provider):
        return {'listable': False, 'models': [], 'error': ''}
    error = url_error(url)
    if error:
        return {'listable': True, 'models': [], 'error': error}
    path = {'vlms': '/api/tags', 'visions': '/api/models', 'vlas': '/v1/models'}[kind]
    try:
        # a redirect could lead anywhere: the address asked for is the only one called
        reply = requests.get(url.rstrip('/') + path, timeout=TIMEOUT, allow_redirects=False)
        reply.raise_for_status()
        return {'listable': True, 'models': _rows(kind, reply.json()), 'error': ''}
    except requests.ConnectionError:
        return {'listable': True, 'models': [], 'error': 'url: the server cannot be reached'}
    except requests.HTTPError as e:                         # the exception's own text repeats the url
        status = getattr(e.response, 'status_code', '?')
        return {'listable': True, 'models': [], 'error': f'url: the server answered HTTP {status}'}
    except Exception as e:                                  # noqa: BLE001 - any odd answer is a message
        error = f'url: no model list from the server ({type(e).__name__})'
        return {'listable': True, 'models': [], 'error': error}


def _same_model(wanted: str, name: str) -> bool:
    return wanted == name or f'{wanted}:latest' == name


def line_warning(kind: str, line: dict) -> str:
    """What to tell the user after saving *line*: its server does not answer, or does not hold its model yet."""
    model, url = str(line.get('model') or ''), str(line.get('url') or '')
    if not line.get('enabled', True) or not url or kind == 'vlas' or not listable(kind, line.get('provider', '')):
        return ''                                           # a VLA server lists loaded models only
    got = server_models(kind, url, line.get('provider', ''))
    if got['error']:
        return got['error']
    if not model or not got['models']:
        return ''
    found = next((m for m in got['models'] if _same_model(model, m['name'])), None)
    if found is None or found.get('state') == NOT_DOWNLOADED:
        return 'model: not downloaded on its server (nothing is downloaded from here)'
    return ''

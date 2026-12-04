"""The call of an external (HTTP) skill. With a header or url password its redirects stay on the same server, and no
message of a failure holds one of them (docs/secrets.md)."""
from __future__ import annotations

import logging
import traceback

import requests

from ..connect.echo import clear_error_answer, error_text, sent_secrets
from ..connect.keyed import SameOriginSession, carries_secret, warn_plain_http
from ..connect.safe_url import backslash_refusal, shown_url
from ..logging_config import debug_response_enabled
from .secret_views import scrub, secret_values

logger = logging.getLogger('robot_agent.core.skill_registry')      # the logger these messages always had


def _send(skill, params: dict):
    method = (skill.method or 'POST').upper()
    request = {'method': method, 'url': skill.url,
               'json': params if method in ('POST', 'PUT', 'PATCH') else None,
               'params': params if method == 'GET' else None,
               'headers': skill.headers or {}, 'timeout': skill.timeout or 30.0}
    if not carries_secret(skill.url, skill.headers):
        return requests.request(**request)
    warn_plain_http(skill.url, f"skill '{skill.name}'")
    with SameOriginSession() as session:
        return session.request(**request)


def _failure(skill, name: str, error: Exception, trace: str) -> dict:
    secrets = secret_values({'url': skill.url, 'headers': skill.headers or {}})
    if isinstance(error, requests.exceptions.InvalidHeader):
        trace = ''                                       # it quotes the header value, escaped
    message, trace = scrub(error_text(error), secrets), scrub(trace, secrets)
    url = shown_url(skill.url or '', bare=True)
    logger.error(f"External skill '{name}' ({skill.method} {url}) failed: {message}\n{trace}")
    result = {'isdone': False, 'msg': message}
    if debug_response_enabled():
        result.update({'skill': name, 'url': url, 'method': skill.method, 'timeout': skill.timeout,
                       'traceback': trace})
    return result


def call_http_skill(skill, name: str, params: dict) -> dict:
    """The decoded answer of the skill's server, or ``{isdone: False, msg}``."""
    refused = backslash_refusal(skill.url, bool(skill.headers))      # e.g. written into skills.json by hand
    if refused:
        return {'isdone': False, 'msg': refused}
    try:
        reply = _send(skill, params)
        reply.raise_for_status()
        return clear_error_answer(reply.json(), sent_secrets(skill.headers, skill.url))
    except Exception as e:
        return _failure(skill, name, e, traceback.format_exc())

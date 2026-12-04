"""A request that carries a key follows no redirect (docs/ai_cards.md "Cloud keys"). No sockets: only the transport of
``requests`` is faked, so its own redirect handling is what runs."""

import numpy as np
import pytest
import requests

from robot_agent.connect import pool as pool_mod
from robot_agent.connect.stt import WhisperClient

KEY = 'sk-test-0123456789abcdef'
CHAT = {'messages': [{'role': 'user', 'content': 'q'}]}
ASKED, OTHER = 'https://asked.example', 'https://other.example'


def answer(request, status, headers):
    reply = requests.Response()
    reply.status_code, reply.url, reply.request = status, request.url, request
    reply.headers.update(headers)
    reply._content, reply._content_consumed = b'{}', True
    return reply


@pytest.fixture(params=[302, 307])
def redirecting(request, monkeypatch):
    """(url of a server that redirects to another host, the requests that host received)."""
    monkeypatch.setenv('AI_ASKED_KEY', KEY)
    received = []

    def send(adapter, sent, **_):
        if sent.url.startswith(OTHER):
            received.append(dict(sent.headers))
            return answer(sent, 200, {})
        return answer(sent, request.param, {'Location': f'{OTHER}/x?echo={KEY}'})
    monkeypatch.setattr(requests.adapters.HTTPAdapter, 'send', send)
    return ASKED, received


def line(url, provider):
    return {'provider': provider, 'model': 'm', 'url': url, 'api_key_env': 'AI_ASKED_KEY'}     # not a vendor's key


def assert_refused(error, received):
    assert received == []
    assert 'redirect' in str(error) and KEY not in str(error)


@pytest.mark.parametrize('provider', pool_mod.CLOUD)
def test_a_cloud_chat_follows_no_redirect(redirecting, provider):
    url, received = redirecting
    with pytest.raises(requests.RequestException) as caught:
        pool_mod._CHAT[provider](requests.Session(), line(url, provider), CHAT, 5.0)
    assert_refused(caught.value, received)


@pytest.mark.parametrize('provider', pool_mod.CLOUD)
def test_a_cloud_model_check_follows_no_redirect(redirecting, provider):
    url, received = redirecting
    with pytest.raises(requests.RequestException) as caught:
        pool_mod._cloud_model_check(line(url, provider))
    assert_refused(caught.value, received)


def test_a_pool_says_why_without_the_key(redirecting):
    url, received = redirecting
    pool = pool_mod.make_pool('llm', 'vlms', [line(url, 'anthropic')])
    with pytest.raises(pool_mod.PoolError) as caught:
        pool.chat(CHAT)
    assert_refused(caught.value, received)


def test_a_speech_server_with_a_key_follows_no_redirect(redirecting):
    url, received = redirecting
    client = WhisperClient(url=url, api_key=KEY)
    assert client.ping() is False
    with pytest.raises(requests.RequestException) as caught:
        client.transcribe(np.zeros(160, dtype=np.float32))
    assert_refused(caught.value, received)


def test_a_speech_server_without_a_key_is_as_before(redirecting):
    url, received = redirecting
    assert WhisperClient(url=url).ping() is True
    assert len(received) == 1

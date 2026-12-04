"""An HTTP connection or skill with a token or header follows a redirect only to the same server (docs/secrets.md)."""

import logging

import pytest
import requests

from secret_support import HEADER, PASSWORD, TOKEN, Wire

from robot_agent.connect.http.client import HttpClient
from robot_agent.core.skill_registry import SkillRegistry

ASKED = 'https://asked.example'
SECRET = [{'token': TOKEN}, {'headers': {'X-Api-Key': HEADER}}]
ELSEWHERE = ['https://other.example/x', 'http://asked.example/x', 'https://asked.example:444/x',
             '//other.example/x', 'https://asked.example@other.example/x']
SAME = ['/moved', 'https://asked.example/moved', 'https://ASKED.example:443/moved']


@pytest.fixture
def wire(monkeypatch):
    return Wire().install(monkeypatch)


def redirect(wire, location, status=307):
    wire.redirects = {f'{ASKED}/run': (status, location)}


def secrets_absent(text):
    assert not [s for s in (TOKEN, HEADER, PASSWORD) if s in text], text


@pytest.mark.parametrize('secret', SECRET)
@pytest.mark.parametrize('location', ELSEWHERE)
def test_a_connection_with_a_secret_stops_at_another_server(wire, capsys, secret, location):
    client = HttpClient(url=f'{ASKED}/run', **secret)
    redirect(wire, location)
    wire.sent.clear()
    assert client.send({'a': 1}) is None
    with pytest.raises(requests.RequestException) as caught:
        client.infer_array([[[0, 0, 0]]])
    assert wire.urls() == [f'{ASKED}/run'] * 2
    assert 'redirect' in str(caught.value)
    out = capsys.readouterr().out
    assert 'redirect' in out
    secrets_absent(out + str(caught.value))


@pytest.mark.parametrize('location', SAME)
def test_a_redirect_to_the_same_server_is_followed(wire, location):
    client = HttpClient(url=f'{ASKED}/run', token=TOKEN)
    redirect(wire, location)
    assert client.send({}) == {'isdone': True}
    assert wire.urls()[-1].endswith('/moved')


def test_a_connection_without_a_secret_follows_as_before(wire):
    client = HttpClient(url=f'{ASKED}/run')
    redirect(wire, 'https://other.example/x')
    assert client.send({}) == {'isdone': True}


def skill(**extra):
    sr = SkillRegistry.__new__(SkillRegistry)
    from robot_agent.core.skill_registry import SkillDef
    return sr, SkillDef(name='ext', type='external', url=f'{ASKED}/run', **extra)


def run(sr, definition):
    return sr._run_code(definition, 'ext', {}, None, None)


def test_a_skill_with_a_header_stops_at_another_server(wire, caplog):
    redirect(wire, 'https://other.example/x')
    out = run(*skill(headers={'X-Api-Key': HEADER}))
    assert out['isdone'] is False and 'redirect' in out['msg']
    assert wire.urls() == [f'{ASKED}/run']
    secrets_absent(out['msg'] + caplog.text)


def test_a_skill_without_a_header_follows_as_before(wire):
    redirect(wire, 'https://other.example/x')
    assert run(*skill())['isdone'] is True


@pytest.mark.parametrize('url, warned', [('http://192.168.0.6:8000', True), ('https://asked.example', False),
                                         ('http://127.0.0.1:8000', False)])
def test_a_secret_over_plain_http_is_allowed_with_a_warning(wire, caplog, url, warned):
    with caplog.at_level(logging.WARNING):
        assert HttpClient(url=url, token=TOKEN).send({}) == {'isdone': True}
    assert ('plain http' in caplog.text) is warned
    secrets_absent(caplog.text)

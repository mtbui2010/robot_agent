"""No error message or log line of ``/ai/*`` or ``/connects*`` repeats what was typed (docs/secrets.md)."""

import json
import logging

import pytest

from ai_cards_support import card_item, declare, install_servers, location, start
from secret_support import Wire

from robot_agent.core.ai_cards import manage, models
from robot_agent.core.device_manager import DeviceManager

TYPED = 'sk-typed-in-the-wrong-box'
LINE = {'url': 'http://fake-llm:1', 'model': 'm'}


def said(capsys, caplog, *answers):
    out = capsys.readouterr()
    return json.dumps(answers) + out.out + out.err + caplog.text


@pytest.mark.parametrize('kind, conf', [
    ('vlms', {'servers': [{'provider': TYPED, 'model': 'm'}]}),
    ('llm', {'name': TYPED}),
    ('switchbot', {'mac': TYPED}),
    ('tcp', {'host': 'h', 'port': TYPED}),
    ('http', {'url': 'http://h', 'timeout': TYPED, 'headers': TYPED}),
    ('webrtc', {'host': 'h', 'port': TYPED}),
    ('zmq', {'host': 'h', 'port': TYPED}),
])
def test_a_refused_connection_does_not_repeat_the_value(monkeypatch, tmp_path, capsys, caplog, kind, conf):
    Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path)
    cid, error = dm.add_connect(kind, 'x', dict(conf, agent_name='x'))
    text = said(capsys, caplog, error, dm.save_warning(cid, error), dm.get_all()[0]['error'])
    assert TYPED not in text and TYPED.upper() not in text, text


@pytest.mark.parametrize('url', ['http://typed-host.example:1', 'http://typed-host.example:1/'])
def test_a_server_that_does_not_answer_is_not_named(monkeypatch, tmp_path, capsys, caplog, url):
    Wire().install(monkeypatch).redirects = {'http://': (500, '')}
    dm = DeviceManager(tmp_path)
    cid, error = dm.add_connect('stt', 'x', {'agent_name': 'x', 'url': url})
    text = said(capsys, caplog, error, dm.save_warning(cid, error))
    assert 'typed-host' not in text and 'url' in dm.save_warning(cid, error), text


@pytest.fixture
def robot(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    install_servers(monkeypatch)
    return start(monkeypatch, location(tmp_path, []))


@pytest.mark.parametrize('refused', [
    lambda dm: manage.put_card(dm, 'x', TYPED, [LINE]),
    lambda dm: manage.put_card(dm, 'x', 'vlms', [LINE], new_name=TYPED.upper()),
    lambda dm: manage.put_card(dm, 'x', 'vlms', [dict(LINE, url=TYPED)]),
    lambda dm: manage.put_card(dm, 'x', 'vlms', [dict(LINE, provider=TYPED)]),
    lambda dm: manage.put_card(dm, 'x', 'vlms', [dict(LINE, num_ctx=TYPED)]),
    lambda dm: manage.put_card(dm, 'x', 'vlms', [dict(LINE, api_key_env=f'{TYPED}!')]),
    lambda dm: manage.delete_card(dm, TYPED),
    lambda dm: manage.restore_card(dm, TYPED),
])
def test_a_refused_card_edit_does_not_repeat_the_value(robot, capsys, caplog, refused):
    got = refused(robot)
    assert got['ok'] is False
    got.pop('name', None)                              # the answer's own field, not a message
    text = said(capsys, caplog, got)
    assert TYPED not in text and TYPED.upper() not in text, text


def test_a_taken_name_is_not_repeated(robot):
    assert manage.put_card(robot, 'typed-card', 'vlms', [LINE])['ok']
    assert manage.put_card(robot, 'typed-other', 'vlms', [LINE])['ok']
    got = manage.put_card(robot, 'typed-card', 'vlms', [LINE], new_name='typed-other')
    assert got['ok'] is False and 'typed-' not in got['error']


@pytest.mark.parametrize('url', ['nonsense-typed', 'http://typed-host.example:1'])
def test_a_model_list_error_does_not_repeat_the_url(monkeypatch, url):
    Wire().install(monkeypatch).redirects = {'http://': (404, '')}
    got = models.server_models('vlms', url)
    assert got['error'] and 'typed' not in got['error']


def test_a_save_warning_does_not_repeat_model_or_url(monkeypatch):
    monkeypatch.setattr(models, 'server_models', lambda *a: {'error': '', 'models': [{'name': 'other'}]})
    warning = models.line_warning('vlms', {'url': 'http://typed-host:1', 'model': 'typed-model'})
    assert 'not downloaded' in warning and 'typed' not in warning


def test_a_connecting_client_does_not_log_the_address(monkeypatch, tmp_path, capsys, caplog):
    dm = DeviceManager(tmp_path)                       # the network is refused in a test: each client fails
    with caplog.at_level(logging.DEBUG):
        for kind in ('tcp', 'websocket'):
            dm.add_connect(kind, kind, {'agent_name': kind, 'host': 'typed-host.invalid', 'port': 4321})
    text = said(capsys, caplog, [d['error'] for d in dm.get_all()])
    assert 'typed-host' not in text and '4321' not in text, text

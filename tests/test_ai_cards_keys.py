"""Cloud keys pasted in a card (docs/ai_cards.md "Cloud keys"): write-only, kept in the location's .env only."""

import json
import os

import pytest

from ai_cards_support import LLM, VOICE, Reply, declare, install_servers, location, saved, start

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi import FastAPI                                      # noqa: E402
from fastapi.testclient import TestClient                        # noqa: E402

from robot_agent.api import ai as ai_api                         # noqa: E402
from robot_agent.connect import pool as pool_mod                 # noqa: E402

KEY = 'sk-test-0123456789abcdef'
NAMES = ('OPENAI_API_KEY', 'GOOGLE_API_KEY', 'ANTHROPIC_API_KEY', 'WHISPER_API_KEY', 'MY_TOKEN', 'LAB_API_KEY')
CLOUD_LINE = {'provider': 'openai', 'model': 'm'}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in NAMES:
        monkeypatch.setenv(name, 'x')                   # set first: then the test's own writes are undone too
        monkeypatch.delenv(name)


@pytest.fixture
def api(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    install_servers(monkeypatch)

    def make(items=None):
        dm = start(monkeypatch, location(tmp_path, items))
        import robot_agent.state as state_mod
        monkeypatch.setattr(ai_api, 'current', state_mod.current)
        app = FastAPI()
        app.include_router(ai_api.router)
        return TestClient(app), dm
    return make


def put(client, name, *lines, kind='vlms'):
    return client.put(f'/ai/cards/{name}', json={'kind': kind, 'servers': list(lines)})


def lines_of(client, name):
    return next(c for c in client.get('/ai/cards').json()['cards'] if c['name'] == name)['servers']


def env_file(tmp_path) -> str:
    path = tmp_path / '.env'
    return path.read_text() if path.exists() else ''


def card_files(tmp_path) -> str:
    return ''.join(p.read_text() for p in tmp_path.iterdir() if p.name != '.env' and p.is_file())


def test_a_pasted_key_goes_to_the_env_file_and_nowhere_else(api, tmp_path, capsys, caplog):
    client, _ = api([])
    got = put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY))
    assert got.json()['ok'] is True, got.json()
    assert env_file(tmp_path) == f'OPENAI_API_KEY={KEY}\n' and os.environ['OPENAI_API_KEY'] == KEY
    line = lines_of(client, 'cloud')[0]
    assert (line['api_key_env'], line['key_set']) == ('OPENAI_API_KEY', True) and 'api_key' not in line
    assert 'key_set' not in saved(tmp_path)['cloud']['config']['servers'][0]
    out = capsys.readouterr()
    assert KEY not in got.text + client.get('/ai/cards').text + card_files(tmp_path) + out.out + out.err + caplog.text


@pytest.mark.parametrize('provider, name', [('gemini', 'GOOGLE_API_KEY'), ('anthropic', 'ANTHROPIC_API_KEY')])
def test_the_default_name_follows_the_provider(api, tmp_path, provider, name):
    client, _ = api([])
    assert put(client, 'cloud', {'provider': provider, 'model': 'm', 'api_key': KEY}).json()['ok']
    assert env_file(tmp_path) == f'{name}={KEY}\n'


def test_saving_what_was_read_keeps_the_key(api, tmp_path):
    client, _ = api([])
    put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY, api_key_env='MY_TOKEN'))
    for extra in ({}, {'api_key': ''}):
        assert put(client, 'cloud', dict(lines_of(client, 'cloud')[0], **extra)).json()['ok']
        assert env_file(tmp_path) == f'MY_TOKEN={KEY}\n' and lines_of(client, 'cloud')[0]['key_set'] is True


def test_a_line_without_a_value_or_without_a_key_is_not_set(api):
    client, _ = api([])
    put(client, 'cloud', CLOUD_LINE, {'url': LLM, 'model': 'm'})
    assert [line['key_set'] for line in lines_of(client, 'cloud')] == [False, False]


@pytest.mark.parametrize('line, why', [
    (dict(CLOUD_LINE, api_key=KEY, api_key_env='PATH'), 'upper case'),
    (dict(CLOUD_LINE, api_key=KEY, api_key_env='LD_PRELOAD'), 'upper case'),
    (dict(CLOUD_LINE, api_key=KEY, api_key_env='my_api_key'), 'upper case'),
    (dict(CLOUD_LINE, api_key=KEY + '\nPATH=/tmp'), 'one line'),
    (dict(CLOUD_LINE, api_key=KEY + '\r'), 'one line'),
    (dict(CLOUD_LINE, api_key=KEY + ' x'), 'one line'),
    (dict(CLOUD_LINE, api_key=KEY + '\x00'), 'one line'),
    (dict(CLOUD_LINE, api_key=[KEY]), 'one line'),
    ({'provider': 'ollama', 'url': LLM, 'model': 'm', 'api_key': KEY}, 'takes no key'),
    (dict(CLOUD_LINE, api_key='****'), 'mask'),                  # what the dashboard shows is not a key
])
def test_a_key_that_cannot_be_stored_is_refused_and_nothing_is_written(api, tmp_path, line, why):
    client, _ = api([])
    got = put(client, 'cloud', line)
    assert got.json()['ok'] is False and why in got.json()['error'], got.json()
    assert KEY not in got.text and env_file(tmp_path) == '' and 'cloud' not in card_files(tmp_path)


def test_two_lines_cannot_give_one_name_two_keys(api, tmp_path):
    client, _ = api([])
    got = put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY), dict(CLOUD_LINE, api_key=KEY + '2')).json()
    assert got['ok'] is False and 'OPENAI_API_KEY' in got['error'] and env_file(tmp_path) == ''


def test_a_card_that_is_refused_stores_no_key(api, tmp_path):
    client, _ = api([])
    assert put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY), {'provider': 'openai'}).json()['ok'] is False
    assert env_file(tmp_path) == '' and 'OPENAI_API_KEY' not in os.environ


@pytest.mark.parametrize('body', [
    {'servers': [dict(CLOUD_LINE, api_key=KEY)]},
    {'kind': 'vlms', 'servers': dict(CLOUD_LINE, api_key=KEY)},
    [dict(CLOUD_LINE, api_key=KEY)],
])
def test_a_body_that_cannot_be_read_is_not_echoed(api, body):
    client, _ = api([])
    got = client.put('/ai/cards/cloud', json=body)
    assert KEY not in got.text


def test_the_key_works_at_once_and_after_a_restart(api, monkeypatch, tmp_path):
    client, _ = api([])
    sent = []

    def post(url, json=None, headers=None, timeout=None, **_):
        sent.append((headers or {}).get('Authorization'))
        return Reply({'choices': [{'message': {'content': 'hi'}}]})
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client', lambda pool, s: type('S', (), {'post': staticmethod(post)}))
    put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY))
    from robot_agent.core.ai_cards import ai
    ai('cloud').pool.chat({'messages': [{'role': 'user', 'content': 'q'}]})
    assert sent == [f'Bearer {KEY}']
    monkeypatch.delenv('OPENAI_API_KEY')                # a new process
    start(monkeypatch, tmp_path)
    assert os.environ.get('OPENAI_API_KEY') == KEY


def test_a_new_key_reaches_a_card_that_already_has_a_client(api, monkeypatch):
    client, dm = api([])
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client',
                        lambda pool, s: type('C', (), {'key': os.environ.get(s.get('api_key_env', ''), '')})())
    line = {'url': VOICE.replace('http:', 'https:'), 'api_key': KEY}      # a key needs https
    put(client, 'stt', line, kind='voices')
    assert lines_of(client, 'stt')[0]['api_key_env'] == 'WHISPER_API_KEY'
    pool = dm.card_entry('stt').pool
    assert pool.client(0).key == KEY
    pool.mark(0, 'down', 'HTTP 401')
    put(client, 'mic', dict(line, api_key=KEY + '9'), kind='voices')
    assert pool.client(0).key == KEY + '9' and pool.state[0].status == 'unknown'


def test_a_server_that_echoes_the_key_does_not_put_it_in_the_error(api, monkeypatch, capsys):
    client, dm = api([])
    echo = Reply(status=401)
    echo.text = f'bad key {KEY}'
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client',
                        lambda pool, s: type('S', (), {'post': staticmethod(lambda *a, **k: echo)}))
    put(client, 'cloud', dict(CLOUD_LINE, api_key=KEY))
    with pytest.raises(pool_mod.PoolError) as failed:
        dm.card_entry('cloud').pool.chat({'messages': []})
    out = capsys.readouterr()
    assert KEY not in str(failed.value) + lines_of(client, 'cloud')[0]['error'] + out.out + json.dumps(out.err)

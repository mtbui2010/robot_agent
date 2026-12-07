"""Where a stored key may go and where it may stay (docs/ai_cards.md "Cloud keys")."""

import json
import os
import stat
import threading
import types

import pytest

from ai_cards_support import VOICE, card_item, declare, install_servers, location, saved, start

from robot_agent import state as state_mod
from robot_agent.connect import pool as pool_mod
from robot_agent.core import env_file
from robot_agent.core.ai_cards import manage

KEY = 'sk-test-0123456789abcdef'
NAMES = ('OPENAI_API_KEY', 'GOOGLE_API_KEY', 'GEMINI_API_KEY', 'WHISPER_API_KEY', 'AI_LAB_TOKEN')
CHAT = {'messages': [{'role': 'user', 'content': 'q'}]}
REAL_MAKE_CLIENT = pool_mod.ServerPool._make_client             # taken before any fixture replaces it


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in NAMES:
        monkeypatch.setenv(name, 'x')                   # set first: then the test's own writes are undone too
        monkeypatch.delenv(name)
    monkeypatch.setattr(env_file, '_BEFORE', {}, raising=False)


@pytest.fixture
def robot(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    servers = install_servers(monkeypatch)

    def make(*items, path=None):
        return start(monkeypatch, location(path or tmp_path, list(items))), servers
    return make


def cloud(url=None, provider='openai', **extra):
    return {'provider': provider, 'model': 'm', **({'url': url} if url else {}), **extra}


# ── where a key may be sent ──────────────────────────────────────────────────
BAD_URLS = ['http://example.com', 'http://192.168.0.6:8000', 'http://127.example.com', 'ftp://127.0.0.1',
            'http://example.com\\@127.0.0.1', 'https://user@example.com']
GOOD_URLS = [None, 'https://proxy.example.com/openai', 'http://127.0.0.1:8000', 'http://localhost:1', 'http://[::1]:1']


@pytest.mark.parametrize('url', BAD_URLS)
def test_a_cloud_line_with_an_unsafe_url_is_not_saved(robot, url):
    dm, _ = robot()
    assert manage.put_card(dm, 'mine', 'vlms', [cloud(url)])['ok'] is False


@pytest.mark.parametrize('url', GOOD_URLS)
def test_a_cloud_line_with_a_safe_url_is_saved(robot, url):
    dm, _ = robot()
    assert manage.put_card(dm, 'mine', 'vlms', [cloud(url)])['ok'] is True


def test_a_speech_line_with_a_key_needs_a_safe_url_too(robot):
    dm, _ = robot()
    line = {'url': 'http://example.com', 'api_key_env': 'WHISPER_API_KEY'}
    assert manage.put_card(dm, 'stt', 'voices', [line])['ok'] is False
    assert manage.put_card(dm, 'stt', 'voices', [{'url': VOICE}])['ok'] is True      # no key: any address


@pytest.mark.parametrize('line', [cloud('http://example.com'), cloud(api_key_env='HOME'),
                                  cloud('http://example.com', 'anthropic'), cloud('http://example.com', 'gemini')])
def test_a_stored_unsafe_line_sends_nothing(robot, monkeypatch, line):
    dm, servers = robot(card_item('llm', 'vlms',line))
    for name in ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY'):
        monkeypatch.setenv(name, KEY)
    pool = dm.card_entry('vlm').pool
    with pytest.raises(pool_mod.PoolError):
        pool.chat(CHAT)
    with pytest.raises(PermissionError):
        pool.warm(0)
    assert servers.calls == []


def test_a_stored_unsafe_speech_line_makes_no_client(robot, monkeypatch):
    dm, _ = robot(card_item('stt', 'voices', {'url': 'http://example.com', 'api_key_env': 'WHISPER_API_KEY'}))
    monkeypatch.setenv('WHISPER_API_KEY', KEY)
    pool = dm.card_entry('stt').pool
    with pytest.raises(PermissionError):
        REAL_MAKE_CLIENT(pool, pool.servers[0])


@pytest.mark.parametrize('name', ['GOOGLE_API_KEY', 'GEMINI_API_KEY', 'AI_LAB_TOKEN'])
def test_a_key_variable_name_is_read(robot, monkeypatch, name):
    dm, servers = robot(card_item('llm', 'vlms',cloud(provider='gemini', api_key_env=name)))
    monkeypatch.setenv(name, KEY)
    dm.card_entry('vlm').pool.chat(CHAT)
    assert len(servers.calls) == 1
    assert manage.list_cards(dm)['cards'][0]['servers'][0]['key_set'] is True


def test_another_variable_is_not_a_key(robot):
    dm, _ = robot(card_item('llm', 'vlms',cloud(api_key_env='HOME')))
    assert manage.list_cards(dm)['cards'][0]['servers'][0]['key_set'] is False
    got = manage.put_card(dm, 'llm', 'vlms', [cloud(api_key_env='HOME')])       # kept; its key is not sent
    assert got['ok'] is True and 'AI_KEY_NAMES' in got['warning']


def test_a_pool_without_cards_calls_as_before(monkeypatch):
    servers = install_servers(monkeypatch)
    monkeypatch.setenv('AI_LAB_TOKEN', KEY)
    pool = pool_mod.make_pool('vlm', 'vlms', [cloud('http://192.168.0.6:1', 'gemini', api_key_env='AI_LAB_TOKEN')])
    pool.chat(CHAT)
    assert len(servers.calls) == 1


# ── secrets typed into a server line ─────────────────────────────────────────
SECRET_FIELDS = {'api_key': KEY, 'token': KEY, 'key': KEY, 'Authorization': f'Bearer {KEY}'}


@pytest.mark.parametrize('lines', [[{'url': VOICE, **SECRET_FIELDS}], [dict(SECRET_FIELDS)]])   # saved / refused
def test_a_secret_in_a_server_line_is_neither_stored_nor_returned(robot, tmp_path, lines):
    dm, _ = robot()
    dm.add_connect('voices', 'ear', {'agent_name': 'ear', 'servers': [dict(line) for line in lines]})
    assert KEY not in (tmp_path / 'connections.json').read_text() + json.dumps(dm.get_all())


def test_a_card_write_drops_secret_fields(robot, tmp_path):
    dm, _ = robot()
    line = {'url': VOICE, 'token': KEY, 'key': KEY, 'authorization': KEY}
    assert manage.put_card(dm, 'ear', 'voices', [line])['ok']
    assert KEY not in (tmp_path / 'connections.json').read_text()


# ── the .env file ────────────────────────────────────────────────────────────
def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


@pytest.fixture
def umask():
    old = os.umask(0o022)
    yield
    os.umask(old)


def test_a_new_env_file_is_private_and_an_old_one_keeps_its_mode(tmp_path, umask):
    path = tmp_path / '.env'
    env_file.set_variable(path, 'AI_LAB_TOKEN', KEY)
    assert mode(path) == 0o600
    path.chmod(0o640)
    env_file.set_variable(path, 'AI_LAB_TOKEN', KEY + '2')
    assert mode(path) == 0o640


def test_a_failed_write_leaves_no_temp_file_and_no_variable(tmp_path, monkeypatch):
    def broken(*_):
        raise OSError(28, 'No space left')
    monkeypatch.setattr(env_file.os, 'replace', broken)
    with pytest.raises(OSError):
        env_file.set_variable(tmp_path / '.env', 'AI_LAB_TOKEN', KEY)
    assert list(tmp_path.iterdir()) == [] and 'AI_LAB_TOKEN' not in os.environ


def test_two_writes_at_once_keep_both_keys(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    both = threading.Barrier(2)
    real = env_file.read_fresh

    def slow(p):
        try:
            return real(p)
        finally:
            try:
                both.wait(timeout=0.3)          # without a lock both threads read before either writes
            except threading.BrokenBarrierError:
                pass
    path.write_text('A=1\n')
    monkeypatch.setattr(env_file, 'read_fresh', slow)
    writers = [threading.Thread(target=env_file.set_variable, args=(path, name, KEY))
               for name in ('AI_LAB_TOKEN', 'WHISPER_API_KEY')]
    [w.start() for w in writers], [w.join() for w in writers]
    assert set(real(path).split()) == {'A=1', f'AI_LAB_TOKEN={KEY}', f'WHISPER_API_KEY={KEY}'}


# ── another site ─────────────────────────────────────────────────────────────
def test_switching_the_site_removes_the_old_sites_variables(robot, monkeypatch, tmp_path):
    monkeypatch.setenv('GOOGLE_API_KEY', 'from-the-shell')
    for site in ('a', 'b'):
        (tmp_path / site).mkdir()
    (tmp_path / 'a' / '.env').write_text(f'OPENAI_API_KEY={KEY}\nGOOGLE_API_KEY={KEY}\n')
    line = card_item('llm', 'vlms',cloud())
    dm, _ = robot(line, path=tmp_path / 'a')
    location(tmp_path / 'b', [line])
    assert os.environ['OPENAI_API_KEY'] == KEY
    site = types.SimpleNamespace(locations_dir=tmp_path, location='a', dm=dm, presence=None,
                                 cm=types.SimpleNamespace(reload_from=lambda p: None),
                                 _write_active_location=lambda name: None)
    site._reload_env = lambda path: state_mod.AgentState._reload_env(site, path)
    state_mod.AgentState.switch_location(site, 'b')
    assert 'OPENAI_API_KEY' not in os.environ and os.environ['GOOGLE_API_KEY'] == 'from-the-shell'
    assert manage.list_cards(dm)['cards'][0]['servers'][0]['key_set'] is False


# ── rename with a key that cannot be stored ──────────────────────────────────
def test_a_rename_whose_key_cannot_be_stored_leaves_one_card(robot, monkeypatch, tmp_path):
    dm, _ = robot(card_item('vlm', 'vlms', cloud()), card_item('old', 'vlms', cloud()))      # a card that is not the main one

    def broken(*_):
        raise OSError(30, 'Read-only file system')
    from robot_agent.core.ai_cards import keys
    monkeypatch.setattr(keys, 'set_variable', broken)
    got = manage.put_card(dm, 'old', 'vlms', [cloud(api_key=KEY)], new_name='new')
    assert got['ok'] is False and got['name'] == 'new' and KEY not in got['error']
    assert 'new' in saved(tmp_path) and 'old' not in saved(tmp_path)


# ── probes after a real call ─────────────────────────────────────────────────
def test_a_called_line_keeps_its_time_through_a_failed_and_a_good_probe(robot):
    dm, servers = robot(card_item('llm', 'vlms', {'provider': 'ollama', 'url': 'http://fake-llm:1', 'model': 'm'}))
    pool = dm.card_entry('vlm').pool
    pool.chat(CHAT)
    took = pool.state[0].last_sec
    servers.broken = {'http://fake-llm:1'}
    pool.check(0)
    servers.broken = set()
    pool.check(0)
    assert (pool.state[0].status, pool.state[0].last_sec) == ('ok', took) and took is not None

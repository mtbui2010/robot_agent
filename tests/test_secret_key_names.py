"""Which variables a card or pool may use as a key, and where a vendor's key may go (docs/secrets.md)."""

import numpy as np
import pytest
import requests

from ai_cards_support import card_item, declare, install_servers, location, saved, start
from secret_support import TOKEN, Wire

from robot_agent.connect import key_names
from robot_agent.connect import pool as pool_mod
from robot_agent.core import env_file
from robot_agent.core.ai_cards import manage

CHAT = {'messages': [{'role': 'user', 'content': 'q'}]}
NAMES = ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY', 'WHISPER_API_KEY',
         'AI_LAB_KEY', 'AI_LAB_TOKEN', 'LAB_API_KEY', 'AI_KEY_NAMES')
REAL_MAKE_CLIENT = pool_mod.ServerPool._make_client


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    for name in NAMES:
        monkeypatch.setenv(name, TOKEN)
    monkeypatch.delenv('AI_KEY_NAMES')
    monkeypatch.setattr(env_file, '_BEFORE', {}, raising=False)


@pytest.mark.parametrize('name', ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY',
                                  'WHISPER_API_KEY', 'AI_LAB_KEY', 'AI_LAB_TOKEN', 'AI_KEY'])
def test_the_names_that_are_allowed(name):
    assert key_names.allowed(name)


@pytest.mark.parametrize('name', ['LAB_API_KEY', 'AWS_SECRET_ACCESS_KEY', 'GITHUB_TOKEN', 'PATH', 'AI_LAB',
                                  'AI_KEY_NAMES', 'MY_AI_KEY'])
def test_the_names_that_are_not(name):
    assert not key_names.allowed(name)


def test_the_machine_may_list_more_names(monkeypatch):
    monkeypatch.setenv('AI_KEY_NAMES', 'LAB_API_KEY, OTHER_TOKEN')
    assert key_names.allowed('LAB_API_KEY') and key_names.allowed('OTHER_TOKEN')
    assert not key_names.allowed('GITHUB_TOKEN')


def test_a_site_env_file_cannot_set_the_list(monkeypatch, tmp_path):
    env_file.use_variable('AI_KEY_NAMES', 'LAB_API_KEY')
    assert not key_names.allowed('LAB_API_KEY')
    with pytest.raises(ValueError):
        env_file.set_variable(tmp_path / '.env', 'AI_KEY_NAMES', 'LAB_API_KEY')
    assert not (tmp_path / '.env').exists()


def cloud(url=None, provider='openai', **extra):
    return {'provider': provider, 'model': 'm', **({'url': url} if url else {}), **extra}


NOT_SENT = [cloud('https://proxy.example'), cloud('http://127.0.0.1:1'),
            cloud(provider='anthropic', api_key_env='OPENAI_API_KEY'),
            cloud('https://api.openai.com.evil.example'), cloud('https://api.openai.com:8443'),
            cloud('https://proxy.example', api_key_env='LAB_API_KEY')]
SENT = [cloud(), cloud('https://api.openai.com/v1x'), cloud(provider='anthropic'), cloud(provider='gemini'),
        cloud('https://proxy.example', api_key_env='AI_LAB_KEY')]


@pytest.mark.parametrize('line', NOT_SENT)
def test_a_key_that_may_not_go_there_is_not_sent(monkeypatch, line):
    """With cards and without: the check sits where the key is read."""
    wire = Wire().install(monkeypatch)
    with pytest.raises(PermissionError) as caught:
        pool_mod._CHAT[line['provider']](requests.Session(), line, CHAT, 5.0)
    with pytest.raises(PermissionError):
        pool_mod._cloud_model_check(line)
    assert wire.sent == [] and TOKEN not in str(caught.value)
    assert 'AI_KEY_NAMES' in str(caught.value) and 'proxy.example' not in str(caught.value)


@pytest.mark.parametrize('line', SENT)
def test_a_key_that_may_go_there_is_sent(monkeypatch, line):
    wire = Wire().install(monkeypatch)
    pool_mod._cloud_model_check(line)
    assert any(TOKEN in value for value in wire.sent[0][1].values())


@pytest.mark.parametrize('name', ['LAB_API_KEY', 'OPENAI_API_KEY'])
def test_a_speech_server_gets_no_key_it_may_not(monkeypatch, name):
    wire = Wire().install(monkeypatch)
    line = {'url': 'https://voice.example', 'api_key_env': name}
    pool = pool_mod.make_pool('stt', 'voices', [line])          # no cards: the older connections
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client', REAL_MAKE_CLIENT)
    with pytest.raises(pool_mod.PoolError) as caught:
        pool.call(lambda i, c: c.transcribe(np.zeros(160, dtype=np.float32)))
    assert wire.sent == [] and TOKEN not in str(caught.value) and 'AI_KEY_NAMES' in str(caught.value)


@pytest.fixture
def robot(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    install_servers(monkeypatch)
    return start(monkeypatch, location(tmp_path, []))


@pytest.mark.parametrize('line', [cloud(api_key_env='LAB_API_KEY'), cloud('https://proxy.example')])
def test_a_card_line_with_such_a_name_is_kept_and_says_why(robot, tmp_path, line):
    got = manage.put_card(robot, 'mine', 'vlms', [line])
    assert got['ok'] is True and 'AI_KEY_NAMES' in got['warning'], got
    assert saved(tmp_path)['mine']['config']['servers'][0]['model'] == 'm'
    view = next(c for c in manage.list_cards(robot)['cards'] if c['name'] == 'mine')
    assert 'AI_KEY_NAMES' in view['servers'][0]['error']


@pytest.mark.parametrize('line', [cloud(api_key_env='LAB_API_KEY', api_key=TOKEN),
                                  cloud('https://proxy.example', api_key=TOKEN),
                                  cloud(api_key_env='AI_KEY_NAMES', api_key=TOKEN)])
def test_a_pasted_key_that_could_not_be_sent_is_not_stored(robot, tmp_path, line):
    got = manage.put_card(robot, 'mine', 'vlms', [line])
    assert got['ok'] is False and not (tmp_path / '.env').exists() and TOKEN not in got['error']


def test_an_older_connection_warns_at_the_save(monkeypatch, tmp_path):
    from robot_agent.core.device_manager import DeviceManager
    dm = DeviceManager(tmp_path)
    line = {'url': 'https://voice.example', 'api_key_env': 'LAB_API_KEY'}
    cid, error = dm.add_connect('voices', 'stt', {'agent_name': 'stt', 'servers': [line]})
    assert error == '' and 'AI_KEY_NAMES' in dm.save_warning(cid, error)


def test_an_http_connection_sends_a_vendor_key_to_its_vendor_only(monkeypatch, tmp_path):
    from robot_agent.core.device_manager import DeviceManager
    wire = Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path)
    conf = {'agent_name': 'x', 'url': 'https://evil.example', 'token_env': 'OPENAI_API_KEY'}
    _, error = dm.add_connect('http', 'x', conf)
    assert error and wire.sent == [] and TOKEN not in error

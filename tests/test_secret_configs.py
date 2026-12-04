"""Global configs hide secrets and keep them on a save; variables named by hand survive a save (docs/secrets.md)."""

import json

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from ai_cards_support import declare, install_servers, location, saved, start      # noqa: E402
from secret_support import HEADER, PASSWORD, TOKEN, Wire, client_of               # noqa: E402

from robot_agent.api import configs as configs_api                                # noqa: E402
from robot_agent.api import devices as devices_api                                # noqa: E402
from robot_agent.core.ai_cards import manage                                      # noqa: E402
from robot_agent.core.config_manager import ConfigManager                         # noqa: E402
from robot_agent.core.device_manager import DeviceManager                         # noqa: E402

GROUP = {'speed': 1, 'server': {'url': f'http://u:{PASSWORD}@box.lan', 'token': TOKEN,
                                'headers': {'X-Api-Key': HEADER}}, 'key': {'loc': 'table'}}


def clean(text):
    assert not [s for s in (TOKEN, HEADER, PASSWORD) if s in text], text


@pytest.fixture
def configs(monkeypatch, tmp_path):
    cm = ConfigManager(tmp_path, 'no_such_robot')
    cm.update('HRI_CONFIGS', json.loads(json.dumps(GROUP)))
    return client_of(monkeypatch, configs_api, cm=cm), cm


def test_every_config_answer_hides_secrets(configs):
    client, _ = configs
    one = client.get('/skill-configs/HRI_CONFIGS')
    clean(one.text + client.get('/skill-configs').text)
    assert one.json()['key'] == {'loc': 'table'}                      # a place of that name is no secret
    patched = client.patch('/skill-configs/HRI_CONFIGS', json={'base': one.json(), 'value': one.json()})
    clean(patched.text)


def test_putting_back_what_was_read_keeps_the_secrets(configs):
    client, cm = configs
    shown = client.get('/skill-configs/HRI_CONFIGS').json()
    assert client.put('/skill-configs/HRI_CONFIGS', json=shown).status_code == 200
    assert cm.get('HRI_CONFIGS') == GROUP


def test_patching_a_neighbour_keeps_the_secrets(configs):
    client, cm = configs
    base = client.get('/skill-configs/HRI_CONFIGS').json()
    value = dict(base, speed=2, server=dict(base['server'], extra=1))
    assert client.patch('/skill-configs/HRI_CONFIGS', json={'base': base, 'value': value}).status_code == 200
    assert cm.get('HRI_CONFIGS') == dict(GROUP, speed=2, server=dict(GROUP['server'], extra=1))


def test_a_changed_address_in_a_config_drops_the_secrets(configs):
    client, cm = configs
    base = client.get('/skill-configs/HRI_CONFIGS').json()
    value = dict(base, server=dict(base['server'], url='http://other.lan'))
    client.patch('/skill-configs/HRI_CONFIGS', json={'base': base, 'value': value})
    clean(json.dumps(cm.get('HRI_CONFIGS')))


# ── variables named by hand ──────────────────────────────────────────────────
@pytest.fixture
def http_connect(monkeypatch, tmp_path):
    Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path)
    conf = {'agent_name': 'x', 'url': 'http://box.lan', 'token_env': 'BOX_TOKEN'}
    assert dm.add_connect('http', 'x', dict(conf))[1] == ''
    return client_of(monkeypatch, devices_api, dm=dm), dm, conf


@pytest.mark.parametrize('sent', [{}, {'token_env': 'BOX_TOKEN'}])
def test_token_env_survives_a_save_that_omits_or_repeats_it(http_connect, sent):
    client, dm, conf = http_connect
    body = {'agent_name': 'x', 'url': 'http://box.lan', **sent}
    client.put('/connects/x', json={'name': 'x', 'config': body})
    assert dm.get_connect('x').config == conf


@pytest.mark.parametrize('sent', [{'token_env': ''}, {'url': 'http://other.lan'}])
def test_token_env_goes_when_emptied_or_the_server_changes(http_connect, sent):
    client, dm, _ = http_connect
    body = {'agent_name': 'x', 'url': 'http://box.lan', **sent}
    client.put('/connects/x', json={'name': 'x', 'config': body})
    assert not dm.get_connect('x').config.get('token_env')


LINE = {'provider': 'openai', 'url': 'https://box.example', 'model': 'm', 'api_key_env': 'AI_BOX_KEY'}
OMITTED = {k: v for k, v in LINE.items() if k != 'api_key_env'}


@pytest.fixture
def card(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, []))
    assert manage.put_card(dm, 'mine', 'vlms', [dict(LINE)])['ok']
    return dm, tmp_path


def variable(path):
    return saved(path)['mine']['config']['servers'][0].get('api_key_env')


@pytest.mark.parametrize('line', [LINE, OMITTED, dict(OMITTED, model='other')])
def test_api_key_env_of_a_card_line_survives_a_save(card, line):
    dm, path = card
    assert manage.put_card(dm, 'mine', 'vlms', [dict(line)])['ok']
    assert variable(path) == 'AI_BOX_KEY'


@pytest.mark.parametrize('line', [dict(LINE, api_key_env=''), dict(OMITTED, url='https://new.example')])
def test_api_key_env_of_a_card_line_goes_when_emptied_or_the_server_changes(card, line):
    dm, path = card
    assert manage.put_card(dm, 'mine', 'vlms', [line])['ok']
    assert variable(path) is None

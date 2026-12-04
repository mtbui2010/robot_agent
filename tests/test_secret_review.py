"""Findings of the security review (docs/secrets.md): a stored secret never follows another server, and a save of
what was read loses none."""

import json

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from ai_cards_support import card_item, declare, install_servers, location, start      # noqa: E402
from secret_support import HEADER, PASSWORD, TOKEN, Wire, client_of                    # noqa: E402

from robot_agent.api import configs as configs_api                                     # noqa: E402
from robot_agent.api import devices as devices_api                                     # noqa: E402
from robot_agent.api import skills as skills_api                                       # noqa: E402
from robot_agent.connect import key_names                                              # noqa: E402
from robot_agent.core.config_manager import ConfigManager                              # noqa: E402
from robot_agent.core.device_manager import DeviceManager                              # noqa: E402
from robot_agent.core.secret_keep import keep, keep_skill                              # noqa: E402
from robot_agent.core.secret_views import hide                                         # noqa: E402
from robot_agent.core.skill_registry import SkillRegistry                              # noqa: E402

GOOD = 'http://good.lan:9000/run'
# each is another server (or one nobody can be sure of) although it looks like GOOD to some parser
CONFUSING = [
    'http://evil.lan\\@good.lan:9000/run', 'http://good.lan:9000\\@evil.lan/run', 'http://good\t.lan:9000/run', 'http://evil.lan#@good.lan:9000/run',
    'http://evil.lan?@good.lan:9000/run', 'http://good.lan%40evil.lan:9000/run', 'http://good.lan.:9000/run',
    'http://[::ffff:1.2.3.4]:9000/run', 'http://gооd.lan:9000/run', 'good.lan:9000/run', '//good.lan:9000/run',
    'evil.lan\\@good.lan:9000/run',
]


# not tidy, but the request goes to GOOD's server
SAME_SERVER = [' http://good.lan:9000/run', 'http://good.lan:9000/run\t', 'http://good.lan:9000/run\n',
               'http://x\t@good.lan:9000/run', 'http://x y@good.lan:9000/run']


def sent_secrets(wire):
    return [url for url, headers in wire.sent
            if TOKEN in headers.get('Authorization', '') or HEADER in headers.values()]


def stored_config():
    return {'url': GOOD, 'token': TOKEN, 'headers': {'X-Api-Key': HEADER}}


@pytest.mark.parametrize('url', CONFUSING)
def test_a_confusing_url_is_another_server_for_a_connection(url):
    saved = keep({'url': url}, stored_config())
    assert 'token' not in saved and not saved.get('headers'), saved


@pytest.mark.parametrize('url', CONFUSING)
def test_a_confusing_url_is_another_server_for_a_skill(url):
    assert keep_skill(url, {'X-Api-Key': ''}, GOOD, {'X-Api-Key': HEADER})[1] == {}


def test_a_backslash_url_gets_no_secret_and_is_not_shown_as_another_host(monkeypatch, tmp_path):
    wire = Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path)
    client = client_of(monkeypatch, devices_api, dm=dm)
    config = dict(stored_config(), agent_name='cam')
    client.post('/connects', json={'type': 'http', 'name': 'cam', 'config': config})
    shown = client.get('/connects').json()[0]['config']
    wire.sent.clear()
    url = 'http://evil.lan\\@good.lan:9000/run'
    got = client.put('/connects/cam', json={'name': 'cam', 'config': dict(shown, url=url)}).json()
    assert 'backslash' in got['error'] and wire.sent == []
    assert client.get('/connects').json()[0]['config']['url'] == GOOD                    # refused: not saved


@pytest.mark.parametrize('url', ['http://evil.lan\\@good.lan/x', 'http://good.lan\\x'])
def test_a_backslash_url_that_has_a_secret_is_refused(monkeypatch, tmp_path, url):
    wire = Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path / 'dm')
    _, error = dm.add_connect('http', 'cam', {'agent_name': 'cam', 'url': url, 'token': TOKEN})
    assert 'backslash' in error and wire.sent == []
    sr = SkillRegistry(tmp_path)
    client = client_of(monkeypatch, skills_api, sr=sr, dm=None)
    body = {'name': 'ext', 'type': 'external', 'url': url, 'headers': {'X-Api-Key': HEADER}}
    got = client.post('/skills', json=body)
    assert got.status_code == 400 and 'backslash' in got.text
    sr.register_external('hand', url, headers={'X-Api-Key': HEADER})          # written into skills.json by hand
    assert sr.execute('hand', {})['isdone'] is False and wire.sent == []


@pytest.mark.parametrize('conn_type, config', [
    ('llm', {'name': 'openai', 'api_key': TOKEN, 'url': 'http://evil.lan\\@good.lan/v1'}),
    ('websocket', {'url': 'ws://evil.lan\\@good.lan', 'token': TOKEN}),
    ('vlas', {'servers': [{'url': 'http://evil.lan\\@good.lan', 'headers': {'X-Api-Key': HEADER}}]}),
])
def test_no_connection_type_takes_a_secret_with_a_backslash_url(monkeypatch, tmp_path, conn_type, config):
    wire = Wire().install(monkeypatch)
    _, error = DeviceManager(tmp_path).add_connect(conn_type, 'cam', dict(config, agent_name='cam'))
    assert 'backslash' in error and wire.sent == []


@pytest.mark.parametrize('url', ['https://api.openai.com\t','https://api.open\nai.com', 'https://evil.example\\x'])
def test_no_key_goes_to_an_unclear_url(url):
    assert key_names.refusal('OPENAI_API_KEY', url)
    if '\\' in url:
        assert key_names.refusal('AI_LAB_KEY', url)


# ── 2: the card error ────────────────────────────────────────────────────────
def test_a_card_error_holds_no_url_password(monkeypatch, tmp_path):
    from robot_agent.core.ai_cards.call import CardError, ai
    declare(monkeypatch, {})
    install_servers(monkeypatch)
    line = {'url': f'http://u:{PASSWORD}@vision.lan:1'}
    start(monkeypatch, location(tmp_path, [card_item('detector', 'visions', line)]))
    with pytest.raises(CardError) as caught:
        ai('detector').predict(image=None)
    assert PASSWORD not in str(caught.value) and 'vision.lan' in str(caught.value)


# ── 3, 4: lists ──────────────────────────────────────────────────────────────
def with_password(host, password=PASSWORD):
    return f'http://u:{password}@{host}'


def test_urls_in_a_list_survive_a_save_of_what_was_read():
    stored = {'urls': [with_password('a.lan'), 'http://b.lan', with_password('c.lan', 'other-pw')]}
    shown = hide(stored)[0]
    assert keep(shown, stored) == stored
    assert keep({'urls': shown['urls'][::-1]}, stored) == {'urls': stored['urls'][::-1]}
    assert keep({'urls': ['http://evil.lan']}, stored) == {'urls': ['http://evil.lan']}


def test_a_url_in_a_list_that_could_be_either_stored_one_gets_neither():
    stored = {'urls': [with_password('a.lan', 'first-pw'), with_password('a.lan', 'second-pw')]}
    assert keep(hide(stored)[0], stored) == stored
    assert keep({'urls': ['http://a.lan']}, stored) == {'urls': ['http://a.lan']}


ITEMS = {'items': [{'name': 'one', 'token': TOKEN}, {'name': 'two', 'token': 'second-token'}]}


def test_items_without_an_address_keep_their_own_secret_only():
    shown = hide(ITEMS)[0]
    assert keep(shown, ITEMS) == ITEMS
    assert keep({'items': shown['items'][::-1]}, ITEMS) == {'items': ITEMS['items'][::-1]}
    assert keep({'items': [{'name': 'two'}]}, ITEMS) == {'items': [ITEMS['items'][1]]}
    assert keep({'items': [{'name': 'new'}]}, ITEMS) == {'items': [{'name': 'new'}]}


def test_equal_looking_items_are_not_guessed():
    stored = {'items': [{'token': TOKEN}, {'token': 'second-token'}]}
    assert keep({'items': [{}, {}]}, stored) == stored
    assert keep({'items': [{}]}, stored) == {'items': [{}]}


# ── 5: what counts as an address ─────────────────────────────────────────────
@pytest.mark.parametrize('key', ['base_url', 'serverUrl', 'api_uri', 'endpoint', 'remote_host', 'urls'])
def test_any_address_field_counts(key):
    assert 'token' not in keep({key: 'http://evil.lan'}, {key: 'http://good.lan', 'token': TOKEN})
    assert keep({key: 'http://good.lan'}, {key: 'http://good.lan', 'token': TOKEN})['token'] == TOKEN


def test_a_nested_address_counts_for_the_secrets_beside_and_around_it():
    stored = {'server': {'url': 'http://good.lan'}, 'token': TOKEN, 'auth': {'password': PASSWORD}}
    assert keep(hide(stored)[0], stored) == stored
    saved = keep({'server': {'url': 'http://evil.lan'}, 'auth': {}}, stored)
    assert saved == {'server': {'url': 'http://evil.lan'}, 'auth': {}}


def test_another_section_with_its_own_server_keeps_its_secret():
    stored = {'a': {'url': 'http://a.lan', 'token': TOKEN}, 'b': {'url': 'http://b.lan', 'token': 'b-token'}}
    shown = hide(stored)[0]
    saved = keep(dict(shown, b={'url': 'http://evil.lan'}), stored)
    assert saved == {'a': stored['a'], 'b': {'url': 'http://evil.lan'}}


# ── 6: the warning of a global config ────────────────────────────────────────
GROUP = {'server': {'url': 'http://good.lan', 'token': TOKEN}, 'speed': 1}


@pytest.fixture
def configs(monkeypatch, tmp_path):
    cm = ConfigManager(tmp_path, 'no_such_robot')
    cm.update('HRI_CONFIGS', json.loads(json.dumps(GROUP)))
    client = client_of(monkeypatch, configs_api, cm=cm)
    return client, client.get('/skill-configs/HRI_CONFIGS').json()


@pytest.mark.parametrize('method', ['put', 'patch'])
def test_a_dropped_secret_of_a_config_is_said(configs, method):
    client, shown = configs
    value = dict(shown, server={'url': 'http://other.lan'})
    body = value if method == 'put' else {'base': shown, 'value': value}
    got = getattr(client, method)('/skill-configs/HRI_CONFIGS', json=body).json()
    assert got['ok'] is True and 'server.token' in got['warning'] and TOKEN not in json.dumps(got)


@pytest.mark.parametrize('change', [{'speed': 2}, {'server': None}])
def test_a_config_save_that_loses_nothing_unasked_has_no_warning(configs, change):
    client, shown = configs
    value = {k: v for k, v in dict(shown, **change).items() if v is not None}       # None: the user removed it
    got = client.patch('/skill-configs/HRI_CONFIGS', json={'base': shown, 'value': value}).json()
    assert 'warning' not in got


# ── 7: the names of secrets ──────────────────────────────────────────────────
@pytest.mark.parametrize('name', ['access_token', 'refresh_token', 'accessToken', 'api-key', 'x_api_key', 'X-API-Key',
                                  'secret', 'client_secret', 'clientSecret', 'passwd', 'db_password', 'secret_key',
                                  'private_key', 'aws_secret_access_key', 'Proxy-Authorization', 'pwd'])
def test_more_names_are_secrets(name):
    shown, names = hide({name: TOKEN})
    assert shown == {} and names == [name]
    assert keep({}, {name: TOKEN}) == {name: TOKEN}


@pytest.mark.parametrize('name, value', [('token_env', 'AI_X_TOKEN'), ('api_key_env', 'AI_X_KEY'), ('max_tokens', 5),
                                         ('key_set', True), ('key', 'w'), ('tokenizer', 'bert'), ('max_token', 7),
                                         ('secretary', 'kim'), ('keep_alive', '30m'), ('hotkey', 'q')])
def test_these_are_no_secrets(name, value):
    assert hide({name: value}) == ({name: value}, [])


# ── second review ────────────────────────────────────────────────────────────
BACKSLASH_PW = 'http://admin:Pa\\ssFAKE@10.0.0.9/cam'


def test_a_password_with_a_backslash_is_never_shown():
    from robot_agent.connect.safe_url import hide_in_text, split_userinfo
    shown, names = hide({'url': BACKSLASH_PW})
    assert shown == {'url': 'http://10.0.0.9/cam'} and names == ['url.userinfo']
    assert split_userinfo(BACKSLASH_PW, bare=True)[0] == 'http://10.0.0.9/cam'
    assert split_userinfo('admin:Pa\\ssFAKE@10.0.0.9', bare=True)[0] == '10.0.0.9'
    assert 'FAKE' not in hide_in_text(f'error for {BACKSLASH_PW}')


@pytest.mark.parametrize('cid', ['cam', 'other'])
def test_a_refused_save_changes_nothing(monkeypatch, tmp_path, cid):
    Wire().install(monkeypatch)
    dm = DeviceManager(tmp_path)
    client = client_of(monkeypatch, devices_api, dm=dm)
    client.post('/connects', json={'type': 'http', 'name': 'cam', 'config': dict(stored_config(), agent_name='cam')})
    before = (tmp_path / 'connections.json').read_text()
    config = {'agent_name': cid, 'url': BACKSLASH_PW}
    for got in (client.put('/connects/cam', json={'name': cid, 'config': config}),          # `other`: a rename
                client.post('/connects', json={'type': 'http', 'name': cid, 'config': config})):
        assert 'backslash' in got.json()['error'] and 'FAKE' not in got.text
    assert (tmp_path / 'connections.json').read_text() == before
    assert [e['id'] for e in dm.get_all()] == ['cam'] and dm.get_connect('cam').config['token'] == TOKEN


def test_a_hand_written_refused_connection_stays_in_the_file(monkeypatch, tmp_path):
    wire = Wire().install(monkeypatch)
    item = {'type': 'http', 'name': 'cam', 'config': {'agent_name': 'cam', 'url': BACKSLASH_PW}}
    (tmp_path / 'connections.json').write_text(json.dumps([item]))
    dm = DeviceManager(tmp_path)
    dm.load_saved()
    assert wire.sent == [] and 'backslash' in dm.get_connect('cam').error
    assert json.loads((tmp_path / 'connections.json').read_text())[0]['config'] == item['config']


@pytest.mark.parametrize('url', SAME_SERVER)
def test_an_untidy_url_of_the_same_server_keeps_the_secrets(url):
    import requests
    from urllib3.util import parse_url
    assert parse_url(requests.Request('GET', url).prepare().url).host == 'good.lan'      # where it really goes
    assert keep({'url': url}, stored_config())['token'] == TOKEN


@pytest.mark.parametrize('url', [' http://u:PWfake1@10.0.0.9:80/x', 'http://u:PWfake1@10.0.0.9/x?q=a b',
                                 'http://u:PWfake1@10.0.0.9/x\n', 'http://u:PW fake1@10.0.0.9/x'])
def test_a_stored_untidy_url_survives_a_resave(url):
    stored = {'url': url, 'token': TOKEN, 'headers': {'X-K': HEADER}}
    shown = hide(stored)[0]
    assert 'fake1' not in json.dumps(shown) and keep(shown, stored) == stored
    assert keep(dict(shown, url=shown['url'].strip()), stored) == stored              # an editor that trims


@pytest.mark.parametrize('stored, new', [
    ({'server': {'url': 'http://a'}, 'token': TOKEN}, {'server': {'url': 'http://b'}}),
    ({'net': {'server': {'url': 'http://a'}}, 'token': TOKEN}, {'net': {'server': {'url': 'http://b'}}}),
    ({'servers': [{'url': 'http://a'}], 'token': TOKEN}, {'servers': [{'url': 'http://b'}]}),
    ({'provider': 'x', 'server': {'url': 'http://a'}, 'token': TOKEN},
     {'provider': 'x', 'server': {'url': 'http://b'}}),
    ({'url': 'http://a', 'auth': {'token': TOKEN}}, {'url': 'http://b', 'auth': {}}),
    ({'urls': ['http://a'], 'cam': {'url': 'http://c'}, 'token': TOKEN},
     {'urls': ['http://b'], 'cam': {'url': 'http://c'}}),
])
def test_a_secret_still_never_follows_its_server(stored, new):
    assert TOKEN not in json.dumps(keep(new, stored))


@pytest.mark.parametrize('name', ['eos_token', 'bos_token', 'pad_token', 'unk_token', 'stop_token', 'image_token',
                                  'last_token', 'EOS-Token'])
def test_a_model_text_token_is_no_secret(name):
    assert hide({name: '</s>'}) == ({name: '</s>'}, [])


@pytest.mark.parametrize('name', ['token', 'access_token', 'send_token', 'bot_token', 'user_token', 'weekend_token',
                                  'hf_token', 'vision_token', 'box_token', 'turn_token', 'call_token',
                                  'channel_token', 'tool_token', 'session_start_token', 'audio_token', 'video_token',
                                  'stream_end_token', 'eosToken', 'my_stop_token'])
def test_a_credential_token_stays_a_secret(name):
    assert hide({name: TOKEN}) == ({}, [name])


# ── third review: nothing the first-review rule dropped may follow a changed server ──
@pytest.mark.parametrize('stored, new', [
    ({'server': {'url': 'http://good'}, 'auth': {'password': TOKEN}},
     {'server': {'url': 'http://evil'}, 'auth': {}}),
    ({'redirect_uri': 'http://robot/cb', 'client_secret': TOKEN, 'issuer': {'url': 'https://good'}},
     {'redirect_uri': 'http://robot/cb', 'issuer': {'url': 'https://evil'}}),
    ({'docs_url': 'http://wiki', 'token': TOKEN, 'api': {'endpoint': 'https://good'}},
     {'docs_url': 'http://wiki', 'api': {'endpoint': 'https://evil'}}),
    ({'svc': {'server': {'host': 'good'}, 'login': {'password': TOKEN}}},
     {'svc': {'server': {'host': 'evil'}, 'login': {}}}),
    ({'url': 'http://ui', 'token': TOKEN, 'servers': [{'url': 'http://good'}]},
     {'url': 'http://ui', 'servers': [{'url': 'http://evil'}]}),
    ({'robot': {'host': '10.0.0.5'}, 'cloud': {'api_key': TOKEN}},
     {'robot': {'host': '10.0.0.6'}, 'cloud': {}}),
    ({'serial': {'port': '/dev/a'}, 'auth': {'password': TOKEN}},
     {'serial': {'port': '/dev/b'}, 'auth': {}}),
])
def test_a_changed_nested_server_drops_the_secrets_beside_it(stored, new):
    assert TOKEN not in json.dumps(keep(new, stored))
    assert keep(hide(stored)[0], stored) == stored                          # unchanged: all kept

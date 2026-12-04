"""No endpoint returns a stored secret, and saving back what a GET returned keeps it (docs/secrets.md)."""

import json

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from secret_support import HEADER, PASSWORD, TOKEN, Wire, client_of          # noqa: E402

from robot_agent.api import agent as agent_api                              # noqa: E402
from robot_agent.api import devices as devices_api                          # noqa: E402
from robot_agent.api import diagnostics as diagnostics_api                  # noqa: E402
from robot_agent.api import locations as locations_api                      # noqa: E402
from robot_agent.api import skills as skills_api                            # noqa: E402
from robot_agent.core.device_manager import DeviceManager                   # noqa: E402
from robot_agent.core.skill_registry import SkillRegistry                   # noqa: E402

URL = f'http://user:{PASSWORD}@cam.lan:9000/run'
SHOWN = 'http://cam.lan:9000/run'
SECRETS = (TOKEN, HEADER, PASSWORD)


def config(**changes):
    base = {'agent_name': 'cam', 'url': URL, 'token': TOKEN, 'headers': {'X-Api-Key': HEADER},
            'nested': {'Password': PASSWORD}}
    return dict(base, **changes)


def clean(text):
    assert not [s for s in SECRETS if s in text], text


@pytest.fixture
def wire(monkeypatch):
    return Wire().install(monkeypatch)


@pytest.fixture
def connects(monkeypatch, tmp_path, wire):
    dm = DeviceManager(tmp_path)
    client = client_of(monkeypatch, devices_api, dm=dm)
    got = client.post('/connects', json={'type': 'http', 'name': 'cam', 'config': config()})
    assert got.json()['error'] == '', got.json()
    return client, dm


def entry(client):
    return client.get('/connects').json()[0]


def put(client, conf, **body):
    got = client.put('/connects/cam', json={'name': 'cam', 'config': conf, **body})
    assert got.json()['error'] == '', got.json()


def stored(dm):
    return dm.get_connect('cam').config


def test_the_list_hides_every_secret_and_says_which_are_set(connects):
    client, _ = connects
    got = entry(client)
    clean(json.dumps(got))
    assert got['config']['url'] == SHOWN and got['config']['headers'] == {'X-Api-Key': ''}
    assert 'token' not in got['config'] and got['config']['nested'] == {}
    assert sorted(got['secrets_set']) == ['headers.X-Api-Key', 'nested.Password', 'token', 'url.userinfo']


def test_the_runtime_still_gets_the_real_values(connects, wire):
    _, dm = connects
    dm.get_client('cam').send({})
    url, headers = wire.sent[-1]
    assert headers['Authorization'] and headers['X-Api-Key'] == HEADER
    assert stored(dm)['token'] == TOKEN and stored(dm)['url'] == URL


def test_saving_back_what_was_read_keeps_every_secret(connects, tmp_path):
    client, dm = connects
    put(client, entry(client)['config'])
    assert stored(dm) == config()
    assert json.loads((tmp_path / 'connections.json').read_text())[0]['config'] == config()


def test_an_empty_secret_keeps_and_a_new_one_replaces(connects):
    client, dm = connects
    put(client, config(token='', headers={}))
    assert stored(dm)['token'] == TOKEN and stored(dm)['headers'] == {'X-Api-Key': HEADER}
    put(client, config(token='new-token-1'))
    assert stored(dm)['token'] == 'new-token-1'


def test_clear_secrets_removes_the_named_ones(connects):
    client, dm = connects
    put(client, entry(client)['config'], clear_secrets=['token', 'headers.X-Api-Key', 'url.userinfo'])
    assert 'token' not in stored(dm) and stored(dm)['headers'] == {} and stored(dm)['url'] == SHOWN
    assert stored(dm)['nested'] == {'Password': PASSWORD}


@pytest.mark.parametrize('change', [{'url': 'http://other.lan/run'}, {'port': 9001}, {'host': 'other.lan'}])
def test_a_changed_server_address_drops_the_stored_secrets(connects, change):
    client, dm = connects
    put(client, dict(entry(client)['config'], **change))
    text = json.dumps(stored(dm))
    clean(text)
    assert stored(dm).get('headers', {}) == {}


def test_a_changed_server_keeps_the_secrets_sent_with_it(connects):
    client, dm = connects
    put(client, config(url='http://other.lan/run', token='new-token-1', headers={'X-Api-Key': ''}))
    assert stored(dm)['token'] == 'new-token-1' and stored(dm)['headers'] == {}


def test_posting_a_connection_that_exists_keeps_its_secrets(connects):
    client, dm = connects
    got = client.post('/connects', json={'type': 'http', 'name': 'cam', 'config': entry(client)['config']})
    assert got.json()['error'] == '' and stored(dm) == config()


def test_a_server_label_and_its_error_hold_no_password(monkeypatch, tmp_path):
    dm = DeviceManager(tmp_path)
    client = client_of(monkeypatch, devices_api, dm=dm)
    line = {'url': f'http://u:{PASSWORD}@voice.lan:8000'}
    client.post('/connects', json={'type': 'voices', 'name': 'stt', 'config': {'agent_name': 'stt', 'servers': [line]}})
    pool = dm.get_connect('stt').pool
    pool.mark(0, 'down', 'boom')
    clean(client.get('/connects/servers').text + client.get('/connects').text)
    assert client.get('/connects').json()[0]['secrets_set'] == ['servers.0.url.userinfo']
    put_back = client.get('/connects').json()[0]['config']
    client.put('/connects/stt', json={'name': 'stt', 'config': put_back})
    assert dm.get_connect('stt').config['servers'][0]['url'] == line['url']


def test_diagnostics_show_no_secret(connects, monkeypatch, tmp_path):
    _, dm = connects
    state = {'dm': dm, 'sr': SkillRegistry(tmp_path), 'robot_pkg': 'r', 'common_dir': tmp_path, 'location': '',
             'locations_dir': tmp_path, 'location_dir': tmp_path, 'log_dir': tmp_path,
             'boot_errors': [{'error': f'cannot open {URL}', 'traceback': f'... {URL}'}]}
    client = client_of(monkeypatch, diagnostics_api, **state)
    clean(client.get('/diagnostics').text + client.get('/diagnostics/boot').text)


def test_the_llm_config_is_hidden_and_survives_a_save(monkeypatch):
    class Agent:
        cfg = {'name': 'llama', 'url': f'http://u:{PASSWORD}@llm.lan', 'token': TOKEN, 'headers': {'a': HEADER}}

        def effective_llm_cfg(self):
            return self.cfg

        def configure_llm(self, cfg):
            self.cfg = cfg

    ua = Agent()
    client = client_of(monkeypatch, agent_api, ua=ua)
    shown = client.get('/agent/llm-config').json()
    clean(json.dumps(shown))
    client.post('/agent/llm-config', json={'config': shown})
    assert ua.cfg == Agent.cfg
    client.post('/agent/llm-config', json={'config': dict(shown, url='http://other.lan')})
    clean(json.dumps(ua.cfg))


def test_skills_json_is_never_served_as_a_site_file(monkeypatch, tmp_path):
    (tmp_path / 'skills.json').write_text(json.dumps([{'headers': {'a': HEADER}}]))
    client = client_of(monkeypatch, locations_api, location='', locations_dir=tmp_path)
    assert client.get('/config/locations/_active/files/skills.json').status_code == 403


def test_a_run_record_holds_no_secret_of_the_llm_config():
    from robot_agent.observe import record

    rows = []

    class Record:
        def row(self, kind, **fields):
            rows.append(fields)

    class Loop:
        cfg, _llm_cfg, robot_pkg = {}, {'url': URL, 'headers': {'a': HEADER}, 'token': TOKEN}, 'r'

    token = record.current_record
    try:
        record.current_record = lambda: Record()
        record.note_loop(Loop(), 'task')
    finally:
        record.current_record = token
    clean(json.dumps(rows[0]['llm_cfg']))


# ── skills ───────────────────────────────────────────────────────────────────
@pytest.fixture
def skills(monkeypatch, tmp_path):
    sr = SkillRegistry(tmp_path)
    client = client_of(monkeypatch, skills_api, sr=sr, dm=None)
    body = {'name': 'ext', 'type': 'external', 'url': URL, 'headers': {'X-Api-Key': HEADER, 'X-Two': TOKEN}}
    assert client.post('/skills', json=body).status_code == 200
    return client, sr


def listed(client):
    return next(s for s in client.get('/skills').json() if s['name'] == 'ext')


def held(sr):
    return sr.get('ext').url, sr.get('ext').headers


def test_the_skill_list_hides_header_values(skills):
    client, _ = skills
    got = listed(client)
    clean(client.get('/skills').text)
    assert got['headers'] == {'X-Api-Key': '', 'X-Two': ''} and got['url'] == SHOWN
    assert sorted(got['headers_set']) == ['X-Api-Key', 'X-Two']


def test_saving_a_listed_skill_keeps_its_headers(skills):
    client, sr = skills
    got = listed(client)
    before = held(sr)
    body = {k: got[k] for k in ('url', 'headers', 'method', 'timeout', 'description')}
    assert client.put('/skills/ext', json=body).status_code == 200
    assert held(sr) == before
    assert client.post('/skills', json=dict(body, name='ext', type='external')).status_code == 200
    assert held(sr) == before


def test_a_removed_header_goes_and_a_new_value_replaces(skills):
    client, sr = skills
    client.put('/skills/ext', json={'headers': {'X-Api-Key': 'new-1'}})
    assert held(sr) == (URL, {'X-Api-Key': 'new-1'})


@pytest.mark.parametrize('body', [{'url': 'http://other.lan', 'headers': {'X-Api-Key': ''}},
                                  {'url': 'http://other.lan'}])
def test_a_changed_skill_url_drops_the_stored_headers(skills, body):
    client, sr = skills
    client.put('/skills/ext', json=body)
    assert held(sr) == ('http://other.lan', {})


def test_a_skill_call_sends_the_real_values_and_a_failure_does_not_say_them(skills, wire, monkeypatch, caplog):
    client, sr = skills
    assert sr.execute('ext', {})['isdone']
    assert wire.sent[-1][1]['X-Api-Key'] == HEADER
    monkeypatch.setenv('ROBOT_AGENT_DEBUG_RESPONSE', '1')
    wire.redirects = {'http://': (500, '')}
    out = sr.execute('ext', {})
    clean(json.dumps(out) + caplog.text)


def test_a_body_that_cannot_be_read_is_not_repeated(skills, connects):
    client, _ = skills
    got = client.post('/skills', json={'name': 'x', 'type': 'nope', 'headers': {'a': HEADER}})
    assert got.status_code == 422
    clean(got.text)
    got = connects[0].post('/connects', json={'type': 'nope', 'name': 'x', 'config': {'token': TOKEN}})
    assert got.status_code == 422
    clean(got.text)


def test_an_error_event_of_the_agent_socket_holds_no_url_password(monkeypatch):
    class Agent:
        async def run_direct(self, **_):
            raise RuntimeError(f'cannot reach {URL}')
            yield

    client = client_of(monkeypatch, agent_api, ua=Agent())
    with client.websocket_connect('/ws/agent') as socket:
        socket.send_json({'prompt': 'move', 'direct': True})
        event = socket.receive_json()
        while event['event'] != 'error':
            event = socket.receive_json()
    clean(json.dumps(event))
    assert 'cannot reach' in event['msg']


def test_another_llm_backend_gets_no_stored_key(monkeypatch, tmp_path):
    dm = DeviceManager(tmp_path)
    monkeypatch.setattr(DeviceManager, '_connect_llm', staticmethod(lambda entry, config: None))
    client = client_of(monkeypatch, devices_api, dm=dm)
    config = {'agent_name': 'brain', 'name': 'chatgpt', 'api_key': TOKEN}
    client.post('/connects', json={'type': 'llm', 'name': 'brain', 'config': config})
    shown = {'agent_name': 'brain', 'name': 'chatgpt'}
    client.put('/connects/brain', json={'name': 'brain', 'config': shown})
    assert dm.get_connect('brain').config['api_key'] == TOKEN
    client.put('/connects/brain', json={'name': 'brain', 'config': dict(shown, name='gemini')})
    assert 'api_key' not in dm.get_connect('brain').config


def test_an_empty_secret_field_that_was_never_set_stays():
    from robot_agent.core.secret_keep import keep
    assert keep({'password': '', 'a': 1}, {'password': '', 'a': 0}) == {'password': '', 'a': 1}
    assert keep({'password': ''}, {}) == {'password': ''}

"""``SERVER_CONFIGS``, the role look-up and the core ``warmup_servers`` skill (docs/server_warmup.md). Fake servers
only: ``requests`` and the vision / voice clients are replaced, nothing goes over a network."""

import types

import pytest

from robot_agent import skill_configs as sc
from robot_agent.connect import pool as pool_mod
from robot_agent.core import config_manager, server_configs, warmup

OLLAMA = 'http://fake-llm:1'
VISION = 'http://fake-vision:2'
VOICE = 'http://fake-voice:3'
VLA = 'http://fake-vla:4'


class Reply:
    def __init__(self, status=200):
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f'HTTP {self.status}')

    def json(self):
        return {'models': []}


class Servers:
    """Every fake server: what was asked of it, and which URLs / models fail."""

    def __init__(self):
        self.calls = []                 # (what, url, model)
        self.broken = set()             # a url or a model name

    def failing(self, *keys):
        return any(k in self.broken for k in keys)

    def post(self, url, json=None, timeout=None, **_):
        self.calls.append(('post', url, (json or {}).get('model')))
        return Reply(500 if self.failing(url.split('/api/')[0].split('/v1/')[0], (json or {}).get('model')) else 200)

    def client(self, pool, server):
        servers, url = self, server['url']

        class Client:
            def predict(self, model, image, **_):
                servers.calls.append(('predict', url, model))
                if servers.failing(url, model):
                    raise RuntimeError(f'no model {model}')

            def transcribe(self, audio, **_):
                servers.calls.append(('transcribe', url, server.get('model')))
                if servers.failing(url):
                    raise RuntimeError('voice down')
        return Client()


class Devices:
    """The part of DeviceManager the warm-up reads: ``pools()`` and ``saved_connect()``."""

    def __init__(self, pools=(), saved=None):
        self._pools = list(pools)
        self.saved = saved or {}

    def pools(self):
        return [(p.kind, p.cid, p) for p in self._pools]

    def saved_connect(self, cid):
        return self.saved.get(cid)


@pytest.fixture
def servers(monkeypatch):
    fake = Servers()
    monkeypatch.setattr(pool_mod.requests, 'post', fake.post)
    monkeypatch.setattr(pool_mod.requests, 'get', lambda *a, **k: Reply())
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client', lambda pool, s: fake.client(pool, s))
    return fake


def vlm_pool(*urls, cid='vlm'):
    return pool_mod.make_pool(cid, 'vlms', [{'provider': 'ollama', 'url': u, 'model': 'chat-model'} for u in urls or (OLLAMA,)])


def vision_pool(*urls, cid='vision'):
    return pool_mod.make_pool(cid, 'visions', [{'url': u} for u in urls or (VISION,)])


def voice_pool(cid='voice'):
    return pool_mod.make_pool(cid, 'voices', [{'url': VOICE}])


def vla_saved():
    return {'policy': {'type': 'http', 'name': 'policy', 'config': {'url': VLA + '/'}}}


@pytest.fixture
def robot(monkeypatch):
    """Install the running robot: ``robot(devices, SERVER_CONFIGS)``."""
    def install(devices, configs=None):
        import robot_agent.state as state_mod
        cm = types.SimpleNamespace(get=lambda name: configs if name == 'SERVER_CONFIGS' else None)
        monkeypatch.setattr(state_mod, 'current', lambda: types.SimpleNamespace(dm=devices, cm=cm))
        return devices
    return install


def role(kind, connection, model):
    return {'kind': kind, 'connection': connection, 'model': model}


# ── the config group ─────────────────────────────────────────────────
def test_server_configs_is_a_known_live_proxy_with_an_empty_default():
    assert 'SERVER_CONFIGS' in config_manager.KNOWN_CONFIGS
    assert sc.PROXY_REGISTRY['SERVER_CONFIGS'] is sc.SERVER_CONFIGS
    assert sc.SERVER_CONFIGS._default == {}


def test_get_skill_configs_lists_server_configs(tmp_path, monkeypatch):
    pytest.importorskip('fastapi')
    pytest.importorskip('httpx')
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from robot_agent.api import configs as configs_api
    cm = config_manager.ConfigManager(data_dir=tmp_path, robot_pkg='no_such_robot_pkg')
    monkeypatch.setattr(configs_api, 'current', lambda: types.SimpleNamespace(cm=cm))
    app = FastAPI()
    app.include_router(configs_api.router)
    with TestClient(app) as client:
        assert client.get('/skill-configs').json()['SERVER_CONFIGS'] == {}
        assert client.get('/skill-configs/SERVER_CONFIGS').json() == {}


# ── looking a role up (what a skill uses) ────────────────────────────
def test_server_role_gives_the_model_and_the_connection_pool(robot):
    pool = vision_pool()
    robot(Devices([pool]), {'detector': role('visions', 'vision', 'det-a')})
    got = server_configs.server_role('detector', kind='visions')
    assert (got.role, got.kind, got.connection, got.model, got.url) == ('detector', 'visions', 'vision', 'det-a', '')
    assert got.pool is pool


def test_server_role_of_a_vla_gives_the_url_of_its_connection(robot):
    robot(Devices(saved=vla_saved()), {'policy': role('vlas', 'policy', 'pol-a')})
    got = server_configs.server_role('policy')
    assert (got.model, got.url, got.pool) == ('pol-a', VLA, None)


def test_server_role_not_declared_is_none(robot):
    robot(Devices([vision_pool()]), {})
    assert server_configs.server_role('detector') is None


@pytest.mark.parametrize('entry, why', [
    ('det-a', 'must be'),
    ({'kind': 'voices', 'connection': 'vision', 'model': 'm'}, 'kind'),
    ({'kind': 'visions', 'model': 'm'}, 'connection'),
    ({'kind': 'visions', 'connection': 'vision', 'model': ''}, 'model'),
    (role('visions', 'nowhere', 'm'), "unknown connection 'nowhere'"),
    (role('visions', 'vlm', 'm'), 'is a vlms connection'),
    (role('vlas', 'nowhere', 'm'), "unknown connection 'nowhere'"),
])
def test_server_role_with_a_bad_entry_raises_and_names_the_role(robot, entry, why):
    robot(Devices([vision_pool(), vlm_pool()]), {'detector': entry})
    with pytest.raises(server_configs.ServerRoleError) as e:
        server_configs.server_role('detector')
    assert "'detector'" in str(e.value) and why in str(e.value)


def test_server_role_of_another_kind_than_the_skill_needs_raises(robot):
    robot(Devices([vlm_pool()]), {'detector': role('vlms', 'vlm', 'm')})
    with pytest.raises(server_configs.ServerRoleError, match="'detector'.*visions"):
        server_configs.server_role('detector', kind='visions')


# ── the warm-up ──────────────────────────────────────────────────────
def test_parse_kinds():
    assert warmup.parse_kinds(None) == warmup.parse_kinds([]) == ('vlms', 'visions', 'voices')
    assert warmup.parse_kinds('vlas, visions') == ('visions', 'vlas')
    with pytest.raises(ValueError, match='unknown kind audio'):
        warmup.parse_kinds(['audio'])


def test_warms_the_connections_and_every_declared_model(servers, robot):
    robot(Devices([vlm_pool(), vision_pool(), voice_pool()], vla_saved()),
          {'detector': role('visions', 'vision', 'det-a'), 'policy': role('vlas', 'policy', 'pol-a'),
           'judge': role('vlms', 'vlm', 'judge-model')})
    got = warmup.warmup_servers(kinds=['vlms', 'visions', 'voices', 'vlas'])
    assert got['isdone'] is True and got['level'] == 'ok' and got['skipped'] == {}
    assert {k: v['level'] for k, v in got['kinds'].items()} == dict.fromkeys(['vlms', 'visions', 'voices', 'vlas'], 'ok')
    assert sorted(servers.calls) == sorted([
        ('post', OLLAMA + '/api/generate', 'chat-model'), ('post', OLLAMA + '/api/generate', 'judge-model'),
        ('predict', VISION, 'det-a'), ('transcribe', VOICE, None), ('post', VLA + '/v1/models/load', 'pol-a')])
    row = got['kinds']['visions']['servers'][0]                  # the shape the dashboard reads
    assert set(row) == {'connection', 'idx', 'label', 'primary', 'ok', 'sec', 'error'}
    assert (row['connection'], row['idx'], row['primary'], row['ok']) == ('vision', 0, True, True)
    assert 'det-a' in row['label']
    assert len(got['kinds']['vlms']['servers']) == 1             # one row per server, both models in it


def test_every_enabled_server_of_a_connection_is_warmed(servers, robot):
    pool = vision_pool(VISION, 'http://fake-vision-2:2', 'http://fake-vision-3:2')
    pool.servers[2]['enabled'] = False
    robot(Devices([pool]), {'detector': role('visions', 'vision', 'det-a')})
    got = warmup.warmup_servers(kinds='visions')
    assert [r['idx'] for r in got['kinds']['visions']['servers']] == [0, 1]


def test_only_the_chosen_kinds_are_called_and_vlas_only_when_asked(servers, robot):
    robot(Devices([vlm_pool(), voice_pool()], vla_saved()), {'policy': role('vlas', 'policy', 'pol-a')})
    got = warmup.warmup_servers()
    assert sorted(got['kinds']) == ['vlms', 'voices'] and got['skipped'] == {'visions': 'no model declared'}
    assert not any('/v1/models/load' in url for _, url, _ in servers.calls)


def test_a_vision_connection_without_a_declared_model_is_skipped_not_green(servers, robot):
    robot(Devices([vision_pool()]), {})
    got = warmup.warmup_servers(kinds=['visions'])
    assert servers.calls == []                                   # nothing was loaded ...
    assert got['isdone'] is True and got['level'] == 'warn'      # ... so never 'ok', and no failure either
    assert got['kinds'] == {}                                    # the dashboard then shows msg in amber
    assert got['skipped'] == {'visions': 'no model declared'}
    assert 'Visions skipped: no model declared' in got['msg']


def test_a_skipped_kind_among_ready_ones_has_no_card_of_its_own(servers, robot):
    robot(Devices([vlm_pool(), vision_pool()]), {})
    got = warmup.warmup_servers(kinds='vlms, visions, vlas')
    assert list(got['kinds']) == ['vlms'] and got['kinds']['vlms']['level'] == 'ok'
    assert got['isdone'] is True and got['level'] == 'warn'
    assert 'Visions skipped: no model declared' in got['msg'] and 'VLAs skipped: no model declared' in got['msg']


def test_a_failed_server_of_a_kind_makes_it_an_error(servers, robot):
    robot(Devices([vision_pool()]), {'detector': role('visions', 'vision', 'det-a'),
                                     'embedder': role('visions', 'vision', 'emb-a')})
    servers.broken.add('det-a')
    got = warmup.warmup_servers(kinds='visions')
    row = got['kinds']['visions']['servers'][0]
    assert got['isdone'] is False and got['kinds']['visions']['level'] == 'error'
    assert "role 'detector'" in row['error'] and 'det-a' in row['error']
    assert ('predict', VISION, 'emb-a') in servers.calls          # the other model is still loaded


def test_the_pool_state_stays_down_after_one_of_its_models_failed(servers, robot):
    pool = vision_pool()
    robot(Devices([pool]), {'a': role('visions', 'vision', 'det-a'), 'b': role('visions', 'vision', 'emb-a')})
    servers.broken.add('det-a')
    warmup.warmup_servers(kinds='visions')
    assert pool.level() == 'error'                               # the Connections panel shows the same colour


def test_a_failed_main_server_with_a_working_fallback_is_a_warning(servers, robot):
    robot(Devices([vlm_pool(OLLAMA, 'http://fake-llm-2:1')]), {})
    servers.broken.add(OLLAMA)
    got = warmup.warmup_servers(kinds='vlms')
    assert got['isdone'] is True and got['level'] == got['kinds']['vlms']['level'] == 'warn'


def test_a_failed_vla_load_is_an_error(servers, robot, monkeypatch):
    import requests
    monkeypatch.setattr(requests, 'post', servers.post)
    robot(Devices(saved=vla_saved()), {'policy': role('vlas', 'policy', 'pol-a'), 'again': role('vlas', 'policy', 'pol-a')})
    servers.broken.add(VLA)
    got = warmup.warmup_servers(kinds='vlas')
    rows = got['kinds']['vlas']['servers']
    assert got['isdone'] is False and len(rows) == 1              # the same model on the same server once
    assert "role 'policy'" in rows[0]['error'] and 'HTTP 500' in rows[0]['error']


@pytest.mark.parametrize('entry, why', [
    (role('visions', 'nowhere', 'det-a'), "unknown connection 'nowhere'"),
    ({'kind': 'visions', 'connection': 'vision'}, 'model'),
    ({'kind': 'cameras', 'connection': 'vision', 'model': 'm'}, 'kind'),
    ('det-a', 'must be'),
])
def test_a_bad_entry_is_an_error_naming_the_role(servers, robot, entry, why):
    robot(Devices([vision_pool()]), {'detector': entry})
    got = warmup.warmup_servers(kinds='visions')
    row = got['kinds']['visions']['servers'][0]
    assert got['isdone'] is False and got['level'] == 'error' and got['skipped'] == {}
    assert "'detector'" in row['error'] and why in row['error'] and "'detector'" in got['msg']
    assert row['idx'] < 0 and 'detector' in row['label']


def test_a_bad_entry_beside_a_good_one_is_a_warning_not_green(servers, robot):
    robot(Devices([vision_pool()]), {'ok': role('visions', 'vision', 'det-a'), 'bad': role('visions', 'nowhere', 'm')})
    got = warmup.warmup_servers(kinds='visions')
    assert got['isdone'] is True and got['kinds']['visions']['level'] == 'warn'
    rows = got['kinds']['visions']['servers']
    assert len({(r['connection'], r['idx']) for r in rows}) == len(rows)    # the dashboard's row keys


def test_a_group_that_is_not_a_dict_is_an_error(servers, robot):
    robot(Devices([vision_pool()]), ['det-a'])
    got = warmup.warmup_servers(kinds='visions')
    assert got['isdone'] is False and 'SERVER_CONFIGS' in got['msg']


@pytest.mark.parametrize('configs', [{'detector': 'det-a'},
                                     {'detector': {'kind': 'cameras', 'connection': 'vision', 'model': 'm'}},
                                     ['det-a']])
def test_a_bad_entry_does_not_fail_a_kind_that_holds_no_role(servers, robot, configs):
    robot(Devices([voice_pool()]), configs)
    got = warmup.warmup_servers(kinds='voices')
    assert got['isdone'] is True and got['level'] == got['kinds']['voices']['level'] == 'ok'
    assert list(got['kinds']) == ['voices'] and 'detector' not in got['msg']


@pytest.mark.parametrize('kinds, why', [('audio', 'unknown kind audio'), (5, 'kinds must be'), (0, 'kinds must be'),
                                        ({'vlms': 1}, 'kinds must be')])
def test_kinds_that_cannot_be_read_are_refused(robot, kinds, why):
    robot(Devices())
    got = warmup.warmup_servers(kinds=kinds)
    assert got['isdone'] is False and got['level'] == 'error' and got['kinds'] == {} and why in got['msg']

"""The core ``warmup_servers`` skill: it warms the AI role cards (docs/server_warmup.md). Fake servers only:
``requests`` and the vision / voice clients are replaced, nothing goes over a network."""

import types

import pytest

from robot_agent.connect import pool as pool_mod
from robot_agent.core import config_manager, warmup

OLLAMA = 'http://fake-llm:1'
OLLAMA2 = 'http://fake-llm-2:1'
VISION = 'http://fake-vision:2'
VISION2 = 'http://fake-vision-2:2'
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
    """The part of DeviceManager the warm-up reads: ``pools()`` and ``resolve_id()``."""

    cards_on = True                  # the robot declares AI_CARDS (without: tests/test_ai_cards_review.py)

    def __init__(self, pools=(), aliases=None):
        self._pools = list(pools)
        self.aliases = aliases or {}

    def pools(self):
        return [(p.kind, p.cid, p) for p in self._pools]

    def resolve_id(self, name):
        return self.aliases.get(name, name)


@pytest.fixture
def servers(monkeypatch):
    fake = Servers()
    monkeypatch.setattr(pool_mod.requests, 'post', fake.post)
    monkeypatch.setattr(pool_mod.requests, 'get', lambda *a, **k: Reply())
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client', lambda pool, s: fake.client(pool, s))
    return fake


def card(cid, kind, *lines):
    return pool_mod.make_pool(cid, kind, pool_mod.normalize_servers(kind, [dict(s) for s in lines]))


def llm(cid='llm', *urls):
    return card(cid, 'vlms', *[{'provider': 'ollama', 'url': u, 'model': f'{cid}-model'} for u in urls or (OLLAMA,)])


def detector():
    return card('detector', 'visions', {'url': VISION, 'model': 'det-a'}, {'url': VISION2, 'model': 'det-b'})


def stt():
    return card('stt', 'voices', {'url': VOICE, 'model': 'ear'})


def policy():
    return card('policy', 'vlas', {'url': VLA, 'model': 'pol-a'})


@pytest.fixture
def robot(monkeypatch):
    """Install the running robot: ``robot(*pools, aliases=...)``."""
    def install(*pools, aliases=None):
        import robot_agent.state as state_mod
        devices = Devices(pools, aliases)
        monkeypatch.setattr(state_mod, 'current', lambda: types.SimpleNamespace(dm=devices))
        return devices
    return install


def test_server_configs_is_gone():
    from robot_agent import skill_configs as sc
    assert 'SERVER_CONFIGS' not in config_manager.KNOWN_CONFIGS and 'SERVER_CONFIGS' not in sc.PROXY_REGISTRY
    with pytest.raises(ImportError):
        from robot_agent.core import server_configs  # noqa: F401


def test_parse_kinds():
    assert warmup.parse_kinds(None) == warmup.parse_kinds([]) == ('vlms', 'visions', 'voices')
    assert warmup.parse_kinds('vlas, visions') == ('visions', 'vlas')
    with pytest.raises(ValueError, match='unknown kind audio'):
        warmup.parse_kinds(['audio'])


def test_warms_line_one_of_every_card(servers, robot):
    robot(llm('llm', OLLAMA, OLLAMA2), detector(), stt(), policy())
    got = warmup.warmup_servers(kinds=['vlms', 'visions', 'voices', 'vlas'])
    assert got['isdone'] is True and got['level'] == 'ok' and got['skipped'] == {}
    assert {k: v['level'] for k, v in got['kinds'].items()} == dict.fromkeys(['vlms', 'visions', 'voices', 'vlas'], 'ok')
    assert sorted(servers.calls) == sorted([
        ('post', OLLAMA + '/api/generate', 'llm-model'), ('predict', VISION, 'det-a'), ('transcribe', VOICE, 'ear'),
        ('post', VLA + '/v1/models/load', 'pol-a')])
    row = got['kinds']['visions']['servers'][0]                  # the shape the dashboard reads
    assert set(row) == {'connection', 'idx', 'label', 'primary', 'ok', 'sec', 'error'}
    assert (row['connection'], row['idx'], row['primary'], row['ok']) == ('detector', 0, True, True)
    assert 'det-a' in row['label']


def test_the_reserve_lines_only_when_asked(servers, robot):
    robot(detector())
    got = warmup.warmup_servers(kinds='visions', all_lines=True)
    assert [(r['idx'], r['primary']) for r in got['kinds']['visions']['servers']] == [(0, True), (1, False)]
    assert ('predict', VISION2, 'det-b') in servers.calls


def test_line_one_is_the_first_enabled(servers, robot):
    pool = detector()
    pool.servers[0]['enabled'] = False
    robot(pool)
    warmup.warmup_servers(kinds='visions')
    assert servers.calls == [('predict', VISION2, 'det-b')]


def test_cards_picks_cards_of_any_kind(servers, robot):
    robot(llm(), llm('judge'), policy(), aliases={'vlaserve': 'policy'})
    got = warmup.warmup_servers(cards='judge, vlaserve')
    assert sorted(got['kinds']) == ['vlas', 'vlms'] and got['skipped'] == {}
    assert sorted(servers.calls) == [('post', OLLAMA + '/api/generate', 'judge-model'),
                                     ('post', VLA + '/v1/models/load', 'pol-a')]


def test_an_unknown_card_is_refused(servers, robot):
    robot(llm())
    got = warmup.warmup_servers(cards=['nothing'])
    assert got['isdone'] is False and 'nothing' in got['msg'] and servers.calls == []


def test_only_the_chosen_kinds_are_called_and_vlas_only_when_asked(servers, robot):
    robot(llm(), stt(), policy())
    got = warmup.warmup_servers()
    assert sorted(got['kinds']) == ['vlms', 'voices'] and got['skipped'] == {'visions': 'no model declared'}
    assert not any('/v1/models/load' in url for _, url, _ in servers.calls)


def test_a_vision_connection_without_a_model_is_skipped_not_green(servers, robot):
    robot(card('visionserve', 'visions', {'url': VISION}))
    got = warmup.warmup_servers(kinds=['visions'])
    assert servers.calls == []                                   # nothing was loaded ...
    assert got['isdone'] is True and got['level'] == 'warn'      # ... so never 'ok', and no failure either
    assert got['kinds'] == {} and got['skipped'] == {'visions': 'no model declared'}
    assert 'Visions skipped: no model declared' in got['msg']


def test_a_failed_card_is_an_error_and_stays_down(servers, robot):
    pool = card('detector', 'visions', {'url': VISION, 'model': 'det-a'})
    robot(pool)
    servers.broken.add('det-a')
    got = warmup.warmup_servers(kinds='visions')
    assert got['isdone'] is False and got['kinds']['visions']['level'] == 'error'
    assert pool.level() == 'error'                               # the Connections panel shows the same colour


def test_a_failed_main_server_with_a_working_reserve_is_a_warning(servers, robot):
    robot(llm('llm', OLLAMA, OLLAMA2))
    servers.broken.add(OLLAMA)
    got = warmup.warmup_servers(kinds='vlms', all_lines=True)
    assert got['isdone'] is True and got['level'] == got['kinds']['vlms']['level'] == 'warn'


def test_a_failed_vla_load_is_an_error(servers, robot):
    robot(policy())
    servers.broken.add(VLA)
    got = warmup.warmup_servers(kinds='vlas')
    rows = got['kinds']['vlas']['servers']
    assert got['isdone'] is False and len(rows) == 1 and 'HTTP 500' in rows[0]['error']


@pytest.mark.parametrize('kinds, why', [('audio', 'unknown kind audio'), (5, 'kinds must be'), (0, 'kinds must be'),
                                        ({'vlms': 1}, 'kinds must be')])
def test_kinds_that_cannot_be_read_are_refused(robot, kinds, why):
    robot()
    got = warmup.warmup_servers(kinds=kinds)
    assert got['isdone'] is False and got['level'] == 'error' and got['kinds'] == {} and why in got['msg']

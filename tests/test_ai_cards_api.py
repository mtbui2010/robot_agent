"""``/ai/cards`` and ``/ai/models`` (docs/ai_cards.md "HTTP API")."""

import types

import pytest

from ai_cards_support import (LLM, LLM2, VISION, VOICE, Reply, card_item, declare, install_servers, llm_item,
                              location, saved, start)

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi import FastAPI                                      # noqa: E402
from fastapi.testclient import TestClient                        # noqa: E402

from robot_agent.api import ai as ai_api                         # noqa: E402

DECLARED = {'detector': {'kind': 'visions', 'skills': ['find', 'pick'], 'servers': [{'url': VISION, 'model': 'det-a'}]}}
CARD_KEYS = {'name', 'kind', 'locked', 'skills', 'aliases', 'level', 'using', 'overridden_by', 'servers'}
LINE_KEYS = {'url', 'model', 'provider', 'api_key_env', 'enabled', 'num_ctx', 'keep_alive', 'timeout', 'think',
             'status', 'error', 'last_sec', 'key_set'}


@pytest.fixture
def servers(monkeypatch):
    declare(monkeypatch, DECLARED)
    return install_servers(monkeypatch)


@pytest.fixture
def api(monkeypatch, tmp_path, servers):
    for name in ('ROBOT_AGENT_UNDERSTAND_MODEL', 'ROBOT_AGENT_TRANSLATE_MODEL'):
        monkeypatch.delenv(name, raising=False)

    def make(items=None, **kw):
        dm = start(monkeypatch, location(tmp_path, items), **kw)
        import robot_agent.state as state_mod
        monkeypatch.setattr(ai_api, 'current', state_mod.current)
        app = FastAPI()
        app.include_router(ai_api.router)
        return TestClient(app), dm
    return make


def cards(client):
    return {c['name']: c for c in client.get('/ai/cards').json()['cards']}


def test_a_card_lists_its_lines_with_their_state(api):
    client, _ = api([llm_item('ollama', active=True)])
    got = cards(client)
    assert list(got) == ['vlm', 'detector']
    assert set(got['vlm']) == CARD_KEYS and set(got['vlm']['servers'][0]) == LINE_KEYS
    assert (got['vlm']['kind'], got['vlm']['locked'], got['vlm']['aliases']) == ('vlms', True, ['ollama', 'llm'])
    assert (got['detector']['skills'], got['detector']['locked'], got['detector']['level']) == (
        ['find', 'pick'], False, 'unknown')
    assert got['detector']['servers'][0]['model'] == 'det-a' and got['detector']['using'] is None


def test_the_locked_card_is_listed_before_it_exists(api):
    client, _ = api([])
    got = cards(client)['vlm']
    assert (got['servers'], got['level'], got['locked'], got['kind']) == ([], 'error', True, 'vlms')


def test_a_card_served_by_a_later_line_is_a_warning(api):
    client, dm = api([card_item('mine', 'visions', {'url': VISION, 'model': 'm', 'enabled': False},
                                {'url': VISION + '9', 'model': 'm'})])
    from robot_agent.core.ai_cards import ai
    ai('mine').predict(image='img')
    got = cards(client)['mine']
    assert (got['level'], got['using']) == ('warn', 1)
    assert [s['status'] for s in got['servers']] == ['off', 'ok']


def test_put_creates_renames_and_replaces(api, tmp_path):
    client, dm = api([])
    body = {'kind': 'visions', 'servers': [{'url': VISION + '/', 'model': 'm', 'status': 'ok', 'last_sec': 1}]}
    got = client.put('/ai/cards/mine', json=body).json()
    assert (got['ok'], got['name'], got['error']) == (True, 'mine', '')
    assert saved(tmp_path)['mine']['config']['servers'] == [{'url': VISION, 'model': 'm', 'enabled': True}]
    assert client.put('/ai/cards/mine', json=dict(body, new_name='yours')).json()['name'] == 'yours'
    assert 'mine' not in saved(tmp_path) and 'yours' in saved(tmp_path)


@pytest.mark.parametrize('name, body, why', [
    ('Bad Name', {'kind': 'visions', 'servers': [{'url': VISION}]}, 'name'),
    ('x' * 41, {'kind': 'visions', 'servers': [{'url': VISION}]}, 'name'),
    ('lamp', {'kind': 'visions', 'servers': [{'url': VISION}]}, 'not a card'),
    ('mine', {'kind': 'cameras', 'servers': [{'url': VISION}]}, 'kind'),
    ('mine', {'kind': 'visions', 'servers': []}, 'at least one'),
    ('mine', {'kind': 'visions', 'servers': [{'model': 'm'}]}, 'url'),
    ('mine', {'kind': 'visions', 'servers': [{'url': 'fake-vision:2'}]}, 'http'),
    ('mine', {'kind': 'vlms', 'servers': [{'provider': 'openai', 'model': 'm', 'api_key_env': 'sk-123'}]}, 'variable'),
    ('mine', {'kind': 'vlms', 'servers': [{'url': LLM, 'num_ctx': 'many'}]}, 'num_ctx'),
    ('vlm', {'kind': 'visions', 'servers': [{'url': VISION}]}, 'vlms'),
    ('stt', {'kind': 'vlms', 'servers': [{'url': LLM}]}, 'voices'),
    ('vlm', {'kind': 'vlms', 'servers': [{'url': LLM}], 'new_name': 'brain'}, 'locked'),
    ('detector', {'kind': 'visions', 'servers': [{'url': VISION}], 'new_name': 'vlm'}, 'already'),
])
def test_put_refuses_with_a_sentence(api, name, body, why):
    client, _ = api([llm_item('ollama', active=True),
                     {'type': 'switchbot', 'name': 'lamp', 'config': {'agent_name': 'lamp', 'mac': 'AA:BB:CC:DD:EE:FF'}}])
    got = client.put(f'/ai/cards/{name}', json=body).json()
    assert got['ok'] is False and why in got['error'], got


def test_a_model_that_is_not_downloaded_is_saved_with_a_warning(api, servers, monkeypatch):
    client, _ = api([])
    from robot_agent.core.ai_cards import models
    monkeypatch.setattr(models.requests, 'get', lambda url, **_: Reply(
        [{'name': 'det-a', 'state': 'not_downloaded'}, {'name': 'det-b', 'state': 'loaded'}]))
    got = client.put('/ai/cards/mine', json={'kind': 'visions', 'servers': [{'url': VISION, 'model': 'det-a'}]}).json()
    assert got['ok'] is True and 'download' in got['warning'] and 'det-a' not in got['warning']   # no echo
    got = client.put('/ai/cards/mine', json={'kind': 'visions', 'servers': [{'url': VISION, 'model': 'det-b'}]}).json()
    assert got['warning'] == ''


def test_delete_dismisses_and_restore_brings_back(api, tmp_path):
    client, _ = api([llm_item('ollama', active=True)])
    assert client.delete('/ai/cards/llm').json()['ok'] is False
    assert client.delete('/ai/cards/detector').json() == {'ok': True, 'error': ''}
    got = client.get('/ai/cards').json()
    assert got['missing'] == [{'name': 'detector', 'kind': 'visions', 'skills': ['find', 'pick'],
                               'servers': got['missing'][0]['servers']}]
    assert got['missing'][0]['servers'][0]['model'] == 'det-a'
    restored = client.post('/ai/cards/detector/restore').json()
    assert (restored['ok'], restored['name']) == (True, 'detector') and 'detector' in saved(tmp_path)
    assert client.post('/ai/cards/detector/restore').json()['ok'] is False
    assert client.post('/ai/cards/unknown/restore').json()['ok'] is False
    assert client.delete('/ai/cards/unknown').json()['ok'] is False
    import json
    assert json.loads((tmp_path / 'ai_cards.json').read_text()) == {'dismissed': [], 'migrated': True}


def test_an_override_of_a_step_is_reported(api, monkeypatch):
    client, _ = api([llm_item('ollama', active=True), card_item('understand', 'vlms', {'url': LLM, 'model': 'u'}),
                     card_item('translate', 'vlms', {'url': LLM, 'model': 't'})])
    monkeypatch.setenv('ROBOT_AGENT_UNDERSTAND_MODEL', 'forced')
    got = cards(client)
    assert got['understand']['overridden_by'] == 'ROBOT_AGENT_UNDERSTAND_MODEL=forced'
    assert got['translate']['overridden_by'] is None and got['vlm']['overridden_by'] is None


def test_the_llm_set_by_the_api_is_reported_on_llm_and_plan(api):
    client, _ = api([llm_item('ollama', active=True)], llm_cfg={'name': 'llama', 'model': 'x'})
    assert 'llm-config' in cards(client)['vlm']['overridden_by']


@pytest.mark.parametrize('kind, provider, reply, expect', [
    ('vlms', 'ollama', {'models': [{'name': 'a'}, {'name': 'b'}]}, [{'name': 'a'}, {'name': 'b'}]),
    ('visions', '', [{'name': 'd', 'state': 'not_downloaded'}], [{'name': 'd', 'state': 'not_downloaded'}]),
    ('vlas', '', {'data': [{'id': 'p'}]}, [{'name': 'p'}]),
])
def test_the_models_of_a_server(api, monkeypatch, kind, provider, reply, expect):
    client, _ = api([])
    from robot_agent.core.ai_cards import models
    monkeypatch.setattr(models.requests, 'get', lambda url, **_: Reply(reply))
    got = client.get('/ai/models', params={'kind': kind, 'url': VISION, 'provider': provider}).json()
    assert got == {'listable': True, 'models': expect, 'error': ''}


def test_speech_and_cloud_names_are_typed(api):
    client, _ = api([])
    for params in ({'kind': 'voices', 'url': VOICE}, {'kind': 'vlms', 'provider': 'openai'}):
        assert client.get('/ai/models', params=params).json() == {'listable': False, 'models': [], 'error': ''}
    assert 'url' in client.get('/ai/models', params={'kind': 'visions', 'url': 'file:///etc'}).json()['error']


def test_only_the_robot_computer_may_change_cards_or_probe_a_url(api, monkeypatch):
    from robot_agent.api import dashboards
    from robot_agent.api.origin_guard import OriginGuard
    guard = OriginGuard(None, lambda: (), local_only=dashboards.LOCAL_ONLY)
    for method, path in (('PUT', '/ai/cards/x'), ('DELETE', '/ai/cards/x'), ('POST', '/ai/cards/x/restore')):
        assert guard.is_local_only(method, path)
    client, _ = api([])
    monkeypatch.setattr(ai_api, 'local_refusal', lambda host, machine: ('not here', ''))
    assert client.get('/ai/models', params={'kind': 'visions', 'url': VISION}).status_code == 403


def test_the_app_serves_the_routes():
    import inspect

    from robot_agent import app_factory
    assert 'ai.router' in inspect.getsource(app_factory.create_app)


def test_the_old_connects_calls_cannot_delete_or_rename_llm(api, monkeypatch):
    from robot_agent.api import devices
    _, dm = api([llm_item('ollama', active=True)])
    import robot_agent.state as state_mod
    monkeypatch.setattr(devices, 'current', state_mod.current)
    assert devices.remove_connect('vlm')['ok'] is False
    config = dict(dm.get_connect('vlm').config, agent_name='brain')
    assert 'locked' in devices.update_connect('vlm', devices.UpdateConnectReq(name='brain', config=config))['error']
    kept = devices.UpdateConnectReq(name='vlm', config={'agent_name': 'vlm', 'servers': [{'url': LLM2, 'model': 'b'}]})
    assert devices.update_connect('vlm', kept)['error'] == '' and dm.get_connect('ollama').id == 'vlm'


def test_get_then_put_keeps_every_stored_field_of_a_line(api, tmp_path):
    stored = {'provider': 'ollama', 'url': LLM2, 'model': 'm', 'enabled': True, 'num_ctx': 4096, 'keep_alive': '5m',
              'timeout': 7.0, 'think': False, 'slow_sec': 3.0, 'num_predict': 64}     # the last one: no form knows it
    client, dm = api([card_item('plan', 'vlms', stored)])
    line = next(c for c in client.get('/ai/cards').json()['cards'] if c['name'] == 'plan')['servers'][0]
    assert line['slow_sec'] == 3.0 and line['num_predict'] == 64
    assert client.put('/ai/cards/plan', json={'kind': 'vlms', 'servers': [line]}).json()['ok']
    assert dm.get_connect('plan').config['servers'] == [stored]


def test_a_foreign_page_on_the_robot_computer_cannot_probe_and_redirects_are_not_followed(api, monkeypatch):
    client, _ = api([])
    from robot_agent.core.ai_cards import models
    asked = {}
    monkeypatch.setattr(models.requests, 'get', lambda url, **kw: asked.update(kw) or Reply({'models': []}))
    params = {'kind': 'visions', 'url': VISION}
    assert client.get('/ai/models', params=params, headers={'Origin': 'http://evil.example'}).status_code == 403
    assert asked == {}
    assert client.get('/ai/models', params=params).status_code == 200 and asked['allow_redirects'] is False

"""Review findings of the AI role cards (docs/ai_cards.md): opt-in by AI_CARDS, a one-time migration, nothing lost or
taken over, one probe per run, files that cannot be read, concurrent edits, lines without a model."""

import json
import threading
import time
import types
from pathlib import Path

import pytest

from ai_cards_support import (LLM, LLM2, VISION, VOICE, VLA, card_item, declare, install_servers, llm_item, location,
                              saved, start)
from robot_agent import utils
from robot_agent.core import warmup
from robot_agent.core.ai_cards import CardError, ai, step_llm

LLM3 = 'http://fake-llm-3:1'
DECLARED = {'vlm': {'kind': 'vlms', 'servers': [{'provider': 'ollama', 'url': LLM3, 'model': 'declared-chat'}]},
            'stt': {'kind': 'voices', 'servers': [{'url': VOICE + '8', 'model': 'declared-ear'}]}}
ROLES = {'SERVER_CONFIGS': {'detector': {'kind': 'visions', 'connection': 'vision', 'model': 'det-a'}}}
KEYED = {'type': 'llm', 'name': 'gpt', 'config': {'name': 'chatgpt', 'agent_name': 'gpt', 'api_key': 'k',
                                                  'model': 'cloud-m', 'is_active': True}}


@pytest.fixture(autouse=True)
def servers(monkeypatch):
    declare(monkeypatch, {})
    monkeypatch.setattr(utils, '_llm_client', None)
    monkeypatch.setattr(utils, '_card_client', None, raising=False)
    return install_servers(monkeypatch)


def old_items():
    return [llm_item('ollama', active=True), llm_item('other', url=LLM2, model='chat-b'),
            {'type': 'stt', 'name': 'whisper', 'config': {'url': VOICE, 'model': 'ear'}},
            card_item('translate', 'vlms', {'url': LLM2, 'model': 't'})]


def files(path):
    return {p.name: p.read_bytes() for p in path.iterdir()}


# ── opt-in: a robot without AI_CARDS is as before ────────────────────
def test_without_ai_cards_nothing_is_migrated_written_locked_or_aliased(monkeypatch, tmp_path):
    declare(monkeypatch, None)
    location(tmp_path, old_items(), ROLES)
    before = (tmp_path / 'skill_configs_override.json').read_bytes()
    dm = start(monkeypatch, tmp_path)
    assert dm.cards_on is False and list(saved(tmp_path)) == ['ollama', 'other', 'whisper', 'translate']
    assert (tmp_path / 'skill_configs_override.json').read_bytes() == before
    assert not (tmp_path / 'ai_cards.json').exists()
    assert dm.card_entry('translate') is None and step_llm(dm, 'translate') is None and dm.card_entries() == []
    assert dm.is_locked('vlm') is False and dm.get_connect('vlm') is None
    assert 'card' not in dm.active_llm_config()
    dm.remove_connect('translate')
    assert not (tmp_path / 'ai_cards.json').exists()


def test_without_ai_cards_the_planner_line_is_not_probed_and_helpers_keep_their_client(monkeypatch, tmp_path, servers):
    declare(monkeypatch, None)
    two = card_item('vlm', 'vlms', {'url': LLM, 'model': 'a', 'think': True, 'keep_alive': '1m'},
                    {'url': LLM2, 'model': 'b'})
    two['config']['is_active'] = True
    dm = start(monkeypatch, location(tmp_path, [two]))
    servers.broken.add(LLM)
    assert dm.active_llm_config()['url'] == LLM and servers.calls == []
    first = utils._llm({'name': 'pool', 'connection': 'vlm'})
    assert utils._llm({'name': 'pool', 'connection': 'nothing'}) is first
    servers.broken.clear()
    sent = []
    monkeypatch.setattr(servers, 'post', lambda *a, **k: None)
    from robot_agent.connect import pool as pool_mod
    monkeypatch.setitem(pool_mod._CHAT, 'ollama', lambda sess, s, body, t: sent.append(s) or 'ok')
    dm.get_connect('vlm').pool.chat({'messages': []})
    assert 'think' not in sent[0] and 'keep_alive' not in sent[0]


def test_without_ai_cards_warm_up_is_as_before(monkeypatch, tmp_path, servers):
    declare(monkeypatch, None)
    items = [card_item('vlm', 'vlms', {'url': LLM, 'model': 'a'}, {'url': LLM2, 'model': 'b'}),
             card_item('visionserve', 'visions', {'url': VISION, 'model': 'm'})]
    start(monkeypatch, location(tmp_path, items))
    got = warmup.warmup_servers(cards=['visionserve'], all_lines=False)        # unknown arguments there: ignored
    assert [r['idx'] for r in got['kinds']['vlms']['servers']] == [0, 1]
    assert got['skipped'] == {'visions': 'no model declared', 'voices': 'no model declared'}
    assert not any(what == 'predict' for what, _, _ in servers.calls)


def test_without_ai_cards_the_ai_routes_are_not_there(monkeypatch, tmp_path):
    pytest.importorskip('fastapi')
    pytest.importorskip('httpx')
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from robot_agent import state as state_mod
    from robot_agent.api import ai as ai_api
    declare(monkeypatch, None)
    start(monkeypatch, tmp_path)
    monkeypatch.setattr(ai_api, 'current', state_mod.current)
    app = FastAPI()
    app.include_router(ai_api.router)
    client = TestClient(app)
    assert client.get('/ai/cards').status_code == 404
    assert client.get('/ai/models', params={'kind': 'visions', 'url': VISION}).status_code == 404
    assert client.put('/ai/cards/x', json={'kind': 'visions', 'servers': [{'url': VISION}]}).status_code == 404
    assert client.delete('/ai/cards/x').status_code == 404


# ── 1: the migration happens once ────────────────────────────────────
def test_a_deleted_or_renamed_card_is_not_remade_by_a_later_start(monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, old_items()))
    dm.remove_connect('stt')
    dm.add_connect('voices', 'dictation', {'agent_name': 'dictation', 'servers': [{'url': VOICE + '9'}]})
    before = list(saved(tmp_path))
    start(monkeypatch, tmp_path)
    assert list(saved(tmp_path)) == before and 'stt' not in before
    assert json.loads((tmp_path / 'ai_cards.json').read_text())['migrated'] is True


def test_the_migration_skips_a_dismissed_name_and_a_card(monkeypatch, tmp_path):
    declare(monkeypatch, {'ears': {'kind': 'voices', 'servers': [{'url': VOICE + '7'}]}})
    items = [card_item('ears', 'voices', {'url': VOICE}), card_item('mine', 'voices', {'url': VOICE + '9'},
                                                                    aliases=['x'])]
    location(tmp_path, items)
    start(monkeypatch, tmp_path)
    assert list(saved(tmp_path)) == ['ears', 'mine']
    other = tmp_path / 'b'
    other.mkdir()
    location(other, [{'type': 'stt', 'name': 'whisper', 'config': {'url': VOICE}}])
    (other / 'ai_cards.json').write_text('{"dismissed": ["stt"]}')
    start(monkeypatch, other)
    assert list(saved(other)) == ['whisper', 'ears']                  # not renamed; the declared card is added


# ── 3: a connection that cannot move keeps its place ─────────────────
def test_a_declared_llm_never_takes_over_from_a_connection_that_cannot_move(monkeypatch, tmp_path, capsys):
    declare(monkeypatch, DECLARED)
    dm = start(monkeypatch, location(tmp_path, [KEYED]))
    assert 'vlm' not in saved(tmp_path) and 'stt' in saved(tmp_path)
    assert dm.active_llm_config() == {}                 # a key-holding connection cannot become the card: no fallback to it
    assert 'API key' in capsys.readouterr().out
    start(monkeypatch, tmp_path)
    assert 'vlm' not in saved(tmp_path)


# ── 4: the other connections keep their own server ───────────────────
def test_only_the_main_connection_is_moved(monkeypatch, tmp_path):
    items = [llm_item('first', url=LLM2, model='chat-b'), llm_item('ollama', active=True)]
    original = json.loads(json.dumps(items[0]))
    dm = start(monkeypatch, location(tmp_path, items))
    got = saved(tmp_path)
    assert got['first'] == original and got['vlm']['config']['aliases'] == ['ollama', 'llm']
    assert [(s['url'], s['enabled']) for s in got['vlm']['config']['servers']] == [(LLM, True), (LLM2, False)]
    assert (dm.get_connect('first').id, dm.get_connect('first').config['url']) == ('first', LLM2)


# ── 5: the planner stops at the first healthy line ───────────────────
def test_the_planner_probe_stops_at_the_first_line_that_answers(monkeypatch, tmp_path, servers):
    three = card_item('llm', 'vlms', *[{'url': u, 'model': 'm'} for u in (LLM, LLM2, LLM3)])
    dm = start(monkeypatch, location(tmp_path, [three]))
    assert dm.active_llm_config()['url'] == LLM
    assert [url for _, url, _ in servers.calls] == [LLM + '/api/version']
    del servers.calls[:]
    servers.broken.add(LLM)
    assert dm.active_llm_config()['url'] == LLM2
    assert [url for _, url, _ in servers.calls] == [LLM + '/api/version', LLM2 + '/api/version']


# ── 6: a file that should be there and cannot be read ────────────────
@pytest.mark.parametrize('how', ['broken', 'broken with a backup', 'missing', 'missing with a backup'])
def test_connections_that_cannot_be_read_are_not_written_over(monkeypatch, tmp_path, how):
    declare(monkeypatch, DECLARED)
    location(tmp_path, None, ROLES)
    if how.startswith('broken'):
        (tmp_path / 'connections.json').write_text('[{"type":')
    if how.endswith('backup'):
        (tmp_path / 'connections.json.bak').write_text(json.dumps([card_item('vision', 'visions', {'url': VISION})]))
    before = files(tmp_path)
    start(monkeypatch, tmp_path)
    after = files(tmp_path)
    for name in ('connections.json', 'skill_configs_override.json', 'ai_cards.json'):
        assert after.get(name) == before.get(name), name


# ── 7: concurrent edits ──────────────────────────────────────────────
def run_together(*calls):
    threads = [threading.Thread(target=c) for c in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def test_two_deletes_are_both_remembered(monkeypatch, tmp_path):
    from robot_agent.core.ai_cards import declared
    declare(monkeypatch, {n: {'kind': 'voices', 'servers': [{'url': VOICE}]} for n in ('one', 'two')})
    for method in ('read_text', 'read_bytes'):
        real = getattr(Path, method)

        def slow(self, *a, _real=real, **k):
            out = _real(self, *a, **k)
            if self.name == 'ai_cards.json':
                time.sleep(0.05)
            return out
        monkeypatch.setattr(Path, method, slow)
    (tmp_path / 'ai_cards.json').write_text('{"dismissed": []}')
    run_together(lambda: declared.dismiss(tmp_path, 'cardbot', 'one'),
                 lambda: declared.dismiss(tmp_path, 'cardbot', 'two'))
    assert sorted(declared.dismissed(tmp_path)) == ['one', 'two']


def test_two_renames_onto_one_name_refuse_one(monkeypatch, tmp_path):
    from robot_agent.core.ai_cards import manage
    items = [card_item(n, 'visions', {'url': VISION}) for n in ('aa', 'bb')]
    dm = start(monkeypatch, location(tmp_path, items))
    real = dm.add_connect

    def slow(*a, **k):
        time.sleep(0.05)
        return real(*a, **k)
    monkeypatch.setattr(dm, 'add_connect', slow)
    got = []
    run_together(*[lambda n=n: got.append(manage.put_card(dm, n, 'visions', [{'url': VISION, 'model': n}], 'cc'))
                   for n in ('aa', 'bb')])
    assert sorted(r['ok'] for r in got) == [False, True]
    assert len(saved(tmp_path)) == 2 and 'cc' in saved(tmp_path)


# ── 8: a line without a model ────────────────────────────────────────
@pytest.mark.parametrize('kind, call', [('visions', lambda c: c.predict(image='img')),
                                        ('vlms', lambda c: c.chat(prompt='hi')),
                                        ('vlas', lambda c: c.post('/v1/act', {}))])
def test_a_line_without_a_model_is_refused_before_any_server(monkeypatch, tmp_path, servers, kind, call):
    url = {'visions': VISION, 'vlms': LLM, 'vlas': VLA}[kind]
    dm = start(monkeypatch, location(tmp_path, [card_item('plan' if kind == 'vlms' else 'mine', kind, {'url': url})]))
    name = 'plan' if kind == 'vlms' else 'mine'
    with pytest.raises(CardError, match='no model'):
        call(ai(name))
    assert dm.get_connect(name).pool.state[0].status == 'unknown' and servers.calls == []


@pytest.mark.parametrize('step, key', [('understand', 'understand_model_lang'), ('dialog', 'dialog_model_lang')])
def test_a_per_language_model_is_reported(monkeypatch, step, key):
    from robot_agent.core.ai_cards import manage
    monkeypatch.delenv(f'ROBOT_AGENT_{step.upper()}_MODEL', raising=False)
    monkeypatch.delenv('ROBOT_AGENT_' + key.upper(), raising=False)
    assert key in manage.overridden_by(step, {key: {'zz': 'm'}}, False)
    monkeypatch.setenv('ROBOT_AGENT_' + key.upper(), '{"zz": "m"}')
    assert 'ROBOT_AGENT_' + key.upper() in manage.overridden_by(step, {}, False)


# ── a card that is not configured has its own error ──────────────────
def test_only_a_missing_card_raises_card_not_configured(monkeypatch, tmp_path):
    from robot_agent.core.ai_cards import CardNotConfigured
    off = card_item('off', 'visions', {'url': VISION, 'enabled': False})
    start(monkeypatch, location(tmp_path, [off]))
    assert issubclass(CardNotConfigured, CardError)
    with pytest.raises(CardNotConfigured, match='is not configured'):
        ai('nothing', kind='visions')
    for name, kind in (('off', None), ('off', 'vlms')):
        with pytest.raises(CardError) as raised:
            ai(name, kind)
        assert not isinstance(raised.value, CardNotConfigured)

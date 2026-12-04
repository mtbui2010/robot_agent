"""``ai()``: calling a role card (docs/ai_cards.md "Calling a card")."""

import pytest

from ai_cards_support import (LLM, LLM2, VISION, VISION2, VLA, VOICE, card_item, declare, install_servers,
                              llm_item, location, start)
from robot_agent.core.ai_cards import CardError, ai


@pytest.fixture
def servers(monkeypatch):
    declare(monkeypatch, {})
    return install_servers(monkeypatch)


def detector(**line1):
    return card_item('detector', 'visions', {'url': VISION, 'model': 'det-a', **line1},
                     {'url': VISION2, 'model': 'det-b'})


def test_a_vision_card_asks_the_model_of_its_line(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [detector()]))
    card = ai('detector', kind='visions')
    assert card.used is None
    out = card.predict(image='img', prompt='cup.', box_threshold=0.25)
    assert out == {'url': VISION, 'model': 'det-a', 'prompt': 'cup.', 'box_threshold': 0.25}
    assert card.used == {'line': 0, 'label': 'fake-vision:2', 'model': 'det-a', 'fallback': False}


def test_a_failed_line_is_skipped_for_the_cooldown(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [detector()]))
    servers.broken.add(VISION)
    card = ai('detector')
    assert card.predict(image='img')['model'] == 'det-b'
    assert card.used == {'line': 1, 'label': 'fake-vision-2:2', 'model': 'det-b', 'fallback': True}
    servers.broken.clear()
    servers.calls.clear()
    card.predict(image='img')                                    # line 1 is in its 60 s cooldown
    assert [c[1] for c in servers.calls] == [VISION2]


def test_a_disabled_first_line_is_a_fallback(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [detector(enabled=False)]))
    card = ai('detector')
    card.predict(image='img')
    assert card.used['line'] == 1 and card.used['fallback'] is True


@pytest.mark.parametrize('name, kind, why', [
    ('nothing', None, 'not configured'),
    ('detector', 'vlms', 'visions card'),
    ('off', None, 'no enabled line'),
    ('camera', None, 'not configured'),
])
def test_a_card_that_cannot_be_used_says_why(servers, monkeypatch, tmp_path, name, kind, why):
    items = [detector(), card_item('off', 'visions', {'url': VISION, 'enabled': False}),
             {'type': 'switchbot', 'name': 'camera', 'config': {'agent_name': 'camera', 'mac': 'AA:BB:CC:DD:EE:FF'}}]
    start(monkeypatch, location(tmp_path, items))
    with pytest.raises(CardError, match=why) as e:
        ai(name, kind=kind)
    assert name in str(e.value)


def test_a_step_card_that_does_not_exist_gives_llm(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM, 'model': 'chat-a'})]))
    assert ai('understand').name == 'llm' and ai('repair', kind='vlms').name == 'llm'
    with pytest.raises(CardError):
        ai('stt')                                                # not a step: no stand-in


def test_a_vlm_card_chats_and_sends_the_line_settings(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {
        'url': LLM, 'model': 'chat-a', 'keep_alive': '5m', 'think': False, 'num_ctx': 4096})]))
    sent = []
    post = servers.post
    servers.post = lambda url, json=None, timeout=None, **kw: (sent.append(json), post(url, json=json))[1]
    card = ai('llm')
    assert card.chat(prompt='hello') == f'answer of {LLM}/api/chat'
    assert (sent[0]['model'], sent[0]['keep_alive'], sent[0]['think']) == ('chat-a', '5m', False)
    assert sent[0]['options']['num_ctx'] == 4096
    assert card.used['model'] == 'chat-a' and card.used['fallback'] is False


def test_a_voice_card_transcribes_on_the_next_line_when_one_fails(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [card_item('stt', 'voices', {'url': 'http://fake-broken:9'},
                                                     {'url': VOICE, 'model': 'ear'})]))
    servers.broken.add('http://fake-broken:9')
    card = ai('stt')
    assert card.transcribe(b'x') == f'heard by {VOICE}' and card.used['line'] == 1


def test_a_vla_card_posts_to_its_line_with_its_model(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [card_item('policy', 'vlas', {'url': 'http://fake-broken:9', 'model': 'pol-0'},
                                                     {'url': VLA, 'model': 'pol-a'})]))
    servers.broken.add('http://fake-broken:9')
    card = ai('policy', kind='vlas')
    assert card.post('/v1/act', {'obs': 1})['sent'] == {'model': 'pol-a', 'obs': 1}
    assert servers.calls[-1] == ('post', VLA + '/v1/act', 'pol-a') and card.used['fallback'] is True


def test_an_old_id_answers_through_the_alias_and_a_real_connection_wins(servers, monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM, 'model': 'chat-a'},
                                                     aliases=['vlm', 'ollama'])]))
    import robot_agent.state as state_mod
    dm = state_mod.current().dm
    assert dm.get_client('vlm') is dm.get_client('llm') and dm.get_connect('ollama').id == 'llm'
    assert dm.saved_connect('vlm')['type'] == 'vlms' and ai('vlm').name == 'llm'
    dm.add_connect('vlms', 'vlm', {'agent_name': 'vlm', 'servers': [{'url': LLM2, 'model': 'chat-b'}]})
    assert dm.get_connect('vlm').id == 'vlm'

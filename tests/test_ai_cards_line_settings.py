"""Optional card line settings (docs/ai_cards.md): separate text / vision model, a full LLM config for other clients, a
keep_alive of the warm-up only, and a detector call that keeps its own model. A line without them is as before."""
from unittest import mock

import requests

from robot_agent.connect import pool as pool_mod
from robot_agent.core.ai_cards.call import Card
from robot_agent.core.device_manager import DeviceManager

URL = 'http://fake-llm:1'
LINE = {'provider': 'ollama', 'url': URL, 'text_model': 'm-text', 'vision_model': 'm-vision', 'think': True,
        'keep_alive': '1m', 'timeout': 240, 'num_ctx': 4096}
TEXT = [{'role': 'user', 'content': 'hi'}]
IMAGE = [{'role': 'user', 'content': 'hi', 'images': ['aGk=']}]


def _sent(line, messages, cards=True):
    pool = pool_mod.make_pool('llm', 'vlms', [dict(line)])
    pool.cards = cards
    session = mock.Mock()
    session.post.return_value = mock.Mock(json=lambda: {'message': {'content': 'ok'}})
    pool._clients[0] = session
    pool.chat({'messages': messages})
    return session.post.call_args.kwargs['json']


def test_a_card_line_asks_the_text_or_the_vision_model():
    assert _sent(LINE, TEXT)['model'] == 'm-text'
    assert _sent(LINE, IMAGE)['model'] == 'm-vision'


def test_a_pool_without_cards_ignores_the_card_settings():
    body = _sent(dict(LINE, model='m'), IMAGE, cards=False)
    assert body['model'] == 'm' and 'think' not in body and 'keep_alive' not in body


def test_a_card_with_both_models_and_no_model_can_be_called():
    pool = pool_mod.make_pool('llm', 'vlms', [dict(LINE)])
    Card('llm', 'vlms', pool, None)._need_models(None)          # no CardError


def _llm_config(tmp_path, line, cards=True):
    manager = DeviceManager(tmp_path, robot_pkg='')
    with mock.patch.object(DeviceManager, 'cards_on', new_callable=mock.PropertyMock, return_value=cards):
        manager.add_connect('vlms', 'llm', {'agent_name': 'llm', 'servers': [dict(line)]})
        return manager.active_llm_config()


def test_the_llm_config_holds_the_text_and_vision_model_and_with_the_mark_think_and_timeout(tmp_path):
    marked = _llm_config(tmp_path / 'a', dict(LINE, full_llm_config=True))
    assert {k: marked[k] for k in ('text_model', 'vision_model', 'think', 'timeout')} == {
        'text_model': 'm-text', 'vision_model': 'm-vision', 'think': True, 'timeout': 240}
    plain = _llm_config(tmp_path / 'b', dict(LINE))
    assert 'think' not in plain and 'timeout' not in plain
    assert 'text_model' not in _llm_config(tmp_path / 'c', dict(LINE), cards=False)


def test_warm_keep_alive_is_what_a_warm_up_sends(monkeypatch):
    sent = []
    monkeypatch.setattr(requests, 'post', lambda url, json=None, **_: sent.append(json) or mock.Mock())
    pool = pool_mod.make_pool('llm', 'vlms', [{'provider': 'ollama', 'url': URL, 'model': 'm', 'warm_keep_alive': '2m'}])
    monkeypatch.setattr(pool, '_ollama_cpu', lambda i, model=None: '')
    pool.warm(0)
    assert sent[0]['keep_alive'] == '2m'


def _predicted(line_model, **kwargs):
    pool = pool_mod.make_pool('detector', 'visions', [{'url': URL, **({'model': line_model} if line_model else {})}])
    client = mock.Mock()
    pool._clients[0] = client
    with mock.patch.object(pool_mod, '_tcp_check'):
        Card('detector', 'visions', pool, None).predict(**kwargs)
    return client.predict.call_args.kwargs['model']


def test_a_detector_call_keeps_its_model_only_when_it_asks_to():
    assert _predicted('line-model', model='mine') == 'line-model'
    assert _predicted('line-model', model='mine', keep_model=True) == 'mine'
    assert _predicted('line-model', keep_model=True) == 'line-model'


def _warmed(line, cards=True):
    pool = pool_mod.make_pool('llm', 'vlms', [dict(line)])
    pool.cards = cards
    sent = []
    with mock.patch.object(requests, 'post', lambda url, json=None, **_: sent.append(json['model']) or mock.Mock()), \
            mock.patch.object(pool, '_ollama_cpu', lambda i, model=None: ''):
        pool.warm(0)
    return sent


def test_a_line_with_only_a_text_and_a_vision_model_warms_both():
    assert _warmed(LINE) == ['m-text', 'm-vision']
    assert _warmed(dict(LINE, vision_model='m-text')) == ['m-text']
    assert _warmed(dict(LINE, model='m')) == ['m']


def test_the_core_says_its_version():
    import re
    from pathlib import Path

    import robot_agent
    declared = re.search(r'^version = "(.+)"$', (Path(__file__).parents[1] / 'pyproject.toml').read_text(), re.M)
    assert robot_agent.__version__ == declared.group(1) == '0.3.0'

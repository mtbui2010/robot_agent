"""What happens to a location at each start: migration of older connections and SERVER_CONFIGS, and the cards the robot
declares (docs/ai_cards.md "Migration", "What a robot declares")."""

import json

import pytest

from ai_cards_support import (LLM, LLM2, VISION, VLA, VOICE, card_item, declare, install_servers, llm_item,
                              location, saved, start)

DECLARED = {'vlm': {'kind': 'vlms', 'servers': [{'provider': 'ollama', 'url': LLM, 'model': 'declared-chat'}]},
            'detector': {'kind': 'visions', 'skills': ['find'], 'servers': [{'url': VISION, 'model': 'det-a'}]}}


@pytest.fixture(autouse=True)
def servers(monkeypatch):
    declare(monkeypatch, {})
    return install_servers(monkeypatch)


def lines(item):
    return [(s.get('url'), s.get('model'), s.get('enabled')) for s in item['config']['servers']]


def test_nothing_declared_and_nothing_saved_writes_nothing(monkeypatch, tmp_path):
    start(monkeypatch, tmp_path)
    assert not (tmp_path / 'connections.json').exists()


def test_the_active_llm_connection_becomes_llm_and_the_others_disabled_lines(monkeypatch, tmp_path):
    camera = {'type': 'switchbot', 'name': 'lamp', 'config': {'agent_name': 'lamp', 'mac': 'AA:BB:CC:DD:EE:FF'}}
    items = [llm_item('first', url=LLM2, model='chat-b'), camera, llm_item('ollama', active=True)]
    dm = start(monkeypatch, location(tmp_path, items))
    got = saved(tmp_path)
    assert list(got) == ['first', 'lamp', 'vlm'] and got['vlm']['type'] == 'vlms'
    assert lines(got['vlm']) == [(LLM, 'chat-a', True), (LLM2, 'chat-b', False)]
    assert got['vlm']['config']['servers'][0]['num_ctx'] == 8192
    assert got['vlm']['config']['aliases'] == ['ollama', 'llm']
    assert dm.get_client('ollama') is dm.get_client('vlm') is not None
    assert (dm.get_connect('first').id, dm.get_connect('first').config['url']) == ('first', LLM2)


def test_a_second_start_changes_nothing(monkeypatch, tmp_path):
    start(monkeypatch, location(tmp_path, [llm_item('ollama', active=True),
                                           {'type': 'stt', 'name': 'whisper', 'config': {'url': VOICE, 'model': 'ear'}}]))
    before = (tmp_path / 'connections.json').read_text()
    start(monkeypatch, tmp_path)
    assert (tmp_path / 'connections.json').read_text() == before


def test_voice_connections_become_stt(monkeypatch, tmp_path):
    items = [{'type': 'stt', 'name': 'whisper', 'config': {'url': VOICE, 'model': 'ear', 'timeout': 30}},
             card_item('other', 'voices', {'url': VOICE + '9'})]
    dm = start(monkeypatch, location(tmp_path, items))
    got = saved(tmp_path)['stt']
    assert got['type'] == 'voices' and got['config']['aliases'] == ['whisper'] and 'other' in saved(tmp_path)
    assert lines(got) == [(VOICE, 'ear', True), (VOICE + '9', None, False)]
    assert dm.stt_client('whisper') is dm.get_client('stt') is dm.stt_client()


def test_a_cloud_line_never_becomes_enabled_by_itself(monkeypatch, tmp_path):
    items = [llm_item('ollama', active=True),
             {'type': 'llm', 'name': 'gpt', 'config': {'name': 'chatgpt', 'agent_name': 'gpt', 'model': 'cloud-m'}}]
    start(monkeypatch, location(tmp_path, items))
    cloud = saved(tmp_path)['vlm']['config']['servers'][1]
    assert (cloud['provider'], cloud['enabled']) == ('openai', False)


def test_an_llm_connection_with_a_key_inside_is_left_as_it_is(monkeypatch, tmp_path):
    items = [{'type': 'llm', 'name': 'gpt', 'config': {'name': 'chatgpt', 'agent_name': 'gpt', 'api_key': 'k',
                                                        'model': 'cloud-m', 'is_active': True}}]
    start(monkeypatch, location(tmp_path, items))
    assert list(saved(tmp_path)) == ['gpt'] and saved(tmp_path)['gpt']['type'] == 'llm'


def test_legacy_vision_connections_stay_as_they_are(monkeypatch, tmp_path):
    vision = {'type': 'visions', 'name': 'visionserve',
              'config': {'agent_name': 'visionserve', 'servers': [{'url': VISION, 'enabled': True}]}}
    declare(monkeypatch, DECLARED)
    start(monkeypatch, location(tmp_path, [vision]))
    assert saved(tmp_path)['visionserve'] == vision and 'detector' in saved(tmp_path)


def test_saved_server_configs_become_cards_and_the_group_goes(monkeypatch, tmp_path):
    items = [card_item('vision', 'visions', {'url': VISION}, {'url': VISION + '9', 'enabled': False}),
             {'type': 'http', 'name': 'vlaserve', 'config': {'agent_name': 'vlaserve', 'url': VLA + '/',
                                                              'is_client': False, 'port': 0}},
             llm_item('ollama', active=True)]
    override = {'SERVER_CONFIGS': {'detector': {'kind': 'visions', 'connection': 'vision', 'model': 'det-a'},
                                   'policy': {'kind': 'vlas', 'connection': 'vlaserve', 'model': 'pol-a'},
                                   'judge': {'kind': 'vlms', 'connection': 'ollama', 'model': 'judge-m'},
                                   'lost': {'kind': 'visions', 'connection': 'nowhere', 'model': 'm'}},
                'ENV': {'kitchen': {}}}
    start(monkeypatch, location(tmp_path, items, override))
    got = saved(tmp_path)
    assert lines(got['detector']) == [(VISION, 'det-a', True), (VISION + '9', 'det-a', False)]
    assert (got['policy']['type'], lines(got['policy'])) == ('vlas', [(VLA, 'pol-a', True)])
    assert lines(got['judge']) == [(LLM, 'judge-m', True)] and lines(got['vlm']) == [(LLM, 'chat-a', True)]
    assert 'lost' not in got and 'vision' in got and 'vlaserve' in got
    assert json.loads((tmp_path / 'skill_configs_override.json').read_text()) == {'ENV': {'kitchen': {}}}


def test_declared_cards_are_created_when_missing(monkeypatch, tmp_path):
    declare(monkeypatch, DECLARED)
    start(monkeypatch, tmp_path)
    got = saved(tmp_path)
    assert lines(got['vlm']) == [(LLM, 'declared-chat', True)] and lines(got['detector']) == [(VISION, 'det-a', True)]


def test_a_declared_llm_does_not_replace_the_sites_own(monkeypatch, tmp_path):
    declare(monkeypatch, DECLARED)
    start(monkeypatch, location(tmp_path, [llm_item('ollama', active=True)]))
    assert lines(saved(tmp_path)['vlm']) == [(LLM, 'chat-a', True)]


@pytest.mark.parametrize('how', ['delete', 'rename'])
def test_a_removed_declared_card_is_not_created_again(monkeypatch, tmp_path, how):
    declare(monkeypatch, DECLARED)
    dm = start(monkeypatch, tmp_path)
    if how == 'delete':
        assert dm.remove_connect('detector')
    else:
        config = dict(dm.get_connect('detector').config, agent_name='mine')
        dm.update_connect('detector', 'mine', config)
    assert json.loads((tmp_path / 'ai_cards.json').read_text()) == {'dismissed': ['detector'], 'migrated': True}
    start(monkeypatch, tmp_path)
    assert 'detector' not in saved(tmp_path)


def test_an_edit_through_the_old_connects_call_keeps_the_aliases(monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [llm_item('ollama', active=True)]))
    dm.update_connect('vlm', 'vlm', {'agent_name': 'vlm', 'servers': [{'url': LLM2, 'model': 'chat-b'}]})
    assert dm.get_connect('ollama').id == 'vlm'


def test_dismissed_cards_are_copied_to_a_new_location(tmp_path):
    from robot_agent.state import AgentState
    (tmp_path / 'a').mkdir()
    (tmp_path / 'a' / 'ai_cards.json').write_text('{"dismissed": ["detector"]}')
    state = AgentState.__new__(AgentState)
    state.locations_dir = tmp_path
    state.create_location('b', copy_from='a')
    assert (tmp_path / 'b' / 'ai_cards.json').read_text() == '{"dismissed": ["detector"]}'

"""The mandatory card ``vlm`` and "every AI server comes from a card" (docs/ai_cards.md "Mandatory card").

A robot that declares ``vlm`` is converted: its main card is ``vlm`` (``llm`` answers as an alias), a missing card is
``CardNotConfigured``, and nothing falls back to an older connection. A robot that declares cards but not ``vlm`` is
not converted yet: it keeps ``llm`` as before."""
import pytest

from ai_cards_support import LLM, LLM2, VISION, card_item, declare, install_servers, llm_item, location, start
from robot_agent.core import warmup
from robot_agent.core.ai_cards import CardNotConfigured, ai
from robot_agent.core.ai_cards import manage, problems

CONVERTED = {'vlm': {'kind': 'vlms', 'servers': [{'provider': 'ollama', 'url': LLM, 'model': 'chat-a'}]}}


@pytest.fixture
def servers(monkeypatch):
    declare(monkeypatch, CONVERTED)
    return install_servers(monkeypatch)


def test_the_main_card_is_vlm_and_llm_is_its_alias(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, []))                # the declared card is created
    assert dm.main_card == 'vlm'
    assert ai('vlm', kind='vlms').name == 'vlm' and ai('llm', kind='vlms').name == 'vlm'
    assert ai('understand').name == 'vlm'                          # a step without a card of its own


ONE_LINE = [{'provider': 'ollama', 'url': LLM, 'model': 'chat-a'}]
DETECTOR = {'kind': 'visions', 'servers': [{'url': VISION, 'model': 'm'}]}


def _names(listing):
    return [c['name'] for c in listing['cards']], [c['name'] for c in listing['missing']]


@pytest.mark.parametrize('declared', [
    {'vlm': {'kind': 'vlms', 'aliases': ['llm'], 'servers': ONE_LINE}, 'detector': DETECTOR},          # like mir / aiworker
    {'llm': {'kind': 'vlms', 'servers': ONE_LINE}, 'detector': DETECTOR},                              # the old spelling
    {'vlm': {'kind': 'vlms', 'servers': ONE_LINE}, 'detector': DETECTOR}], ids=['vlm+alias', 'old-llm', 'vlm'])
def test_one_mandatory_card_and_no_phantom_llm(monkeypatch, tmp_path, declared):
    declare(monkeypatch, declared)
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, []))
    assert dm.main_card == 'vlm'
    assert _names(manage.list_cards(dm)) == (['vlm', 'detector'], [])             # red on the old code: a phantom `llm`
    assert ai('llm', kind='vlms').name == 'vlm'
    assert manage.delete_card(dm, 'llm')['ok'] is False and manage.delete_card(dm, 'vlm')['ok'] is False


def test_a_missing_declared_vlm_is_listed_once_and_restored_by_either_name(monkeypatch, tmp_path):
    declare(monkeypatch, {'vlm': {'kind': 'vlms', 'aliases': ['llm'], 'servers': ONE_LINE}})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, []))
    dm.remove_connect('vlm')
    assert _names(manage.list_cards(dm)) == (['vlm'], ['vlm'])                    # the locked card shown, and offered back
    assert manage.restore_card(dm, 'llm')['ok'] is True and dm.card_entry('vlm') is not None


def test_a_robot_that_declares_only_the_old_name_gets_a_deprecation_note(monkeypatch, tmp_path):
    declare(monkeypatch, {'llm': {'kind': 'vlms', 'servers': ONE_LINE}})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, []))
    note = [p for p in problems.card_problems(dm) if "old name of 'vlm'" in p]
    assert len(note) == 1 and "rename it 'vlm'" in note[0]
    declare(monkeypatch, {'vlm': {'kind': 'vlms', 'servers': ONE_LINE}})
    (tmp_path / 'b').mkdir()
    assert problems.card_problems(start(monkeypatch, location(tmp_path / 'b', []))) == []


def test_a_location_that_already_has_a_card_llm_gets_it_renamed_vlm_with_llm_as_alias(monkeypatch, tmp_path):
    declare(monkeypatch, {'vlm': {'kind': 'vlms', 'aliases': ['llm'], 'servers': ONE_LINE}})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM2, 'model': 'mine'})]))
    assert [e.id for e in dm.card_entries()] == ['vlm']                              # not a second card
    assert dm.card_entry('llm').config['servers'][0]['url'] == LLM2                  # the location's own server is kept
    assert dm.card_entry('llm').config['aliases'] == ['llm']


def test_a_location_that_has_both_cards_keeps_both_and_a_real_llm_wins_over_the_alias(monkeypatch, tmp_path):
    declare(monkeypatch, {'vlm': {'kind': 'vlms', 'aliases': ['llm'], 'servers': ONE_LINE}})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM2, 'model': 'a'}),
                                                  card_item('vlm', 'vlms', {'url': LLM, 'model': 'b'})]))
    assert dm.main_card == 'vlm' and dm.active_llm_config()['model'] == 'b'          # the planner asks `vlm`
    assert ai('llm').name == 'llm'                                                   # a real connection wins over an alias


def test_a_missing_card_says_where_to_add_it(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, []))
    dm.remove_connect('vlm')
    with pytest.raises(CardNotConfigured, match="add card vlm in the AI panel"):
        ai('vlm')
    with pytest.raises(CardNotConfigured, match="add card detector in the AI panel"):
        ai('detector')


def test_an_older_llm_connection_is_not_a_fallback(servers, monkeypatch, tmp_path):
    """No `vlm` card (the user removed it): the active `llm` connection must not stand in for it."""
    dm = start(monkeypatch, location(tmp_path, [llm_item('qwen', url=LLM2, active=True)]))
    for name in [c.id for c in dm.card_entries() if c.id == 'vlm']:
        dm.remove_connect(name)
    assert dm.active_llm_config() == {}
    assert dm.get_client('llm') is None


def test_a_speech_connection_that_is_not_the_stt_card_is_not_a_fallback(servers, monkeypatch, tmp_path):
    (tmp_path / 'ai_cards.json').write_text('{"migrated": true}')   # no migration: `other` stays what it is
    dm = start(monkeypatch, location(tmp_path, [card_item('other', 'voices', {'url': 'http://v:3', 'model': 'w'})]))
    assert dm.get_client('other') is not None and dm.stt_client() is None


def test_the_listing_and_the_start_name_a_missing_main_card(servers, monkeypatch, tmp_path, capsys):
    dm = start(monkeypatch, location(tmp_path, []))
    assert problems.card_problems(dm) == []
    dm.remove_connect('vlm')
    assert 'add card vlm in the AI panel' in problems.card_problems(dm)[0]


@pytest.mark.parametrize('line, words', [
    ({'url': LLM, 'model': 'm', 'enabled': False}, 'no enabled line'),
    ({'url': LLM, 'enabled': True}, 'names a model')])
def test_a_disabled_or_modelless_main_card_is_a_problem(servers, monkeypatch, tmp_path, line, words):
    dm = start(monkeypatch, location(tmp_path, [card_item('vlm', 'vlms', line)]))
    assert words in problems.card_problems(dm)[0]


def test_a_robot_without_cards_has_no_problem(monkeypatch, tmp_path):
    declare(monkeypatch, None)
    assert problems.card_problems(start(monkeypatch, location(tmp_path, []))) == []


def test_warm_up_warms_the_cards_and_not_the_older_connections_left_beside_them(servers, monkeypatch, tmp_path):
    old = {'type': 'visionserve', 'name': 'visionserve', 'config': {'agent_name': 'visionserve', 'url': 'http://old:1'}}
    detector = card_item('detector', 'visions', {'url': VISION})
    dm = start(monkeypatch, location(tmp_path, [old, detector]))
    _, rows = warmup._jobs(dm, ['visions'], None, False, models=['m1'])
    assert {pool.cid for _, pool, _, _, _ in rows} == {'detector'}      # red when the older connection is listed
    assert rows[0][4] == ['m1']                                         # the robot's models go to the nameless line


def test_no_stt_card_is_card_not_configured_and_no_tcp_microphone_stands_in(monkeypatch, tmp_path):
    """A robot with cards and a TCP `vlms` connection but no `stt` card: the microphone does not use the TCP server."""
    import numpy as np
    from robot_agent import utils
    declare(monkeypatch, {'vlm': {'kind': 'vlms', 'servers': ONE_LINE}})
    install_servers(monkeypatch)
    dm = start(monkeypatch, location(tmp_path, []))
    dm.get_client = lambda name: (_ for _ in ()).throw(AssertionError('the TCP vlms server was asked'))
    with pytest.raises(CardNotConfigured, match='add card stt in the AI panel'):
        utils.speech_to_text(np.zeros(1600, dtype=np.float32), lang='ko')

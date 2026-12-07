"""Which card each core step uses, what still wins over a card, and the planner's line (docs/ai_cards.md "Names")."""

import types

import pytest

from ai_cards_support import (LLM, LLM2, card_item, declare, install_servers, llm_item, location, start)
from fakes import FakeLLM, FakeRobot, ScriptedPlanner, steps
from robot_agent import utils
from robot_agent.core.planning import role_models, step_models
from robot_agent.core.unified_agent import UnifiedAgent
from test_sage_lab_r2_grounding import ENV, HOUSE, G, U
from test_sage_v2_r3_language_layer import loop_with

CUP = U(G("on", "cup", "", "shelf@hall"))


@pytest.fixture
def env():
    return ENV


@pytest.fixture
def servers(monkeypatch):
    declare(monkeypatch, {})
    monkeypatch.setattr(utils, '_llm_client', None)
    monkeypatch.setattr(utils, '_card_client', None)
    return install_servers(monkeypatch)


@pytest.fixture
def built(monkeypatch):
    """The cfgs ``init_llm_client`` was called with for a model named outside the cards."""
    import robot_agent.connect.llm as llm_mod
    real, box = llm_mod.init_llm_client, types.SimpleNamespace(cfgs=[], client=FakeLLM(default='forced'))

    def init(cfg=None, **kw):
        if cfg.get('name') == 'pool':
            return real(cfg)
        box.cfgs.append(dict(cfg))
        return box.client
    monkeypatch.setattr(llm_mod, 'init_llm_client', init)
    monkeypatch.setattr(utils, 'init_llm_client', init)            # imported there by name
    return box


def cards(**clients):
    """A device manager that holds a card per keyword, each answering with that client."""
    def card_entry(name):
        if name not in clients:
            return None
        pool = types.SimpleNamespace(enabled=lambda: [0])
        return types.SimpleNamespace(type='vlms', pool=pool, client=clients[name])
    return types.SimpleNamespace(card_entry=card_entry, _ros_node=None)


def two_lines(cid='vlm', model='chat'):
    return card_item(cid, 'vlms', {'url': LLM, 'model': model + '-a'}, {'url': LLM2, 'model': model + '-b'})


# ── the planner's line ───────────────────────────────────────────────
def test_the_planner_takes_the_first_line_that_answers(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [two_lines()]))
    ua = UnifiedAgent(skill_registry=None, device_manager=dm)
    assert ua.effective_llm_cfg()['url'] == LLM
    servers.broken.add(LLM)
    assert (ua.effective_llm_cfg()['url'], ua.effective_llm_cfg()['model']) == (LLM2, 'chat-b')


def test_one_line_is_not_probed(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM, 'model': 'm'})]))
    assert dm.active_llm_config()['url'] == LLM and servers.calls == []


def test_the_plan_card_gives_the_planner_its_line(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [two_lines(), two_lines('plan', 'planner')]))
    ua = UnifiedAgent(skill_registry=None, device_manager=dm)
    agent_cfg = ua.effective_llm_cfg()
    assert agent_cfg['connection'] == 'vlm'
    assert step_models.plan_cfg(ua, agent_cfg) == dict(agent_cfg, connection='plan', model='planner-a')
    dm.remove_connect('plan')
    assert step_models.plan_cfg(ua, agent_cfg) is agent_cfg


def test_the_llm_set_by_the_api_wins_over_the_plan_card(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [two_lines('plan', 'planner')]))
    ua = UnifiedAgent(skill_registry=None, device_manager=dm)
    ua.configure_llm({'name': 'llama', 'model': 'mine'})
    assert step_models.plan_cfg(ua, ua.effective_llm_cfg())['model'] == 'mine'


def test_a_closed_loop_reads_its_planner_line_at_each_run(make_assist, env, agent_state, tmp_path, servers,
                                                          monkeypatch):
    from robot_agent.core.device_manager import DeviceManager
    from robot_agent.core.planning.assist_loop import AssistLoop
    from fakes import FakeSkillRegistry
    (tmp_path / 'loc').mkdir()
    dm = DeviceManager(location(tmp_path / 'loc', [two_lines(), two_lines('plan', 'planner')]), robot_pkg='cardbot')
    dm.load_saved()
    ua = UnifiedAgent(skill_registry=FakeSkillRegistry(FakeRobot(env, {})), device_manager=dm)
    first = AssistLoop(ua, emit=None, log_dir=str(tmp_path))
    assert (first.cfg['model'], first.cfg['host']) == ('planner-a', LLM)
    assert first._planner_cfg()['llm_cfg']['connection'] == 'plan' and first._llm_cfg['connection'] == 'vlm'
    dm.add_connect('vlms', 'plan', {'agent_name': 'plan', 'servers': [{'url': LLM2, 'model': 'new'}]})
    assert AssistLoop(ua, emit=None, log_dir=str(tmp_path)).cfg['model'] == 'new'
    assert first.cfg['model'] == 'planner-a'                     # the run keeps its line


# ── the shared client of the helpers ─────────────────────────────────
def test_translate_sees_a_changed_card(servers, monkeypatch, tmp_path):
    dm = start(monkeypatch, location(tmp_path, [card_item('llm', 'vlms', {'url': LLM, 'model': 'm'})]))
    assert utils.translate('x', 'english') == f'answer of {LLM}/api/chat'
    dm.add_connect('vlms', 'vlm', {'agent_name': 'vlm', 'servers': [{'url': LLM2, 'model': 'm'}]})
    assert utils.translate('x', 'english') == f'answer of {LLM2}/api/chat'
    dm.add_connect('vlms', 'translate', {'agent_name': 'translate', 'servers': [{'url': LLM, 'model': 't'}]})
    assert utils.translate('x', 'english') == f'answer of {LLM}/api/chat'


def test_a_configured_client_is_rebuilt_only_when_its_cfg_changes(built, monkeypatch):
    monkeypatch.setattr(utils, '_card_client', None)
    monkeypatch.setattr(utils, '_cards_on', lambda: True)
    cfg = {'name': 'llama', 'model': 'a'}
    utils._llm(cfg), utils._llm(dict(cfg)), utils._llm(dict(cfg, model='b'))
    assert [c['model'] for c in built.cfgs] == ['a', 'b']


# ── understand ───────────────────────────────────────────────────────
def run(make_assist, planner_llm, dm, **opts):
    loop = make_assist(FakeRobot(ENV, dict(HOUSE)), planner_llm, ScriptedPlanner(steps('MoveTo table@kitchen')),
                       confirm_task=False, **opts)
    loop.dm = dm
    list(loop.run_blocking('put the cup on the shelf'))
    return loop


def asked(llm):
    return [p for p, _f in llm.calls if p.startswith('You turn a household robot task')]


def test_the_understand_card_reads_the_request(make_assist, monkeypatch):
    monkeypatch.delenv('ROBOT_AGENT_UNDERSTAND_MODEL', raising=False)
    main, own = FakeLLM(default=CUP), FakeLLM(default=CUP)
    run(make_assist, main, cards(understand=own))
    assert asked(own) and not asked(main)


def test_a_named_understand_model_wins_over_the_card(make_assist, built, monkeypatch):
    own, main = FakeLLM(default=CUP), FakeLLM(default=CUP)
    built.client = FakeLLM(default=CUP)
    monkeypatch.setenv('ROBOT_AGENT_UNDERSTAND_MODEL', 'forced')
    run(make_assist, main, cards(understand=own))
    assert asked(built.client) and not asked(own)
    monkeypatch.setenv('ROBOT_AGENT_UNDERSTAND_MODEL', 'scripted')      # the planner's own model, named: not the card
    run(make_assist, main, cards(understand=own))
    assert asked(main) and not asked(own)


def test_a_model_named_outside_the_cards_is_not_swallowed_by_the_card_pool(built):
    got = step_models.direct_cfg({'name': 'pool', 'card': True, 'connection': 'vlm', 'url': LLM, 'model': 'card',
                                  'num_ctx': 4}, model='x')
    assert got == {'name': 'llama', 'url': LLM, 'model': 'x', 'num_ctx': 4}
    assert step_models.direct_cfg({'name': 'fake', 'model': 'a'}, model='x') == {'name': 'fake', 'model': 'x'}


# ── translate, dialog, repair, verify ────────────────────────────────
def test_the_translate_card_translates(built):
    own = FakeLLM(default='hi')
    lp = loop_with(FakeLLM())
    lp.dm = cards(translate=own)
    assert lp.language.translator() is own
    lp.cfg['translate_model'] = 'forced'
    assert lp.language.translator() is built.client and built.cfgs[0]['model'] == 'forced'


def test_the_dialog_card_writes_the_robots_words(built):
    main, own = FakeLLM(default='main'), FakeLLM(default='own')
    lp = loop_with(main)
    lp.dm = cards(dialog=own)
    assert lp.language.chat_out('ko', 'say it') == 'own' and lp.language.translator() is main
    lp.cfg['dialog_model'] = 'forced'
    assert lp.language.chat_out('ko', 'say it') == 'forced'


def test_the_repair_card_answers_the_gate_repair(built):
    own = FakeLLM(default='fixed plan')
    loop = types.SimpleNamespace(cfg={'model': 'p'}, dm=cards(repair=own), _planner_model=lambda: 'p')
    fn = role_models.repair_chat(loop)
    assert fn(lambda m, t: ('own', 1, 1), [{'content': 'repair this'}])[0] == 'fixed plan'
    loop.dm = cards()
    assert role_models.repair_chat(loop) is None
    loop.dm, loop.cfg = cards(repair=own), {'model': 'p', 'repair_model': 'p'}   # named: the planner repairs itself
    assert role_models.repair_chat(loop) is None


def test_the_verify_card_checks_what_is_still_missing(make_assist):
    own, main = FakeLLM(default={'parts': []}), FakeLLM(default=CUP)
    loop = make_assist(FakeRobot(ENV, dict(HOUSE)), main, ScriptedPlanner([]), request_coverage='1')
    loop.dm = cards(verify=own)
    run_state = types.SimpleNamespace(coverage_checked=False, dialogue=[], task='t', completed=[], goals=[],
                                      llm_budget=None, places=None)
    list(loop._coverage_gap(run_state) or ())
    assert own.calls and not main.calls

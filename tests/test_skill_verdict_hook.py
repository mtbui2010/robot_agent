"""What a pack's ``apply_skill_effect`` hook is told after a step: the believed hand is never emptier than before the fix.

A ``&&`` group tells the hook the first skill's own answer. An answer that never came (None, or a step that raised) is
told as ``result=None`` and may only fill the hand; a release also counts only when its whole group succeeded."""

import asyncio
import types

import pytest

from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

ANSWER = {}                 # skill -> what it answers in the running test
SEEN = []                   # (skill, result) of every hook call
CALLS = []


def _act(name):
    def run(node=None, **params):
        CALLS.append(name)
        answer = ANSWER.get(name, {'isdone': True})
        return dict(answer) if isinstance(answer, dict) else answer
    return run


pick, place, other = map(_act, ('pick', 'place', 'other'))


def hook(world, skill, params=None, result=None, node=None):
    # the guard and the two holding effects of kcare's grace_namemap.apply_skill_effect
    if isinstance(result, dict) and 'isdone' in result and not result.get('isdone'):
        return
    SEEN.append((skill, result))
    if skill == 'pick':
        world.holding = 'mug'
    elif skill == 'place':
        world.holding = None


@pytest.fixture
def robot(agent_state, tmp_path, monkeypatch):
    import robot_agent.core.planning.loop as LP
    ANSWER.clear()
    SEEN.clear()
    CALLS.clear()
    monkeypatch.setattr(LP, '_robot_namemap', lambda: types.SimpleNamespace(apply_skill_effect=hook))
    reg = SkillRegistry(tmp_path)
    for name in ('pick', 'place', 'other'):
        reg.register_internal(name, __name__)
    reg.register_plan('p_pick', 'pick::')
    reg.register_plan('p_bang_pick', '!pick::')
    reg.register_plan('p_place', 'place::')
    reg.register_plan('p_bang_place', '!place::')
    agent_state.sr = reg
    agent_state.agent = UnifiedAgent(reg, types.SimpleNamespace(_ros_node=None, _connects={}))
    return agent_state


def run(robot, plan):
    async def collect():
        return [event async for event in robot.agent.run_direct(plan)]
    events = asyncio.run(collect())
    assert not [e for e in events if e['event'] == 'error'], events
    return [e for e in events if e['event'] == 'done'][-1]['success'] in (True, 'True', 1)


NOTHING = None
NO = {'ok': False}
YES = {'isdone': True}
ODD = [True, {'isdone': True, 'msg': None}]       # a direct step cannot read these: its thread raises


@pytest.mark.parametrize('mine, theirs', [(NOTHING, YES), (YES, NOTHING), (YES, NO), ({'ok': True}, YES), (YES, YES),
                                          (ODD[0], YES), (ODD[1], YES)], ids=repr)
def test_a_pick_in_a_group_fills_the_hand(robot, mine, theirs):
    ANSWER.update(pick=mine, other=theirs)
    run(robot, 'pick::mug && other::x')
    assert robot.world.holding == 'mug'


@pytest.mark.parametrize('mine, theirs', [(NOTHING, YES), (YES, NOTHING), (YES, NO), ({'ok': True}, YES)], ids=repr)
@pytest.mark.parametrize('bang', ['', '!'])
def test_the_hook_is_told_of_the_first_skill_of_a_group(robot, mine, theirs, bang):
    # the review's probe: the hook sees the group's first skill (without its ! marker) and its guard does not skip it
    ANSWER.update(pick=mine, other=theirs)
    run(robot, f'pick{bang}::cup && other::x\nother::y')
    assert SEEN and SEEN[0][0] == 'pick' and robot.world.holding == 'mug'


@pytest.mark.parametrize('mine', [NOTHING, ODD[0]], ids=repr)
def test_the_hook_gets_none_for_an_answer_that_never_came(robot, mine):
    ANSWER.update(pick=mine)
    run(robot, 'pick::mug && other::x')
    assert SEEN[0] == ('pick', None)


def test_the_hook_gets_the_first_skills_own_answer_of_a_group(robot):
    ANSWER.update(pick={'isdone': True, 'grasppose': 7})
    run(robot, 'pick::mug && other::x')
    assert SEEN[0][1] == {'isdone': True, 'grasppose': 7}


def test_a_single_step_hands_its_answer_over_whole(robot):
    ANSWER.update(pick={'isdone': True, 'rets': [{'x': 1}]})        # a skill that itself ran a parallel group
    run(robot, 'pick::mug')
    assert SEEN == [('pick', {'isdone': True, 'rets': [{'x': 1}]})]


@pytest.mark.parametrize('plan', ['pick::mug', 'p_pick::', 'p_bang_pick::'])
def test_a_pick_that_answers_nothing_fills_the_hand(robot, plan):
    ANSWER.update(pick=NOTHING)
    run(robot, plan)
    assert robot.world.holding == 'mug'


@pytest.mark.parametrize('plan, mine, theirs', [
    ('place::shelf', NOTHING, YES), ('place::shelf && other::x', NOTHING, YES), ('p_place::', NOTHING, YES),
    ('p_bang_place::', NOTHING, YES), ('place::shelf && other::x', YES, NO), ('place::shelf && other::x', YES, NOTHING),
    ('!place::shelf', NOTHING, YES), ('!place::shelf && other::x', NOTHING, YES),
    ('place::shelf', NO, YES), ('place::shelf && other::x', NO, YES), ('place::shelf && other::x', ODD[0], YES)], ids=repr)
def test_a_release_that_is_not_certain_keeps_the_hand_full(robot, plan, mine, theirs):
    robot.world.holding = 'mug'
    ANSWER.update(place=mine, other=theirs)
    run(robot, plan)
    assert robot.world.holding == 'mug'


@pytest.mark.parametrize('plan', ['place::shelf', 'place::shelf && other::x', 'p_place::'])
def test_a_successful_release_empties_the_hand(robot, plan):
    robot.world.holding = 'mug'
    assert run(robot, plan) and robot.world.holding is None


def test_the_open_loop_group_tells_the_hook_the_same(robot):
    from robot_agent.core.unified_agent import _emit_world
    robot.world.holding = 'mug'
    for mine, theirs in ((NOTHING, YES), (False, YES), (YES, NO)):
        ANSWER.update(place=mine, other=theirs)
        ret = robot.agent._exec_parallel([['place', 'shelf'], ['other', 'x']], None, {})
        _emit_world(lambda event: None, None, skill='place', params='shelf', result=ret, group=True)
        assert robot.world.holding == 'mug', (mine, theirs)


def test_bang_applies_to_a_step_that_answers_nothing(robot):
    ANSWER.update(pick=NOTHING)
    assert run(robot, '!pick::mug\nother::x') and CALLS == ['pick', 'other']


def test_without_bang_it_is_a_clear_failed_step(robot):
    ANSWER.update(pick=NOTHING)
    assert not run(robot, 'pick::mug\nother::x') and CALLS == ['pick']


def test_the_ask_skills_reply_is_read_by_isdone_only():
    from robot_agent.core.planning.phases.answer import AnswerPhase
    spec = types.SimpleNamespace(required_params=['inputs'], param_names=[], name='ask')
    host = types.SimpleNamespace(robot=types.SimpleNamespace(ask_spec=lambda: spec), _humanize=str,
                                 sr=types.SimpleNamespace(execute=lambda *a, **k: {'ok': True, 'text': 'yes'}),
                                 _in_lang=lambda text, lang: text)
    assert AnswerPhase._ask_io(host, 'which?', None, None, 'en') == ''

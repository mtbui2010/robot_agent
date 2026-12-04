"""A structured (direct) run of a pack with no ``apply_skill_effect`` hook still knows what the hand holds."""

import asyncio
import sys
import types

import pytest

from robot_agent.core.planning import loop as planner_loop
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

FAIL = set()                      # skills that report failure in the running test


def _skill(name):
    def run(node=None, **params):
        return {'isdone': name not in FAIL, 'msg': 'cancelled' if name in FAIL else ''}
    return run


move, find, pick, place, llm = map(_skill, ('move', 'find', 'pick', 'place', 'llm'))


@pytest.fixture
def robot(agent_state, tmp_path):
    FAIL.clear()
    reg = SkillRegistry(tmp_path)
    for name in ('move', 'find', 'pick', 'place', 'llm'):
        reg.register_internal(name, __name__)
    reg.register_plan('fetch', 'find::mug\npick::mug && llm::hi')
    agent_state.sr = reg
    dm = types.SimpleNamespace(_ros_node=None, _connects={})
    agent_state.agent = UnifiedAgent(reg, dm)
    return agent_state


def run(state, plan):
    """The ``holding`` of each ``world`` event of a structured run of *plan*."""
    async def collect():
        return [event async for event in state.agent.run_direct(plan)]
    events = asyncio.run(collect())
    assert not [e for e in events if e['event'] == 'error'], events
    return [e['world']['holding'] for e in events if e['event'] == 'world']


def test_pick_then_place(robot):
    assert run(robot, 'find::mug\npick::mug') == [None, None, 'mug']
    assert robot.world.holding == 'mug' and robot.world.holding_since
    assert run(robot, 'place::shelf') == ['mug', None]
    assert robot.world.holding is None and robot.world.holding_since is None


def test_only_the_holding_effect_is_applied(robot):
    run(robot, 'move::shelf\nfind::mug')
    assert robot.world.arrived is None and robot.world.found is None


def test_a_failed_pick_changes_nothing(robot):
    FAIL.add('pick')
    run(robot, 'find::mug\npick::mug')
    assert robot.world.holding is None


@pytest.mark.parametrize('after', ['place::shelf', '!place::shelf', 'place::shelf && llm::x', '~llm::x\nplace::shelf'])
def test_a_failed_or_cancelled_step_after_a_pick_keeps_the_object(robot, after):
    FAIL.add('place')
    run(robot, f'pick::mug\n{after}')
    assert robot.world.holding == 'mug'


@pytest.mark.parametrize('answer, succeeded', [
    ({'ok': False, 'code': 'grasp', 'msg': 'stuck'}, False), ({'ok': False}, False), ({'isdone': False}, False),
    (False, False), ({'ok': True}, True), ({'isdone': True}, True), ({}, True), (True, True), ('done', True),
])
def test_success_is_what_the_contract_reads_from_the_answer(robot, monkeypatch, answer, succeeded):
    # called as the registry calls it, so that answers a run itself cannot take (not a dict) are covered too
    from robot_agent.skills import direct_run_scope
    monkeypatch.setattr(sys.modules[__name__], 'pick', lambda node=None, **params: answer)
    monkeypatch.setattr(sys.modules[__name__], 'place', lambda node=None, **params: answer)
    with direct_run_scope():
        robot.sr.execute('pick', {'inputs': 'mug'})
        assert robot.world.holding == ('mug' if succeeded else None)
        robot.world.holding = 'mug'
        robot.sr.execute('place', {'inputs': 'shelf'})
    assert robot.world.holding == (None if succeeded else 'mug')


def test_no_answer_errs_toward_holding(robot, monkeypatch):
    # the verdict is unknown: the hand may hold the object after a pick, and may still hold it after a place
    from robot_agent.skills import direct_run_scope
    monkeypatch.setattr(sys.modules[__name__], 'pick', lambda node=None, **params: None)
    monkeypatch.setattr(sys.modules[__name__], 'place', lambda node=None, **params: None)
    with direct_run_scope():
        robot.sr.execute('pick', {'inputs': 'mug'})
        assert robot.world.holding == 'mug' and robot.world.holding_since
        robot.sr.execute('place', {'inputs': 'shelf'})
    assert robot.world.holding == 'mug'
    robot.world.holding = None
    run(robot, '!fetch::')              # a plan skill whose pick says nothing
    assert robot.world.holding == 'mug'


def test_the_skills_own_verdict_counts_not_the_markers(robot):
    run(robot, '~pick::mug')                  # the pick happened: the run only counts it as failed
    assert robot.world.holding == 'mug'


def test_spoken_names_plan_skills_and_parallel_steps(robot):
    run(robot, 'pick::컵->mug')
    assert robot.world.holding == 'mug'
    run(robot, 'place::shelf && llm::x')
    assert robot.world.holding is None
    run(robot, 'fetch::')
    assert robot.world.holding == 'mug'


def test_what_the_model_cannot_judge_leaves_the_belief(robot):
    robot.world.holding = 'mug'
    run(robot, 'llm::hi\npick::')             # no rules; a pick that names nothing, and nothing was found
    assert robot.world.holding == 'mug'


def test_a_pack_with_its_own_hook_is_left_to_it(robot, monkeypatch):
    seen = []
    hook = types.SimpleNamespace(apply_skill_effect=lambda world, skill, *a: seen.append(skill))
    monkeypatch.setattr(planner_loop, '_robot_namemap', lambda: hook)
    run(robot, 'pick::mug\nfetch::')
    assert robot.world.holding is None and 'pick' in seen and 'fetch' in seen


def test_outside_a_structured_run_nothing_is_applied(robot):
    # planner runs and single skill calls reach the registry without the structured run's scope
    robot.sr.execute('pick', {'inputs': 'mug'})
    robot.sr.execute('fetch', {})
    assert robot.world.holding is None
    run(robot, 'llm::x')
    robot.sr.execute('pick', {'inputs': 'mug'})          # and none is left behind by one
    assert robot.world.holding is None

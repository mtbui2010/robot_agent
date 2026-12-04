"""A step that never answered changes nothing in the believed world, except that an empty hand it may have filled is full.

The pack hook below changes the world as a real pack's ``apply_skill_effect`` does, and reads ``result=None`` as success."""

import asyncio
import types

import pytest

from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

NAMES = ('pick', 'place', 'open_drawer', 'close_drawer', 'find', 'other')
ANSWER = {}                 # skill -> its answer in the running test ('RAISE': it raises)


def _act(name):
    def run(node=None, **params):
        answer = ANSWER.get(name, {'isdone': True})
        if answer == 'RAISE':
            raise RuntimeError('boom')
        return dict(answer) if isinstance(answer, dict) else answer
    return run


pick, place, open_drawer, close_drawer, find, other = map(_act, NAMES)


def hook(world, skill, params=None, result=None, node=None):
    if isinstance(result, dict) and 'isdone' in result and not result.get('isdone'):
        return
    if skill == 'find':
        world.found, world.found_pose = 'cup', {'ts': 2}
    elif skill == 'pick':
        world.holding, world.holding_since, world.holding_pose = 'cup', 2.0, {'ts': 2}
        world.found, world.found_pose = None, None
    elif skill == 'place':
        world.holding, world.holding_since, world.holding_pose = None, None, None
        world.on.add('shelf')
    elif skill == 'open_drawer':
        world.opened.add('drawer')
    elif skill == 'close_drawer':
        world.opened.discard('drawer')


@pytest.fixture
def robot(agent_state, tmp_path, monkeypatch):
    import robot_agent.core.planning.loop as LP
    ANSWER.clear()
    monkeypatch.setattr(LP, '_robot_namemap', lambda: types.SimpleNamespace(apply_skill_effect=hook))
    reg = SkillRegistry(tmp_path)
    for name in NAMES:
        reg.register_internal(name, __name__)
        reg.register_plan(f'p_{name}', f'{name}::drawer')
        reg.register_plan(f'pb_{name}', f'!{name}::drawer')
    agent_state.sr = reg
    agent_state.agent = UnifiedAgent(reg, types.SimpleNamespace(_ros_node=None, _connects={}))
    return agent_state


def run(robot, plan):
    async def collect():
        return [event async for event in robot.agent.run_direct(plan)]
    assert not [e for e in asyncio.run(collect()) if e['event'] == 'error']


def believed(world):
    return {name: value for name, value in world.to_dict().items() if name not in ('arrived', 'provenance')}


PLANS = ['{}::drawer', 'p_{}::', 'pb_{}::', '{}::drawer && other::x']


@pytest.mark.parametrize('plan', PLANS)
@pytest.mark.parametrize('skill, opened', [('open_drawer', set()), ('close_drawer', {'drawer'}), ('find', set()),
                                           ('place', set()), ('pick', set())])
@pytest.mark.parametrize('held', [None, 'mug'])
def test_no_answer_changes_only_an_empty_hand_that_may_now_be_full(robot, plan, skill, opened, held):
    world = robot.world
    world.opened, world.found, world.found_pose = set(opened), 'mug2', {'ts': 1}
    world.holding, world.holding_since = held, 1.0 if held else None
    before = believed(world)
    ANSWER[skill] = None
    run(robot, plan.format(skill))
    after = believed(world)
    if skill == 'pick' and held is None:
        assert (after['holding'], after['holding_since'], after['holding_pose']) == ('cup', 2.0, {'ts': 2})
        before.update(holding='cup', holding_since=2.0, holding_pose={'ts': 2})
    assert after == before


@pytest.mark.parametrize('plan', ['open_drawer::drawer', 'p_open_drawer::', 'open_drawer::drawer && other::x'])
def test_an_answered_step_still_changes_the_world(robot, plan):
    run(robot, plan)
    assert robot.world.opened == {'drawer'}


def test_a_step_that_raised_in_its_group_changes_nothing_else(robot):
    ANSWER['open_drawer'] = True                  # not a dict: a direct group member's thread raises on it
    run(robot, 'open_drawer::drawer && other::x')
    assert robot.world.opened == set()


def test_a_silent_member_does_not_undo_what_its_sibling_did(robot):
    ANSWER['find'] = None
    robot.sr.register_plan('pair', 'open_drawer::drawer && find::cup')
    run(robot, 'pair::')
    assert robot.world.opened == {'drawer'} and robot.world.found is None

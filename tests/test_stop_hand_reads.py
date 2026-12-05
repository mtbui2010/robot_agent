"""A Stop rewrites only a skill that takes or releases something. A read or a motion cut by Stop keeps the answer it gave,
so no reader takes it for an empty hand, and nobody is asked to check the hand for it."""

import types

import pytest

from robot_agent.api import events as events_api
from robot_agent.contract import confirmed
from robot_agent.core import run_control
from robot_agent.core.planning import loop as planner_loop
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.interact.run_manager import reset_manager

STOP_IN: dict = {}          # skill name -> the answer it gives after Stop was pressed while it ran


def _skill(name):
    def run(node=None, **params):
        if name not in STOP_IN:
            return {'isdone': True}
        run_control.request_cancel()
        return STOP_IN[name]
    return run


grasp_succeed, move, pick, place, grab, drop = map(_skill, ('grasp_succeed', 'move', 'pick', 'place', 'grab', 'drop'))


def pack_hook(world, skill, params, result, node):
    """Like a robot pack's hook, with raw skills (grab, drop) that its manifest does not list."""
    if result is not None and not result.get('isdone'):
        return
    if skill in ('pick', 'grab'):
        world.holding = params.get('inputs') or getattr(world, 'found', None)
    elif skill in ('place', 'drop'):
        world.holding = None
    elif skill == 'move':
        world.arrived = params.get('inputs')


@pytest.fixture(params=['model', 'hook'])
def robot(request, agent_state, tmp_path, monkeypatch):
    reset_manager()
    run_control._CANCEL.clear()
    STOP_IN.clear()
    if request.param == 'hook':
        monkeypatch.setattr(planner_loop, '_robot_namemap', lambda: types.SimpleNamespace(apply_skill_effect=pack_hook))
    reg = SkillRegistry(tmp_path)
    for name in ('grasp_succeed', 'move', 'pick', 'place', 'grab', 'drop'):
        reg.register_internal(name, __name__)
    agent_state.sr = reg
    agent_state.dm = types.SimpleNamespace(_ros_node=None, _connects={})
    agent_state.pack = request.param
    yield agent_state
    reset_manager()
    run_control._CANCEL.clear()


def run_with_events(state, skill, **params):
    """Run one skill inside a run; (its answer, the check_hand events)."""
    run = run_control.manager().start('fetch').run
    seen = []
    run.subscribe(seen.append)
    out = state.sr.execute(skill, params)
    return out, [e for e in seen if e['event'] == 'check_hand']


# what an unchanged robot pack does with its hand sensor: only a falsy isdone is "empty"
def pack_reads_holding(out) -> bool:
    return bool((out or {}).get('isdone'))


@pytest.mark.parametrize('answer', [{'isdone': True}, {'isdone': False, 'msg': 'no depth'}], ids=['holds', 'failed'])
def test_a_hand_sensor_read_cut_by_stop_keeps_its_answer(robot, answer):
    robot.world.holding = 'mug'
    STOP_IN['grasp_succeed'] = dict(answer)
    out, told = run_with_events(robot, 'grasp_succeed')
    assert dict(out) == answer                      # no code, no message of the core's: nothing was rewritten
    assert pack_reads_holding(out) == confirmed(out) == answer['isdone']
    assert not told and robot.world.holding == 'mug'


def test_a_motion_cut_by_stop_does_not_ask_to_check_the_hand(robot):
    STOP_IN['move'] = {'isdone': True}
    out, told = run_with_events(robot, 'move', inputs='desk')
    assert dict(out) == {'isdone': True} and not told
    assert robot.world.holding is None and robot.world.arrived is None     # its other effects are still not trusted


@pytest.mark.parametrize('skill, held', [('pick', None), ('pick', 'mug'), ('place', None), ('place', 'mug')])
def test_a_take_or_release_cut_by_stop_says_how_to_correct_the_belief(robot, skill, held):
    robot.world.holding = held
    STOP_IN[skill] = {'isdone': True}
    out, told = run_with_events(robot, skill, inputs='mug')
    assert out['isdone'] is False and out['code'] == 'cancelled'
    assert told and 'check the hand' in told[0]['msg']
    assert 'PUT /agent/world' in out['msg'] and 'PUT /agent/world' in told[0]['msg']


@pytest.mark.parametrize('skill, held', [('grab', None), ('drop', 'mug')])
def test_a_raw_hand_skill_that_only_the_pack_hook_knows_counts(robot, skill, held):
    if robot.pack != 'hook':
        pytest.skip('only a pack with the hook knows this skill')
    robot.world.holding = held
    STOP_IN[skill] = {'isdone': True}
    out, told = run_with_events(robot, skill, inputs='mug')
    assert out['code'] == 'cancelled' and told
    assert robot.world.holding == 'mug'             # taken, never released


def test_check_hand_is_in_the_event_schema():
    schema = events_api.events_schema()
    assert 'check_hand' in schema['events'] and schema['version'] == '1.1.0'
    assert {'skill', 'msg'} <= set(schema['$defs']['CheckHandEvent']['properties'])

"""Model steps: ``verb::object.part`` resolves to the declared model skill; a failure stops the plan and asks.

The robot's table is a stub (as a robot would declare it in ``VLA_CONFIGS``); skills are stubs."""

import asyncio
import types

import pytest

from robot_agent.core import model_steps
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

CALLS = []                         # (skill, params) of every stub skill that ran
FAIL = set()                       # skills that report failure
AT_START = [True]                  # what the robot's start-pose skill finds

TABLE = {
    'multi': {
        'skill': 'policy', 'prepare': 'to_start',
        'start_pose': [{'name': 'box', 'min': [0], 'max': [0]}, {'name': 'door', 'min': [1], 'max': [1]}],
        'table': [
            {'action': 'open', 'object': 'box', 'part': 'top', 'prompt': 'open the top box', 'start': 'box', 'done': 'stop'},
            {'action': 'open', 'object': 'box', 'part': 'low', 'prompt': 'open the low box', 'start': 'box'},
            {'action': 'shut', 'object': 'door', 'prompt': 'shut the door', 'start': 'door'},
        ],
    },
}


def policy(node=None, **params):
    CALLS.append(('policy', params))
    return {'isdone': 'policy' not in FAIL, 'msg': 'timed out' if 'policy' in FAIL else ''}


def to_start(node=None, **params):
    params = {k: v for k, v in params.items() if k in ('model_group', 'model_start', 'check_only')}
    if params.get('check_only'):
        return {'isdone': True, 'needed': not AT_START[0]}
    CALLS.append(('to_start', params))
    return {'isdone': 'to_start' not in FAIL, 'msg': 'would collide' if 'to_start' in FAIL else ''}


def grab(node=None, **params):
    CALLS.append(('grab', params))
    return {'isdone': True}


@pytest.fixture
def robot(agent_state, tmp_path, monkeypatch):
    CALLS.clear()
    FAIL.clear()
    AT_START[0] = True
    monkeypatch.setattr(model_steps, 'declared', lambda: TABLE)
    reg = SkillRegistry(tmp_path)
    for name in ('policy', 'to_start', 'grab'):
        reg.register_internal(name, __name__)
    agent_state.sr = reg
    agent_state.agent = UnifiedAgent(reg, types.SimpleNamespace(_ros_node=None, _connects={}))
    return agent_state


def run(state, plan, lang='en'):
    async def collect():
        return [event async for event in state.agent.run_direct(plan, lang=lang)]
    return asyncio.run(collect())


def ran():
    return [name for name, _ in CALLS]


def test_a_step_resolves_to_the_declared_skill_with_its_prompt_and_start_pose(robot):
    out = robot.sr.execute('open', {'inputs': 'box.top'})
    assert out['isdone'] is True
    (name, params), = CALLS
    assert name == 'policy' and params['inputs'] == 'open the top box' and params['require_done'] is True
    assert params['start_pose']['name'] == 'box'


def test_options_after_the_target_reach_the_skill(robot):
    robot.sr.execute('shut', {'inputs': 'door, execute=False'})
    assert CALLS[0][1]['execute'] is False and CALLS[0][1]['inputs'] == 'shut the door'
    assert 'require_done' not in CALLS[0][1]


@pytest.mark.parametrize('target', ['box', 'box.middle', 'drawer.top', '', 'box.top@hall'])
def test_an_unknown_combination_is_refused_with_the_supported_list(robot, target):
    out = robot.sr.execute('open', {'inputs': target})
    assert out['isdone'] is False and out['code'] == 'unsupported' and not CALLS
    assert 'open::box.top' in out['msg'] and 'shut::door' in out['msg'] and 'not registered' not in out['msg']


def test_a_registered_skill_of_the_same_name_wins(robot):
    robot.sr.register_internal('open', __name__, 'grab')
    robot.sr.execute('open', {'inputs': 'box.top'})
    assert ran() == ['grab']


def test_an_unknown_action_is_still_not_registered(robot):
    assert 'not registered' in robot.sr.execute('juggle', {'inputs': 'box'})['msg']


def test_the_free_text_form_keeps_working(robot):
    assert robot.sr.execute('policy', {'inputs': 'tidy the shelf'})['isdone']
    assert CALLS == [('policy', {'inputs': 'tidy the shelf'})]


@pytest.mark.parametrize('first', ['open::box.top', '!open::box.top', 'policy::tidy the shelf'])
def test_a_failed_model_step_stops_the_plan_and_asks(robot, first):
    FAIL.add('policy')
    events = run(robot, f'{first}\ngrab::cup')
    assert ran() == ['policy']
    stopped = [e for e in events if e['event'] == 'stopped']
    assert len(stopped) == 1 and stopped[0]['ask'] is True
    assert 'step 1' in stopped[0]['msg'] and 'timed out' in stopped[0]['msg'] and stopped[0]['say']
    assert [e['step'] for e in events if e['event'] == 'step_start'] == [1]      # the next step is not announced
    assert events[-1]['event'] == 'done' and events[-1]['success'] is False


def test_a_refused_combination_stops_the_plan_too(robot):
    events = run(robot, 'open::box.middle\ngrab::cup')
    assert not CALLS and any(e.get('ask') for e in events)


def test_a_succeeding_plan_asks_nothing(robot):
    events = run(robot, 'open::box.top\ngrab::cup')
    assert ran() == ['policy', 'grab'] and not any(e.get('ask') for e in events)
    assert events[-1]['success'] is True


def test_a_visible_step_moves_to_the_start_pose_when_needed(robot):
    AT_START[0] = False
    events = run(robot, 'grab::cup\nopen::box.top')
    assert ran() == ['grab', 'to_start', 'policy']
    assert CALLS[1][1] == {'model_group': 'multi', 'model_start': 'box'}
    starts = [e for e in events if e['event'] == 'step_start']
    assert [(e['step'], e['total']) for e in starts] == [(1, 2), (2, 3), (3, 3)]
    assert 'to_start' in starts[1]['task']


def test_a_failed_move_to_the_start_pose_stops_before_the_model(robot):
    AT_START[0], _ = False, FAIL.add('to_start')
    events = run(robot, 'open::box.top\ngrab::cup')
    assert ran() == ['to_start']
    assert any(e.get('ask') and 'would collide' in e['msg'] for e in events)


def test_plan_skills_get_the_step_and_the_stop(robot):
    robot.sr.register_plan('chore', 'open::box.top\ngrab::cup')
    assert model_steps.is_action('open') and not model_steps.is_action('grab')
    from robot_agent.core.plan_skill import validate_plan
    assert validate_plan('chore2', 'shut::door', robot.sr) == ''
    AT_START[0] = False
    FAIL.add('policy')
    events = run(robot, 'chore::\ngrab::plate')
    assert ran() == ['to_start', 'policy']
    assert any(e.get('ask') for e in events)


def test_the_concrete_step_of_a_planner_knows_the_model_action(robot):
    from robot_agent.core.planning.robot import RobotView
    view = RobotView.__new__(RobotView)
    view.manifest = types.SimpleNamespace(skills=[])
    view.adapter = types.SimpleNamespace(skill_map={})
    view.registry = robot.sr
    assert view.knows_skill('open') and not view.knows_skill('juggle')


def test_a_failed_model_step_that_a_stop_cut_stays_never_answered(robot, monkeypatch):
    """A Stop inside the model skill: what it did is unknown (contract.NoAnswer), also once the step is marked."""
    from robot_agent.contract import NoAnswer
    from robot_agent.core import run_control
    from robot_agent.interact.run_manager import reset_manager
    FAIL.add('policy')
    real = policy

    def stopped_inside(node=None, **params):                   # the Stop button is pressed while the policy runs
        run_control.request_cancel()
        return real(node, **params)
    monkeypatch.setitem(globals(), 'policy', stopped_inside)   # the registry looks the stub up by name
    try:
        out = robot.sr.execute('open', {'inputs': 'box.top'})
    finally:
        reset_manager()
        run_control._CANCEL.clear()
    assert isinstance(out, NoAnswer) and out['isdone'] is False and out['model_step'] == 'open::box.top'


def test_marking_keeps_a_never_answered_failure_never_answered():
    from robot_agent.contract import NoAnswer
    marked = model_steps.mark('policy', {'inputs': 'box.top'}, NoAnswer(isdone=False, msg='cut'), written='open')
    assert isinstance(marked, NoAnswer) and marked['model_step'] == 'open::box.top'
    plain = model_steps.mark('policy', {'inputs': 'box.top'}, {'isdone': False}, written='open')
    assert not isinstance(plain, NoAnswer) and plain['model_step'] == 'open::box.top'


def test_a_model_group_without_a_table_is_not_touched(robot, monkeypatch):
    """A robot that declares a model skill but no table: its failures are plain failures, not model steps."""
    monkeypatch.setattr(model_steps, 'declared', lambda: {'plain': {'skill': 'policy', 'prepare': 'to_start'}})
    FAIL.add('policy')
    out = robot.sr.execute('policy', {'inputs': 'tidy the shelf'})
    assert out['isdone'] is False and 'model_step' not in out
    assert model_steps.mark('to_start', {}, {'isdone': False}) == {'isdone': False}

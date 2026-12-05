"""Every place that decides success from a skill's answer reads it as the contract does (``contract.verdict``).

``{'ok': False}`` is a failure everywhere; an answer of None stops the run; a dict with neither flag stays a success.
An answer that is not a dict stays what each path made of it before (test_skill_verdict_never_looser)."""

import asyncio
import json
import sys
import types

import pytest

from robot_agent.connect.parallel import run_parallel_check
from robot_agent.contract import SkillResult
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

NOT_OK = {'ok': False, 'code': 'blocked', 'msg': 'stuck'}
ANSWER = {}                 # what the skill ``act`` answers in the running test
CALLS = []                  # the skills that ran, in order


def act(node=None, **params):
    CALLS.append('act')
    answer = ANSWER['value']
    return dict(answer) if isinstance(answer, dict) else answer


def after(node=None, **params):
    CALLS.append('after')
    return {'isdone': True}


FAILURES = [NOT_OK, {'ok': False}, {'ok': None}, {'isdone': False}]
SUCCESSES = [{'ok': True}, {'isdone': True}, {'isdone': True, 'ok': False}, {}, {'text': 'hi'}]
# not a dict: a direct or open-loop step cannot read it; a plan skill takes its truth value, as before
OTHERS = [None, False, '', 0, True, 'done', SkillResult.success('fine'), SkillResult.failure('blocked', 'stuck')]


@pytest.fixture
def robot(agent_state, tmp_path):
    CALLS.clear()
    reg = SkillRegistry(tmp_path)
    for name in ('act', 'after'):
        reg.register_internal(name, __name__)
    reg.register_plan('plan_one', 'act::\nafter::')
    reg.register_plan('plan_both', 'act:: && after::x\nafter::')
    agent_state.sr = reg
    agent_state.dm = types.SimpleNamespace(_ros_node=None, _connects={})
    agent_state.agent = UnifiedAgent(reg, agent_state.dm)
    return agent_state


def run(state, plan):
    """The events of a structured run of *plan*."""
    async def collect():
        return [event async for event in state.agent.run_direct(plan)]
    return asyncio.run(collect())


def succeeded(events):
    if [e for e in events if e['event'] == 'error']:
        return False
    return [e for e in events if e['event'] == 'done'][-1]['success'] in (True, 'True', 1)


# `plan`, and how often `after` runs when `act` succeeded / failed
PLANS = [('act::\nafter::', 1, 0), ('act:: && after::x\nafter::', 2, 1), ('plan_one::\nafter::', 2, 0),
         ('plan_both::\nafter::', 3, 1)]


@pytest.mark.parametrize('plan, ok_runs, failed_runs', PLANS)
@pytest.mark.parametrize('answer', FAILURES, ids=repr)
def test_a_failed_answer_stops_a_structured_run(robot, answer, plan, ok_runs, failed_runs):
    ANSWER['value'] = answer
    events = run(robot, plan)
    assert not succeeded(events) and CALLS.count('after') == failed_runs
    assert [e for e in events if e['event'] == 'step_done'][-1]['result']['isdone'] in (False, 'False', 0)


@pytest.mark.parametrize('plan, ok_runs, failed_runs', PLANS)
@pytest.mark.parametrize('answer', SUCCESSES, ids=repr)
def test_a_successful_answer_lets_the_run_go_on(robot, answer, plan, ok_runs, failed_runs):
    ANSWER['value'] = answer
    assert succeeded(run(robot, plan)) and CALLS.count('after') == ok_runs


@pytest.mark.parametrize('answer', OTHERS, ids=repr)
def test_an_answer_that_is_not_a_dict(robot, answer):
    ANSWER['value'] = answer
    assert not succeeded(run(robot, 'act::\nafter::')) and 'after' not in CALLS
    assert not succeeded(run(robot, 'act:: && after::x'))
    passes = not any(answer is bad for bad in (None, False, '', 0, OTHERS[-1]))   # OTHERS[-1]: a failed SkillResult
    both = robot.agent._exec_parallel([['act', ''], ['after', '']], None, {})       # an open-loop group
    assert both['isdone'] == passes
    assert succeeded(run(robot, 'plan_one::')) == bool(answer)


@pytest.mark.parametrize('answer, plan', [(NOT_OK, '!act::\nafter::'), (NOT_OK, 'plan_bang::'), (None, 'plan_bang::'),
                                          (False, 'plan_bang::')], ids=repr)
def test_bang_ignores_the_failure(robot, answer, plan):
    robot.sr.register_plan('plan_bang', '!act::\nafter::')
    ANSWER['value'] = answer
    assert succeeded(run(robot, plan)) and 'after' in CALLS


@pytest.mark.parametrize('plan', ['~act::\nafter::', 'plan_tilde::'])
def test_tilde_counts_a_success_as_failed(robot, plan):
    robot.sr.register_plan('plan_tilde', '~act::\nafter::')
    ANSWER['value'] = {'ok': True}
    assert not succeeded(run(robot, plan)) and 'after' not in CALLS


def test_a_plan_skill_reports_the_failed_step(robot):
    ANSWER['value'] = NOT_OK
    out = robot.sr.execute('plan_one', {})
    assert out['isdone'] is False and out['failed_step'] == 1 and out['code'] == 'blocked'


@pytest.mark.parametrize('answer', FAILURES + SUCCESSES, ids=repr)
def test_the_open_loop_executor_agrees(robot, answer):
    ANSWER['value'] = answer
    out = robot.agent._exec_task(['act', ''], None, {})
    assert out.get('isdone', True) == (answer not in FAILURES)
    both = robot.agent._exec_parallel([['act', ''], ['after', '']], None, {})
    assert both['isdone'] == (answer not in FAILURES)


@pytest.mark.parametrize('answer', [NOT_OK, None], ids=repr)
def test_the_skill_endpoint_says_isdone_false(robot, monkeypatch, answer):
    from robot_agent.api import skills as api
    monkeypatch.setattr(api, 'current', lambda: robot)
    ANSWER['value'] = answer
    assert api.execute_skill('act', {})['isdone'] is False


@pytest.mark.parametrize('answer', FAILURES + SUCCESSES, ids=repr)
def test_the_cli_exit_code_agrees(robot, monkeypatch, capsys, answer):
    from robot_agent import cli, runtime
    robot.sr_answer = ANSWER['value'] = answer
    monkeypatch.setattr(runtime, 'bootstrap', lambda *a, **k: types.SimpleNamespace(sr=robot.sr, dm=robot.dm))
    monkeypatch.setattr('atexit.register', lambda *a: None)
    assert cli.main('fakebot', ['act']) == (1 if answer in FAILURES else 0)    # a non-dict still exits 1
    assert json.loads(capsys.readouterr().out).get('isdone', True) == (answer not in FAILURES)


class _Device:
    def __init__(self, answer):
        self.answer = answer

    def send(self, params):
        return self.answer


@pytest.mark.parametrize('answer, ok', [({'ok': False}, False), ({'ok': True}, True), ({'x': 1}, True), (None, True)])
def test_a_device_answer(robot, monkeypatch, answer, ok):
    from robot_agent.api import skills as api
    node = types.SimpleNamespace(agents={'lamp': _Device(answer)})
    out = robot.agent._exec_task_direct(['lamp', ''], node, {})
    assert out.get('isdone', True) is ok  # a device that returns nothing (a publisher) did send
    monkeypatch.setattr(api, 'current', lambda: types.SimpleNamespace(dm=types.SimpleNamespace(_ros_node=node)))
    assert api.send_to_agent('lamp', {}).get('isdone', True) is ok


def test_a_parallel_group_of_device_calls():
    # inside a skill: a device command that returns nothing is not a failure, one that raises or says no is
    assert run_parallel_check([lambda: None, lambda: {'isdone': True}, lambda: (1, 2)])['isdone']
    assert not run_parallel_check([lambda: {'ok': False}])['isdone']
    assert not run_parallel_check([lambda: False])['isdone']

    def boom():
        raise RuntimeError('no arm')
    out = run_parallel_check([boom, lambda: {'isdone': True}])
    assert not out['isdone'] and 'no arm' in out['rets'][0]['msg']


def test_the_run_record_reads_nothing_as_a_failure(monkeypatch):
    from robot_agent.observe import record
    rows = []
    monkeypatch.setattr(record, 'current_record', lambda: types.SimpleNamespace(skill=lambda **row: rows.append(row)))
    assert record.observed_skill('act', {}, lambda: None) is None
    assert rows[0]['result']['ok'] is False


@pytest.mark.parametrize('answer, holding', [({'ok': True}, True), ({'ok': False}, False), ({'isdone': True}, True),
                                             ({'ok': 'no'}, False), ({}, None)])    # {}: not read (2026-12-05)
def test_a_sensor_read_follows_the_contract(answer, holding):
    from robot_agent.core.planning.phases.exec_helpers import ExecHelpers
    from robot_agent.options import drop_search
    assert drop_search.reading(dict(answer)) is holding
    host = types.SimpleNamespace(robot=types.SimpleNamespace(holding_sensor=lambda: 'hand'),
                                 sr=types.SimpleNamespace(execute=lambda *a: dict(answer)))
    for default in (True, False) if holding is None else (not holding,):      # None: the default decides
        assert ExecHelpers._holding(host, None, default) is (default if holding is None else holding)


def test_a_ros_answer_with_ok_false_is_not_marked_done(monkeypatch):
    from test_action_fail_on_abort import node_mod
    mod = node_mod.__wrapped__(monkeypatch)
    reform = lambda data: mod.NodeAgent.reform_response(None, data)      # noqa: E731
    assert reform({'ok': False})['isdone'] is False
    assert reform({'ok': True})['isdone'] is True and reform({'x': 1})['isdone'] is True
    assert reform({'isdone': True, 'ok': False})['isdone'] is True and reform(5) == {'isdone': True, 'ret': 5}
    sys.modules.pop('robot_agent.connect.ros.node', None)

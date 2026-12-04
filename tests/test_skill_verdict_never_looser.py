"""The one reading of a skill's answer only made runs STRICTER: path x answer shape, against what main (b51e557) did.

``MAIN_SUCCESS`` was recorded by running ``verdict()`` below on b51e557; a path may succeed only for shapes listed there.
The exceptions are listed in ``NEW_YES``. This file uses nothing new on purpose."""

import asyncio
import sys
import types

import pytest

from robot_agent.contract import SkillResult
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

RAISE = object()
SHAPES = {
    'none': None, 'true': True, 'false': False, 'text': 'done', 'empty_text': '', 'zero': 0, 'one': 1, 'empty_list': [],
    'list': [1], 'empty_tuple': (), 'empty_dict': {}, 'other_dict': {'x': 1}, 'ok': {'ok': True}, 'not_ok': {'ok': False},
    'ok_none': {'ok': None}, 'ok_word': {'ok': 'no'}, 'done': {'isdone': True}, 'not_done': {'isdone': False},
    'done_not_ok': {'isdone': True, 'ok': False}, 'not_done_ok': {'isdone': False, 'ok': True},
    'done_none': {'isdone': None}, 'msg_none': {'isdone': True, 'msg': None}, 'stop_not_ok': {'ok': False, 'stop': True},
    'result_ok': SkillResult.success('fine'), 'result_failed': SkillResult.failure('blocked', 'stuck'), 'raises': RAISE,
}
NOW = {}                    # the answer of ``act`` in the running case


def _copy(value):
    return dict(value) if isinstance(value, dict) else value


def act(node=None, **params):
    if NOW['value'] is RAISE:
        raise RuntimeError('boom')
    return _copy(NOW['value'])


def other(node=None, **params):
    return {'isdone': True}


def _answer():
    if NOW['value'] is RAISE:
        raise RuntimeError('boom')
    return _copy(NOW['value'])


@pytest.fixture
def robot(agent_state, tmp_path, monkeypatch):
    reg = SkillRegistry(tmp_path)
    for name in ('act', 'other'):
        reg.register_internal(name, __name__)
    reg.register_plan('p_one', 'act::')
    reg.register_plan('p_bang', '!act::')
    reg.register_plan('p_pair', 'act:: && other::')
    node = types.SimpleNamespace(agents={'lamp': types.SimpleNamespace(send=lambda params: _answer())})
    agent_state.sr = reg
    agent_state.dm = types.SimpleNamespace(_ros_node=node, _connects={})
    agent_state.agent = UnifiedAgent(reg, agent_state.dm)
    return agent_state


def _run(robot, plan):
    async def collect():
        return [event async for event in robot.agent.run_direct(plan)]
    events = asyncio.run(collect())
    done = [e for e in events if e['event'] == 'done']
    return not [e for e in events if e['event'] == 'error'] and done[-1]['success'] in (True, 'True', 1)


def _open(robot, group):
    """The open-loop run's own steps: execute, ``ctx.update``, read ``ctx['isdone']``."""
    agent, ctx = robot.agent, {'isdone': True}
    ctx.update(agent._exec_task(group[0], None, ctx) if len(group) == 1 else agent._exec_parallel(group, None, ctx))
    return bool(ctx.get('isdone', True))


def _reads_done(reply):
    return bool(reply.get('isdone', True)) if isinstance(reply, dict) else True      # nothing says it failed


def _cli(robot, monkeypatch):
    from robot_agent import cli, runtime
    monkeypatch.setattr(runtime, 'bootstrap', lambda *a, **k: types.SimpleNamespace(sr=robot.sr, dm=robot.dm))
    monkeypatch.setattr('atexit.register', lambda *a: None)
    monkeypatch.setattr(cli.json, 'dump', lambda *a, **k: None)
    return cli.main('fakebot', ['act']) == 0


def _api(robot, monkeypatch, call):
    from robot_agent.api import skills as api
    monkeypatch.setattr(api, 'current', lambda: robot)
    return _reads_done(call(api))


def _group(robot):
    from robot_agent.connect.parallel import run_parallel_check
    return bool(run_parallel_check([_answer, lambda: {'isdone': True}])['isdone'])


def _record(robot, monkeypatch):
    from robot_agent.observe import record
    rows = []
    monkeypatch.setattr(record, 'current_record', lambda: types.SimpleNamespace(skill=lambda **row: rows.append(row)))
    record.observed_skill('act', {}, _answer)
    return rows[0]['result']['ok'] is True


def _belief(robot, monkeypatch):
    """Does the holding belief count the skill as done?"""
    from robot_agent.core import direct_belief
    from robot_agent.core.planning import loop, robot as robot_view
    from robot_agent.skills import direct_run_scope
    applied = []
    monkeypatch.setattr(loop, 'has_effect_hook', lambda: False)
    monkeypatch.setattr(robot_view, 'current_robot', lambda: object())
    monkeypatch.setattr(direct_belief, 'apply_holding', lambda *a: applied.append(1))
    with direct_run_scope():
        direct_belief.note_result('act', {}, _answer())
    return bool(applied)


def _hand(robot, monkeypatch):
    from robot_agent.core.planning.phases.exec_helpers import ExecHelpers
    host = types.SimpleNamespace(robot=types.SimpleNamespace(holding_sensor=lambda: 'hand'),
                                 sr=types.SimpleNamespace(execute=lambda *a: _answer()))
    return ExecHelpers._holding(host, None, False) is True


def _drop(robot, monkeypatch):
    from robot_agent.options import drop_search
    return drop_search.reading(_answer()) is True


def _asked(robot, monkeypatch):
    from robot_agent.core.planning.phases.answer import AnswerPhase
    reply = _answer()
    if isinstance(reply, dict):
        reply = {**reply, 'text': 'yes'}
    spec = types.SimpleNamespace(name='ask', required_params=['inputs'], param_names=[])
    host = types.SimpleNamespace(robot=types.SimpleNamespace(ask_spec=lambda: spec), _humanize=str,
                                 sr=types.SimpleNamespace(execute=lambda *a, **k: reply),
                                 _in_lang=lambda text, lang: text)
    return AnswerPhase._ask_io(host, 'which?', None, None, 'en') == 'yes'


def _ros(robot, monkeypatch):
    from test_action_fail_on_abort import node_mod
    mod = node_mod.__wrapped__(monkeypatch)
    try:
        return bool(mod.NodeAgent.reform_response(None, _answer())['isdone'])
    finally:
        sys.modules.pop('robot_agent.connect.ros.node', None)


PATHS = {
    'direct': lambda r, m: _run(r, 'act::'),
    'direct_bang': lambda r, m: _run(r, '!act::'),
    'direct_pair': lambda r, m: _run(r, 'act:: && other::'),
    'direct_bang_pair': lambda r, m: _run(r, '!act:: && other::'),
    'direct_tilde': lambda r, m: _run(r, '~act::'),
    'open': lambda r, m: _open(r, [['act', '']]),
    'open_pair': lambda r, m: _open(r, [['act', ''], ['other', '']]),
    'plan': lambda r, m: _run(r, 'p_one::'),
    'plan_bang': lambda r, m: _run(r, 'p_bang::'),
    'plan_pair': lambda r, m: _run(r, 'p_pair::'),
    'cli': _cli,
    'skill_endpoint': lambda r, m: _api(r, m, lambda api: api.execute_skill('act', {})),
    'device_fallback': lambda r, m: _run(r, 'lamp::'),
    'device_send': lambda r, m: _api(r, m, lambda api: api.send_to_agent('lamp', {})),
    'parallel_check': lambda r, m: _group(r),
    'run_record': _record,
    'holding_belief': _belief,
    'hand_sensor': _hand,
    'drop_sensor': _drop,
    'asked_answer': _asked,
    'ros_reply': _ros,
}
# the only new "yes": a sensor read of an explicit {'ok': True} (main looked at isdone only), and, asked for,
# ``!`` also ignoring a step that answers nothing (main: an AttributeError ended the run)
NEW_YES = {('hand_sensor', 'ok'), ('drop_sensor', 'ok'), ('direct_bang', 'none')}


def verdict(path, shape, robot, monkeypatch) -> bool:
    """True when *path* counts the answer *shape* as a success; an exception is not one."""
    NOW['value'] = SHAPES[shape]
    try:
        return bool(PATHS[path](robot, monkeypatch))
    except Exception:
        return False


MAIN_SUCCESS = {            # path -> shapes that succeeded on b51e557
    'direct': 'empty_dict other_dict ok not_ok ok_none ok_word done done_not_ok stop_not_ok ',
    'direct_bang': 'empty_dict other_dict ok not_ok ok_none ok_word done not_done done_not_ok not_done_ok done_none '
        'stop_not_ok raises ',
    'direct_pair': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
    'direct_bang_pair': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done not_done done_not_ok not_done_ok done_none msg_none stop_not_ok '
        'result_ok result_failed raises ',
    'direct_tilde': '',
    'open': 'empty_text empty_list empty_tuple empty_dict other_dict ok not_ok ok_none ok_word done '
        'done_not_ok msg_none stop_not_ok ',
    'open_pair': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
    'plan': 'true text one list empty_dict other_dict ok not_ok ok_none ok_word done done_not_ok stop_not_ok '
        'result_ok ',
    'plan_bang': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done not_done done_not_ok not_done_ok done_none stop_not_ok result_ok '
        'result_failed raises ',
    'plan_pair': 'true text one list empty_dict other_dict ok not_ok ok_none ok_word done done_not_ok msg_none '
        'stop_not_ok result_ok ',
    'cli': 'empty_dict other_dict ok not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok ',
    'skill_endpoint': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
    'device_fallback': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
    'device_send': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
    'parallel_check': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed raises ',
    'run_record': 'none true text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok ok_word '
        'done done_not_ok msg_none result_ok ',
    'holding_belief': 'none true text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok ok_word '
        'done done_not_ok msg_none result_ok ',
    'hand_sensor': 'done done_not_ok msg_none ',
    'drop_sensor': 'done done_not_ok msg_none ',
    'asked_answer': 'done done_not_ok msg_none ',
    'ros_reply': 'none true false text empty_text zero one empty_list list empty_tuple empty_dict other_dict ok '
        'not_ok ok_none ok_word done done_not_ok msg_none stop_not_ok result_ok result_failed ',
}


@pytest.mark.parametrize('shape', SHAPES)
@pytest.mark.parametrize('path', PATHS)
def test_never_a_success_where_main_had_a_failure(robot, monkeypatch, path, shape):
    if verdict(path, shape, robot, monkeypatch) and (path, shape) not in NEW_YES:
        assert shape in MAIN_SUCCESS[path].split()


@pytest.mark.parametrize('path, shape', sorted(NEW_YES))
def test_the_listed_new_yes(robot, monkeypatch, path, shape):
    assert verdict(path, shape, robot, monkeypatch)

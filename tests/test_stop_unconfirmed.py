"""A stop or cancel hook that says nothing is "no confirmation", never a successful stop (docs/safety.md); every other
hook still runs and the latch stays. An empty answer in an open-loop ``&&`` group is a failure. No ROS, no network."""

import types

import pytest

from robot_agent.contract import NoAnswer, SkillResult
from robot_agent.core import estop, run_control
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

from test_estop_topic_gate import cancel_node, clean_latch, node_module, use_pack  # noqa: F401 - fixtures

SILENT = [None, '', 0, [], {}, {'msg': 'sent'}, 'stopping', {'ok': 'no'}]
CONFIRMED = [True, {'isdone': True}, {'ok': True}, SkillResult.success()]


@pytest.mark.parametrize('answer', SILENT, ids=repr)
def test_a_silent_estop_hook_is_not_a_confirmed_stop(monkeypatch, answer):
    use_pack(monkeypatch, estop=lambda node=None: answer)
    out = estop.press()
    assert not out['ok'] and out['estopped'] and out['hook'] and out['code'] == 'unknown'
    assert out['unconfirmed'] == ['estop'] and 'no confirmation from estop' in out['msg']


@pytest.mark.parametrize('answer', CONFIRMED, ids=repr)
def test_an_explicit_yes_confirms_the_stop(monkeypatch, answer):
    use_pack(monkeypatch, estop=lambda node=None: answer)
    out = estop.press()
    assert out['ok'] and out['unconfirmed'] == []


@pytest.mark.parametrize('answer', [False, {'ok': False, 'code': 'hw_fault', 'msg': 'stuck'}], ids=repr)
def test_a_refusal_stays_a_failure_and_not_silence(monkeypatch, answer):
    use_pack(monkeypatch, estop=lambda node=None: answer)
    out = estop.press()
    assert not out['ok'] and out['unconfirmed'] == []


def test_a_silent_cancel_hook_is_listed_and_every_other_hook_still_runs(node_module, monkeypatch):
    ran = []

    def stop_base():
        ran.append('base')                       # says nothing

    def stop_arm():
        ran.append('arm')
        return False

    def stop_lift():
        ran.append('lift')
        raise RuntimeError('no lift')

    def stop_head():
        ran.append('head')
        return True

    use_pack(monkeypatch, estop=lambda node=None: ran.append('estop') or True)
    node = cancel_node(node_module, [stop_base, stop_arm, stop_lift, stop_head])
    out = estop.press(node)
    assert sorted(ran) == ['arm', 'base', 'estop', 'head', 'lift']
    assert not out['ok'] and out['estopped'] and estop.latched()
    assert out['unconfirmed'] == ['stop_base', 'stop_arm'] and out['errors'] == {'stop_lift': 'no lift'}


def test_only_a_silent_cancel_hook_still_makes_the_stop_unconfirmed(node_module, monkeypatch):
    def stop_base():
        pass

    use_pack(monkeypatch, estop=lambda node=None: True)
    out = estop.press(cancel_node(node_module, [stop_base]))
    assert not out['ok'] and out['code'] == 'unknown' and 'no confirmation from stop_base' in out['msg']
    cancel = run_control.request_cancel(cancel_node(node_module, [stop_base]))
    assert not cancel['ok'] and cancel['unconfirmed'] == ['stop_base'] and cancel['errors'] == {}


def _action(module, cancel_func):
    agent = module.ActionClientAgent.__new__(module.ActionClientAgent)
    agent.id, agent.do_log_msg, agent.node, agent.rev_data = 'move', False, None, None
    agent._goal_lock, agent._goal_handles, agent.cancel_func = module.threading.Lock(), [], cancel_func
    return agent


def _raise(node, agent):
    raise RuntimeError('boom')


@pytest.mark.parametrize('func, unconfirmed', [
    (lambda node, agent: None, ['move']), (_raise, ['move']), (lambda node, agent: {'ok': False}, ['move']),
    (lambda node, agent: True, []), (lambda node, agent: False, ['move'])], ids=['none', 'raises', 'no', 'yes', 'false'])
def test_a_silent_cancel_func_is_listed(node_module, func, unconfirmed):
    node = cancel_node(node_module, [])
    agent = _action(node_module, func)
    node.agents = {'move': agent}
    out = node.cancel_all()
    assert out['unconfirmed'] == unconfirmed and not (unconfirmed and out['cancelled'])
    assert agent.rev_data['isdone'] is False             # a blocked send() is released either way


def test_a_cancel_that_never_returns_is_listed_and_does_not_block_the_rest(node_module, monkeypatch):
    release = node_module.threading.Event()
    monkeypatch.setattr(node_module, 'CANCEL_JOIN_S', 0.05)
    node = cancel_node(node_module, [])
    node.agents = {'stuck': types.SimpleNamespace(cancel=lambda: release.wait(5)),
                   'arm': types.SimpleNamespace(cancel=lambda: True)}
    out = node.cancel_all()
    release.set()
    assert out['unconfirmed'] == ['stuck'] and out['cancelled'] == ['arm']


@pytest.mark.parametrize('answer', SILENT, ids=repr)
def test_a_silent_clear_hook_keeps_the_latch_and_the_operator_may_retry(monkeypatch, answer):
    says = {'clear': answer}
    use_pack(monkeypatch, estop=lambda node=None: True, estop_clear=lambda node=None: says['clear'])
    estop.press()
    out = estop.clear()
    assert not out['ok'] and out['estopped'] and estop.latched() and out['code'] == 'unknown'
    assert out['unconfirmed'] == ['estop_clear'] and 'no confirmation from estop_clear' in out['msg']
    says['clear'] = {'isdone': True}                     # the same request again, now answered
    assert estop.clear()['ok'] and not estop.latched()


def test_a_press_during_a_silent_clear_stops_the_robot_again(monkeypatch):
    stops = []

    def clear_hook(node=None):
        estop.press()                                    # the clear may undo this press on the robot

    use_pack(monkeypatch, estop=lambda node=None: stops.append(1) or True, estop_clear=clear_hook)
    out = estop.clear()
    assert not out['ok'] and out['code'] == 'estop' and estop.latched() and len(stops) == 2


@pytest.mark.parametrize('built', [[], ()], ids=repr)
def test_an_empty_declared_stop_command_is_no_confirmation(monkeypatch, built):
    ran = []
    use_pack(monkeypatch, estop=lambda node=None: ran.append(1) or True)
    with estop.stop_command(lambda: built):
        out = estop.press()
    assert ran == [1] and not out['ok'] and estop.latched() and out['code'] == 'unknown'
    assert out['unconfirmed'] == ['stop_command'] and 'no confirmation from stop_command' in out['msg']


# ── the open-loop && group ───────────────────────────────────────────────────────────────────────────────────────────
ANSWER = {}


def act(node=None, **params):
    return ANSWER['value']


def other(node=None, **params):
    return {'isdone': True}


@pytest.fixture
def robot(agent_state, tmp_path):
    reg = SkillRegistry(tmp_path)
    for name in ('act', 'other'):
        reg.register_internal(name, __name__)
    return UnifiedAgent(reg, types.SimpleNamespace(_ros_node=None, _connects={}))


@pytest.mark.parametrize('answer', ['', 0, 0.0, [], ()], ids=repr)
def test_an_empty_answer_fails_an_open_loop_group(robot, answer):
    ANSWER['value'] = answer
    out = robot._exec_parallel([['act', ''], ['other', '']], None, {})
    assert out['isdone'] is False
    assert isinstance(out['rets'][0], NoAnswer)          # the hand belief errs toward holding


@pytest.mark.parametrize('answer', [True, 'done', 1, [1], SkillResult.success()], ids=repr)
def test_other_non_dict_answers_stay_a_success_in_an_open_loop_group(robot, answer):
    ANSWER['value'] = answer
    assert robot._exec_parallel([['act', ''], ['other', '']], None, {})['isdone'] is True

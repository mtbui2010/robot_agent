"""A run that the emergency stop ends says so (``code: estop``), not "Cancelled by user"; a user's cancel keeps its words.

Both executives of ``UnifiedAgent`` (direct steps and a closed loop) with made-up skills and loops; no ROS, no network."""

import asyncio
import types

import pytest

from robot_agent.core import estop, run_control
from robot_agent.core import unified_agent as unified
from robot_agent.interact.run_manager import reset_manager

CANCEL_WORDS = 'Cancelled by user'


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
    wipe()
    monkeypatch.setattr(estop, 'hook', lambda name: None)           # no robot pack
    yield
    wipe()


def _agent(during_step):
    """A UnifiedAgent whose every skill runs ``during_step`` and succeeds."""
    def execute(action, params, node=None, log_fn=None):
        during_step()
        return {'isdone': True}
    registry = types.SimpleNamespace(execute=execute)
    return unified.UnifiedAgent(registry, types.SimpleNamespace(_ros_node=None))


def _ends(events):
    """The ``stopped`` and ``done`` events of a run, as the API publishes them (the run is the manager's active one)."""
    run = run_control.manager().start(goal='tidy up').run

    async def drain():
        return [event async for event in events()]
    out = asyncio.run(drain())
    run_control.manager().finish(run.run_id)
    return [e for e in out if e['event'] in ('stopped', 'done')]


def _press_and_clear():
    estop.press()
    estop.clear()                       # released before the run has ended: the run still knows what ended it


@pytest.mark.parametrize('stop', [estop.press, _press_and_clear])
@pytest.mark.parametrize('plan', ['wave::1', 'wave::1\nwave::2'])
def test_a_direct_run_ended_by_the_emergency_stop_says_so(stop, plan):
    ends = _ends(lambda: _agent(stop).run_direct(plan=plan))
    assert ends and all(e['msg'] == estop.ENDED_WORDS and e['code'] == 'estop' for e in ends), ends


def test_a_users_cancel_keeps_its_words_and_has_no_estop_code():
    ends = _ends(lambda: _agent(run_control.request_cancel).run_direct(plan='wave::1'))
    assert [e['msg'] for e in ends] == [CANCEL_WORDS] and 'code' not in ends[0], ends


@pytest.mark.parametrize('stop, words', [(estop.press, None), (run_control.request_cancel, CANCEL_WORDS)])
def test_a_closed_loop_run_says_what_ended_it(monkeypatch, stop, words):
    import robot_agent.core.planning.assist_loop as assist

    class Loop:
        cfg: dict = {}

        def __init__(self, agent, emit=None, **kw):
            pass

        def run_blocking(self, task, lang='en', plan_only=False, **kw):
            run_control.begin_run()
            stop()
            yield {'event': 'done', 'status': 'aborted', 'msg': CANCEL_WORDS, 'code': 'cancelled'}

    monkeypatch.setattr(assist, 'AssistLoop', Loop)
    end = _ends(lambda: _agent(None).run('tidy up', planner='sage'))[-1]
    assert (end['msg'], end['code']) == ((estop.ENDED_WORDS, 'estop') if words is None else (words, 'cancelled'))
    assert end['status'] == 'aborted'

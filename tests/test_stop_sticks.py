"""A Stop stays up until the work that was running when it was pressed has ended (docs/run_manager.md, "After a Stop").

Outside a run, a second ``POST /skill/<name>`` used to clear the Stop (``begin_run``), so a multi-step skill still
running carried on. Made-up node and skills, no ROS, no LLM."""
import threading
import types

import pytest

pytest.importorskip('fastapi')
from fastapi import HTTPException

from robot_agent.api import poses as poses_api
from robot_agent.api import run_start
from robot_agent.api import skills as skills_api
from robot_agent.core import run_control
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.interact.run_manager import reset_manager


class Node:
    """The bits of CustomNode a stop uses, and one device agent that counts what was sent."""

    def __init__(self):
        self.cancel_requested = False
        self.sent = []
        self.agents = {'arm': types.SimpleNamespace(send=self._send)}
        self.block = None           # an Event: send() waits for it

    def _send(self, params):
        if self.block is not None:
            self.block.wait(5)
        self.sent.append(params)
        return {'isdone': True}

    def cancel_all(self):
        self.cancel_requested = True
        return {'cancelled': []}

    def clear_cancel(self):
        self.cancel_requested = False


class Job:
    """A skill held in flight by the test; afterwards it records whether it still reads as stopped."""

    def __init__(self):
        self.entered, self.release = threading.Event(), threading.Event()
        self.saw_stop = None
        self.ran = 0


JOB = Job()
QUICK: list = []


def long_job(node=None, **_):
    JOB.ran += 1
    JOB.entered.set()
    JOB.release.wait(5)
    JOB.saw_stop = run_control.cancel_requested()
    return {'isdone': True}


def quick(node=None, **_):
    QUICK.append(run_control.cancel_requested())
    return {'isdone': True}


def composite(node=None, **_):
    """A multi-step skill that makes its next step through the HTTP route, as an external skill server does."""
    JOB.entered.set()
    JOB.release.wait(5)
    JOB.saw_stop = skills_api.execute_skill('quick', {})
    return {'isdone': True}


@pytest.fixture
def env(tmp_path, monkeypatch):
    reset_manager()
    global JOB
    JOB = Job()
    QUICK.clear()
    node = Node()
    sr = SkillRegistry(tmp_path)
    for name in ('long_job', 'quick', 'composite'):
        sr.register_internal(name, __name__, name)
    state = types.SimpleNamespace(sr=sr, dm=types.SimpleNamespace(_ros_node=node))
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    monkeypatch.setattr(poses_api, 'current', lambda: state)
    run_control.begin_run(node)
    threads = []

    def start(fn):
        t = threading.Thread(target=fn, daemon=True)
        t.start()
        threads.append(t)
        return t

    yield types.SimpleNamespace(node=node, sr=sr, start=start)
    JOB.release.set()
    if node.block is not None:
        node.block.set()
    for t in threads:
        t.join(2)
    reset_manager()
    run_control.begin_run(node)


def _stop_during(env, skill='long_job'):
    thread = env.start(lambda: skills_api.execute_skill(skill, {}))
    assert JOB.entered.wait(2)
    run_control.request_cancel(env.node)
    return thread


def _finish(thread):
    JOB.release.set()
    thread.join(2)
    assert not thread.is_alive()


def test_a_second_skill_call_does_not_undo_the_stop_of_a_running_skill(env):
    thread = _stop_during(env)
    out = skills_api.execute_skill('quick', {})
    assert out['isdone'] is False and out['code'] == 'cancelled'
    assert QUICK == []                                                  # not run at all
    assert env.node.cancel_requested and run_control.cancel_requested()
    _finish(thread)
    assert JOB.saw_stop is True


def test_a_new_command_works_once_the_stopped_skill_has_ended(env):
    _finish(_stop_during(env))
    assert skills_api.execute_skill('quick', {})['isdone'] is True
    assert QUICK == [False] and env.node.cancel_requested is False


def test_a_new_command_after_an_idle_stop_works_at_once(env):
    run_control.request_cancel(env.node)
    assert skills_api.execute_skill('quick', {})['isdone'] is True
    assert QUICK == [False]


def test_a_skill_still_running_without_a_stop_does_not_hold_other_calls(env):
    thread = env.start(lambda: skills_api.execute_skill('long_job', {}))
    assert JOB.entered.wait(2)
    assert skills_api.execute_skill('quick', {})['isdone'] is True
    _finish(thread)
    assert JOB.saw_stop is False


def test_the_stopped_skills_own_next_http_step_is_refused(env):
    _finish(_stop_during(env, 'composite'))
    assert JOB.saw_stop['code'] == 'cancelled' and QUICK == []


def test_a_direct_device_send_is_refused_while_stopped_work_runs(env):
    thread = _stop_during(env)
    out = skills_api.send_to_agent('arm', {'x': 1})
    assert out['isdone'] is False and out['code'] == 'cancelled'
    assert env.node.sent == [] and env.node.cancel_requested
    _finish(thread)
    assert skills_api.send_to_agent('arm', {'x': 1})['isdone'] is True


def test_a_direct_send_in_flight_at_the_stop_holds_later_calls(env):
    env.node.block = threading.Event()
    entered = threading.Event()
    send = env.node.agents['arm'].send
    env.node.agents['arm'].send = lambda p: (entered.set(), send(p))[1]
    thread = env.start(lambda: skills_api.send_to_agent('arm', {'x': 1}))
    assert entered.wait(2)
    run_control.request_cancel(env.node)
    assert skills_api.execute_skill('quick', {})['code'] == 'cancelled'
    env.node.block.set()
    thread.join(2)
    assert skills_api.execute_skill('quick', {})['isdone'] is True


def test_a_pose_move_is_refused_while_stopped_work_runs(env, monkeypatch):
    monkeypatch.setattr(poses_api, '_pm', lambda: types.SimpleNamespace(plan_to_run=lambda pid: ('home', 'quick::')))
    thread = _stop_during(env)
    with pytest.raises(HTTPException) as refused:
        poses_api.run_pose('p1')
    assert refused.value.status_code == 409 and QUICK == [] and env.node.cancel_requested
    _finish(thread)


def test_no_run_starts_while_stopped_work_runs(env):
    mgr = run_control.manager()
    thread = _stop_during(env)
    kind, msg, _ = run_start.decide(mgr, {}, 'tidy up', False, '', None)
    assert kind == 'answer' and msg['code'] == 'cancelled' and mgr.active() is None
    kind, msg, _ = run_start.decide(mgr, {'busy': 'refuse'}, 'tidy up', False, '', None)
    assert kind == 'answer' and msg == {'event': 'refused', 'reason': 'stopping'}
    _finish(thread)
    assert run_start.decide(mgr, {}, 'tidy up', False, '', None)[0] == 'start'


def test_a_run_started_anyway_cannot_unstop_the_old_work(env):
    """A new run has its own, clear flag: neither it nor its begin_run may speak for the stopped skill."""
    thread = _stop_during(env)
    run_control.manager().start('another goal')
    assert run_control.begin_run(env.node) is False
    assert env.node.cancel_requested
    seen = []
    env.start(lambda: seen.append(run_control.cancel_requested())).join(2)     # a helper thread of the old skill
    assert seen == [True]
    _finish(thread)
    assert JOB.saw_stop is True


def test_a_run_cancel_holds_the_flags_like_the_stop_button(env, monkeypatch):
    """A spoken "stop" / POST /runs/{id}/cancel stops the robot too: work it cut must have ended first."""
    monkeypatch.setattr(run_control, '_node', lambda node=None: env.node)   # the robot's node, as in the agent
    mgr = run_control.manager()
    run = mgr.start('tidy up').run
    thread = env.start(lambda: env.sr.execute('long_job', {}, node=env.node))
    assert JOB.entered.wait(2)
    mgr.cancel(run.run_id)
    mgr.finish(run.run_id)                          # the client went away: the run is over, the skill is not
    assert skills_api.execute_skill('quick', {})['code'] == 'cancelled'
    assert env.node.cancel_requested
    _finish(thread)
    assert JOB.saw_stop is True
    assert skills_api.execute_skill('quick', {})['isdone'] is True

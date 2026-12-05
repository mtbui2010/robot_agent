"""The pack's ``command_scope`` / ``motion_owned`` hooks: a direct device command does not go through a skill, so the
robot pack is asked around it (a robot may be owned by a running policy). A made-up robot; no ROS, no network."""

import contextlib
import types

import pytest

pytest.importorskip('fastapi')

from robot_agent.api import skills as skills_api
from robot_agent.core import direct_command, estop, run_control
from robot_agent.core.planning import robot as robot_mod
from robot_agent.core.unified_agent import UnifiedAgent
from robot_agent.interact.run_manager import reset_manager

REFUSAL = {'isdone': False, 'code': 'busy', 'msg': 'arm: refused, busy'}


class Agent:
    conn_type = 'client_action'

    def __init__(self):
        self.sent, self.read = [], 0

    def send(self, data):
        self.sent.append(data)
        return {'isdone': True}

    def get(self):
        self.read += 1
        return {'isdone': True}


class Node:
    def __init__(self):
        self.agents, self.cancel_requested = {'arm': Agent()}, False

    def clear_cancel(self):
        self.cancel_requested = False


class Pack:
    """``owned``: a policy has the robot. ``scopes``: what was claimed and released."""

    def __init__(self, owned=False):
        self.owned, self.scopes = owned, []

    @contextlib.contextmanager
    def command_scope(self, name):
        self.scopes.append(('in', name))
        try:
            yield REFUSAL if self.owned else None
        finally:
            self.scopes.append(('out', name))

    def motion_owned(self):
        return self.owned


@pytest.fixture(autouse=True)
def clean():
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
    wipe()
    yield
    wipe()


@pytest.fixture
def node(monkeypatch):
    made = Node()
    state = types.SimpleNamespace(dm=types.SimpleNamespace(_ros_node=made, _connects={}))
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    return made


def use(monkeypatch, adapter):
    view = None if adapter is None else types.SimpleNamespace(adapter=adapter)
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: view)
    return adapter


def direct_step(node):
    """The plan executor's fallback for a step that names a device agent instead of a skill."""
    agent = types.SimpleNamespace(
        skill_registry=types.SimpleNamespace(execute=lambda *a, **k: {'isdone': False, 'msg': 'Skill "arm" not registered'}),
        device_manager=types.SimpleNamespace(_connects={}))
    return UnifiedAgent._exec_task_direct(agent, ['arm', 'x=1'], node, {})


def test_without_the_hooks_a_direct_command_is_as_before(monkeypatch, node):
    use(monkeypatch, None)
    assert skills_api.send_to_agent('arm', {'x': 1}) == {'isdone': True}
    assert direct_step(node)['isdone'] and len(node.agents['arm'].sent) == 2


def test_a_refused_direct_command_is_not_sent(monkeypatch, node):
    pack = use(monkeypatch, Pack(owned=True))
    assert skills_api.send_to_agent('arm', {}) == REFUSAL
    assert direct_step(node) == REFUSAL
    with pytest.raises(Exception) as refused:      # get() of an action client sends a request too
        skills_api.get_from_agent('arm')
    assert getattr(refused.value, 'status_code', 0) == 409
    assert node.agents['arm'].sent == [] and node.agents['arm'].read == 0
    assert pack.scopes.count(('in', 'arm')) == pack.scopes.count(('out', 'arm')) == 3


def test_the_claim_is_held_while_the_command_is_sent(monkeypatch, node):
    pack = use(monkeypatch, Pack())
    held = []
    node.agents['arm'].send = lambda data: held.append(list(pack.scopes)) or {'isdone': True}
    skills_api.send_to_agent('arm', {})
    assert held == [[('in', 'arm')]] and pack.scopes[-1] == ('out', 'arm')


def test_a_new_command_does_not_undo_a_cancel_while_the_robot_is_owned(monkeypatch, node):
    use(monkeypatch, Pack(owned=True))
    run_control.request_cancel(node)
    run_control.begin_run(node)                    # e.g. POST /skill/<name> that will be refused
    assert run_control.cancel_requested()


def test_a_new_command_clears_a_cancel_as_before_when_nothing_owns_the_robot(monkeypatch, node):
    use(monkeypatch, Pack())
    run_control.request_cancel(node)
    run_control.begin_run(node)
    assert not run_control.cancel_requested()


def test_the_emergency_stop_does_not_ask_the_hook(monkeypatch, node):
    pack = use(monkeypatch, Pack(owned=True))
    node.cancel_all = lambda: {'cancelled': [], 'errors': {}}
    assert estop.press(node)['estopped'] and pack.scopes == []


# ── adapted to main: Stop always stops; a Cancel the owner has not obeyed is stopped work ──
def test_a_stop_is_never_refused_or_asked_while_the_robot_is_owned(monkeypatch, node):
    from robot_agent.api import agent as agent_api
    pack = use(monkeypatch, Pack(owned=True))
    node.cancels = 0
    node.cancel_all = lambda: node.__dict__.update(cancels=node.cancels + 1) or {'cancelled': ['arm']}
    monkeypatch.setattr(run_control, '_node', lambda n=None: node)
    run = run_control.manager().start('a made-up task').run
    assert agent_api.cancel_one_run(run.run_id, None)['ok']       # POST /runs/{id}/cancel
    assert agent_api.cancel_run()['ok']                           # the Stop button
    assert run_control.request_cancel(node)['ok']                 # a spoken stop
    assert estop.press(node)['estopped']                          # the emergency stop
    assert node.cancels == 4 and run.cancel_requested and pack.scopes == []


def test_while_the_owner_has_not_obeyed_a_cancel_new_commands_are_refused(monkeypatch, node):
    pack = use(monkeypatch, Pack(owned=True))
    pack.command_scope = lambda name: contextlib.nullcontext()    # the pack lets this command through
    run_control.request_cancel(node)
    answer = skills_api.send_to_agent('arm', {})
    assert answer['isdone'] is False and answer['code'] == 'cancelled'
    assert node.agents['arm'].sent == [] and run_control.cancel_requested()
    pack.owned = False                                            # the owner has stopped: the next command runs
    assert skills_api.send_to_agent('arm', {}) == {'isdone': True} and not run_control.cancel_requested()


def test_a_run_that_starts_while_the_owner_has_not_obeyed_a_cancel_is_cancelled(monkeypatch, node):
    use(monkeypatch, Pack(owned=True))
    run_control.request_cancel(node)
    run = run_control.manager().start('a made-up task').run
    assert run_control.begin_run(node, own_run=True) is False and run.cancel_requested


# ── review of kc3-up: a raising hook, the order of the claim, the lock, the run-manager stop ──
class OwnsWhileSending(Pack):
    """Like a pack whose direct send to the model connection claims the robot for the length of the send."""

    @contextlib.contextmanager
    def command_scope(self, name):
        self.owned = True
        try:
            yield None
        finally:
            self.owned = False


class RaisingHook(Pack):
    def motion_owned(self):
        raise RuntimeError('a bug in the pack')


def test_a_raising_motion_owned_hook_counts_as_not_owned(monkeypatch, node):
    use(monkeypatch, RaisingHook())
    run_control.request_cancel(node)
    assert run_control.begin_run(node) is True and not run_control.cancel_requested()
    run_control.request_cancel(node)
    assert run_control.begin_run(node) is True and not run_control._LOCK.locked()


def test_a_send_that_claims_the_robot_runs_after_a_finished_stop(monkeypatch, node):
    use(monkeypatch, OwnsWhileSending())
    run_control.request_cancel(node)                              # pressed earlier; nothing runs any more
    assert skills_api.send_to_agent('arm', {}) == {'isdone': True}
    assert node.agents['arm'].sent == [{}]


def test_a_send_the_owner_refuses_keeps_a_stop_that_is_still_needed(monkeypatch, node):
    use(monkeypatch, Pack(owned=True))
    run_control.request_cancel(node)
    assert skills_api.send_to_agent('arm', {})['isdone'] is False
    assert node.agents['arm'].sent == [] and run_control.cancel_requested()


def test_the_hook_is_not_asked_under_the_run_control_lock(monkeypatch, node):
    pack = use(monkeypatch, Pack(owned=True))
    held = []
    pack.motion_owned = lambda: held.append(run_control._LOCK.locked()) or True
    run_control.request_cancel(node)
    assert run_control.begin_run(node) is False and held and not any(held)


def test_a_stop_pressed_while_the_hook_is_read_is_not_dropped(monkeypatch, node):
    pack = use(monkeypatch, Pack())
    run_control.request_cancel(node)                              # an earlier Stop, which the owner has obeyed

    def a_new_stop_meanwhile():                                   # a second Stop lands while the hook answers
        run_control.request_cancel(node)
        return False
    pack.motion_owned = a_new_stop_meanwhile
    assert run_control.begin_run(node) is False and run_control.cancel_requested()


def test_a_stop_through_the_run_manager_holds_while_the_owner_has_not_obeyed(monkeypatch, node):
    use(monkeypatch, Pack(owned=True))
    monkeypatch.setattr(run_control, '_node', lambda n=None: node)
    node.cancel_all = lambda: {'cancelled': ['arm']}
    run = run_control.manager().start('a made-up task').run
    run_control.manager().inject(run.run_id, 'stop')              # a spoken stop
    run_control.manager().finish(run.run_id, ok=False)
    cleared = []
    node.clear_cancel = lambda: cleared.append(1)
    assert run_control.begin_run(node) is False and not cleared   # the node's cancel stays up

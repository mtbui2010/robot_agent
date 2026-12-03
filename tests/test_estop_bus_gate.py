"""While the emergency stop is latched the robot bus sends nothing: no publish, service, action, controller enable or
``agent.raw`` send. What stops the robot still goes out: the pack's stop hooks (and the threads they join), cancel hooks,
cancel requests, disables, and the stop command a running skill declared (``estop.stop_command``), exactly once."""
import asyncio
import threading
import time
import types
from concurrent.futures import Future, ThreadPoolExecutor

import pytest

from robot_agent.connect import stop_gate
from robot_agent.connect.bus_factory import reset_bus, set_bus
from robot_agent.connect.fake import FakeBus
from robot_agent.connect.fake_ros import FakeRos
from robot_agent.connect.ros.bus import Ros2Bus
from robot_agent.connect.ros.profile import load_profile
from robot_agent.contract.bus import (ActionResult, BusEstopped, BusRejected, CommandChannelSpec, ControllerGroupSpec,
                                      SwitchRequest)
from robot_agent.core import estop, run_control
from robot_agent.core.planning import robot as robot_mod
from robot_agent.interact.run_manager import reset_manager

from test_estop_topic_gate import cancel_node, node_module  # noqa: F401  (node_module is a fixture)

ARM = CommandChannelSpec('arm', '/arm/cmd')
ENABLE = SwitchRequest(activate=('forward',), deactivate=('trajectory',))
DISABLE = SwitchRequest(deactivate=('forward',))
SRV, ACT, CANCEL = '/gripper/set', '/move', '/move/_action/cancel_goal'


@pytest.fixture(autouse=True)
def clean_latch():
    def wipe():
        reset_manager()
        estop.reset()
        reset_bus()
        run_control._CANCEL.clear()
    wipe()
    yield
    wipe()


@pytest.fixture
def bus():
    fake = FakeBus(services={SRV: {'ok': True}, CANCEL: {'return_code': 0}},
                   actions={ACT: ActionResult('succeeded')})
    set_bus(fake)
    return fake


def sent(bus):
    """(role, target) of everything that left the bus."""
    return [(c.role, c.target) for c in bus.calls() if c.role in ('command', 'switch', 'service', 'action')]


def use_pack(monkeypatch, **hooks):
    view = types.SimpleNamespace(adapter=types.SimpleNamespace(**hooks))
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: view)


def send_everything(bus):
    """One call of every sending kind; the names of those the latch refused."""
    calls = {'publish': lambda: bus.command(ARM).publish([1.0]),
             'switch': lambda: bus.controllers(ControllerGroupSpec('arm')).switch(ENABLE),
             'service': lambda: bus.call_service(SRV, {}, srv_type='a/srv/B'),
             'action': lambda: bus.send_action(ACT, {}, action_type='a/action/B')}
    refused = []
    for name, call in calls.items():
        try:
            call()
        except BusEstopped as e:
            assert 'emergency stop is latched' in str(e) and isinstance(e, BusRejected)
            refused.append(name)
    return refused


def test_while_latched_a_skill_sends_nothing_through_the_bus(bus):
    port = bus.command(ARM)                        # taken before the press, as a running skill has it
    estop.press()
    assert send_everything(bus) == ['publish', 'switch', 'service', 'action']
    with pytest.raises(BusEstopped):
        port.publish([2.0])
    assert sent(bus) == []


def test_after_the_clear_the_bus_sends_again(bus):
    estop.press()
    estop.clear()
    assert send_everything(bus) == [] and len(sent(bus)) == 4


def test_a_disable_and_a_cancel_are_never_blocked(bus):
    estop.press()
    bus.controllers(ControllerGroupSpec('arm')).switch(DISABLE)
    bus.call_service(CANCEL, {}, srv_type='action_msgs/srv/CancelGoal')
    assert sent(bus) == [('switch', 'arm'), ('service', CANCEL)]


def test_the_stop_hook_may_send_also_from_threads_it_joins(monkeypatch, bus):
    """A pack hook that holds the arm and switches controllers in a thread of its own (kcare does): it hands the pass
    to that thread with ``stop_gate.carry``."""
    def hook(node=None):
        bus.command(ARM).publish([0.0])
        switch = stop_gate.carry(lambda: bus.controllers(ControllerGroupSpec('arm')).switch(ENABLE))
        thread = threading.Thread(target=switch)
        thread.start()
        thread.join()
        return {'isdone': True}
    use_pack(monkeypatch, estop=hook)
    assert estop.press()['ok']
    assert sent(bus) == [('command', 'arm'), ('switch', 'arm')]


def test_a_thread_born_in_a_stop_hook_loses_the_pass_when_the_hook_ends(monkeypatch, bus):
    """A worker started lazily by the hook (an executor thread) must not stay a way around the latch."""
    go, out = threading.Event(), []

    def worker():
        go.wait(2.0)
        out.append(send_everything(bus))

    threads = []

    def hook(node=None):
        threads.append(threading.Thread(target=stop_gate.carry(worker)))     # even one that was handed the pass
        threads[0].start()
        return {'isdone': True}

    use_pack(monkeypatch, estop=hook)
    estop.press()
    thread = threads[0]
    go.set()
    thread.join()
    assert out == [['publish', 'switch', 'service', 'action']] and sent(bus) == []


def test_a_thread_started_by_a_skill_while_latched_has_no_pass(bus):
    estop.press()
    out = []
    thread = threading.Thread(target=lambda: out.append(stop_gate.in_stop_path()))
    thread.start()
    thread.join()
    assert out == [False]


def test_the_gate_does_not_patch_how_python_starts_threads():
    assert threading.Thread.start.__module__ == 'threading'


def test_no_thread_or_pool_worker_inherits_the_pass(monkeypatch, bus):
    out = {}

    def passes(name):
        out[name] = stop_gate.in_stop_path()

    def hook(node=None):
        thread = threading.Thread(target=passes, args=('thread',))
        thread.start()
        thread.join()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(passes, 'pool').result()

        async def run():
            await asyncio.to_thread(passes, 'to_thread')        # copies the contextvars context
        asyncio.run(run())
        return {'isdone': True}

    use_pack(monkeypatch, estop=hook)
    assert estop.press()['ok']
    assert out == {'thread': False, 'pool': False, 'to_thread': False}


def test_a_pool_worker_holds_a_carried_pass_only_for_that_call():
    with ThreadPoolExecutor(max_workers=1) as pool:
        with stop_gate.stop_path():
            assert pool.submit(stop_gate.carry(stop_gate.in_stop_path)).result() is True
            assert pool.submit(stop_gate.in_stop_path).result() is False


def test_carry_outside_a_stop_path_gives_no_pass_and_takes_none_away():
    plain = stop_gate.carry(stop_gate.in_stop_path)
    assert plain() is False
    with stop_gate.stop_path():
        assert plain() is True


def test_a_nested_stop_path_opens_its_own_pass_and_restores_the_outer_one():
    with stop_gate.stop_path():
        with stop_gate.stop_path():
            handed = stop_gate.carry(stop_gate.in_stop_path)
        assert stop_gate.in_stop_path() is True            # the outer pass is back
        assert handed() is False                           # what the inner block handed out ended with it
        assert stop_gate.in_stop_path() is True
    assert stop_gate.in_stop_path() is False


def test_a_connections_cancel_func_may_publish_its_stop(node_module):
    published = []
    node = cancel_node(node_module, [])
    node.agents = {'base': types.SimpleNamespace(cancel=lambda: published.append(stop_gate.in_stop_path()) or True)}
    estop.press(node)
    assert published == [True]


# ── the one stop command a running skill declares ────────────────────────────────────────────────────────────────────
def published(bus):
    return [(c.target, c.args['values']) for c in bus.calls('command', 'publish')]


def hold():
    return [(ARM, [0.5, -0.5])]


def test_a_declared_stop_command_is_sent_once_at_the_press_and_never_again(bus):
    with estop.stop_command(hold):
        assert published(bus) == []
        answer = estop.press()
        estop.press()                              # a second press repeats nothing
        assert published(bus) == [('arm', [0.5, -0.5])]
    assert 'stop_command' not in answer['errors']


def test_a_stop_command_outside_its_block_is_not_sent(bus):
    with estop.stop_command(hold):
        pass
    estop.press()
    assert published(bus) == []


def test_a_stop_command_declared_while_latched_is_never_sent(bus):
    estop.press()
    with estop.stop_command(hold):
        estop.press()
    assert published(bus) == []


def test_the_builder_itself_cannot_send(bus):
    seen = []

    def sneaky():
        seen.append(send_everything(bus))
        return []

    with estop.stop_command(sneaky):
        estop.press()
    assert seen == [['publish', 'switch', 'service', 'action']] and sent(bus) == []


@pytest.mark.parametrize('bad', [float('nan'), float('inf')])
def test_a_stop_command_that_is_not_finite_is_not_sent_and_the_press_says_so(monkeypatch, bus, bad):
    use_pack(monkeypatch, estop=lambda node=None: {'isdone': True})
    with estop.stop_command(lambda: [(ARM, [0.0, bad])]):
        answer = estop.press()
    assert published(bus) == [] and answer['ok'] is False and 'not finite' in answer['errors']['stop_command']
    assert answer['code'] == 'hw_fault' and 'not finite' in answer['msg']


def test_a_builder_that_cannot_answer_is_reported_and_does_not_block_the_stop(monkeypatch, bus):
    stopped = []
    use_pack(monkeypatch, estop=lambda node=None: stopped.append(1) or {'isdone': True})

    def broken():
        raise RuntimeError('no fresh joint state')

    with estop.stop_command(broken):
        answer = estop.press()
    assert stopped == [1] and 'no fresh joint state' in answer['errors']['stop_command'] and answer['estopped']


def test_a_builder_that_hangs_does_not_hold_up_the_press(monkeypatch, bus):
    monkeypatch.setattr(estop, 'HOOK_TIMEOUT_S', 0.2)
    free = threading.Event()
    with estop.stop_command(lambda: free.wait(5.0) and []):
        t = time.monotonic()
        answer = estop.press()
        free.set()
    assert time.monotonic() - t < 2.0 and 'stop_command' in answer['errors']


def test_a_send_already_under_way_ends_before_the_stop_command_goes_out(bus):
    """A press between a skill's latch check and its publish must not let the old target follow the hold."""
    holds_seen_by_the_old_send, entered = [], threading.Event()

    def slow_skill_send():
        with stop_gate.passing('arm'):
            entered.set()
            time.sleep(0.1)                         # still on its way out while the stop is pressed
            holds_seen_by_the_old_send.append(len(published(bus)))

    thread = threading.Thread(target=slow_skill_send)
    thread.start()
    entered.wait(1.0)
    with estop.stop_command(hold):
        estop.press()
    thread.join()
    assert holds_seen_by_the_old_send == [0] and published(bus) == [('arm', [0.5, -0.5])]


def test_a_stuck_send_does_not_hold_up_the_press(bus):
    free, entered = threading.Event(), threading.Event()

    def stuck():
        with stop_gate.passing('arm'):
            entered.set()
            free.wait(5.0)

    thread = threading.Thread(target=stuck)
    thread.start()
    entered.wait(1.0)
    t = time.monotonic()
    estop.press()
    assert time.monotonic() - t < 2.0
    free.set()
    thread.join()


# ── the ROS 2 adapter and agent.raw ──────────────────────────────────────────────────────────────────────────────────
def test_the_ros2_adapter_publishes_calls_and_switches_nothing_while_latched():
    with FakeRos() as ros:
        ros.answer_service(SRV, lambda req: FakeRos.msg(ok=True))
        switch_service = '/arm/controller_manager/switch_controller'
        ros.answer_service(switch_service, lambda req: FakeRos.msg(ok=True))
        b = Ros2Bus.standalone(profile=load_profile('humble'))
        port, group = b.command(ARM), b.controllers(ControllerGroupSpec('arm'))
        estop.press()
        with pytest.raises(BusEstopped):
            port.publish([1.0])
        with pytest.raises(BusEstopped):
            group.switch(ENABLE)
        with pytest.raises(BusEstopped):
            b.call_service(SRV, {}, srv_type='controller_manager_msgs/srv/SwitchController')
        assert ros.published == [] and ros.calls_of('client.call_async') == []
        group.switch(DISABLE)
        assert [name for name, _ in ros.calls_of('client.call_async')] == [switch_service]
        b.close()


def answered(value):
    future = Future()
    future.set_result(value)
    return future


class RawThing:
    """A stand-in rclpy publisher / client / action client. As in rclpy, the blocking ``call`` / ``send_goal`` send
    through the object's own async method and then wait."""

    def __init__(self, srv_name=''):
        self.srv_name, self.sent, self.depth = srv_name, [], 3

    def publish(self, msg):
        self.sent.append('publish')

    def call_async(self, req):
        self.sent.append('call_async')
        return answered(f'answer to {req}')

    def call(self, req):
        return self.call_async(req).result()

    def send_goal_async(self, goal, **kwargs):
        self.sent.append('send_goal_async')
        result = answered(f'result of {goal}')
        return answered(types.SimpleNamespace(get_result_async=lambda: result))

    def send_goal(self, goal, **kwargs):
        return self.send_goal_async(goal, **kwargs).result().get_result_async().result()


def raw_of(module, thing):
    agent = module.NodeAgent.__new__(module.NodeAgent)
    agent.id, agent.executor = 'x', thing
    return agent.raw


def test_agent_raw_sends_nothing_while_latched_also_when_taken_before_the_press(node_module):
    thing = RawThing()
    raw = raw_of(node_module, thing)
    estop.press()
    for name in ('publish', 'call_async', 'call', 'send_goal_async', 'send_goal'):
        with pytest.raises(BusEstopped):
            getattr(raw, name)(1)
    assert thing.sent == [] and raw.depth == 3             # everything else passes through
    with stop_gate.stop_path():
        raw.publish(1)
    estop.clear()
    assert raw.call(1) == 'answer to 1' and raw.send_goal(2) == 'result of 2'
    assert thing.sent == ['publish', 'call_async', 'send_goal_async']


@pytest.mark.parametrize('name, sender', [('call', 'call_async'), ('send_goal', 'send_goal_async')])
def test_a_blocking_raw_send_under_way_ends_before_the_stop_command_goes_out(bus, node_module, name, sender):
    """The latch check and the send are one step: a press in between waits, so the stop command is the last one."""
    holds_seen_by_the_old_send, entered = [], threading.Event()

    class Slow(RawThing):
        pass

    def slow(self, *args, **kwargs):
        entered.set()
        time.sleep(0.1)                             # still on its way out while the stop is pressed
        holds_seen_by_the_old_send.append(len(published(bus)))
        return getattr(RawThing, sender)(self, *args, **kwargs)

    setattr(Slow, sender, slow)
    raw = raw_of(node_module, Slow())
    thread = threading.Thread(target=lambda: getattr(raw, name)(1))
    thread.start()
    entered.wait(1.0)
    with estop.stop_command(hold):
        estop.press()
    thread.join()
    assert holds_seen_by_the_old_send == [0] and published(bus) == [('arm', [0.5, -0.5])]


def test_waiting_for_a_blocking_raw_answer_holds_up_no_other_send(node_module):
    waiting, answer = threading.Event(), Future()

    class Unanswered(RawThing):
        def call_async(self, req):
            waiting.set()
            return answer

    raw, other, out = raw_of(node_module, Unanswered()), RawThing(), []
    thread = threading.Thread(target=lambda: out.append(raw.call(1)))
    thread.start()
    waiting.wait(1.0)
    sender = threading.Thread(target=lambda: raw_of(node_module, other).publish(1))
    sender.start()
    sender.join(1.0)
    assert other.sent == ['publish'] and out == []
    answer.set_result('late')
    thread.join(1.0)
    assert out == ['late']


def test_a_blocking_raw_call_keeps_its_timeout_and_its_errors(node_module):
    failed = Future()
    failed.set_exception(RuntimeError('server died'))
    answers = [Future(), failed]                    # the first is never answered

    class Client(RawThing):
        def call_async(self, req):
            return answers.pop(0)

    raw = raw_of(node_module, Client())
    assert raw.call(1, timeout_sec=0.05) is None
    with pytest.raises(RuntimeError, match='server died'):
        raw.call(1)


def test_agent_raw_may_always_cancel_goals(node_module):
    thing = RawThing(srv_name=CANCEL)
    raw = raw_of(node_module, thing)
    estop.press()
    raw.call_async(1)
    assert thing.sent == ['call_async']


def test_agent_raw_is_none_when_there_is_no_rclpy_object(node_module):
    assert raw_of(node_module, None) is None

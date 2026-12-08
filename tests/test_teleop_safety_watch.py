"""A disarm (or a stop) at the robot's service switches the running teleop functions marked ``needs_armed`` off, and their start is refused
while disarmed (job FX).

The robot pack's adapter may offer the hook ``safety_status(node=None) -> {'armed': bool, 'stops': int}`` (keys optional, ``{}`` = not known).
A marked function publishes to the controllers directly, so the service's own refusal cannot stop it: the agent must. An unmarked one (the
default) is never touched. Fake transport and fake service, no ROS, no network; the thread is tested with the real clock.
"""
import json
import time

import pytest

from robot_agent.core import teleop as T

CFG = {'functions': [{'name': 'leader_follow', 'label': 'Leader follow', 'needs_armed': True}, {'name': 'arm'}]}
ON = {'state': 'engaged'}
OFF = {'state': 'off'}


class FakeTransport:
    def __init__(self):
        self.subs, self.sent = {}, []

    def subscribe(self, topic, cb):
        self.subs[topic] = cb

    def publish(self, topic, text):
        self.sent.append((topic, json.loads(text)))


class FakeService:
    """What GET /safety says; ``reads`` counts the questions, ``fail`` makes it unreachable."""

    def __init__(self, armed=True, stops=0):
        self.armed, self.stops, self.reads, self.fail = armed, stops, 0, False

    def __call__(self):
        self.reads += 1
        if self.fail:
            raise OSError('service down')
        return {'armed': self.armed, 'stops': self.stops}


def make(service=None, state=ON):
    tr = FakeTransport()
    bridge = T.TeleopBridge(lambda: CFG, lambda: tr, get_safety=service)
    bridge.listing()                                                         # subscribes
    tr.subs['/teleop/leader_follow/state'](json.dumps(state))
    return bridge, tr


def disables(tr):
    return [t for t, m in tr.sent if m == {'cmd': 'disable'}]


def test_a_disarm_while_a_marked_function_is_on_disables_it_and_only_it():
    svc = FakeService(armed=True)
    b, tr = make(svc)
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'active'}))            # an unmarked function is on too (it does not move the robot past the service)
    assert b.check_safety() is False and tr.sent == []                       # armed: nothing
    svc.armed = False
    assert b.check_safety() is True
    assert disables(tr) == ['/teleop/leader_follow/command']


def test_an_unmarked_function_alone_is_never_polled_for_nor_touched():
    svc = FakeService(armed=False)
    b, tr = make(svc, OFF)
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'active'}))
    assert b.check_safety() is False
    assert svc.reads == 0 and tr.sent == []


@pytest.mark.parametrize('state', ['off', 'inactive'])
def test_nothing_is_asked_and_nothing_sent_while_every_function_is_off(state):
    svc = FakeService(armed=False)
    b, tr = make(svc, {'state': state})
    assert b.check_safety() is False
    assert svc.reads == 0 and tr.sent == []                                  # the service is not polled for nothing


def test_an_unknown_answer_does_not_stop_anything():
    svc = FakeService(armed=False)
    b, tr = make(svc)
    svc.fail = True
    assert b.check_safety() is False and tr.sent == []                       # unreachable: no information, no cut
    b2, tr2 = make(lambda: {})                                               # a robot whose service has no /safety
    assert b2.check_safety() is False and tr2.sent == []
    b3, tr3 = make(None)                                                     # a robot pack without the hook
    assert b3.check_safety() is False and tr3.sent == []


def test_a_stop_at_the_service_switches_the_marked_function_off_once():
    svc = FakeService(armed=True, stops=4)
    b, tr = make(svc)
    assert b.check_safety() is False                                         # the first reading is the baseline
    svc.stops = 5
    assert b.check_safety() is True and len(disables(tr)) == 1
    tr.sent.clear()
    assert b.check_safety() is False and tr.sent == []                       # the same count again: not a new stop


def test_the_baseline_is_forgotten_while_everything_is_off():
    svc = FakeService(armed=True, stops=4)
    b, tr = make(svc)
    b.check_safety()
    tr.subs['/teleop/leader_follow/state'](json.dumps(OFF))
    b.check_safety()                                                         # nothing on: baseline dropped
    svc.stops = 9                                                            # stops while it was off are not news
    tr.subs['/teleop/leader_follow/state'](json.dumps(ON))
    assert b.check_safety() is False and tr.sent == []


def test_a_disarm_that_goes_on_is_repeated_but_not_at_every_poll():
    svc = FakeService(armed=False)
    b, tr = make(svc)
    assert b.check_safety() is True
    n = len(tr.sent)
    assert b.check_safety() is False and len(tr.sent) == n                   # inside the repeat time
    b._last_cut -= T.SAFETY_RESEND_S + 0.1                                   # the function still shows on a second later
    assert b.check_safety() is True and len(tr.sent) == 2 * n


def test_enable_is_refused_while_disarmed_and_allowed_when_armed_or_unknown():
    svc = FakeService(armed=False)
    b, tr = make(svc, OFF)
    assert b.command('leader_follow', 'enable', confirm=True) is False and tr.sent == []
    assert 'disarmed' in b.start_refusal('leader_follow')
    assert b.command('leader_follow', 'disable') is True                     # a stop is always accepted
    assert b.command('leader_follow', 'mode', 'hold') is True                # nothing that moves
    svc.armed = True
    assert b.start_refusal('leader_follow') is None
    assert b.command('leader_follow', 'enable', confirm=True) is True
    svc.fail = True                                                          # not known: not refused ("if the agent knows it")
    assert b.start_refusal('leader_follow') is None and b.command('leader_follow', 'enable', confirm=True) is True


def test_the_watch_thread_cuts_within_a_third_of_a_second():
    svc = FakeService(armed=True)
    b, tr = make(svc)
    b.start_watch()
    try:
        time.sleep(0.25)
        assert tr.sent == []
        t0 = time.monotonic()
        svc.armed = False
        while not disables(tr) and time.monotonic() - t0 < 2:
            time.sleep(0.005)
        latency = time.monotonic() - t0
    finally:
        b.stop_watch()
    assert disables(tr), 'the watch never cut'
    assert latency < 0.3, latency


def test_the_watch_thread_starts_only_with_a_safety_reader():
    b, _ = make(None)
    b.start_watch()
    assert b._watch is None


# ── the routes ───────────────────────────────────────────────────────────
@pytest.fixture
def client(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from robot_agent.api import teleop as api
    svc = FakeService(armed=False)
    b, tr = make(svc, OFF)
    monkeypatch.setattr(api, 'bridge', lambda: b)
    monkeypatch.setattr(api.estop, 'latched', lambda: False)
    monkeypatch.setattr(T.estop, 'latched', lambda: False)

    class _Mgr:
        active = staticmethod(lambda: None)
    monkeypatch.setattr(api.run_control, 'manager', lambda: _Mgr)
    app = FastAPI(); app.include_router(api.router)
    return TestClient(app), svc, tr


def test_the_follow_start_route_says_why_it_refuses_when_disarmed(client):
    c, svc, tr = client
    r = c.post('/teleop/leader_follow/enable', json={'confirm': True})
    assert r.status_code == 409 and 'disarmed' in r.json()['detail']
    assert tr.sent == []
    svc.armed = True
    assert c.post('/teleop/leader_follow/enable', json={'confirm': True}).status_code == 200
    assert tr.sent[-1] == ('/teleop/leader_follow/command', {'cmd': 'enable', 'confirm': True})


def test_the_generic_start_route_refuses_only_a_function_marked_needs_armed(client):
    c, svc, tr = client
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'inactive'}))
    tr.subs['/teleop/leader_follow/state'](json.dumps(OFF))
    r = c.post('/teleop/leader_follow/enable', json={'on': True, 'confirm': True})        # marked: refused (409)
    assert r.status_code == 409 and 'disarmed' in r.json()['detail']
    assert c.post('/teleop/arm/enable', json={'on': True, 'confirm': True}).status_code == 200   # no mark: as before, disarmed or not
    assert tr.sent[-1] == ('/teleop/arm/command', {'cmd': 'enable'})
    assert c.post('/teleop/arm/enable', json={'on': False}).status_code == 200
    assert c.post('/teleop/leader_follow/disable').status_code == 200
    assert c.post('/teleop/leader_follow/realign').status_code == 200


def test_the_mark_is_read_from_the_entry_and_absent_by_default():
    rows = {f['name']: f for f in T._functions(CFG)}
    assert rows['leader_follow']['needs_armed'] is True and 'needs_armed' not in rows['arm']
    assert 'needs_armed' not in T._functions({'functions': [{'name': 'x', 'needs_armed': 'yes'}]})[0]    # only True counts


# ── the wiring to the robot pack's hook ──────────────────────────────────
def test_the_reader_of_the_process_bridge_calls_the_adapter_hook(monkeypatch):
    calls = []

    def hook(node=None):
        calls.append(node)
        return {'armed': False, 'stops': 3}
    monkeypatch.setattr(T.estop, 'hook', lambda name: hook if name == 'safety_status' else None)
    assert T.read_safety() == {'armed': False, 'stops': 3} and calls == [None]


@pytest.mark.parametrize('answer', [None, 'junk', [1]])
def test_a_hook_that_answers_nonsense_or_is_missing_reads_as_unknown(monkeypatch, answer):
    monkeypatch.setattr(T.estop, 'hook', lambda name: (lambda node=None: answer))
    assert T.read_safety() == {}
    monkeypatch.setattr(T.estop, 'hook', lambda name: None)
    assert T.read_safety() == {}


def test_a_hook_that_raises_reads_as_unknown(monkeypatch):
    def boom(node=None):
        raise RuntimeError('x')
    monkeypatch.setattr(T.estop, 'hook', lambda name: boom)
    assert T.read_safety() == {}

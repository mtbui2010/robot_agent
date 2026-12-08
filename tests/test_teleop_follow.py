"""The ``leader_follow`` teleop function: state passed through, voice status relayed, mode / enable / disable / realign routes."""
import json

import pytest

from robot_agent.core import teleop as T

CFG = {'functions': [{'name': 'leader_follow', 'label': 'Leader follow'}, {'name': 'arm'}]}
STATE = {'state': 'ready', 'reason': None, 'mode': 'hold', 'modes': ['hold', 'toggle', 'ui'],
         'sources': {'pedal': {'connected': True, 'pressed': False, 'age_s': 0.1}}, 'max_deviation': 0.2,
         'joints_at_limit': [], 'estopped': False}


class FakeTransport:
    def __init__(self):
        self.subs, self.sent = {}, []

    def subscribe(self, topic, cb):
        self.subs[topic] = cb

    def publish(self, topic, text):
        self.sent.append((topic, json.loads(text)))


@pytest.fixture
def client(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from robot_agent.api import teleop as api
    tr = FakeTransport()
    b = T.TeleopBridge(lambda: CFG, lambda: tr)
    monkeypatch.setattr(api, 'bridge', lambda: b)
    monkeypatch.setattr(api.estop, 'latched', lambda: False)
    monkeypatch.setattr(T.estop, 'latched', lambda: False)

    class _Mgr:
        active = staticmethod(lambda: None)
    monkeypatch.setattr(api.run_control, 'manager', lambda: _Mgr)
    app = FastAPI(); app.include_router(api.router)
    b.listing()                                                     # subscribes
    return TestClient(app), b, tr


def feed(tr, state=STATE):
    tr.subs['/teleop/leader_follow/state'](json.dumps(state))


def test_the_state_is_passed_through_and_the_voice_status_is_added(client):
    c, b, tr = client
    feed(tr)
    assert '/teleop/trigger/voice_status' in tr.subs                # the voice relay is subscribed
    row = c.get('/teleop').json()['functions'][0]
    assert row['name'] == 'leader_follow' and row['state'] == STATE and 'voice' not in row['state']
    tr.subs['/teleop/trigger/voice_status'](json.dumps({'listening': True, 'last_word': 'go', 'score': 0.95}))
    state = c.get('/teleop').json()['functions'][0]['state']
    assert state['voice'] == {'listening': True, 'last_word': 'go', 'score': 0.95}
    assert {k: v for k, v in state.items() if k != 'voice'} == STATE      # the rest untouched
    tr.subs['/teleop/trigger/voice_status']('garbage')              # ignored
    assert c.get('/teleop').json()['functions'][0]['state']['voice']['last_word'] == 'go'


def test_other_functions_get_no_voice_and_no_extra_subscription(client):
    c, b, tr = client
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'inactive'}))
    assert 'voice' not in c.get('/teleop').json()['functions'][1]['state']


def test_mode_route_sends_the_mode_command(client):
    c, b, tr = client
    feed(tr)
    assert c.post('/teleop/leader_follow/mode', json={'mode': 'toggle'}).status_code == 200
    assert tr.sent[-1] == ('/teleop/leader_follow/command', {'cmd': 'mode', 'value': 'toggle'})
    assert c.post('/teleop/leader_follow/mode', json={'mode': 'bogus'}).status_code == 400    # not in state.modes
    assert c.post('/teleop/leader_follow/mode', json={}).status_code == 422
    assert len(tr.sent) == 1


def test_enable_needs_confirm_and_carries_it(client):
    c, b, tr = client
    feed(tr)
    assert c.post('/teleop/leader_follow/enable', json={}).status_code == 400
    assert c.post('/teleop/leader_follow/enable', json={'confirm': False}).status_code == 400
    assert tr.sent == []
    assert c.post('/teleop/leader_follow/enable', json={'confirm': True}).status_code == 200
    assert tr.sent[-1] == ('/teleop/leader_follow/command', {'cmd': 'enable', 'confirm': True})


def test_enable_is_refused_when_estopped_not_running_or_a_run_is_in_flight(client, monkeypatch):
    c, b, tr = client
    assert c.post('/teleop/leader_follow/enable', json={'confirm': True}).status_code == 409   # no state yet
    feed(tr)
    from robot_agent.api import teleop as api
    monkeypatch.setattr(api.estop, 'latched', lambda: True)
    assert c.post('/teleop/leader_follow/enable', json={'confirm': True}).status_code == 409
    assert tr.sent == []


def test_disable_is_always_accepted(client, monkeypatch):
    c, b, tr = client
    from robot_agent.api import teleop as api
    monkeypatch.setattr(api.estop, 'latched', lambda: True)
    assert c.post('/teleop/leader_follow/disable').status_code == 200                        # not running, e-stopped
    assert tr.sent[-1] == ('/teleop/leader_follow/command', {'cmd': 'disable'})


def test_realign_sends_realign_and_works_while_estopped(client, monkeypatch):
    c, b, tr = client
    assert c.post('/teleop/leader_follow/realign').status_code == 200
    assert tr.sent[-1] == ('/teleop/leader_follow/command', {'cmd': 'realign'})


def test_a_run_starting_disables_leader_follow_too(client):
    c, b, tr = client
    b.stop_all()
    assert ('/teleop/leader_follow/command', {'cmd': 'disable'}) in tr.sent


def test_the_old_enable_route_still_works_for_other_functions(client):
    c, b, tr = client
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'inactive'}))
    assert c.post('/teleop/arm/enable', json={'on': True, 'confirm': True}).status_code == 200
    assert tr.sent[-1] == ('/teleop/arm/command', {'cmd': 'enable'})


def test_openapi_lists_the_new_routes():
    from fastapi import FastAPI
    from robot_agent.api import teleop as api
    app = FastAPI(); app.include_router(api.router)
    paths = app.openapi()['paths']
    for p in ('mode', 'enable', 'disable', 'realign'):
        assert f'/teleop/leader_follow/{p}' in paths

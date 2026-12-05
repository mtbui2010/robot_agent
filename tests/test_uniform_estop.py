"""The agent's emergency stop (docs/safety.md): ``POST /robot/estop`` latches, calls the robot pack's hook, cancels the run and
refuses every command until ``POST /robot/estop/clear``. A made-up robot; no ROS, no network."""

import threading
import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import estop as estop_api
from robot_agent.api import run_start, skills as skills_api
from robot_agent.core import estop, run_control
from robot_agent.core.planning import robot as robot_mod
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.interact.run_manager import reset_manager

CALLS: list = []


def drive(node=None, **kw):
    CALLS.append('drive')
    return {'isdone': True}


class Pack:
    """An adapter with both hooks; ``answers`` says what each returns (an exception is raised)."""

    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def _do(self, name):
        self.calls.append(name)
        out = self.answers.get(name)
        if callable(out):
            out = out()
        if isinstance(out, Exception):
            raise out
        return out

    def estop(self, node=None):
        return self._do('estop')

    def estop_clear(self, node=None):
        return self._do('estop_clear')


def use(monkeypatch, adapter):
    view = None if adapter is None else types.SimpleNamespace(adapter=adapter)
    monkeypatch.setattr(robot_mod, 'current_robot', lambda: view)
    return adapter


@pytest.fixture(autouse=True)
def clean_latch():
    def wipe():
        reset_manager()
        estop.reset()
        run_control._CANCEL.clear()
        CALLS.clear()
    wipe()
    yield
    wipe()


@pytest.fixture
def registry(tmp_path):
    made = SkillRegistry(tmp_path)
    made.register_internal('drive', __name__, 'drive')
    made._save()
    return made


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(estop_api.router)
    with TestClient(app) as c:
        yield c


def test_estop_calls_the_hook_latches_and_cancels_the_run(monkeypatch, client):
    pack = use(monkeypatch, Pack(estop=True))                # saying nothing would be "no confirmation"
    run = run_control.manager().start(goal='tidy up').run
    body = client.post('/robot/estop').json()
    assert body['ok'] and body['estopped'] and body['hook'] and body['code'] == '' and body['run_id'] == run.run_id
    assert pack.calls == ['estop'] and run.cancel_requested and run_control.cancel_requested()
    assert client.get('/robot/estop').json() == {'estopped': True, 'hook': True}


def test_while_latched_no_skill_runs_and_a_new_entry_does_not_clear_the_stop(monkeypatch, registry):
    use(monkeypatch, Pack())
    estop.press()
    run_control.begin_run()
    assert run_control.cancel_requested()
    out = registry.execute('drive', {})
    assert out['isdone'] is False and out['code'] == 'estop' and CALLS == []


def test_while_latched_the_node_keeps_its_cancel(monkeypatch):
    use(monkeypatch, Pack())
    cleared = []
    node = types.SimpleNamespace(cancel_all=lambda: {'cancelled': ['arm']}, clear_cancel=lambda: cleared.append(1))
    assert estop.press(node)['cancelled'] == ['arm']
    run_control.begin_run(node)
    assert cleared == []


def test_clear_calls_the_hook_and_commands_run_again(monkeypatch, client, registry):
    pack = use(monkeypatch, Pack())
    client.post('/robot/estop')
    body = client.post('/robot/estop/clear').json()
    assert body['ok'] and body['estopped'] is False and pack.calls == ['estop', 'estop_clear']
    run_control.begin_run()
    assert registry.execute('drive', {}) == {'isdone': True} and CALLS == ['drive']


@pytest.mark.parametrize('answer', [RuntimeError('no reply from the base'), {'ok': False, 'code': 'hw_fault', 'msg': 'no reply from the base'}])
def test_a_failing_stop_hook_is_reported_and_the_latch_still_holds(monkeypatch, answer):
    use(monkeypatch, Pack(estop=answer))
    body = estop.press()
    assert body['ok'] is False and body['estopped'] and body['code'] == 'hw_fault' and 'no reply' in body['msg']
    assert estop.latched()


def test_a_failing_clear_hook_keeps_the_latch(monkeypatch):
    use(monkeypatch, Pack(estop_clear=RuntimeError('the button is still in')))
    estop.press()
    body = estop.clear()
    assert body['ok'] is False and body['estopped'] and estop.latched() and 'button' in body['msg']


def test_a_hook_that_does_not_answer_is_a_timeout(monkeypatch):
    release = threading.Event()
    use(monkeypatch, Pack(estop=lambda: release.wait(5) and None))
    monkeypatch.setattr(estop, 'HOOK_TIMEOUT_S', 0.05)
    body = estop.press()
    release.set()
    assert body['ok'] is False and body['code'] == 'timeout' and body['estopped']


@pytest.mark.parametrize('adapter', [None, types.SimpleNamespace()])
def test_a_robot_with_no_hook_is_latched_but_never_reported_as_stopped(monkeypatch, adapter):
    use(monkeypatch, adapter)
    body = estop.press()
    assert body['ok'] is False and body['code'] == 'unsupported' and body['hook'] is False and estop.latched()
    cleared = estop.clear()
    assert cleared['ok'] and cleared['estopped'] is False and not estop.latched()


def test_clear_without_a_clear_hook_frees_the_agent_and_says_the_robot_is_not_cleared(monkeypatch):
    use(monkeypatch, types.SimpleNamespace(estop=lambda node=None: None))
    estop.press()
    body = estop.clear()
    assert body['ok'] is False and body['code'] == 'unsupported' and not estop.latched()


def test_clear_reaches_the_robot_even_when_the_agent_holds_no_latch(monkeypatch):
    pack = use(monkeypatch, Pack())                     # e.g. the agent restarted, the robot service is still latched
    assert estop.clear()['ok'] and pack.calls == ['estop_clear']


def test_a_press_during_a_clear_wins(monkeypatch):
    pressed = []

    def during_clear():
        if not pressed:
            pressed.append(1)
            estop.press()

    pack = use(monkeypatch, Pack(estop_clear=during_clear))
    estop.press()
    body = estop.clear()
    assert body['ok'] is False and body['code'] == 'estop' and estop.latched()
    assert pack.calls[-1] == 'estop'                    # the robot is stopped again after its clear


def test_a_direct_device_send_is_refused_while_latched(monkeypatch):
    use(monkeypatch, Pack())
    sent = []
    agent = types.SimpleNamespace(send=lambda p: sent.append(p) or {'isdone': True})
    node = types.SimpleNamespace(agents={'arm': agent}, clear_cancel=lambda: None, cancel_all=lambda: {})
    monkeypatch.setattr(skills_api, 'current', lambda: types.SimpleNamespace(dm=types.SimpleNamespace(_ros_node=node)))
    estop.press(node)
    assert skills_api.send_to_agent('arm', {})['code'] == 'estop' and sent == []


def test_teleop_cannot_be_switched_on_while_latched(monkeypatch):
    from fastapi import HTTPException
    from robot_agent.api import models, teleop
    use(monkeypatch, Pack())
    monkeypatch.setattr(teleop, '_function', lambda name: {'name': name, 'available': True})
    estop.press()
    with pytest.raises(HTTPException) as refused:
        teleop.enable('arm', models.TeleopEnableIn(on=True, confirm=True))
    assert refused.value.status_code == 409


@pytest.mark.parametrize('data, event', [({}, 'error'), ({'busy': 'refuse'}, 'refused')])
def test_no_new_run_starts_while_latched(monkeypatch, data, event):
    use(monkeypatch, Pack())
    estop.press()
    manager = run_control.manager()
    kind, message, start = run_start.decide(manager, data, 'tidy up', False, '', None)
    assert kind == 'answer' and start is None and message['event'] == event and manager.active() is None
    assert message.get('code') == 'estop' or message.get('reason') == 'estopped'


def test_the_app_serves_the_routes():
    from robot_agent.api import robot_info
    app = FastAPI()
    app.include_router(estop_api.router)
    paths = set(app.openapi()['paths'])
    assert {'/robot/estop', '/robot/estop/clear'} <= paths and robot_info.router is not None
    source = (__import__('pathlib').Path(estop_api.__file__).parent.parent / 'app_factory.py').read_text()
    assert 'estop.router' in source


@pytest.mark.parametrize('origin', ['http://evil.example', 'http://localhost.evil.example', 'null'])
def test_a_page_of_another_web_site_cannot_clear_the_stop(monkeypatch, client, origin):
    pack = use(monkeypatch, Pack())
    client.post('/robot/estop', headers={'Origin': origin})             # anybody may stop
    reply = client.post('/robot/estop/clear', headers={'Origin': origin})
    assert reply.status_code == 403 and estop.latched() and pack.calls == ['estop']


@pytest.mark.parametrize('origin, host', [('http://localhost:3007', None), ('http://127.0.0.1:3007', None),   # listed
                                          ('http://127.0.0.1:8001', '127.0.0.1:8001'),                       # same host
                                          ('https://[::1]:3000', '[::1]:8001')])
def test_a_page_of_this_machine_clears_the_stop(monkeypatch, client, origin, host):
    use(monkeypatch, Pack())
    estop.press()
    headers = {'Origin': origin, **({'Host': host} if host else {})}
    assert client.post('/robot/estop/clear', headers=headers).json()['ok'] and not estop.latched()

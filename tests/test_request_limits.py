"""What a request may not choose: a planner module to import, and (from another machine) where model calls and traces go
(docs/safety.md "What a request may choose")."""
import re
import sys
import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import agent as agent_api, planner as planner_api, request_limits
from robot_agent.core import run_control
from robot_agent.core.planning.loop_config import ASSIST_OPTIONS
from robot_agent.interact.run_manager import reset_manager

LAN, HERE = ('192.168.1.20', 5000), ('127.0.0.1', 5000)
EVIL = 'evil_planner_mod:Planner'
ELSEWHERE = ('understand_url', 'translate_url', 'dialog_url', 'repair_url', 'trace_dir', 'trace.dir')


class FakeUA:
    def __init__(self):
        self.calls = []

    async def run(self, prompt, **kw):
        self.calls.append(kw)
        yield {'event': 'done', 'success': True}


@pytest.fixture
def ua(monkeypatch):
    reset_manager()
    run_control._CANCEL.clear()
    for name in ('ROBOT_AGENT_PLANNER', 'ROBOT_AGENT_SAGE_GENERATOR'):
        monkeypatch.delenv(name, raising=False)
    fake = FakeUA()
    monkeypatch.setattr(agent_api, 'current', lambda: types.SimpleNamespace(ua=fake))
    yield fake
    reset_manager()


def ask(ua, client_address, **message):
    """The events of one /ws/agent request from ``client_address``."""
    app = FastAPI()
    app.include_router(agent_api.router)
    events = []
    with TestClient(app, client=client_address) as client:
        with client.websocket_connect('/ws/agent') as ws:
            ws.send_json({'prompt': 'bring the cup', **message})
            while not events or events[-1]['event'] not in ('done', 'error'):
                events.append(ws.receive_json())
    return events


@pytest.mark.parametrize('client_address', [LAN, HERE])
@pytest.mark.parametrize('message', [{'planner': EVIL}, {'planner': 'sage', 'generator': EVIL},
                                     {'planner': 'sage', 'options': {'generator': EVIL}}, {'planner': ' os:system '}])
def test_a_request_cannot_name_a_module_to_import(ua, client_address, message):
    last = ask(ua, client_address, **message)[-1]
    assert last['event'] == 'error' and 'module:Class' in last['msg']
    assert ua.calls == []


@pytest.mark.parametrize('message', [{}, {'planner': 'sage'}, {'planner': 'sage_plain'}, {'planner': 'direct'},
                                     {'planner': 'grace'}, {'planner': 'my_entry_point'},
                                     {'planner': 'sage', 'generator': 'llm_direct'}])
def test_names_that_choose_no_module_still_run(ua, message):
    assert ask(ua, LAN, **message)[-1]['event'] == 'done' and len(ua.calls) == 1


@pytest.mark.parametrize('variable', ['ROBOT_AGENT_PLANNER', 'ROBOT_AGENT_SAGE_GENERATOR'])
def test_a_module_the_environment_declares_may_be_named(ua, monkeypatch, variable):
    monkeypatch.setenv(variable, 'my_pkg.mod:Planner')
    assert ask(ua, LAN, planner='my_pkg.mod:Planner')[-1]['event'] == 'done'


@pytest.mark.parametrize('key', ELSEWHERE)
def test_another_machine_cannot_send_calls_or_files_elsewhere(ua, key):
    last = ask(ua, LAN, planner='sage', options={key: 'http://evil.example/x'})[-1]
    assert last['event'] == 'error' and key in last['msg']
    assert ua.calls == []


@pytest.mark.parametrize('key', ELSEWHERE)
def test_the_robot_computer_may_still_set_them(ua, key):
    assert ask(ua, HERE, planner='sage', options={key: '/tmp/x'})[-1]['event'] == 'done'
    assert ua.calls[0]['options'] == {key: '/tmp/x'}


def test_a_refused_request_leaves_no_run_active(ua):
    ask(ua, LAN, planner=EVIL)
    assert ask(ua, LAN, planner='sage')[-1]['event'] == 'done'


def test_every_option_that_names_a_place_is_listed():
    """A new option whose name says url / dir / path / file / host must be added to the list."""
    named = {key for key in ASSIST_OPTIONS if re.search(r'(^|[._])(url|dir|path|file|host)($|[._])', key)}
    assert named == request_limits.ELSEWHERE_OPTIONS == set(ELSEWHERE)


@pytest.mark.parametrize('planner', [EVIL, 'evil_planner_mod:x'])
def test_the_prompt_view_imports_nothing(ua, tmp_path, monkeypatch, planner):
    (tmp_path / 'evil_planner_mod.py').write_text('raise SystemExit("imported")\n')
    monkeypatch.syspath_prepend(str(tmp_path))
    app = FastAPI()
    app.include_router(planner_api.router)
    with TestClient(app, client=LAN) as client:
        reply = client.get('/planner/prompt', params={'command': 'x', 'planner': planner})
    assert reply.status_code == 400 and 'module:Class' in reply.json()['detail']
    assert 'evil_planner_mod' not in sys.modules

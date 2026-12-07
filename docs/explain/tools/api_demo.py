"""Real run for docs/explain/14_api_and_dashboard.md: call the API routes with a test client.

No ROS, no server process, no network, no robot: FastAPI's TestClient talks to the app in memory, and the robot parts
(estop hook, config manager, camera table) are tiny fakes made here.

Run:  PYTHONPATH=<worktree> python docs/explain/tools/api_demo.py
"""
import json
import os
import sys
import tempfile
import types

from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import agent as agent_api, camera as camera_api, configs as configs_api
from robot_agent.api import dashboards, estop as estop_api, event_stream
from robot_agent.api import trusted_dashboards
from robot_agent.core import estop, run_control
from robot_agent.interact.run_manager import reset_manager

# The tests treat the name "testclient" as an address on this machine (tests/conftest.py); do the same here.
_is_local = trusted_dashboards.is_local_address
trusted_dashboards.is_local_address = lambda host: host == 'testclient' or _is_local(host)
_is_loopback = trusted_dashboards.is_loopback_address           # code / keys / settings routes ask for loopback
trusted_dashboards.is_loopback_address = lambda host: host == 'testclient' or _is_loopback(host)
# The list of trusted dashboards: an empty private file, never this machine's file.
os.environ['ROBOT_API_FILE'] = os.path.join(tempfile.mkdtemp(), 'api.local')

LAN = {'Host': '192.168.1.5:8001'}                       # the robot computer's own address: a program, no Origin
EVIL = {'Origin': 'http://evil.example', 'Host': '192.168.1.5:8001'}   # some other web page in a browser
TOKEN = 'tok-made-up-0123456789'


def show(title: str, reply) -> None:
    """One line per call: what was asked, the status, the start of the answer."""
    body = reply.text if len(reply.text) < 150 else reply.text[:147] + '...'
    print(f'{title:<46} -> {reply.status_code} {body}')


def app_of(*routers, guard: bool = True) -> FastAPI:
    """An app with only the given routers, and the origin guard in front when asked (as create_app does)."""
    app = FastAPI()
    if guard:
        dashboards.install(app)
    for router in routers:
        app.include_router(router)
    return app


def part_estop() -> None:
    print('--- 1. estop routes, with the guard in front')
    estop.reset()
    estop.hook = lambda name: None                       # no robot pack: the latch alone
    with TestClient(app_of(estop_api.router, dashboards.router)) as c:
        show('GET  /robot/estop', c.get('/robot/estop'))
        show('POST /robot/estop (evil page)', c.post('/robot/estop', headers=EVIL))
        show('GET  /robot/estop', c.get('/robot/estop'))
        show('POST /robot/estop/clear (evil page)', c.post('/robot/estop/clear', headers=EVIL))
        show('GET  /robot/dashboards (evil page)', c.get('/robot/dashboards', headers=EVIL))
        show('POST /robot/estop/clear (program on LAN)', c.post('/robot/estop/clear', headers=LAN))
        show('GET  /robot/estop', c.get('/robot/estop'))
    estop.reset()


class FakeConfigManager:
    """What configs.py asks of ConfigManager, with one group that holds a secret."""

    def __init__(self):
        self.groups = {'HRI_CONFIGS': {'speed': 1, 'server': {'url': 'http://box.lan', 'token': TOKEN}}}

    def get_all(self):
        return json.loads(json.dumps(self.groups))       # a copy, as the real one gives

    def get(self, name):
        return self.groups.get(name)

    def layers(self):
        return None

    def site_value(self, name):
        return self.groups.get(name)

    def update(self, name, body):
        self.groups[name] = body                         # '' means: no error
        return ''


def part_configs() -> None:
    print('--- 2. config routes: secrets never leave, a save keeps them')
    cm = FakeConfigManager()
    configs_api.current = lambda: types.SimpleNamespace(cm=cm)          # the route reads current().cm
    with TestClient(app_of(configs_api.router)) as c:
        shown = c.get('/skill-configs/HRI_CONFIGS')
        show('GET  /skill-configs/HRI_CONFIGS', shown)
        print('   token in the answer?', TOKEN in shown.text)
        saved = c.put('/skill-configs/HRI_CONFIGS', json={**shown.json(), 'speed': 3}, headers=LAN)
        show('PUT  same group, speed=3 (program on LAN)', saved)
        print('   stored speed, token:', cm.groups['HRI_CONFIGS']['speed'], cm.groups['HRI_CONFIGS']['server']['token'])
        show('PUT  from an evil page', c.put('/skill-configs/HRI_CONFIGS', json={'speed': 9}, headers=EVIL))
        show('GET  /skill-configs/NOPE', c.get('/skill-configs/NOPE'))


def part_runs() -> None:
    print('--- 3. runs: list, pause, cancel; the answers when it is wrong')
    reset_manager()
    run_control._CANCEL.clear()
    with TestClient(app_of(agent_api.router)) as c:
        show('GET  /runs (nothing started)', c.get('/runs'))
        run = run_control.manager().start(goal='tidy up').run          # what /ws/agent does when a client connects
        show('GET  /runs', c.get('/runs'))
        show('POST /runs/<id>/pause', c.post(f'/runs/{run.run_id}/pause', headers=LAN))
        show('POST /runs/<id>/cancel as guest', c.post(f'/runs/{run.run_id}/cancel', json={'role': 'guest'}, headers=LAN))
        show('POST /runs/<id>/cancel as owner', c.post(f'/runs/{run.run_id}/cancel', json={'role': 'owner'}, headers=LAN))
        run_control.manager().finish(run.run_id)
        show('POST /runs/<id>/cancel again', c.post(f'/runs/{run.run_id}/cancel', headers=LAN))
        show('GET  /runs/nope', c.get('/runs/nope'))
    reset_manager()


def part_events() -> None:
    print('--- 4. WS /ws/events is read only')
    reset_manager()
    with TestClient(app_of(event_stream.router)) as c:
        run = run_control.manager().start(goal='tidy up').run
        with c.websocket_connect('/ws/events', headers=LAN) as ws:
            print('first message  ', ws.receive_json())
            run.publish({'event': 'step_start', 'step': 1})
            print('after publish  ', ws.receive_json())
            ws.send_json({'prompt': 'go to the kitchen'})                   # a client tries to start something
            print('client talks   ', ws.receive_json())
        print('active run after the socket closed:', run_control.manager().active().run_id == run.run_id)
        try:
            with c.websocket_connect('/ws/events', headers=EVIL):
                print('evil page      : stream is open (events are open to every page)')
        except Exception as e:                                               # noqa: BLE001
            print('evil page      :', type(e).__name__)
    reset_manager()


def part_camera() -> None:
    print('--- 5. WS /ws/camera/<id>: only a camera connection is served')
    dm = types.SimpleNamespace(get_connect=lambda cid: types.SimpleNamespace(is_camera=False) if cid == 'arm' else None)
    camera_api.current = lambda: types.SimpleNamespace(dm=dm)
    with TestClient(app_of(camera_api.router)) as c:
        for cid in ('nope', 'arm'):
            with c.websocket_connect(f'/ws/camera/{cid}', headers=LAN) as ws:
                print(f'/ws/camera/{cid:<5}', ws.receive_json())


def part_schema() -> None:
    print('--- 6. GET /schema/events: the dashboard reads the event names')
    from robot_agent.api import events as events_api
    with TestClient(app_of(events_api.router)) as c:
        schema = c.get('/schema/events').json()
        print('version', schema['version'], '| events', len(schema['events']), '|', ', '.join(schema['events'][:6]), '...')


if __name__ == '__main__':
    for part in (part_estop, part_configs, part_runs, part_events, part_camera, part_schema):
        part()
    sys.stdout.flush()

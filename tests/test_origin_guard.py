"""The guard on the real app (``create_app``'s routers): every state-changing route and command websocket is guarded unless
it is named as open; a route added later is guarded without further code. docs/safety.md "Who may command"."""
import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI, WebSocket
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.routing import WebSocketRoute
from starlette.websockets import WebSocketDisconnect

from robot_agent.api import dashboards
from robot_agent.api.origin_guard import SAFE_METHODS, WEBSOCKET, OriginGuard

LAN = ('192.168.1.20', 5000)
FOREIGN = {'Origin': 'http://evil.example'}
TRUSTED = {'Origin': 'http://localhost:3007'}

# the whole set of what a page of another web site (and a public address) may do besides reading
OPEN = {('POST', '/robot/estop'), ('POST', '/agent/cancel'), ('POST', '/runs/{run_id}/cancel'), ('POST', '/runs/{run_id}/pause'),
        (WEBSOCKET, '/ws/events'), (WEBSOCKET, '/ws/camera/{connect_id:path}')}


def agent_routes():
    """Every router ``create_app`` includes, read from its source so that a new one cannot be forgotten."""
    import importlib
    import inspect
    import re
    from robot_agent import app_factory
    source = inspect.getsource(app_factory.create_app)
    modules = {m for m, _ in re.findall(r'from \.api\.(\w+) import router as (\w+)', source)}
    modules |= {m.strip() for group in re.findall(r'from \.api import ([\w, ]+)', source) for m in group.split(',')}
    found = []
    for name in sorted(modules):
        router = getattr(importlib.import_module(f'robot_agent.api.{name}'), 'router', None)
        for route in (router.routes if router else ()):
            if isinstance(route, APIRoute):
                found += [(method, route.path) for method in route.methods]
            else:
                found.append((WEBSOCKET, route.path))
    return found


def example(path):
    import re
    return re.sub(r'\{[^}]+\}', 'x', path)


def guarded_app():
    app = FastAPI()

    @app.post('/new/route')
    @app.put('/new/route')
    @app.delete('/new/route')
    @app.patch('/new/route')
    def new_route():
        return {'ran': True}

    @app.get('/new/route')
    def read_route():
        return {'read': True}

    @app.websocket('/ws/new')
    async def new_socket(ws: WebSocket):
        await ws.accept()
        await ws.send_text('open')
        await ws.close()

    dashboards.install(app)
    return app


def test_exactly_the_stop_routes_and_the_read_only_sockets_are_open():
    routes = agent_routes()
    assert len(routes) > 80
    guard = OriginGuard(None, lambda: (), dashboards.OPEN_ROUTES)
    open_now = {(m, p) for m, p in routes if m not in SAFE_METHODS and guard.is_open(m, example(p))}
    assert open_now == OPEN


def test_every_other_route_of_the_agent_is_refused_to_a_foreign_page_before_it_runs():
    ran = []

    async def reached(scope, receive, send):
        ran.append(scope['path'])

    app = FastAPI()
    app.mount('/', reached)
    dashboards.install(app)
    with TestClient(app, client=LAN) as client:
        for method, path in agent_routes():
            if method in SAFE_METHODS or (method, path) in OPEN:
                continue
            if method == WEBSOCKET:
                with pytest.raises(WebSocketDisconnect) as refused:
                    with client.websocket_connect(example(path), headers=FOREIGN):
                        pass
                assert refused.value.code == 1008, path
            else:
                reply = client.request(method, example(path), headers=FOREIGN)
                assert reply.status_code == 403, (method, path)
    assert ran == []


@pytest.mark.parametrize('method', ['POST', 'PUT', 'DELETE', 'PATCH'])
def test_a_new_route_is_guarded_by_default(method):
    with TestClient(guarded_app(), client=LAN) as client:
        assert client.request(method, '/new/route', headers=TRUSTED).json() == {'ran': True}
        assert client.request(method, '/new/route').json() == {'ran': True}          # a program
        refused = client.request(method, '/new/route', headers=FOREIGN)
        assert refused.status_code == 403
        assert refused.headers['access-control-allow-origin'] == 'http://evil.example'
        assert refused.json()['command'] == 'make api-add URL=http://evil.example'
        assert refused.json()['command'] in refused.json()['detail']
        assert client.get('/new/route', headers=FOREIGN).json() == {'read': True}    # reading is unchanged


def test_a_new_websocket_is_guarded_by_default():
    with TestClient(guarded_app(), client=LAN) as client:
        for headers in (TRUSTED, {}):
            with client.websocket_connect('/ws/new', headers=headers) as ws:
                assert ws.receive_text() == 'open'
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws/new', headers=FOREIGN):
                pass


@pytest.mark.parametrize('headers', [{}, TRUSTED, {**TRUSTED, 'X-Forwarded-For': '192.168.1.2'},
                                     {'X-Forwarded-For': '127.0.0.1', 'X-Real-IP': '10.0.0.1'}])
def test_a_public_address_is_refused_whatever_it_says(headers):
    with TestClient(guarded_app(), client=('8.8.8.8', 5000)) as client:
        reply = client.post('/new/route', headers=headers)
        assert reply.status_code == 403 and 'local network' in reply.json()['detail']
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws/new', headers=headers):
                pass
        assert client.get('/new/route').status_code == 200


def test_the_list_takes_effect_without_a_restart(dashboard_file):
    with TestClient(guarded_app(), client=LAN) as client:
        page = {'Origin': 'http://desk:3007'}
        assert client.post('/new/route', headers=page).status_code == 403
        dashboard_file.write_text('http://desk:3007\n')
        assert client.post('/new/route', headers=page).status_code == 200
        assert client.post('/new/route', headers=TRUSTED).status_code == 403          # the file replaces the default
        dashboard_file.write_text('nonsense\n')
        assert client.post('/new/route', headers=TRUSTED).status_code == 200          # broken: the default again
        assert client.post('/new/route', headers=page).status_code == 403


def test_a_page_learns_whether_it_is_allowed_and_the_command():
    app = guarded_app()
    app.include_router(dashboards.router)
    with TestClient(app, client=LAN) as client:
        mine = client.get('/robot/dashboards', headers=TRUSTED).json()
        assert mine['allowed'] and mine['command'] == '' and 'http://localhost:3007' in mine['dashboards']
        other = client.get('/robot/dashboards', headers=FOREIGN)
        assert other.headers['access-control-allow-origin']
        assert other.json() == {'allowed': False, 'command': 'make api-add URL=http://evil.example',
                                'reason': other.json()['reason'], 'dashboards': []}
        assert client.post('/robot/dashboards', headers=TRUSTED).status_code == 405    # not writable over HTTP


def test_create_app_installs_the_guard(tmp_path, monkeypatch):
    """The app a robot package builds: refused at the door, and the preflight still passes so the page can read why."""
    import types
    from robot_agent import app_factory, runtime
    monkeypatch.setattr(runtime, 'bootstrap', lambda **_: types.SimpleNamespace(boot_errors=[], presence=None))
    app = app_factory.create_app('fakebot', config_dir=tmp_path)
    client = TestClient(app, client=LAN)              # no `with`: no start-up, only the door
    assert client.post('/agent/qa/end', headers=FOREIGN).status_code == 403
    preflight = client.options('/skills', headers={**FOREIGN, 'Access-Control-Request-Method': 'POST'})
    assert preflight.status_code == 200 and preflight.headers['access-control-allow-origin']

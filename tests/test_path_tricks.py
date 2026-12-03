"""No spelling of a path gets past the guard (docs/safety.md "Who may command"): every guarded route of the agent, with
control characters, trailing slashes and encoded variants, from another machine, on an app that routes like the real one."""
import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI, Request, WebSocket
from fastapi.testclient import TestClient

from robot_agent.api import dashboards
from robot_agent.api.origin_guard import SAFE_METHODS, WEBSOCKET
from test_local_only import LOCAL_ONLY
from test_origin_guard import FOREIGN, LAN, OPEN, TRUSTED, agent_routes, example

CONTROLS = ('%0A', '%0D', '%00', '%0a', '%09', '%7F', '%C2%85', '%0D%0A', '%0A%0A')
HARMLESS = ('', '/', '//', '%2F', '%20', '%250A', '?x=%0A', ';x', '.', '%2E')


def spellings(path, suffixes):
    """``path`` with each suffix at its end, at the end of its first segment, and in front of it."""
    head, _, tail = path[1:].partition('/')
    for suffix in suffixes:
        yield path + suffix
        if suffix and tail and '?' not in suffix:
            yield f'/{head}{suffix}/{tail}'
            yield f'/{suffix}{path[1:]}'


def routed_app(ran, **options):
    """The agent's route table with handlers that only note that they ran, behind the real guard."""
    app = FastAPI(**options)
    for method, path in agent_routes():
        template = path

        if method == WEBSOCKET:
            async def socket(ws: WebSocket, template=template):
                ran.append((WEBSOCKET, template))
                await ws.accept()
                await ws.close()

            app.add_api_websocket_route(path, socket)
        else:
            async def handler(request: Request, method=method, template=template):
                ran.append((method, template))
                return {}

            app.add_api_route(path, handler, methods=[method])
    dashboards.install(app)
    return app


GUARDED = sorted((m, p) for m, p in agent_routes() if m not in SAFE_METHODS and m != WEBSOCKET)


@pytest.mark.parametrize('headers', [{}, TRUSTED, FOREIGN])
def test_a_control_character_in_the_path_runs_nothing(headers):
    ran = []
    with TestClient(routed_app(ran), client=LAN) as client:
        for method, path in GUARDED:
            for spelled in spellings(example(path), CONTROLS):
                reply = client.request(method, spelled, headers=headers, json={}, follow_redirects=True)
                assert reply.status_code == 403, (method, spelled, reply.status_code)
                assert ran == [], (method, spelled)


def test_no_spelling_reaches_a_local_only_route_from_the_network():
    ran = []
    with TestClient(routed_app(ran), client=LAN) as client:
        for method, path in sorted(LOCAL_ONLY):
            for spelled in spellings(example(path), CONTROLS + HARMLESS):
                client.request(method, spelled, headers=TRUSTED, json={}, follow_redirects=True)
                reached = [hit for hit in ran if hit in LOCAL_ONLY]
                assert reached == [], (method, spelled, reached)
                ran.clear()


def test_no_spelling_lets_a_foreign_page_run_anything_but_a_stop():
    ran = []
    with TestClient(routed_app(ran), client=LAN) as client:
        for method, path in GUARDED:
            for spelled in spellings(example(path), CONTROLS + HARMLESS):
                client.request(method, spelled, headers=FOREIGN, json={}, follow_redirects=True)
                assert set(ran) <= OPEN, (method, spelled, ran)
                ran.clear()


@pytest.mark.parametrize('suffix', CONTROLS)
def test_a_websocket_with_a_control_character_is_closed(suffix):
    ran = []
    with TestClient(routed_app(ran), client=LAN) as client:
        for method, path in agent_routes():
            if method != WEBSOCKET:
                continue
            with pytest.raises(Exception):
                with client.websocket_connect(example(path) + suffix, headers=TRUSTED) as ws:
                    ws.receive_text()
    assert ran == []


def test_a_server_behind_a_path_prefix_keeps_the_rules():
    """The router matches the path without ``root_path`` (uvicorn --root-path), so the guard must too."""
    ran = []
    with TestClient(routed_app(ran), client=LAN, root_path='/proxy') as client:
        for method, path in sorted(LOCAL_ONLY):
            reply = client.request(method, '/proxy' + example(path), headers=TRUSTED, json={})
            assert reply.status_code == 403, (method, path)
    assert ran == []

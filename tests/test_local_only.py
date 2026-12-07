"""Routes that define code, keys or settings answer only the robot computer itself (docs/safety.md "Who may command");
stopping can never be blocked (preflight, teleop off, an odd or slow list file)."""
import asyncio
import os
import threading
import time

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import dashboards, trusted_dashboards as T
from robot_agent.api.origin_guard import SAFE_METHODS, WEBSOCKET, OriginGuard
from test_origin_guard import FOREIGN, LAN, TRUSTED, agent_routes, example

HERE = ('127.0.0.1', 5000)
# the whole set of routes that only the robot computer may use
LOCAL_ONLY = {
    ('POST', '/connects'), ('PUT', '/connects/{cid:path}'), ('DELETE', '/connects/{cid:path}'),
    ('POST', '/connects/{cid:path}/set_active'),
    ('POST', '/skills'), ('PUT', '/skills/{name}'), ('DELETE', '/skills/{name}'), ('POST', '/skills/reload'),
    ('PUT', '/skill-configs/{name}'), ('PATCH', '/skill-configs/{name}'),
    ('PUT', '/skill-configs/common/{name}'), ('DELETE', '/skill-configs/site/{name}'),
    ('POST', '/skill-configs/common/{name}/rename'), ('DELETE', '/skill-configs/common/{name}'),
    ('POST', '/config/locations'), ('PUT', '/config/locations/{name}'), ('DELETE', '/config/locations/{name}'),
    ('POST', '/config/locations/{name}/activate'),
    ('PUT', '/ai/cards/{name}'), ('DELETE', '/ai/cards/{name}'), ('POST', '/ai/cards/{name}/restore'),
    ('POST', '/agent/api-key'), ('POST', '/agent/llm-config'), ('PUT', '/robot/languages'), ('POST', '/map/snapshot'),
}


def guard():
    return OriginGuard(None, lambda: (), local_only=dashboards.LOCAL_ONLY)


def door():
    """The guard alone in front of an app that notes what got through."""
    ran = []

    async def reached(scope, receive, send):
        body = b''
        while True:
            message = await receive()
            body += message.get('body', b'')
            if not message.get('more_body'):
                break
        ran.append((scope['method'], scope['path'], body))
        await send({'type': 'http.response.start', 'status': 200, 'headers': []})
        await send({'type': 'http.response.body', 'body': b'ran'})

    app = FastAPI()
    app.mount('/', reached)
    dashboards.install(app)
    return app, ran


def test_exactly_these_routes_are_for_the_robot_computer_only():
    found = {(m, p) for m, p in agent_routes()
             if m not in SAFE_METHODS and m != WEBSOCKET and guard().is_local_only(m, example(p))}
    assert found == LOCAL_ONLY


@pytest.mark.parametrize('headers', [{}, TRUSTED, {**TRUSTED, 'X-Forwarded-For': '127.0.0.1'}])
def test_another_machine_is_refused_even_when_trusted(headers):
    app, ran = door()
    with TestClient(app, client=LAN) as client:
        for method, path in sorted(LOCAL_ONLY):
            reply = client.request(method, example(path), headers=headers)
            assert reply.status_code == 403 and reply.json()['local_only'], (method, path)
            assert 'only on the robot computer itself' in reply.json()['detail'] and reply.json()['command'] == ''
    assert ran == []


def test_the_robot_computer_is_let_through_but_a_foreign_page_on_it_is_not():
    app, ran = door()
    for client_address in (HERE, ('::1', 1), ('::ffff:127.0.0.1', 1)):
        with TestClient(app, client=client_address) as client:
            assert client.post('/skills', headers=TRUSTED).status_code == 200
            assert client.post('/skills').status_code == 200
            assert client.post('/skills', headers=FOREIGN).status_code == 403
    assert len(ran) == 6


@pytest.mark.parametrize('path', ['/skills/a%0Ab', '/connects/a%0Ab/c', '/config/locations/a%0Ab'])
def test_a_line_break_in_the_path_does_not_slip_past(path):
    app, ran = door()
    with TestClient(app, client=LAN) as client:
        assert client.put(path, headers=TRUSTED).status_code == 403
    assert ran == []


def test_operating_the_robot_stays_open_to_a_trusted_dashboard_on_another_machine():
    app, ran = door()
    with TestClient(app, client=LAN) as client:
        for path in ('/skill/Move', '/poses/p/run', '/teleop/t/enable', '/runs/r/resume', '/robot/estop/clear',
                     '/agent/arm/send', '/buttons'):
            assert client.post(path, headers=TRUSTED, json={'on': True}).status_code == 200, path
        assert client.post('/map/snapshot', headers=TRUSTED, json={'preview': True, 'connection': 'm'}).status_code == 200
        assert client.post('/map/snapshot', headers=TRUSTED, json={'preview': 'true'}).status_code == 403
        assert client.post('/map/snapshot', headers=TRUSTED, content=b'{bad').status_code == 403
    assert ran[-1][2] and b'"preview"' in ran[-1][2]                      # the body still reaches the route


# ----- stopping is never blocked --------------------------------------------------------------------------

def test_teleop_off_is_open_to_every_page_and_address_teleop_on_is_not():
    app, ran = door()
    with TestClient(app, client=('8.8.8.8', 1)) as client:
        reply = client.post('/teleop/t/enable', headers=FOREIGN, json={'on': False})
        assert reply.status_code == 200 and reply.headers['access-control-allow-origin']
        for body in ({'on': True}, {'on': 'false'}, {'on': 0}, {}, {'on': False, 'x': 'y' * 100000}):
            assert client.post('/teleop/t/enable', headers=FOREIGN, json=body).status_code == 403, str(body)[:40]
        assert client.post('/teleop/t/speed', headers=FOREIGN, json={'on': False}).status_code == 403
    assert [(m, p) for m, p, _ in ran] == [('POST', '/teleop/t/enable')] and ran[0][2] == b'{"on":false}'


@pytest.mark.parametrize('path', ['/robot/estop', '/agent/cancel', '/runs/r1/cancel', '/runs/r1/pause',
                                  '/teleop/t/enable'])
@pytest.mark.parametrize('answer_preflight', [False, True])
def test_the_preflight_of_a_stop_passes_for_every_page(path, answer_preflight):
    async def refusing_cors(scope, receive, send):                         # an inner CORS that knows no page
        await send({'type': 'http.response.start', 'status': 400, 'headers': []})
        await send({'type': 'http.response.body', 'body': b''})

    app = OriginGuard(refusing_cors, lambda: (), dashboards.OPEN_ROUTES, open_when=dashboards.OPEN_WHEN,
                      answer_preflight=answer_preflight)
    asked = {**FOREIGN, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type'}
    client = TestClient(app, client=('8.8.8.8', 1))                       # no start-up: the inner app has none
    if client:
        reply = client.options(path, headers=asked)
        assert reply.status_code == 200 and reply.headers['access-control-allow-origin'] == FOREIGN['Origin']
        assert reply.headers['access-control-allow-headers'] == 'content-type'
        assert client.options('/skills', headers=asked).status_code in (200, 400)


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='needs a named pipe')
def test_a_list_file_that_is_not_a_plain_file_is_ignored_and_never_waited_for(tmp_path):
    pipe = tmp_path / 'api.local'
    os.mkfifo(pipe)
    got = []
    reader = threading.Thread(target=lambda: got.append(T.read_config(pipe)), daemon=True)
    reader.start()
    reader.join(2)
    assert got and got[0][:2] == ('127.0.0.1', T.DEFAULT_ENTRIES) and 'not a plain file' in got[0][2][0]
    with pytest.raises((OSError, ValueError)):
        T.add_entry(pipe, 'http://a')
    big = tmp_path / 'big'
    big.write_text('# x\n' * 100000)
    assert T.read_config(big)[2]


def test_a_slow_list_file_delays_neither_the_stop_nor_the_other_requests():
    def slow_entries():
        time.sleep(1.0)
        return T.DEFAULT_ENTRIES

    app = FastAPI()

    @app.post('/robot/estop')
    async def stop():
        return {'stopped': True}

    @app.post('/command')
    async def command():
        return {'ran': True}

    app.add_middleware(OriginGuard, entries=slow_entries, open_routes=dashboards.OPEN_ROUTES)

    async def both():
        transport = httpx.ASGITransport(app=app, client=LAN)
        async with httpx.AsyncClient(transport=transport, base_url='http://robot') as client:
            began = time.monotonic()                      # a blocked loop would also delay the sleep
            slow = asyncio.ensure_future(client.post('/command', headers=TRUSTED))
            await asyncio.sleep(0.1)
            stopped = await client.post('/robot/estop', headers=TRUSTED)
            waited = time.monotonic() - began
            return waited, stopped.status_code, (await slow).status_code

    waited, stopped, slow = asyncio.run(both())
    assert (stopped, slow) == (200, 200) and waited < 0.5


# ----- keys -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize('key', ['a\nOPENAI_API_KEY=b', 'a\r', 'a b', 'a\x00b', 'a\x0bb'])
def test_a_key_with_a_line_break_is_refused(key, tmp_path, monkeypatch):
    from robot_agent.api import agent
    monkeypatch.setattr(agent, '_env_file', lambda: tmp_path / '.env')
    provider, variable = next(iter(agent._PROVIDER_KEY_MAP.items()))
    monkeypatch.delenv(variable, raising=False)
    answer = agent.set_api_key(agent.ApiKeyWithValueReq(provider=provider, key=key))
    assert answer['ok'] is False and 'one line' in answer['error']
    assert not (tmp_path / '.env').exists() and variable not in os.environ

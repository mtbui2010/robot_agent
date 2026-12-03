"""Releasing the emergency stop asks the same question as every command, also when the e-stop router is mounted alone.
The tables of who is allowed are in test_trusted_dashboards.py (docs/safety.md "Who may command")."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import estop as estop_api
from robot_agent.core import estop


@pytest.fixture(autouse=True)
def unlatched():
    estop.reset()
    yield
    estop.reset()


def post(path, headers, client=('192.168.1.20', 5000)):
    app = FastAPI()
    app.include_router(estop_api.router)
    with TestClient(app, client=client) as test_client:
        return test_client.post(path, headers=headers)


@pytest.mark.parametrize('origin, host', [(None, '192.168.1.5:8001'), ('http://localhost:3007', '192.168.1.5:8001'),
                                          ('http://192.168.1.5:3007', '192.168.1.5:8001'),
                                          ('http://[fd00::5]:3007', '[fd00::5]:8001')])
def test_the_route_clears_for_a_program_a_listed_page_and_the_address_of_this_server(origin, host):
    estop.press()
    reply = post('/robot/estop/clear', {'Host': host, **({'Origin': origin} if origin else {})})
    assert reply.status_code == 200 and not estop.latched()


@pytest.mark.parametrize('headers', [
    {'Origin': 'http://evil.example', 'Host': 'evil.example'},
    {'Origin': 'null', 'Host': '192.168.1.5:8001'},
    {'Origin': 'http://[', 'Host': '['},
    {'Origin': 'http://localhost:3000', 'Host': '192.168.1.5:8001'},       # loopback alone is no longer enough
    # forwarded headers are anybody's words: they are not read
    {'Origin': 'http://192.168.1.5', 'Host': 'evil.example', 'X-Forwarded-Host': '192.168.1.5',
     'Forwarded': 'host=192.168.1.5'},
])
def test_the_route_refuses_and_keeps_the_latch_but_the_stop_still_works(headers):
    assert post('/robot/estop', headers).status_code == 200
    assert post('/robot/estop/clear', headers).status_code == 403
    assert estop.latched()


def test_the_refusal_names_the_make_line_for_that_page():
    estop.press()
    reply = post('/robot/estop/clear', {'Origin': 'http://desk:3007', 'Host': '192.168.1.5:8001'})
    assert 'make dashboard-add URL=http://desk:3007' in reply.json()['detail']


def test_a_public_address_may_stop_but_not_clear():
    assert post('/robot/estop', {}, client=('8.8.8.8', 1)).status_code == 200
    assert post('/robot/estop/clear', {}, client=('8.8.8.8', 1)).status_code == 403
    assert estop.latched()

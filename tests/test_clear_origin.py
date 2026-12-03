"""Which browser page may release the emergency stop (docs/safety.md): no ``Origin``, a loopback one, or the same address as
the request's ``Host`` when that address cannot be re-pointed by an outside DNS. robot_fleet runs the same table."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import clear_origin, estop as estop_api
from robot_agent.core import estop

OWN = 'Robot-PC'

ALLOWED = [
    (None, '192.168.1.5:8001'), (None, None),
    ('http://localhost:3007', '192.168.1.5:8001'), ('http://127.0.0.1:3007', 'evil.example'),
    ('https://[::1]:3000', None), ('http://LocalHost:3007', 'localhost:8001'),
    ('http://192.168.1.5:3007', '192.168.1.5:8001'), ('http://192.168.1.5', '192.168.1.5:8001'),
    ('HTTP://192.168.1.5:3007', '192.168.1.5'),
    ('https://[fd00::5]:3000', '[FD00::5]:8001'), ('http://[fd00:0:0:0:0:0:0:5]', '[fd00::5]'),
    ('http://robot-pc:3007', 'ROBOT-PC:8001'), ('http://Robot-PC.local:3007', 'robot-pc.local:8001'),
]
REFUSED = [
    # another address than the one asked
    ('http://192.168.1.6:3007', '192.168.1.5:8001'), ('http://[fd00::6]', '[fd00::5]:8001'),
    ('http://robot-pc:3007', '192.168.1.5:8001'), ('http://robot-pc:3007', 'robot-pc.local:8001'),
    # a name an outside DNS can point here (rebinding), also when Origin and Host agree
    ('http://evil.example:3007', 'evil.example:8001'), ('http://localhost.evil.example', 'localhost.evil.example'),
    ('http://robot-pc.evil.example', 'robot-pc.evil.example'), ('http://other-pc.local', 'other-pc.local'),
    ('http://192.168.1.5.nip.io', '192.168.1.5.nip.io'),
    # malformed Origin
    ('null', '192.168.1.5:8001'), ('null', 'null'), ('', '192.168.1.5:8001'), ('http://', ''),
    ('192.168.1.5:3007', '192.168.1.5:8001'), ('ftp://192.168.1.5', '192.168.1.5'),
    ('http://192.168.1.5/page', '192.168.1.5'), ('http://user@192.168.1.5', '192.168.1.5'),
    ('http://192.168.1.5:abc', '192.168.1.5'), ('http://192.168.1.5:99999', '192.168.1.5'),
    ('http://192.168.1.5 http://localhost', '192.168.1.5'), ('http://[::1', '[::1'),
    ('http://[nonsense]', '[nonsense]'), ('http://[192.168.1.5]', '192.168.1.5'),
    ('http://fd00::5', 'fd00::5'), ('http://[fe80::1%25eth0]', '[fe80::1%25eth0]'),
    ('http://localhost:3007/', 'localhost'),
    # missing or malformed Host
    ('http://192.168.1.5:3007', None), ('http://192.168.1.5:3007', ''), ('http://192.168.1.5', '192.168.1.5:abc'),
    ('http://192.168.1.5', 'x@192.168.1.5'), ('http://[fd00::5]', 'fd00::5'),
]


@pytest.fixture(autouse=True)
def own_name(monkeypatch):
    monkeypatch.setattr(clear_origin.socket, 'gethostname', lambda: OWN)
    estop.reset()
    yield
    estop.reset()


def one(value):
    return [] if value is None else [value]


@pytest.mark.parametrize('origin, host', ALLOWED)
def test_allowed_pages_may_clear(origin, host):
    assert clear_origin.may_clear(one(origin), one(host))


@pytest.mark.parametrize('origin, host', REFUSED)
def test_other_pages_may_not_clear(origin, host):
    assert not clear_origin.may_clear(one(origin), one(host))


def test_a_repeated_header_is_refused():
    page, host = 'http://192.168.1.5', '192.168.1.5'
    assert not clear_origin.may_clear([page, 'http://localhost'], [host])
    assert not clear_origin.may_clear([page], [host, 'evil.example'])


def test_a_machine_without_a_name_matches_no_name(monkeypatch):
    monkeypatch.setattr(clear_origin.socket, 'gethostname', lambda: '')
    assert not clear_origin.may_clear(['http://.local'], ['.local'])


def post(path, headers):
    app = FastAPI()
    app.include_router(estop_api.router)
    with TestClient(app) as client:
        return client.post(path, headers=headers)


@pytest.mark.parametrize('origin, host', [('http://192.168.1.5:3007', '192.168.1.5:8001'),
                                          ('http://[fd00::5]:3007', '[fd00::5]:8001')])
def test_the_route_clears_for_a_page_opened_at_the_address_of_this_server(origin, host):
    estop.press()
    reply = post('/robot/estop/clear', {'Origin': origin, 'Host': host})
    assert reply.status_code == 200 and not estop.latched()


@pytest.mark.parametrize('headers', [
    {'Origin': 'http://evil.example', 'Host': 'evil.example'},
    {'Origin': 'null', 'Host': '192.168.1.5:8001'},
    {'Origin': 'http://[', 'Host': '['},
    # forwarded headers are anybody's words: they are not read
    {'Origin': 'http://192.168.1.5', 'Host': 'evil.example', 'X-Forwarded-Host': '192.168.1.5',
     'Forwarded': 'host=192.168.1.5'},
])
def test_the_route_refuses_and_keeps_the_latch_but_the_stop_still_works(headers):
    assert post('/robot/estop', headers).status_code == 200
    assert post('/robot/estop/clear', headers).status_code == 403
    assert estop.latched()

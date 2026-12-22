"""The `admin=` computer edits every setting from its dashboard; another computer and a foreign web page do not."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import dashboards

ROUTES = ('/ai/cards/x', '/connects/x', '/skill-configs/x', '/config/locations/x', '/skills/x')


def status(tmp_path, monkeypatch, client, route, origin='http://localhost:3007'):
    path = tmp_path / 'api.local'
    path.write_text('http://localhost:3007\nadmin=192.168.6.10\n')
    monkeypatch.setenv('ROBOT_API_FILE', str(path))
    app = FastAPI()
    for one in ROUTES:
        app.add_api_route(one, lambda: {'ok': True}, methods=['PUT'])
    dashboards.install(app)
    headers = {'Origin': origin, 'Host': '192.168.6.2:8210'}
    return TestClient(app, client=(client, 5000)).put(route, headers=headers).status_code


def test_the_admin_edits_every_setting_and_nobody_else(tmp_path, monkeypatch):
    for route in ROUTES:
        assert status(tmp_path, monkeypatch, '192.168.6.10', route) == 200, route
        assert status(tmp_path, monkeypatch, '192.168.6.11', route) == 403, route


def test_a_foreign_page_on_the_admin_computer_is_still_refused(tmp_path, monkeypatch):
    assert status(tmp_path, monkeypatch, '192.168.6.10', '/connects/x', origin='http://evil.example') == 403

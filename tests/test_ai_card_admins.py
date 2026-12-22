"""A computer named by `admin=<IP>` in the settings file may edit the AI cards; nobody else, and nothing else."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import dashboards, trusted_dashboards as trusted

ORIGIN = 'http://localhost:3007'
ADMIN, OTHER = '192.168.6.10', '192.168.6.11'


def app_for(tmp_path, monkeypatch, text):
    path = tmp_path / 'api.local'
    path.write_text(text)
    monkeypatch.setenv('ROBOT_API_FILE', str(path))
    app = FastAPI()
    for route in ('/ai/cards/x', '/connects/x'):
        app.add_api_route(route, lambda: {'ok': True}, methods=['PUT'])
    dashboards.install(app)
    return app, path


def put(app, client, route):
    return TestClient(app, client=(client, 5000)).put(route, headers={'Origin': ORIGIN, 'Host': '192.168.6.2:8210'}).status_code


def test_the_admin_edits_ai_cards_and_nothing_else(tmp_path, monkeypatch):
    app, _ = app_for(tmp_path, monkeypatch, f'{ORIGIN}\nadmin={ADMIN}\n')
    assert put(app, ADMIN, '/ai/cards/x') == 200
    assert put(app, ADMIN, '/connects/x') == 403
    assert put(app, OTHER, '/ai/cards/x') == 403


def test_without_an_admin_line_only_this_machine(tmp_path, monkeypatch):
    app, _ = app_for(tmp_path, monkeypatch, f'{ORIGIN}\n')
    assert put(app, ADMIN, '/ai/cards/x') == 403
    assert put(app, '127.0.0.1', '/ai/cards/x') == 200


@pytest.mark.parametrize('bad', ['admin=8.8.8.8', 'admin=*', 'admin=192.168.6.0/24', 'admin=robot.lan'])
def test_a_bad_admin_line_grants_nothing(tmp_path, monkeypatch, bad):
    app, path = app_for(tmp_path, monkeypatch, f'{ORIGIN}\nadmin={ADMIN}\n{bad}\n')
    assert trusted.admin_addresses(path) == frozenset()
    assert put(app, ADMIN, '/ai/cards/x') == 403


def test_editing_the_dashboards_keeps_the_admin_line(tmp_path):
    path = tmp_path / 'api.local'
    path.write_text(f'{ORIGIN}\nadmin={ADMIN}\n')
    trusted.add_entry(path, 'http://10.0.0.5:3007')
    trusted.delete_entry(path, ORIGIN)
    trusted.set_config(path, urls='http://10.0.0.6:3007')
    assert trusted.admin_addresses(path) == frozenset({ADMIN})

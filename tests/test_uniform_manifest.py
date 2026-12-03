"""``GET /robot/manifest`` also says what this robot-backend pair can do (``backend``, ``provides``, ``unsupported``) when the
robot pack implements ``body_capabilities`` (docs/fleet_seams.md). A made-up robot; no ROS, no network."""

import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import robot_info
from robot_agent.api.models import RobotManifest
from robot_agent.core.planning import robot as robot_mod

OLD = {'robot', 'version', 'plan_actions', 'capabilities', 'places', 'site'}
NEW = {'backend', 'provides', 'unsupported'}


def serve(monkeypatch, adapter):
    view = types.SimpleNamespace(manifest=types.SimpleNamespace(robot='zorbot', version='1', capabilities={'base': True}),
                                 plan_actions={'MoveTo'}, adapter=adapter)
    state = types.SimpleNamespace(robot_pkg='zorbot', location='', dm=types.SimpleNamespace(_ros_node='the node'))
    monkeypatch.setattr(robot_info, 'current', lambda: state)
    monkeypatch.setattr(robot_mod, 'robot_for', lambda pkg: view)
    app = FastAPI()
    app.include_router(robot_info.router)
    with TestClient(app) as client:
        return client.get('/robot/manifest').json()


def test_the_pack_hook_is_reported(monkeypatch):
    seen = []

    def body_capabilities(node=None):
        seen.append(node)
        return {'robot': 'ignored', 'backend': 'mujoco', 'provides': ['base', 'lidar'], 'unsupported': ['camera'], 'details': {}}

    body = serve(monkeypatch, types.SimpleNamespace(body_capabilities=body_capabilities))
    assert body['backend'] == 'mujoco' and body['provides'] == ['base', 'lidar'] and body['unsupported'] == ['camera']
    assert body['robot'] == 'zorbot' and body['capabilities'] == {'base': True} and seen == ['the node']
    assert set(body) == OLD | NEW                                       # nothing else of the hook's answer leaks through


def test_only_what_the_hook_says_is_added(monkeypatch):
    body = serve(monkeypatch, types.SimpleNamespace(body_capabilities=lambda node=None: {'unsupported': []}))
    assert set(body) == OLD | {'unsupported'}


def _down(node=None):
    raise ConnectionError('the robot service is down')


@pytest.mark.parametrize('adapter', [types.SimpleNamespace(), types.SimpleNamespace(body_capabilities=_down),
                                     types.SimpleNamespace(body_capabilities=lambda node=None: 'yes'),
                                     types.SimpleNamespace(body_capabilities=lambda node=None: {'provides': 'base'})])
def test_without_a_usable_answer_the_manifest_is_the_old_one(monkeypatch, adapter):
    assert set(serve(monkeypatch, adapter)) == OLD


def test_the_openapi_schema_names_the_added_keys_and_none_is_required():
    schema = RobotManifest.model_json_schema()
    assert NEW <= set(schema['properties']) and not NEW & set(schema.get('required', []))
    assert not NEW & set(RobotManifest.model_fields)

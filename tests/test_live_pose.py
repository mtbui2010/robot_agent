"""GET /robot/live-pose (docs/live_pose.md): the optional adapter hook ``live_pose(node)``, read-only and bounded.

Made-up map and numbers; no ROS, no network.
"""

import threading
import time
import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import live_pose as api
from robot_agent.core import live_pose as core

SAID = {'x': 1.5, 'y': -2, 'yaw_deg': 90, 'age_s': 0.2, 'map_id': 'm1', 'site_map_id': 'm1',
        'speed_mps': 0.4, 'speed_source': 'sourced'}


def adapter(said=None, hook=None):
    return types.SimpleNamespace(live_pose=hook or (lambda node=None: dict(SAID if said is None else said)))


def test_an_adapter_without_the_hook_says_unsupported():
    assert core.read(types.SimpleNamespace(), None) == {'supported': False}
    assert core.read(None, None) == {'supported': False}


def test_a_reading_is_passed_on():
    assert core.read(adapter(), None) == {'supported': True, 'ok': True, **SAID, 'x': 1.5, 'y': -2.0}


def test_the_age_comes_from_the_time_of_the_reading_on_the_robots_clock():
    got = core.read(adapter({'x': 0, 'y': 0, 'ts': 100.0}), None, now=lambda: 103.0)
    assert got['age_s'] == 3.0 and 'ts' not in got


def test_only_what_was_read_is_in_the_answer():
    assert core.read(adapter({'x': 0, 'y': 0}), None) == {'supported': True, 'ok': True, 'x': 0.0, 'y': 0.0}


@pytest.mark.parametrize('said', [{}, {'x': 1}, {'x': float('nan'), 'y': 0}, {'x': '1', 'y': 0}, {'x': True, 'y': 0}])
def test_no_usable_position_is_not_ok(said):
    got = core.read(adapter(said), None)
    assert got['supported'] and got['ok'] is False and got['why'] and 'x' not in got


def test_a_strange_answer_is_not_ok():
    assert core.read(adapter(hook=lambda node=None: 'here'), None)['ok'] is False


@pytest.mark.parametrize('speed', [0, -1, float('inf'), 'fast', None, True])
def test_a_speed_that_is_not_a_positive_number_is_left_out(speed):
    got = core.read(adapter({**SAID, 'speed_mps': speed}), None)
    assert got['ok'] and 'speed_mps' not in got and 'speed_source' not in got


@pytest.mark.parametrize('label', [None, '', 'measured by me', 5])
def test_a_speed_without_a_known_label_is_assumed(label):
    assert core.read(adapter({**SAID, 'speed_source': label}), None)['speed_source'] == 'assumed'


def test_a_hook_that_raises_is_not_ok():
    def broken(node=None):
        raise RuntimeError('no localisation')

    got = core.read(adapter(hook=broken), None)
    assert got == {'supported': True, 'ok': False, 'why': 'live_pose failed: RuntimeError: no localisation'}


def test_a_hanging_hook_is_given_up_and_not_started_again_while_it_hangs():
    release, calls = threading.Event(), []

    def hang(node=None):
        calls.append(1)
        release.wait(5.0)
        return dict(SAID)

    robot = adapter(hook=hang)
    began = time.monotonic()
    first = core.read(robot, None, wait_s=0.05)
    second = core.read(robot, None, wait_s=5.0)
    assert time.monotonic() - began < 1.0 and calls == [1]
    assert first['ok'] is False and 'did not answer' in first['why']
    assert second['ok'] is False and 'still busy' in second['why']
    release.set()
    end = time.monotonic() + 2.0
    while core.read(robot, None)['ok'] is False:         # it returned: the hook is asked again
        assert time.monotonic() < end
        time.sleep(0.01)
    assert len(calls) == 2


def client_of(monkeypatch, view):
    monkeypatch.setattr(api, 'current', lambda: types.SimpleNamespace(robot_pkg='zorbot', location='flat_one', dm=None))
    monkeypatch.setattr(api, 'robot_for', lambda pkg: view)
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)


def test_the_route_adds_the_active_site(monkeypatch):
    client = client_of(monkeypatch, types.SimpleNamespace(adapter=adapter()))
    got = client.get('/robot/live-pose').json()
    assert got['ok'] and got['site'] == 'flat_one' and got['map_id'] == 'm1' and got['x'] == 1.5


def test_the_route_of_a_robot_without_the_hook_or_without_a_manifest(monkeypatch):
    for view in (types.SimpleNamespace(adapter=types.SimpleNamespace()), None):
        got = client_of(monkeypatch, view).get('/robot/live-pose')
        assert got.status_code == 200 and got.json() == {'supported': False}


def test_the_route_only_reads(monkeypatch):
    client = client_of(monkeypatch, None)
    for send in (client.post, client.put, client.delete):
        assert send('/robot/live-pose').status_code == 405


def test_the_app_serves_the_route():
    import inspect

    from robot_agent import app_factory
    assert 'live_pose.router' in inspect.getsource(app_factory)

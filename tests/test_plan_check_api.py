"""``POST /plan/check`` (docs/plan_check.md): read only, same callers as every other command, nothing typed echoed."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import dashboards, plan_check
from robot_agent.core import run_control
from robot_agent.core.skill_registry import SkillRegistry

PLAN = 'move::table\nfind::cup\npick::cup'


@pytest.fixture
def robot(agent_state, tmp_path):
    reg = SkillRegistry(tmp_path)
    for name in ('move', 'find', 'pick', 'place'):
        reg.register_internal(name, 'no.such.module')
    reg.execute = lambda *a, **k: pytest.fail('a check runs no skill')
    agent_state.sr = reg
    return agent_state


def client(address=('testclient', 5000)):
    app = FastAPI()
    dashboards.install(app)
    app.include_router(plan_check.router)
    return TestClient(app, client=address)


def test_the_answer_has_the_keys_of_the_contract_and_nothing_happens(robot):
    before, runs = robot.world.to_dict(), len(run_control.manager().list())
    reply = client().post('/plan/check', json={'plan': PLAN})
    assert reply.status_code == 200
    got = reply.json()
    assert set(got) == {'ok', 'checked', 'problems', 'unchecked', 'skills', 'missing_skills', 'places', 'holding_at_end'}
    assert got['holding_at_end'] == ['cup'] and got['problems'][0]['code'] == 'holding_at_end'
    assert robot.world.to_dict() == before and len(run_control.manager().list()) == runs


@pytest.mark.parametrize('address, headers, status', [
    (('192.168.1.20', 5000), {}, 200),                                     # a program on the local network (the fleet)
    (('192.168.1.20', 5000), {'Origin': 'http://evil.example'}, 403),
    (('8.8.8.8', 5000), {}, 403),
])
def test_it_is_guarded_as_every_command_is(robot, address, headers, status):
    assert client(address).post('/plan/check', json={'plan': PLAN}, headers=headers).status_code == status


@pytest.mark.parametrize('body', [{'plan': 7777777}, {'plan': 'typed-text ' * 5000}, {}])
def test_a_refused_body_is_not_repeated(robot, body):
    reply = client().post('/plan/check', json=body)
    assert reply.status_code == 422 and 'typed-text' not in reply.text and '7777777' not in reply.text


def test_the_app_includes_the_route():
    import inspect

    from robot_agent import app_factory
    assert 'plan_check.router' in inspect.getsource(app_factory.create_app)

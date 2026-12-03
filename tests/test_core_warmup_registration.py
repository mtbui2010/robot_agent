"""The core registers ``warmup_servers`` at every start; a robot's own skill of that name wins; no planner sees it
(docs/server_warmup.md)."""

import json
import sys
import types

import pytest

from robot_agent import runtime
from robot_agent.core.skill_registry import SkillRegistry

NAME = 'warmup_servers'
CORE = 'robot_agent.core.warmup'
OWN = 'warmbot.skills.warmup'
MOVE = ('warmbot.skills.move', 'move')


@pytest.fixture
def start(tmp_path, monkeypatch):
    """One start of a robot: ``start(SKILL_CONFIGS)`` -> its registry (None: skills_config cannot be imported)."""
    def boot(skill_configs):
        for name in ('warmbot', 'warmbot.configs', 'warmbot.configs.skills_config'):
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
        if skill_configs is None:
            monkeypatch.setitem(sys.modules, 'warmbot.configs.skills_config', None)     # import fails
        else:
            sys.modules['warmbot.configs.skills_config'].SKILL_CONFIGS = skill_configs
        state = types.SimpleNamespace(sr=SkillRegistry(tmp_path), boot_errors=[])
        runtime._load_skills(state, 'warmbot')
        return state
    return boot


def saved(tmp_path) -> dict:
    return {s['name']: s for s in json.loads((tmp_path / 'skills.json').read_text())}


def test_first_start_registers_the_core_skill(start, tmp_path):
    sr = start({'move': MOVE}).sr
    assert (sr.get(NAME).module_path, sr.get(NAME).func_name, sr.get(NAME).type) == (CORE, NAME, 'internal')
    assert saved(tmp_path)[NAME]['module_path'] == CORE and 'move' in saved(tmp_path)


def test_an_old_skills_json_gets_the_core_skill_too(start, tmp_path):
    (tmp_path / 'skills.json').write_text(json.dumps([{'name': 'move', 'type': 'internal', 'module_path': MOVE[0]}]))
    sr = start({'move': MOVE}).sr
    assert sr.get(NAME).module_path == CORE and sr.get('move') is not None
    assert saved(tmp_path)[NAME]['module_path'] == CORE


def test_the_robots_own_skill_wins(start, tmp_path):
    sr = start({NAME: (OWN, NAME)}).sr
    assert sr.get(NAME).module_path == OWN
    assert start({NAME: (OWN, NAME)}).sr.get(NAME).module_path == OWN       # and at the next start


def test_the_robot_adding_it_later_replaces_the_saved_core_entry(start, tmp_path):
    first = start({'move': MOVE}).sr
    first.update(NAME, aliases=['preheat'])
    sr = start({'move': MOVE, NAME: (OWN, NAME)}).sr
    assert sr.get(NAME).module_path == OWN and sr.get(NAME).aliases == ['preheat']
    assert saved(tmp_path)[NAME]['module_path'] == OWN


def test_a_skill_the_operator_saved_under_that_name_or_alias_is_kept(start, tmp_path):
    (tmp_path / 'skills.json').write_text(json.dumps([{'name': NAME, 'type': 'external', 'url': 'http://x/warm'}]))
    assert start({}).sr.get(NAME).url == 'http://x/warm'
    (tmp_path / 'skills.json').write_text(json.dumps([{'name': 'preheat', 'type': 'plan', 'plan': 'move::a',
                                                       'aliases': [NAME]}]))
    sr = start({}).sr
    assert sr.resolve(NAME) == 'preheat' and [s['name'] for s in sr.all()] == ['preheat']


def test_a_broken_skills_config_does_not_freeze_a_registry_without_the_robots_skills(start, tmp_path):
    state = start(None)
    assert state.boot_errors and state.sr.get(NAME).module_path == CORE
    assert not (tmp_path / 'skills.json').exists()                 # the next start reads SKILL_CONFIGS again
    assert start({'move': MOVE}).sr.get('move') is not None


def test_reload_keeps_the_core_skill_and_its_aliases(start, monkeypatch):
    pytest.importorskip('fastapi')
    import importlib

    from robot_agent.api import skills as skills_api
    state = start({'move': MOVE})
    state.sr.update(NAME, aliases=['preheat'])
    state.robot_pkg = 'warmbot'
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    monkeypatch.setattr(importlib, 'reload', lambda mod: mod)
    skills_api.reload_skills()
    assert state.sr.get(NAME).module_path == CORE and state.sr.get(NAME).aliases == ['preheat']

    sys.modules['warmbot.configs.skills_config'].SKILL_CONFIGS = {NAME: (OWN, NAME)}
    skills_api.reload_skills()
    assert state.sr.get(NAME).module_path == OWN


def test_it_is_not_a_plan_step_for_a_planner(start):
    from robot_agent.core.plan_skill import describe_plan_skills
    sr = start({'move': MOVE}).sr
    assert NAME not in describe_plan_skills(sr)                   # the direct prompt's list of registry skills
    assert NAME not in [s.name for s in sr.plan_skills()]


def test_the_registered_skill_runs_through_the_registry(start, monkeypatch):
    import robot_agent.state as state_mod
    devices = types.SimpleNamespace(pools=lambda: [], saved_connect=lambda cid: None)
    cm = types.SimpleNamespace(get=lambda name: {})
    monkeypatch.setattr(state_mod, 'current', lambda: types.SimpleNamespace(dm=devices, cm=cm))
    got = start({}).sr.execute(NAME, {'kinds': ['visions']})
    assert got['isdone'] is True and got['skipped'] == {'visions': 'no model declared'}

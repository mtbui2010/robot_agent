"""The core ``warmup_servers`` is a fallback in memory, behind anything saved: it is never written to skills.json, a
robot's or operator's skill (or alias) of that name wins, and no planner sees it (docs/server_warmup.md)."""

import json
import sys
import types

import pytest

from robot_agent import runtime
from robot_agent.core.shared_json import SharedJson
from robot_agent.core.skill_registry import SkillRegistry

NAME = 'warmup_servers'
CORE = 'robot_agent.core.warmup'
OWN = 'warmbot.skills.warmup'
MOVE = ('warmbot.skills.move', 'move')
SAVED_MOVE = {'name': 'move', 'type': 'internal', 'module_path': MOVE[0], 'func_name': 'move'}
STALE_CORE = {'name': NAME, 'type': 'internal', 'module_path': CORE, 'func_name': NAME}


@pytest.fixture
def start(tmp_path, monkeypatch):
    """One start of a robot: ``start(SKILL_CONFIGS)`` -> its state (None: skills_config cannot be imported)."""
    def boot(skill_configs):
        for name in ('warmbot', 'warmbot.configs', 'warmbot.configs.skills_config'):
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
        if skill_configs is None:
            monkeypatch.setitem(sys.modules, 'warmbot.configs.skills_config', None)     # import fails
        else:
            sys.modules['warmbot.configs.skills_config'].SKILL_CONFIGS = skill_configs
        state = types.SimpleNamespace(sr=SkillRegistry(tmp_path), boot_errors=[], robot_pkg='warmbot')
        runtime._load_skills(state, 'warmbot')
        return state
    return boot


def write(tmp_path, *items):
    """skills.json as another machine (or an earlier start) left it."""
    (tmp_path / 'skills.json').write_text(json.dumps(list(items), indent=1))


def saved(tmp_path) -> dict:
    return {s['name']: s for s in json.loads((tmp_path / 'skills.json').read_text())}


def listed(sr) -> list:
    return [s['name'] for s in sr.all()]


def module_of(sr, name=NAME) -> str:
    return sr.get(name).module_path


# ── never written ────────────────────────────────────────────────────
def test_a_first_start_saves_the_robots_skills_only(start, tmp_path):
    sr = start({'move': MOVE}).sr
    assert list(saved(tmp_path)) == ['move']
    assert module_of(sr) == CORE and listed(sr) == ['move', NAME]


def test_a_start_with_a_skills_json_writes_nothing(start, tmp_path):
    write(tmp_path, SAVED_MOVE)
    before = (tmp_path / 'skills.json').read_bytes()
    sr = start({'move': MOVE}).sr
    assert module_of(sr) == CORE
    assert (tmp_path / 'skills.json').read_bytes() == before
    assert not (tmp_path / 'skills.json.bak').exists()


@pytest.mark.parametrize('skill_configs', [{'move': MOVE}, None])
def test_a_save_that_fails_does_not_stop_the_other_machines_changes(start, tmp_path, monkeypatch, skill_configs):
    def refuse(self, doc):
        raise OSError('read-only folder')
    monkeypatch.setattr(SharedJson, '_write', refuse)
    if skill_configs is not None:
        write(tmp_path, SAVED_MOVE)
    sr = start(skill_configs).sr
    write(tmp_path, SAVED_MOVE, {'name': 'tidy', 'type': 'plan', 'plan': 'move::desk'})
    assert sr.refresh(force=True) is True
    assert listed(sr) == ['move', 'tidy', NAME]


def test_a_broken_skills_config_without_a_file_writes_none(start, tmp_path):
    state = start(None)
    assert state.boot_errors and module_of(state.sr) == CORE
    assert not (tmp_path / 'skills.json').exists()                 # the next start reads SKILL_CONFIGS again
    assert start({'move': MOVE}).sr.get('move') is not None


def test_a_core_entry_saved_earlier_is_ignored_without_a_write(start, tmp_path):
    write(tmp_path, SAVED_MOVE, STALE_CORE)
    before = (tmp_path / 'skills.json').read_bytes()
    sr = start({'move': MOVE}).sr
    assert listed(sr) == ['move', NAME] and module_of(sr) == CORE
    assert (tmp_path / 'skills.json').read_bytes() == before
    sr.register_plan('tidy', 'move::desk')                          # the next real save drops it
    sr._save()
    assert list(saved(tmp_path)) == ['move', 'tidy']


# ── anything saved wins ──────────────────────────────────────────────
def test_the_robots_own_skill_wins(start, tmp_path):
    assert module_of(start({NAME: (OWN, NAME)}).sr) == OWN
    again = start({NAME: (OWN, NAME)}).sr                            # and at the next start
    assert module_of(again) == OWN and listed(again) == [NAME]


@pytest.mark.parametrize('item', [
    {'name': NAME, 'type': 'external', 'url': 'http://x/warm'},
    {'name': NAME, 'type': 'plan', 'plan': 'move::a'},
    {'name': 'preheat', 'type': 'plan', 'plan': 'move::a', 'aliases': [NAME]},
    {'name': 'Warmup_Servers', 'type': 'plan', 'plan': 'move::a'},
])
def test_a_saved_skill_or_alias_of_that_name_wins(start, tmp_path, item):
    write(tmp_path, item)
    sr = start({NAME: (OWN, NAME)}).sr
    assert sr.resolve(NAME) == item['name'] and sr.get(NAME).module_path == ''
    assert listed(sr) == [item['name']]


def test_a_deleted_robot_skill_is_not_brought_back_at_a_start(start, tmp_path):
    sr = start({'move': MOVE, NAME: (OWN, NAME)}).sr
    sr.remove(NAME)
    sr = start({'move': MOVE, NAME: (OWN, NAME)}).sr
    assert list(saved(tmp_path)) == ['move'] and module_of(sr) == CORE      # only the fallback answers


# ── survives every way the registry is re-read ───────────────────────
def test_it_survives_refresh_revert_and_another_machines_rewrite(start, tmp_path):
    write(tmp_path, SAVED_MOVE)
    sr = start({'move': MOVE}).sr
    write(tmp_path, SAVED_MOVE, STALE_CORE, {'name': 'tidy', 'type': 'plan', 'plan': 'move::desk'})
    assert sr.refresh(force=True) is True
    assert listed(sr) == ['move', 'tidy', NAME] and module_of(sr) == CORE
    sr.revert()
    assert listed(sr) == ['move', 'tidy', NAME]
    write(tmp_path)                                                  # every saved skill removed
    sr.refresh(force=True)
    assert listed(sr) == [NAME]
    write(tmp_path, {'name': NAME, 'type': 'external', 'url': 'http://x/warm'})
    sr.refresh(force=True)
    assert sr.get(NAME).url == 'http://x/warm'


def test_reload_keeps_the_fallback_and_takes_the_robots_new_skill(start, tmp_path, monkeypatch):
    pytest.importorskip('fastapi')
    import importlib

    from robot_agent.api import skills as skills_api
    state = start({'move': MOVE})
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    monkeypatch.setattr(importlib, 'reload', lambda mod: mod)
    assert skills_api.reload_skills() == {'ok': True, 'count': 2}
    assert module_of(state.sr) == CORE and list(saved(tmp_path)) == ['move']

    sys.modules['warmbot.configs.skills_config'].SKILL_CONFIGS = {NAME: (OWN, NAME)}
    skills_api.reload_skills()
    assert module_of(state.sr) == OWN and list(saved(tmp_path)) == [NAME]


def test_an_operator_may_take_the_name(start, tmp_path, monkeypatch):
    pytest.importorskip('fastapi')
    from robot_agent.api import skills as skills_api
    from robot_agent.core.plan_skill import plan_rename, validate_plan
    write(tmp_path, SAVED_MOVE, {'name': 'tidy', 'type': 'plan', 'plan': 'move::desk'})
    state = start({'move': MOVE})
    assert plan_rename(state.sr, 'tidy', NAME) == ('', {})           # the fallback does not reserve it
    assert validate_plan('morning', f'{NAME}::', state.sr) == ''     # and a plan may call it
    monkeypatch.setattr(skills_api, 'current', lambda: state)
    skills_api.add_skill(skills_api.SkillIn(name='Warmup_Servers', type='plan', plan='move::desk'))
    assert state.sr.resolve(NAME) == 'Warmup_Servers' and NAME not in listed(state.sr)


# ── running it, and planners ─────────────────────────────────────────
def test_it_is_not_a_plan_step_for_a_planner(start):
    from robot_agent.core.plan_skill import describe_plan_skills
    sr = start({'move': MOVE}).sr
    assert NAME not in describe_plan_skills(sr)                   # the direct prompt's list of registry skills
    assert NAME not in [s.name for s in sr.plan_skills()]


def test_it_runs_by_name_through_the_registry(start, monkeypatch):
    import robot_agent.state as state_mod
    devices = types.SimpleNamespace(pools=lambda: [], saved_connect=lambda cid: None)
    cm = types.SimpleNamespace(get=lambda name: {})
    monkeypatch.setattr(state_mod, 'current', lambda: types.SimpleNamespace(dm=devices, cm=cm))
    got = start({}).sr.execute(NAME, {'kinds': ['visions']})
    assert got['isdone'] is True and got['skipped'] == {'visions': 'no model declared'}

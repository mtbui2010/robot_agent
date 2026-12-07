"""Common config layer: per-key merge over a common file, off by default (docs/common_config.md)."""

import copy
import json
import os
import sys
import types

import pytest

from robot_agent.core import config_layers as L
from robot_agent.core.config_manager import ConfigManager

SWITCH = {'merge': True, 'required': ['ENV', 'MAP'], 'common_file': 'skill_configs.json'}
TASKS = {'GRIP_CONFIGS': {'force': 1, 'speed': 1, 'pads': [1, 2]}, 'ENV': {'tasks_loc': 1},
         'ARM_CONFIGS': {'reach': 0.5}, 'LIST_GROUP': [1, 2]}


def install_tasks(monkeypatch, name, layers=None, **groups):
    """A fake robot package ``name`` whose tasks module holds *groups* (and CONFIG_LAYERS)."""
    tasks = types.SimpleNamespace(**copy.deepcopy(groups))
    if layers is not None:
        tasks.CONFIG_LAYERS = layers
    for mod_name, mod in ((name, types.ModuleType(name)), (f'{name}.configs', types.ModuleType('c')),
                          (f'{name}.configs.tasks', tasks)):
        monkeypatch.setitem(sys.modules, mod_name, mod)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


@pytest.fixture
def dirs(tmp_path):
    return tmp_path / 'common', tmp_path / 'common' / 'locations'


def manager(monkeypatch, dirs, layers=SWITCH, site='lab1', pkg='lp_robot'):
    common, locs = dirs
    install_tasks(monkeypatch, pkg, layers, **TASKS)
    return ConfigManager(locs / site, pkg, common_dir=common)


# ---- pure rules -------------------------------------------------------------------------------------------------

def test_merge_keys_null_deletes_and_values_replace_whole():
    base = {'a': {'x': 1, 'y': 2}, 'b': [1, 2], 'c': 3}
    assert L.merge_keys(base, {'a': {'x': 9}, 'b': None, 'd': 4}) == {'a': {'x': 9}, 'c': 3, 'd': 4}
    assert base['a'] == {'x': 1, 'y': 2}                       # the input is not touched


def test_read_switch_off_when_missing_or_false():
    assert L.read_switch(types.SimpleNamespace()) is None
    assert L.read_switch(types.SimpleNamespace(CONFIG_LAYERS={'merge': False})) is None
    assert L.read_switch(types.SimpleNamespace(CONFIG_LAYERS={'merge': True}))['common_file'] == 'skill_configs.json'


# ---- resolution through ConfigManager ----------------------------------------------------------------------------

def test_switch_off_is_today_s_behaviour(monkeypatch, dirs):
    """Before/after equality: a tasks module without CONFIG_LAYERS (or merge false) resolves as before."""
    common, locs = dirs
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 99}})       # must be ignored
    site = {'GRIP_CONFIGS': {'force': 8}, 'EXTRA': {'k': 1}}
    write(locs / 'lab1' / 'skill_configs_override.json', site)
    seen = []
    for layers in (None, {'merge': False, 'required': ['ENV']}):
        cm = manager(monkeypatch, dirs, layers)
        cm.load_saved()
        seen.append({n: cm.get(n) for n in [*TASKS, 'EXTRA', 'NOPE']} | {'ALL': cm.get_all()})
    for got in seen:
        assert got['GRIP_CONFIGS'] == {'force': 8}                              # whole group replaced
        assert got['ARM_CONFIGS'] == TASKS['ARM_CONFIGS'] and got['NOPE'] is None
        assert got['EXTRA'] == {'k': 1} and 'LIST_GROUP' not in got['ALL']
    assert seen[0] == seen[1]
    with pytest.raises(ValueError):
        cm.layers_view()                                                         # new API: refused when off


def test_common_group_is_the_base_and_site_keys_merge(monkeypatch, dirs):
    common, locs = dirs
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 5, 'speed': 2, 'pads': [9]}})
    write(locs / 'lab1' / 'skill_configs_override.json',
          {'GRIP_CONFIGS': {'force': 8, 'speed': None, 'pads': [3]}})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('GRIP_CONFIGS') == {'force': 8, 'pads': [3]}                  # null deleted, list replaced whole
    assert cm.get('ARM_CONFIGS') == TASKS['ARM_CONFIGS']                        # no common value: the tasks one
    assert cm.get('NOPE') is None


def test_without_a_site_value_the_common_value_counts(monkeypatch, dirs):
    common, _ = dirs
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 5}})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('GRIP_CONFIGS') == {'force': 5}


def test_non_dict_group_is_replaced_by_the_site(monkeypatch, dirs):
    _, locs = dirs
    write(locs / 'lab1' / 'skill_configs_override.json', {'LIST_GROUP': [7]})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('LIST_GROUP') == [7]


def test_required_group_is_site_only_and_missing_is_reported(monkeypatch, dirs, capsys):
    common, locs = dirs
    write(common / 'skill_configs.json', {'ENV': {'common_loc': 1}})           # ignored for a required group
    write(locs / 'lab1' / 'skill_configs_override.json', {'MAP': {'m': 1}})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('MAP') == {'m': 1}
    assert cm.get('ENV') == TASKS['ENV']                                        # falls back, never raises
    assert cm.layers_view()['missing'] == ['ENV']
    assert '[ConfigManager] site lab1: required config group ENV is missing' in capsys.readouterr().out


def test_common_file_is_re_read_when_changed(monkeypatch, dirs):
    common, _ = dirs
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('GRIP_CONFIGS') == TASKS['GRIP_CONFIGS']
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 6}})
    cm._common._store.check_sec = 0
    assert cm.get('GRIP_CONFIGS') == {'force': 6}


def test_a_site_switch_re_resolves(monkeypatch, dirs):
    common, locs = dirs
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 5, 'speed': 2}})
    write(locs / 'lab1' / 'skill_configs_override.json', {'GRIP_CONFIGS': {'force': 8}})
    write(locs / 'lab2' / 'skill_configs_override.json', {'GRIP_CONFIGS': {'speed': 7}})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.get('GRIP_CONFIGS') == {'force': 8, 'speed': 2}
    cm.reload_from(locs / 'lab2')
    assert cm.get('GRIP_CONFIGS') == {'force': 5, 'speed': 7}


# ---- common writes and impact -----------------------------------------------------------------------------------

def test_put_common_writes_and_lists_sites(monkeypatch, dirs):
    common, locs = dirs
    write(locs / 'lab1' / 'skill_configs_override.json', {'GRIP_CONFIGS': {'force': 8}})
    write(locs / 'lab2' / 'skill_configs_override.json', {'ARM_CONFIGS': {'reach': 1}})
    (locs / 'lab3').mkdir()
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    impact = cm.common_impact('GRIP_CONFIGS')
    assert (impact['inheriting_sites'], impact['overriding_sites']) == (['lab2', 'lab3'], ['lab1'])
    answer = cm.put_common('GRIP_CONFIGS', {'force': 4})
    assert answer == {'inheriting_sites': ['lab2', 'lab3'], 'overriding_sites': ['lab1']}
    assert json.loads((common / 'skill_configs.json').read_text()) == {'GRIP_CONFIGS': {'force': 4}}
    assert cm.get('GRIP_CONFIGS') == {'force': 8}
    view = cm.layers_view()
    assert view['common'] == {'GRIP_CONFIGS': {'force': 4}} and view['shadowed'] == {'GRIP_CONFIGS': ['force']}


def test_put_common_refuses_a_required_group(monkeypatch, dirs):
    cm = manager(monkeypatch, dirs)
    with pytest.raises(ValueError, match='required'):
        cm.put_common('ENV', {'a': 1})


def test_delete_site_group_removes_it_for_good(monkeypatch, dirs, capsys):
    common, locs = dirs
    write(common / 'skill_configs.json', {'GRIP_CONFIGS': {'force': 5}})
    write(locs / 'lab1' / 'skill_configs_override.json', {'GRIP_CONFIGS': {'force': 8}, 'ENV': {}, 'MAP': {'m': 1}})
    cm = manager(monkeypatch, dirs)
    cm.load_saved()
    assert cm.layers_view()['missing'] == []                      # an explicit {} still counts as saved
    assert cm.delete_site('GRIP_CONFIGS') == {'force': 5}        # falls back to common
    assert cm.delete_site('ENV') == TASKS['ENV']                 # required: tasks value
    assert cm.layers_view()['missing'] == ['ENV']
    on_disk = json.loads((locs / 'lab1' / 'skill_configs_override.json').read_text())
    assert on_disk == {'MAP': {'m': 1}}                          # not resurrected by the save merge
    cm.refresh(force=True)
    assert 'ENV' not in cm.layers_view()['site']
    capsys.readouterr()
    cm.load_saved()
    assert 'required config group ENV is missing' in capsys.readouterr().out
    assert cm.delete_site('NOPE') is None                        # absent group: nothing to do


def test_delete_site_refused_when_off(monkeypatch, dirs):
    cm = manager(monkeypatch, dirs, None)
    with pytest.raises(ValueError):
        cm.delete_site('X')


# ---- read-only common file (docs/common_config.md) -----------------------------------------
def _can_chmod_block(tmp_path) -> bool:
    """False when this process ignores file modes (root): the chmod cases cannot be tested."""
    probe = tmp_path / 'probe'
    probe.write_text('x')
    probe.chmod(0o444)
    return not os.access(probe, os.W_OK)


def test_readonly_writable_file_and_missing_file_in_writable_dir(tmp_path):
    write(tmp_path / 'c.json', {})
    assert L.common_is_readonly(tmp_path / 'c.json') is False
    assert L.common_is_readonly(tmp_path / 'absent.json') is False          # can be created


def test_readonly_unwritable_file(tmp_path):
    if not _can_chmod_block(tmp_path):
        pytest.skip('running as root: chmod does not block writes')
    f = tmp_path / 'c.json'
    write(f, {})
    f.chmod(0o444)
    assert L.common_is_readonly(f) is True


def test_readonly_symlink_to_unwritable_target(tmp_path):
    if not _can_chmod_block(tmp_path):
        pytest.skip('running as root: chmod does not block writes')
    real = tmp_path / 'real' / 'c.json'
    write(real, {})
    real.chmod(0o444)
    link = tmp_path / 'link.json'
    link.symlink_to(real)
    assert L.common_is_readonly(link) is True
    assert L.common_is_readonly(tmp_path / 'dangling.json') is False
    dangling = tmp_path / 'dangling2.json'
    dangling.symlink_to(tmp_path / 'nowhere.json')
    assert L.common_is_readonly(dangling) is True                           # target cannot be made here


def test_readonly_missing_file_in_unwritable_dir(tmp_path):
    if not _can_chmod_block(tmp_path):
        pytest.skip('running as root: chmod does not block writes')
    d = tmp_path / 'ro'
    d.mkdir()
    d.chmod(0o555)
    try:
        assert L.common_is_readonly(d / 'c.json') is True
    finally:
        d.chmod(0o755)                                                      # let pytest clean up

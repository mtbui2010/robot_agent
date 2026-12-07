"""Rename / delete / add of a whole common group: routes, site files, protection, all-or-nothing (docs/common_config.md)."""

import json
import os
import types

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from secret_support import client_of                                              # noqa: E402
from test_common_config import SWITCH, install_tasks, write                       # noqa: E402

from robot_agent.api import configs as configs_api                                # noqa: E402
from robot_agent.core import config_groups as G                                   # noqa: E402
from robot_agent.core import config_readers                                       # noqa: E402
from robot_agent.core.config_manager import ConfigManager                         # noqa: E402

SITE = 'skill_configs_override.json'


def make(monkeypatch, tmp_path, sites=None, common=None, readers=(), **tasks):
    """A client for site lab1 with the common file and the other sites' files written under *tmp_path*."""
    write(tmp_path / 'skill_configs.json', common if common is not None else {'MY_GROUP': {'a': 1, 'b': 2}})
    for site, doc in (sites or {'lab1': {'MY_GROUP': {'a': 5}}, 'lab2': {'MY_GROUP': {'b': 7, 'c': 8}}, 'lab3': {}}).items():
        write(tmp_path / 'locs' / site / SITE, doc)
    monkeypatch.setattr(config_readers, 'READERS', dict.fromkeys(readers or (), 'test'))   # only the declared readers
    install_tasks(monkeypatch, 'lp_grp', SWITCH, **tasks)
    cm = ConfigManager(tmp_path / 'locs' / 'lab1', 'lp_grp', common_dir=tmp_path)
    cm.load_saved()
    return client_of(monkeypatch, configs_api, cm=cm), cm


def read(path):
    return json.loads(path.read_text())


# ---- pure parts -------------------------------------------------------------------------------------------------

def test_new_name_rules():
    assert G.check_new_name('  NEW ', {'OLD'}) == 'NEW'
    for bad, why in (('', 'empty'), ('  ', 'empty'), ('a/b', '"/"'), ('OLD', 'already'), (None, 'empty')):
        with pytest.raises(ValueError, match=why):
            G.check_new_name(bad, {'OLD'})


def test_rename_keeps_place_and_does_not_touch_input():
    doc = {'A': {'x': 1}, 'OLD': {'k': 2}, 'Z': 3}
    out = G.renamed(doc, 'OLD', 'NEW')
    assert list(out) == ['A', 'NEW', 'Z'] and out['NEW'] == {'k': 2} and 'OLD' in doc
    assert G.without(doc, 'OLD') == {'A': {'x': 1}, 'Z': 3}


def test_protected_names_are_required_cards_and_declared_readers():
    out = G.protected_groups({'required': ['ENV']}, ['vlm', 'stt'], ['SKILLS'])
    assert out == ['ENV', 'SKILLS', 'stt', 'vlm']


def test_a_proxy_and_a_core_import_declare_their_group_as_read(monkeypatch):
    from robot_agent import skill_configs as sc
    monkeypatch.setattr(config_readers, 'READERS', {})
    sc._ConfigProxy('SKILL_OWN', {})
    assert set(config_readers.READERS) == {'SKILL_OWN'}                 # creating a proxy is a read by name
    sc.GRIP_CONFIGS                                                      # noqa: B018 (an import of the core proxy)
    assert set(config_readers.READERS) == {'SKILL_OWN', 'GRIP_CONFIGS'}  # the core's other proxies stay unread
    sc.PROXY_REGISTRY.pop('SKILL_OWN')


# ---- impact -----------------------------------------------------------------------------------------------------

def test_impact_of_an_unknown_group_is_empty_not_404(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    r = client.get('/skill-configs/common/BRAND_NEW/impact')
    assert r.status_code == 200
    assert r.json() == {'inheriting_sites': ['lab1', 'lab2', 'lab3'], 'overriding_sites': [], 'sites': [],
                        'in_common': False, 'protected': False}


def test_impact_lists_sites_with_their_keys(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    body = client.get('/skill-configs/common/MY_GROUP/impact').json()
    assert body['sites'] == [{'site': 'lab1', 'keys': ['a']}, {'site': 'lab2', 'keys': ['b', 'c']}]
    assert body['in_common'] is True and body['protected'] is False


def test_rename_dry_run_refusals(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, common={'MY_GROUP': {'a': 1}, 'OTHER': {}})
    ok = client.get('/skill-configs/common/MY_GROUP/impact', params={'to': 'NEW'})
    assert ok.status_code == 200 and ok.json()['to'] == 'NEW' and len(ok.json()['sites']) == 2
    for to in ('OTHER', '', 'a/b'):
        assert client.get('/skill-configs/common/MY_GROUP/impact', params={'to': to}).status_code == 400
    assert client.get('/skill-configs/common/NOPE/impact', params={'to': 'X'}).status_code == 404
    assert read(tmp_path / 'skill_configs.json') == {'MY_GROUP': {'a': 1}, 'OTHER': {}}      # nothing written


def test_layers_lists_only_groups_something_reads(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, readers=['GRIP_CONFIGS'], TASKS_GROUP={'a': 1})
    protected = client.get('/skill-configs/layers').json()['protected']
    assert set(protected) == {'ENV', 'MAP', 'GRIP_CONFIGS'}              # required + declared; not TASKS_GROUP, not KNOWN


# ---- rename -----------------------------------------------------------------------------------------------------

def test_rename_moves_the_group_in_common_and_every_site(monkeypatch, tmp_path):
    client, cm = make(monkeypatch, tmp_path)
    r = client.post('/skill-configs/common/MY_GROUP/rename', json={'to': 'RENAMED'})
    assert r.status_code == 200 and r.json()['ok'] is True and r.json()['to'] == 'RENAMED'
    assert [s['site'] for s in r.json()['sites']] == ['lab1', 'lab2']
    assert read(tmp_path / 'skill_configs.json') == {'RENAMED': {'a': 1, 'b': 2}}
    assert read(tmp_path / 'locs' / 'lab1' / SITE) == {'RENAMED': {'a': 5}}
    assert read(tmp_path / 'locs' / 'lab2' / SITE) == {'RENAMED': {'b': 7, 'c': 8}}
    assert read(tmp_path / 'locs' / 'lab3' / SITE) == {}
    assert cm.get('RENAMED') == {'a': 5, 'b': 2} and cm.get('MY_GROUP') is None     # the active site follows
    assert (tmp_path / 'skill_configs.json.bak').exists()


def test_rename_refusals_write_nothing(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, common={'MY_GROUP': {'a': 1}, 'OTHER': {}})
    before = (tmp_path / 'skill_configs.json').read_bytes()
    for name, body, code in (('MY_GROUP', {'to': 'OTHER'}, 400), ('MY_GROUP', {'to': ''}, 400),
                             ('MY_GROUP', {'to': 'a/b'}, 400), ('MY_GROUP', {}, 400), ('MY_GROUP', {'to': 3}, 400),
                             ('NOPE', {'to': 'X'}, 404), ('ENV', {'to': 'X'}, 400)):
        r = client.post(f'/skill-configs/common/{name}/rename', json=body)
        assert r.status_code == code, (name, body, r.text)
    assert (tmp_path / 'skill_configs.json').read_bytes() == before
    assert read(tmp_path / 'locs' / 'lab2' / SITE) == {'MY_GROUP': {'b': 7, 'c': 8}}


def test_group_nothing_reads_is_free_even_when_the_tasks_module_defines_it(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, common={'TASKS_GROUP': {'a': 1}, 'GRIP_CONFIGS': {'x': 1}},
                     sites={'lab1': {}}, TASKS_GROUP={'a': 0})
    for name in ('TASKS_GROUP', 'GRIP_CONFIGS'):                 # defined by the robot / a core name, but never read
        assert client.get(f'/skill-configs/common/{name}/impact').json()['protected'] is False
    assert client.post('/skill-configs/common/TASKS_GROUP/rename', json={'to': 'X'}).status_code == 200
    assert client.delete('/skill-configs/common/GRIP_CONFIGS').status_code == 200


def test_protected_group_cannot_be_renamed(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, readers=['HRI_CONFIGS'], common={'HRI_CONFIGS': {'x': 1}}, sites={'lab1': {}})
    r = client.post('/skill-configs/common/HRI_CONFIGS/rename', json={'to': 'X'})
    assert r.status_code == 400 and 'cannot be renamed' in r.json()['detail']
    assert client.get('/skill-configs/common/HRI_CONFIGS/impact', params={'to': 'X'}).status_code == 400
    assert read(tmp_path / 'skill_configs.json') == {'HRI_CONFIGS': {'x': 1}}


def test_protected_delete_needs_the_typed_confirmation(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, readers=['HRI_CONFIGS'], common={'HRI_CONFIGS': {'x': 1}},
                     sites={'lab1': {'HRI_CONFIGS': {'x': 2}}})
    assert client.get('/skill-configs/common/HRI_CONFIGS/impact').json()['protected'] is True    # the dry run still answers
    for params in ({}, {'confirm': ''}, {'confirm': 'delete'}, {'confirm': 'yes'}):
        r = client.delete('/skill-configs/common/HRI_CONFIGS', params=params)
        assert r.status_code == 400 and 'confirm=DELETE' in r.json()['detail'], params           # the text says what to send
    assert read(tmp_path / 'skill_configs.json') == {'HRI_CONFIGS': {'x': 1}}                    # nothing written
    r = client.delete('/skill-configs/common/HRI_CONFIGS', params={'confirm': 'DELETE'})
    assert r.status_code == 200 and r.json()['sites'] == [{'site': 'lab1', 'keys': ['x']}]
    assert read(tmp_path / 'skill_configs.json') == {} and read(tmp_path / 'locs' / 'lab1' / SITE) == {}


def test_confirmation_does_not_open_a_required_group(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    assert client.delete('/skill-configs/common/ENV', params={'confirm': 'DELETE'}).status_code == 400   # site-only group
    assert client.delete('/skill-configs/common/NOPE', params={'confirm': 'DELETE'}).status_code == 404
    assert client.delete('/skill-configs/common/MY_GROUP', params={'confirm': 'DELETE'}).status_code == 200   # extra is harmless


def test_ai_card_group_is_protected(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, common={'detector': {'a': 1}}, sites={'lab1': {}},
                     AI_CARDS={'detector': {'kind': 'visions', 'servers': []}})
    assert client.get('/skill-configs/layers').json()['protected'].count('detector') == 1
    assert client.delete('/skill-configs/common/detector').status_code == 400


def test_skill_group_is_protected_once_declared(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, readers=['SKILL_READS'], common={'SKILL_READS': {'a': 1}}, sites={'lab1': {}})
    assert client.post('/skill-configs/common/SKILL_READS/rename', json={'to': 'X'}).status_code == 400


# ---- delete -----------------------------------------------------------------------------------------------------

def test_delete_removes_the_group_everywhere_and_lists_lost_keys(monkeypatch, tmp_path):
    client, cm = make(monkeypatch, tmp_path, common={'MY_GROUP': {'a': 1}, 'KEEP': {'k': 1}},
                      sites={'lab1': {'MY_GROUP': {'a': 5}, 'KEEP': {'k': 2}}, 'lab2': {'MY_GROUP': {'b': 7, 'c': 8}}})
    dry = client.get('/skill-configs/common/MY_GROUP/impact').json()
    assert dry['sites'] == [{'site': 'lab1', 'keys': ['a']}, {'site': 'lab2', 'keys': ['b', 'c']}]
    r = client.delete('/skill-configs/common/MY_GROUP')
    assert r.status_code == 200 and r.json()['sites'] == dry['sites']
    assert read(tmp_path / 'skill_configs.json') == {'KEEP': {'k': 1}}
    assert read(tmp_path / 'locs' / 'lab1' / SITE) == {'KEEP': {'k': 2}}
    assert read(tmp_path / 'locs' / 'lab2' / SITE) == {}
    assert cm.get('MY_GROUP') is None and cm.get('KEEP') == {'k': 2}


def test_delete_unknown_group_is_404(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    assert client.delete('/skill-configs/common/NOPE').status_code == 404


def test_add_flow_creates_an_empty_group_through_put(monkeypatch, tmp_path):
    client, cm = make(monkeypatch, tmp_path)
    assert client.get('/skill-configs/common/FRESH/impact').json()['sites'] == []
    assert client.put('/skill-configs/common/FRESH', json={'value': {}}).status_code == 200
    assert read(tmp_path / 'skill_configs.json')['FRESH'] == {}
    assert client.delete('/skill-configs/common/FRESH').status_code == 200          # an added group is free


# ---- refusals shared with the other routes ----------------------------------------------------------------------

def test_layers_off_is_400_for_the_new_routes(monkeypatch, tmp_path):
    install_tasks(monkeypatch, 'lp_grp_off', None)
    cm = ConfigManager(tmp_path / 'locs' / 'lab1', 'lp_grp_off', common_dir=tmp_path)
    client = client_of(monkeypatch, configs_api, cm=cm)
    for r in (client.post('/skill-configs/common/X/rename', json={'to': 'Y'}), client.delete('/skill-configs/common/X')):
        assert r.status_code == 400 and 'layers are off' in r.json()['detail']


def test_read_only_common_is_403_and_writes_nothing(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    f = tmp_path / 'skill_configs.json'
    f.chmod(0o444)
    if os.access(f, os.W_OK):
        pytest.skip('running as root: chmod does not block writes')
    before = f.read_bytes()
    for r in (client.post('/skill-configs/common/MY_GROUP/rename', json={'to': 'X'}),
              client.delete('/skill-configs/common/MY_GROUP')):
        assert r.status_code == 403 and 'read-only' in r.json()['detail']
    assert f.read_bytes() == before and read(tmp_path / 'locs' / 'lab2' / SITE)['MY_GROUP']


def test_one_unwritable_site_file_changes_nothing(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path)
    locked = tmp_path / 'locs' / 'lab2' / SITE
    locked.chmod(0o444)
    if os.access(locked, os.W_OK):
        pytest.skip('running as root: chmod does not block writes')
    snapshot = {p: p.read_bytes() for p in (tmp_path / 'skill_configs.json', tmp_path / 'locs' / 'lab1' / SITE, locked)}
    for r in (client.post('/skill-configs/common/MY_GROUP/rename', json={'to': 'X'}),
              client.delete('/skill-configs/common/MY_GROUP')):
        assert r.status_code == 400 and 'nothing was changed' in r.json()['detail']
    assert {p: p.read_bytes() for p in snapshot} == snapshot


def test_a_write_that_fails_midway_puts_the_written_files_back(monkeypatch, tmp_path):
    a, b = tmp_path / 'a.json', tmp_path / 'b.json'
    write(a, {'G': 1})
    write(b, {'G': 2})
    real = G.SharedJson.save
    calls = []

    def flaky(self, doc, merge=True):
        calls.append(self.path.name)
        if self.path == b and calls.count('b.json') == 1:      # the first write to b fails, the undo of a works
            raise OSError('disk full')
        return real(self, doc, merge)

    monkeypatch.setattr(G.SharedJson, 'save', flaky)
    with pytest.raises(ValueError, match='nothing was changed'):
        G.write_all([(a, {'G': 1}, {'H': 1}), (b, {'G': 2}, {'H': 2})])
    assert read(a) == {'G': 1} and read(b) == {'G': 2}

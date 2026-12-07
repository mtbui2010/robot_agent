"""The common-config routes: off answers clearly, on hides and keeps secrets (docs/common_config.md)."""

import json
import os

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from secret_support import TOKEN, client_of                                       # noqa: E402
from test_common_config import SWITCH, install_tasks, write                       # noqa: E402

from robot_agent.api import configs as configs_api                                # noqa: E402
from robot_agent.core.config_manager import ConfigManager                         # noqa: E402

GROUP = {'speed': 1, 'server': {'url': 'http://box.lan', 'token': TOKEN}}


def make(monkeypatch, tmp_path, layers):
    install_tasks(monkeypatch, 'lp_api', layers)
    cm = ConfigManager(tmp_path / 'locs' / 'lab1', 'lp_api', common_dir=tmp_path)
    return client_of(monkeypatch, configs_api, cm=cm), cm


def test_routes_refuse_when_off(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, None)
    for r in (client.get('/skill-configs/layers'), client.get('/skill-configs/common/X/impact')):
        assert r.status_code == 404 and 'layers are off' in r.json()['detail']
    r = client.put('/skill-configs/common/X', json={'value': {}})
    assert r.status_code == 400 and 'layers are off' in r.json()['detail']


def test_layers_shape_and_no_secret(monkeypatch, tmp_path):
    write(tmp_path / 'skill_configs.json', {'HRI_CONFIGS': GROUP})
    write(tmp_path / 'locs' / 'lab1' / 'skill_configs_override.json', {'HRI_CONFIGS': {'speed': 2}})
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    r = client.get('/skill-configs/layers')
    assert TOKEN not in r.text
    body = r.json()
    assert set(body) == {'merge', 'required', 'common', 'site', 'missing', 'shadowed', 'common_readonly', 'protected'}
    assert body['merge'] is True and body['required'] == ['ENV', 'MAP']
    assert body['site'] == {'HRI_CONFIGS': {'speed': 2}} and body['missing'] == ['ENV', 'MAP']
    assert body['shadowed'] == {'HRI_CONFIGS': ['speed']}


def test_put_common_keeps_the_stored_secret_and_answers(monkeypatch, tmp_path):
    write(tmp_path / 'skill_configs.json', {'HRI_CONFIGS': GROUP})
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    shown = client.get('/skill-configs/layers').json()['common']['HRI_CONFIGS']
    assert 'token' not in shown
    r = client.put('/skill-configs/common/HRI_CONFIGS', json={'value': dict(shown, speed=3)})
    assert r.status_code == 200 and r.json()['ok'] is True and 'overriding_sites' in r.json()
    stored = json.loads((tmp_path / 'skill_configs.json').read_text())['HRI_CONFIGS']
    assert stored['speed'] == 3 and stored['server']['token'] == TOKEN
    impact = client.get('/skill-configs/common/HRI_CONFIGS/impact').json()
    assert (impact['inheriting_sites'], impact['overriding_sites']) == ([], [])


def test_put_common_of_a_required_group_is_400(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, SWITCH)
    r = client.put('/skill-configs/common/ENV', json={'value': {'a': 1}})
    assert r.status_code == 400 and 'required' in r.json()['detail']
    assert client.put('/skill-configs/common/G', json={'x': 1}).status_code == 400   # body needs {value}


def test_put_common_value_must_be_a_dict(monkeypatch, tmp_path):
    client, _ = make(monkeypatch, tmp_path, SWITCH)
    for bad in ([1], None, 'x', 3):
        r = client.put('/skill-configs/common/G', json={'value': bad})
        assert r.status_code == 400 and 'object' in r.json()['detail']


def test_impact_unknown_and_required_groups(monkeypatch, tmp_path):
    write(tmp_path / 'skill_configs.json', {'KNOWN': {'a': 1}})
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    assert client.get('/skill-configs/common/KNOWN/impact').status_code == 200
    r = client.get('/skill-configs/common/NOPE/impact')            # unknown everywhere: an empty impact (a group to add)
    assert r.status_code == 200 and r.json()['sites'] == [] and r.json()['in_common'] is False
    r = client.get('/skill-configs/common/ENV/impact')
    assert r.status_code == 400 and 'required' in r.json()['detail']


def test_delete_site_route(monkeypatch, tmp_path):
    write(tmp_path / 'skill_configs.json', {'HRI_CONFIGS': GROUP})
    write(tmp_path / 'locs' / 'lab1' / 'skill_configs_override.json', {'HRI_CONFIGS': {'speed': 2}, 'MAP': {}})
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    r = client.delete('/skill-configs/site/HRI_CONFIGS')
    assert r.status_code == 200 and TOKEN not in r.text
    assert r.json() == {'ok': True, 'value': {'speed': 1, 'server': {'url': 'http://box.lan'}}}
    assert client.get('/skill-configs/layers').json()['site'] == {'MAP': {}}
    assert client.put('/skill-configs/MAP', json={}).status_code == 200      # explicit empty stays valid
    off, _ = make(monkeypatch, tmp_path, None)
    assert off.delete('/skill-configs/site/X').status_code == 400


def test_layers_says_common_is_writable(monkeypatch, tmp_path):
    write(tmp_path / 'skill_configs.json', {'HRI_CONFIGS': GROUP})
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    assert client.get('/skill-configs/layers').json()['common_readonly'] is False


def test_put_common_refused_when_read_only(monkeypatch, tmp_path):
    f = tmp_path / 'skill_configs.json'
    write(f, {'HRI_CONFIGS': GROUP})
    f.chmod(0o444)
    if os.access(f, os.W_OK):
        pytest.skip('running as root: chmod does not block writes')
    client, cm = make(monkeypatch, tmp_path, SWITCH)
    cm.load_saved()
    before = f.read_bytes()
    assert client.get('/skill-configs/layers').json()['common_readonly'] is True
    r = client.put('/skill-configs/common/HRI_CONFIGS', json={'value': {'speed': 9}})
    assert r.status_code == 403 and r.json()['detail'] == (
        "common config is read-only here: edit it in the repository or on the real robot's dashboard")
    assert f.read_bytes() == before and not (tmp_path / 'skill_configs.json.bak').exists()
    assert client.get('/skill-configs/common/HRI_CONFIGS/impact').status_code == 200
    r = client.put('/skill-configs/HRI_CONFIGS', json={'speed': 4})          # the site part still saves
    assert r.status_code == 200

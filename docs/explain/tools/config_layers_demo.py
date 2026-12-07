"""Real run of the common/site config layers on a fake robot package and a fake HTTP client (no ROS, no server, no network).

Usage (from the repo root):
  PYTHONPATH=.:tests python docs/explain/tools/config_layers_demo.py
Every case prints PREDICTION (written from reading robot_agent/core/config_layers.py), RESULT and OK/WRONG.
Used by docs/explain/21_config_layers.md.
"""
import copy
import json
import os
import sys
import tempfile
import types
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import configs as configs_api
from robot_agent.core import config_layers as L
from robot_agent.core.config_manager import ConfigManager

PKG = 'lp_demo'                                                     # name of the fake robot package
SWITCH = {'merge': True, 'required': ['ENV', 'MAP'], 'common_file': 'skill_configs.json'}
TASKS = {'GRIP_CONFIGS': {'force': 1, 'speed': 1, 'pads': [1, 2]}}   # a value computed in Python
COMMON = {'GRIP_CONFIGS': {'force': 5, 'speed': 1, 'pads': [1, 2, 3]},
          'ARM_CONFIGS': {'reach': 0.5, 'tool': {'a': 1}}}
LAB1 = {'GRIP_CONFIGS': {'force': 8, 'speed': None, 'pads': [9]}, 'ARM_CONFIGS': {'tool': {'b': 2}}}
LAB2 = {'ENV': {'places': ['kitchen']}}                              # lab2 sets only the required group
BAD = []                                                            # every case that did not match


def check(title, prediction, result):
    """Print one case: prediction, result and whether they match."""
    ok = prediction == result
    BAD.extend([] if ok else [title])
    print(f'[{title}]\n  prediction: {prediction}\n  result    : {result}\n  -> {"OK" if ok else "WRONG"}')


def write(path, data):
    """Write a JSON file, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def install_fake_package():
    """A fake robot package whose tasks module holds TASKS and the CONFIG_LAYERS switch."""
    tasks = types.SimpleNamespace(CONFIG_LAYERS=copy.deepcopy(SWITCH), **copy.deepcopy(TASKS))
    for name, mod in ((PKG, types.ModuleType(PKG)), (f'{PKG}.configs', types.ModuleType('c')),
                      (f'{PKG}.configs.tasks', tasks)):
        sys.modules[name] = mod


def make_client(cm):
    """A fake HTTP client over the configs router; `current()` answers a namespace holding cm."""
    configs_api.current = lambda: types.SimpleNamespace(cm=cm)
    app = FastAPI()
    app.include_router(configs_api.router)
    return TestClient(app)


def pure_rules():
    """Part 1: the pure function merge_keys, no files at all."""
    base = {'a': {'x': 1, 'y': 2}, 'b': [1, 2], 'c': 3}
    check('merge_keys: replace whole, null deletes', {'a': {'x': 9}, 'c': 3, 'd': 4},
          L.merge_keys(base, {'a': {'x': 9}, 'b': None, 'd': 4}))


def two_layers(root):
    """Part 2: the real ConfigManager merging the common file with the site file of lab1."""
    write(root / 'skill_configs.json', COMMON)
    write(root / 'locs' / 'lab1' / 'skill_configs_override.json', LAB1)
    cm = ConfigManager(root / 'locs' / 'lab1', PKG, common_dir=root)
    cm.load_saved()
    check('GRIP_CONFIGS = common + lab1 (force replaced, speed deleted, pads replaced whole)',
          {'force': 8, 'pads': [9]}, cm.get('GRIP_CONFIGS'))
    check('ARM_CONFIGS: nested dict is replaced, not merged', {'reach': 0.5, 'tool': {'b': 2}}, cm.get('ARM_CONFIGS'))
    check('ENV (required) is missing at lab1, falls back to tasks value (None here)', (None, ['ENV', 'MAP']),
          (cm.get('ENV'), L.missing_required(cm.layers(), cm._overrides)))
    check('a group nobody defines', None, cm.get('NOPE_CONFIGS'))
    return cm


def through_api(root, cm):
    """Part 3: the same layers seen through the routes."""
    client = make_client(cm)
    body = client.get('/skill-configs/layers').json()
    check('GET /skill-configs/layers: missing and shadowed',
          (['ENV', 'MAP'], {'GRIP_CONFIGS': ['force', 'speed', 'pads'], 'ARM_CONFIGS': ['tool']}),
          (body['missing'], body['shadowed']))
    write(root / 'locs' / 'lab2' / 'skill_configs_override.json', LAB2)
    check('impact of GRIP_CONFIGS: lab1 overrides, lab2 inherits',
          {'inheriting_sites': ['lab2'], 'overriding_sites': ['lab1']},
          client.get('/skill-configs/common/GRIP_CONFIGS/impact').json())
    check('impact of a required group: HTTP 400', 400, client.get('/skill-configs/common/ENV/impact').status_code)
    check('impact of an unknown group: HTTP 404', 404, client.get('/skill-configs/common/NOPE/impact').status_code)
    r = client.put('/skill-configs/common/GRIP_CONFIGS', json={'value': {'force': 6, 'speed': 2}})
    check('PUT common GRIP_CONFIGS answers ok', (200, True), (r.status_code, r.json()['ok']))
    check('lab1 after the common change (lab1 still overrides force and deletes speed)',
          {'force': 8}, cm.get('GRIP_CONFIGS'))
    r = client.delete('/skill-configs/site/GRIP_CONFIGS')
    check('DELETE site group: lab1 falls back to the common value', {'force': 6, 'speed': 2}, r.json()['value'])
    check('PUT common on a required group: HTTP 400', 400,
          client.put('/skill-configs/common/ENV', json={'value': {}}).status_code)
    return client


def read_only(root, client):
    """Part 4: a common file this process cannot write answers 403 and nothing is written."""
    path = root / 'skill_configs.json'
    before = path.read_text()
    os.chmod(path, 0o444)
    try:
        view = client.get('/skill-configs/layers').json()['common_readonly']
        r = client.put('/skill-configs/common/GRIP_CONFIGS', json={'value': {'force': 1}})
        check('read-only common file', (True, 403, True), (view, r.status_code, path.read_text() == before))
    finally:
        os.chmod(path, 0o644)                                       # let the temp folder be cleaned


def main():
    """Run the four parts in a temp folder."""
    install_fake_package()
    pure_rules()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        cm = two_layers(root)
        client = through_api(root, cm)
        read_only(root, client)
    print('\nALL AS PREDICTED' if not BAD else f'\nWRONG predictions: {BAD}')


if __name__ == '__main__':
    main()

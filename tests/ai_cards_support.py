"""Fakes for the AI role card tests (docs/ai_cards.md): a robot package declaring AI_CARDS and AI servers that are
plain Python objects. Nothing goes over a network."""

import json
import sys
import types

from robot_agent import state as state_mod
from robot_agent.connect import pool as pool_mod
from robot_agent.core.device_manager import DeviceManager

PKG = 'cardbot'
LLM = 'http://fake-llm:1'
LLM2 = 'http://fake-llm-2:1'
VISION = 'http://fake-vision:2'
VISION2 = 'http://fake-vision-2:2'
VOICE = 'http://fake-voice:3'
VLA = 'http://fake-vla:4'


class Reply:
    def __init__(self, data=None, status=200):
        self.data, self.status_code, self.text = data if data is not None else {}, status, ''

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f'HTTP {self.status_code}', response=self)

    def json(self):
        return self.data


class Servers:
    """Every fake server: what was asked of it, and which urls are broken."""

    def __init__(self):
        self.calls = []                 # (what, url, model)
        self.broken = set()

    def check(self, url):
        if any(url.startswith(b) for b in self.broken):
            import requests
            raise requests.ConnectionError('down')

    def post(self, url, json=None, timeout=None, **_):
        self.calls.append(('post', url, (json or {}).get('model')))
        self.check(url)
        return Reply({'message': {'content': f'answer of {url}'}, 'sent': json})

    def get(self, url, **_):
        self.calls.append(('get', url, None))
        self.check(url)
        return Reply({'models': [], 'data': []})

    def client(self, pool, server):
        servers, url = self, server.get('url', '')            # a cloud line may name no url
        if pool.kind in ('vlms', 'vlas'):
            return types.SimpleNamespace(post=servers.post, close=lambda: None)

        class Client:
            def predict(self, model, image, **kw):
                servers.calls.append(('predict', url, model))
                servers.check(url)
                return {'url': url, 'model': model, **kw}

            def transcribe(self, audio, **_):
                servers.calls.append(('transcribe', url, server.get('model')))
                servers.check(url)
                return f'heard by {url}'

            def close(self):
                pass
        return Client()


def install_servers(monkeypatch) -> Servers:
    fake = Servers()
    monkeypatch.setattr(pool_mod.requests, 'post', fake.post)
    monkeypatch.setattr(pool_mod.requests, 'get', fake.get)
    monkeypatch.setattr(pool_mod.ServerPool, '_make_client', lambda pool, s: fake.client(pool, s))
    monkeypatch.setattr(pool_mod, '_tcp_check', lambda url: None)
    return fake


def declare(monkeypatch, cards):
    """Install the robot package ``cardbot`` whose configs/tasks.py holds ``AI_CARDS = cards``."""
    for name in (PKG, f'{PKG}.configs', f'{PKG}.configs.tasks'):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    if cards is not None:
        sys.modules[f'{PKG}.configs.tasks'].AI_CARDS = cards


def llm_item(cid, url=LLM, model='chat-a', active=False, name='llama'):
    return {'type': 'llm', 'name': cid, 'config': {'name': name, 'agent_name': cid, 'url': url, 'model': model,
                                                    'is_active': active, 'num_ctx': 8192}}


def card_item(cid, kind, *servers, **config):
    return {'type': kind, 'name': cid, 'config': {'agent_name': cid, 'servers': list(servers), **config}}


def location(tmp_path, items=None, override=None):
    if items is not None:
        (tmp_path / 'connections.json').write_text(json.dumps(items))
    if override is not None:
        (tmp_path / 'skill_configs_override.json').write_text(json.dumps(override))
    return tmp_path


def start(monkeypatch, path, robot_pkg=PKG, llm_cfg=None) -> DeviceManager:
    """One start of the robot on the location ``path``; the manager becomes ``current().dm``."""
    dm = DeviceManager(path, robot_pkg=robot_pkg)
    dm.load_saved()
    ua = types.SimpleNamespace(_llm_cfg=llm_cfg or {})
    monkeypatch.setattr(state_mod, 'current', lambda: types.SimpleNamespace(dm=dm, ua=ua, robot_pkg=robot_pkg))
    return dm


def saved(path) -> dict:
    return {c['config'].get('agent_name') or c['name']: c for c in json.loads((path / 'connections.json').read_text())}

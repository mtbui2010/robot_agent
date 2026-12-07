"""Real run of core/warmup.py on FAKE servers (docs/explain/23_warmup.md). No network, no ROS, no LLM server.

Usage (from the repo root): python docs/explain/tools/warmup_demo.py
"""
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))                                   # this checkout first

import robot_agent.state as state_mod  # noqa: E402
from robot_agent.connect import pool as pool_mod  # noqa: E402
from robot_agent.core import warmup  # noqa: E402

CALLS = []                                  # what the fake servers were asked: (what, url, model)
BROKEN = set()                              # urls or model names that fail


class Reply:
    """A fake HTTP reply: 200 or an error."""

    def __init__(self, status=200):
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f'HTTP {self.status}')


def fake_post(url, json=None, timeout=None, **_):
    """Fake requests.post: record the call, fail when the url or model is in BROKEN."""
    model = (json or {}).get('model')
    CALLS.append(('post', url, model))
    base = url.split('/api/')[0].split('/v1/')[0]
    return Reply(500 if base in BROKEN or model in BROKEN else 200)


def fake_client(pool, server):
    """A fake vision / voice client for one line."""
    url = server['url']

    class Client:
        def predict(self, model, image, **_):
            CALLS.append(('predict', url, model))
            if url in BROKEN or model in BROKEN:
                raise RuntimeError(f'no model {model}')

        def transcribe(self, audio, **_):
            CALLS.append(('transcribe', url, server.get('model')))
            if url in BROKEN:
                raise RuntimeError('voice down')
    return Client()


class Devices:
    """The part of DeviceManager the warm-up reads (as in tests/test_core_warmup.py)."""

    cards_on = True

    def __init__(self, pools):
        self._pools = list(pools)

    def pools(self):
        return [(p.kind, p.cid, p) for p in self._pools]

    def resolve_id(self, name):
        return name


def card(cid, kind, *lines):
    """One card = one pool of lines."""
    return pool_mod.make_pool(cid, kind, pool_mod.normalize_servers(kind, [dict(s) for s in lines]))


def robot(*pools, cards_on=True):
    """Install a fake running robot with these pools."""
    devices = Devices(pools)
    devices.cards_on = cards_on
    state_mod.current = lambda: types.SimpleNamespace(dm=devices)


def cards():
    """The same four cards every scene: a model server, a detector with a reserve line, an ear, a policy."""
    return (card('llm', 'vlms', {'provider': 'ollama', 'url': 'http://fake-llm:1', 'model': 'llm-model'}),
            card('detector', 'visions', {'url': 'http://fake-vision:2', 'model': 'det-a'},
                 {'url': 'http://fake-vision-2:2', 'model': 'det-b'}),
            card('stt', 'voices', {'url': 'http://fake-voice:3', 'model': 'ear'}),
            card('policy', 'vlas', {'url': 'http://fake-vla:4', 'model': 'pol-a'}))


def show(title, result):
    """Print the calls the fakes got and the result, without the seconds (they change between runs)."""
    for kind in result['kinds'].values():
        for row in kind['servers']:
            row['sec'] = 0.0
    print(f'--- {title}')
    print('calls :', sorted(c[0] + ' ' + c[1].split('//')[1] + ' ' + str(c[2]) for c in CALLS))
    print('result:', json.dumps(result, ensure_ascii=False, sort_keys=True))
    CALLS.clear()


def main():
    pool_mod.requests.post = fake_post                          # the only things that would touch a network
    pool_mod.requests.get = lambda *a, **k: Reply()
    pool_mod.ServerPool._make_client = fake_client

    robot(*cards())
    show('A default call', warmup.warmup_servers())
    show('B kinds + all_lines', warmup.warmup_servers(kinds='visions, vlas', all_lines=True))
    show('C cards by name', warmup.warmup_servers(cards='stt'))

    BROKEN.add('det-a')
    robot(*cards())
    show('D main line fails, reserve works (all_lines)', warmup.warmup_servers(kinds='visions', all_lines=True))
    BROKEN.add('det-b')
    robot(*cards())
    show('E both lines fail', warmup.warmup_servers(kinds='visions', all_lines=True))
    BROKEN.clear()

    robot(card('visionserve', 'visions', {'url': 'http://fake-vision:2'}))
    show('F vision line without a model', warmup.warmup_servers(kinds='visions'))
    robot(*cards())
    show('G unknown kind', warmup.warmup_servers(kinds='audio'))
    show('H unknown card', warmup.warmup_servers(cards='nothing'))


if __name__ == '__main__':
    main()

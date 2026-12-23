"""examples/remote_control.py with a stand-in for the network: what it sends, and how it reads the end of a run."""
import importlib.util
import io
import json
import sys
import types
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('remote_control', Path(__file__).parents[1] / 'examples' / 'remote_control.py')
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

ROBOT = 'robot:8210'


@pytest.fixture
def sent(monkeypatch):
    """(method, path, body) of every request; GET /skills answers two names, a skill called `bad` fails."""
    seen = []

    def urlopen(request, timeout):
        path = request.full_url.removeprefix(f'http://{ROBOT}')
        seen.append((request.get_method(), path, json.loads(request.data) if request.data else None))
        answer = [{'name': 'b'}, {'name': 'a'}] if path == '/skills' else {'isdone': path != '/skill/bad'}
        return io.BytesIO(json.dumps(answer).encode())

    monkeypatch.setattr(demo.urllib.request, 'urlopen', urlopen)
    return seen


def test_without_a_choice_it_only_reads(sent, capsys):
    assert demo.main(['--robot', ROBOT]) == 0
    assert json.loads(capsys.readouterr().out) == ['a', 'b']
    assert sent == [('GET', '/skills', None)]


def test_skill_check_and_cancel(sent):
    assert demo.main(['--robot', ROBOT, '--skill', 'movel', 'arm=left', 'dz=0.05']) == 0
    assert demo.main(['--robot', ROBOT, '--check', 'x::1']) == 0
    assert demo.main(['--robot', ROBOT, '--cancel']) == 0
    assert demo.main(['--robot', ROBOT, '--skill', 'bad']) == 1
    assert sent[:3] == [('POST', '/skill/movel', {'arm': 'left', 'dz': 0.05}), ('POST', '/plan/check', {'plan': 'x::1'}),
                        ('POST', '/agent/cancel', {})]


@pytest.mark.parametrize('last, ok', [({'event': 'done', 'success': True}, True), ({'event': 'done', 'success': False}, False),
                                      ({'event': 'refused', 'reason': 'busy'}, False), ({'event': 'error', 'msg': 'x'}, False)])
def test_run_plan_sends_the_plan_as_written_and_reads_the_end(monkeypatch, last, ok):
    first = []

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def send(self, text):
            first.append(json.loads(text))

        def __iter__(self):
            return iter([json.dumps({'event': 'status', 'msg': 'running'}), json.dumps(last)])

    client = types.SimpleNamespace(connect=lambda url, max_size: Socket())
    monkeypatch.setitem(sys.modules, 'websockets.sync.client', client)
    assert demo.run_plan(ROBOT, ' a::1\nb::2 ', show=lambda line: None) is ok
    assert first == [{'prompt': 'a::1\nb::2', 'direct': True, 'busy': 'refuse'}]

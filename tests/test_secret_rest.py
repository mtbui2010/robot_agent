"""Secrets in url queries, echoed errors, the access log and per-call headers (docs/secrets.md). Fake servers listen on
random loopback ports; every secret here is made up."""
import json
import logging
import socket
import threading
import time
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

import pytest
import requests

from robot_agent.connect import access_log
from robot_agent.connect.http.client import HttpClient
from robot_agent.connect.keyed import without_redirect
from robot_agent.connect.safe_url import backslash_refusal, hide_in_text, url_identity
from robot_agent.core.http_skill import call_http_skill
from robot_agent.core.secret_keep import keep, keep_skill, lost_secrets
from robot_agent.core.secret_views import connection_view, hide, secret_values, skill_view
from robot_agent.core.typed_echo import without_typed

QKEY = 'qk-made-up-0123456789'
HDR = 'hdr-made-up-9876543210'


_CONNECT = (socket.create_connection, socket.socket.connect)          # the real ones, before any test patches them


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """This file only: connections to the loopback servers it starts are allowed, nothing else."""
    create, connect = _CONNECT

    def loopback(address):
        assert address[0] in ('127.0.0.1', 'localhost'), f'network access in a unit test: {address}'

    def checked_create(address, *a, **k):
        loopback(address)
        return create(address, *a, **k)

    def checked_connect(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            loopback(address)
        return connect(sock, address)
    monkeypatch.setattr(socket, 'create_connection', checked_create)
    monkeypatch.setattr(socket.socket, 'connect', checked_connect)


class _Server:
    """A loopback server: ``reply(handler)`` answers (status, headers, body); ``seen`` holds (path, headers)."""

    def __init__(self, reply):
        seen = self.seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_ANY(self):
                self.rfile.read(int(self.headers.get('Content-Length') or 0))
                seen.append((self.path, dict(self.headers)))
                status, headers, body = reply(self)
                data = body.encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                if self.command != 'HEAD':
                    self.wfile.write(data)
            do_GET = do_POST = do_HEAD = do_ANY

            def log_message(self, *_):
                pass

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.httpd.server_address[1]}'
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


@pytest.fixture
def serve():
    servers = []

    def start(reply=lambda h: (200, {}, '{"isdone": true}')):
        servers.append(_Server(reply))
        return servers[-1]

    yield start
    for server in servers:
        server.httpd.shutdown()
        server.httpd.server_close()


def _echo(status):
    """Answers with every request header and the path it was sent."""
    return lambda h: (status, {}, json.dumps({'isdone': False, 'error': 'bad', 'sent': dict(h.headers), 'at': h.path}))


# ── (1) secrets in a url query ───────────────────────────────────────────────

@pytest.mark.parametrize('name', ['api_key', 'apikey', 'token', 'key', 'sig', 'signature', 'access_token',
                                  'client_secret', 'password', 'auth', 'X-Amz-Signature', 'api%5Fkey'])
def test_a_query_secret_is_hidden_from_answers_and_texts(name):
    url = f'http://srv:1/run?model=a&{name}={QKEY}'
    shown, names = hide({'url': url})
    assert shown == {'url': 'http://srv:1/run?model=a'} and names == ['url.query']
    assert QKEY not in hide_in_text(f'GET {url} failed')
    assert QKEY not in hide_in_text(f'Max retries exceeded with url: /run?{name}={QKEY} (refused)')
    assert QKEY in secret_values({'url': url})


def test_ordinary_query_parameters_stay():
    url = 'http://srv/run?model=a&max_tokens=5&monkey=2'
    assert hide({'url': url}) == ({'url': url}, [])
    assert hide_in_text(url) == url


def test_an_address_without_a_scheme_and_a_path_are_read_too():
    assert hide({'host': f'srv:1/x?key={QKEY}'})[0] == {'host': 'srv:1/x'}
    assert hide({'path': f'/ws?token={QKEY}'})[0] == {'path': '/ws'}


def test_listings_of_connections_and_skills_hold_no_query_secret():
    url = f'http://srv/x?api_key={QKEY}'
    view = connection_view({'id': 'a', 'name': url, 'config': {'url': url, 'servers': [{'url': url}]},
                            'error': f'no answer for {url}', 'servers': [{'error': f'key {QKEY} refused'}]})
    skill = skill_view({'name': 's', 'url': url, 'headers': {}})
    assert QKEY not in json.dumps([view, skill])
    assert view['secrets_set'] == ['url.query', 'servers.0.url.query']


def test_saving_the_shown_url_keeps_the_query_secret_and_clear_removes_it():
    stored = {'url': f'http://srv/x?api_key={QKEY}&m=1', 'token': 'stored-token'}
    assert keep({'url': 'http://srv/x?m=1'}, stored) == stored
    assert keep({'url': 'http://srv/x?m=1&api_key='}, stored) == stored
    cleared = keep({'url': 'http://srv/x?m=1'}, stored, ['url.query'])
    assert cleared == {'url': 'http://srv/x?m=1', 'token': 'stored-token'}
    typed = keep({'url': 'http://srv/x?m=1&api_key=newer-key'}, stored)
    assert typed['url'].endswith('api_key=newer-key') and typed['token'] == 'stored-token'


def test_a_changed_server_drops_the_query_secret():
    stored = {'url': f'http://srv/x?api_key={QKEY}'}
    moved = keep({'url': 'http://other/x'}, stored)
    assert moved == {'url': 'http://other/x'} and lost_secrets(stored, moved) == ['url.query']
    assert url_identity(stored['url']) == url_identity('http://srv/x')
    assert keep_skill('http://srv/x', None, stored['url'], {})[0] == stored['url']
    assert keep_skill('http://other/x', None, stored['url'], {})[0] == 'http://other/x'


def test_a_backslash_url_with_a_query_secret_is_refused():
    assert backslash_refusal(f'http://other\\x/?token={QKEY}', False)


def test_a_typed_url_is_not_repeated():
    typed = {'url': f'http://srv/x?sig={QKEY}'}
    assert QKEY not in without_typed(f'the signature {QKEY} of http://srv/x is wrong', typed)


def test_a_query_secret_keeps_redirects_on_the_server(serve):
    other = serve()
    first = serve(lambda h: (302, {'Location': f'{other.url}/there'}, ''))
    client = HttpClient(url='')
    assert client.send({}, url=f'{first.url}/x?token={QKEY}') is None
    assert other.seen == []


def test_log_lines_hold_no_url_secret(tmp_path):
    from robot_agent.logging_config import SafeFormatter
    record = logging.LogRecord('robot_agent', logging.INFO, __file__, 1, 'called %s', (f'http://s/?key={QKEY}',), None)
    assert QKEY not in SafeFormatter('%(message)s').format(record)


# ── (2) a server that echoes what it was sent ────────────────────────────────

def test_http_client_prints_no_echoed_header(serve, capsys):
    server = serve(lambda h: (401, {}, json.dumps(dict(h.headers))))
    client = HttpClient(url=f'{server.url}/x', headers={'X-Api-Key': HDR}, token=QKEY)
    assert client.send({}, headers={'X-Extra': 'per-call-secret-1'}) is None
    out = capsys.readouterr().out
    assert HDR not in out and QKEY not in out and 'per-call-secret-1' not in out


def test_infer_array_error_holds_no_echo(serve):
    pytest.importorskip('numpy')
    import numpy as np
    server = serve(_echo(403))
    client = HttpClient(url=f'{server.url}/x?api_key={QKEY}', headers={'X-Api-Key': HDR})
    with pytest.raises(requests.HTTPError) as caught:
        client.infer_array(np.zeros((2, 2, 3), dtype=np.uint8))
    error = caught.value
    text = f'{error} {error.response.text} {error.response.url} {error.response.reason}'
    assert HDR not in text and QKEY not in text and error.response.status_code == 403


def test_infer_array_connection_error_holds_no_query_secret():
    pytest.importorskip('numpy')
    import numpy as np
    client = HttpClient(url='')
    with pytest.raises(requests.ConnectionError) as caught:
        client.infer_array(np.zeros((2, 2, 3), dtype=np.uint8), url=f'http://127.0.0.1:1/x?token={QKEY}')
    assert QKEY not in str(caught.value)


@pytest.mark.parametrize('status', [200, 400, 500])
def test_an_error_answer_to_a_client_holds_no_echo(serve, status):
    server = serve(_echo(status))
    client = HttpClient(url=f'{server.url}/x', headers={'X-Api-Key': HDR}, token=QKEY)
    answer = json.dumps(client.send({}))
    assert HDR not in answer and QKEY not in answer


def _skill(url, headers):
    return types.SimpleNamespace(name='s', url=url, headers=headers, method='POST', timeout=5.0)


@pytest.mark.parametrize('status', [200, 401])
def test_a_skill_result_and_log_hold_no_echo(serve, status, caplog, monkeypatch):
    monkeypatch.setenv('ROBOT_AGENT_DEBUG_RESPONSE', '1')
    server = serve(_echo(status))
    skill = _skill(f'{server.url}/x?key={QKEY}', {'Authorization': f'Bearer {HDR}'})
    access_log.install()
    caplog.set_level(logging.DEBUG)
    result = json.dumps(call_http_skill(skill, 's', {}))
    assert HDR not in result + caplog.text and QKEY not in result + caplog.text


def test_a_successful_answer_is_unchanged(serve):
    server = serve(lambda h: (200, {}, json.dumps({'isdone': True, 'room': 'kitchen'})))
    assert call_http_skill(_skill(server.url, {'X-Zone': 'kitchen'}), 's', {}) == {'isdone': True, 'room': 'kitchen'}


def test_a_keyed_cloud_request_gets_a_cleaned_error(serve):
    server = serve(_echo(401))
    reply = without_redirect(requests.get, f'{server.url}/v1/models', headers={'x-api-key': 'abc12'}, timeout=5)
    assert 'abc12' not in reply.text and reply.status_code == 401


def test_a_pool_error_holds_no_query_secret(serve):
    from robot_agent.connect import pool
    server = serve(lambda h: (500, {}, f'bad key {QKEY}'))
    p = pool.make_pool('c', 'vlas', [{'url': f'{server.url}/?token={QKEY}'}], 60)
    with pytest.raises(pool.PoolError) as caught:
        p.call(lambda i, session: pool.vla_post(p.servers[i], session, '', {}))
    assert QKEY not in str(caught.value) + json.dumps(p.status())


def test_a_label_without_a_scheme_has_no_query_secret():
    from robot_agent.connect.pool import server_label
    assert QKEY not in server_label('visions', {'url': f'srv:1/x?key={QKEY}'})


def test_an_unsendable_header_value_is_not_quoted(capsys):
    client = HttpClient(url='')
    assert client.send({}, url='http://127.0.0.1:1/', headers={'X-Api-Key': f'{HDR}\n'}) is None
    assert HDR not in capsys.readouterr().out


# ── (3) the web access log ───────────────────────────────────────────────────

class _Lines(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


def test_the_access_log_of_a_real_server_has_no_query_or_url_secret():
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI()

    @app.get('/{path:path}')
    def anything(path: str):
        return {}

    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level='info'))
    access_log.install()                          # the filters outlive the logging set-up of uvicorn
    seen = _Lines()
    logger = logging.getLogger('uvicorn.access')
    logger.addHandler(seen)
    logger.setLevel(logging.INFO)
    thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()
    try:
        while not server.started:
            time.sleep(0.02)
        base = f'http://127.0.0.1:{sock.getsockname()[1]}'
        in_path = quote(f'http://u:{HDR}@s/x?key={QKEY}', safe='')
        requests.get(f'{base}/ai/models?url={quote("http://s/?k=1", safe="")}&api_key={QKEY}',
                     headers={'Authorization': f'Bearer {HDR}'}, timeout=5)
        requests.get(f'{base}/connects/{in_path}', timeout=5)
        for _ in range(100):
            if len(seen.lines) >= 2:
                break
            time.sleep(0.02)
    finally:
        server.should_exit = True
        thread.join(5)
        logger.removeHandler(seen)
    text = '\n'.join(seen.lines)
    assert len(seen.lines) >= 2 and '/ai/models?<hidden>' in text and '/connects/' in text
    assert QKEY not in text and HDR not in text


def test_websocket_trace_and_wire_lines_are_cleaned():
    access_log.install()
    seen = _Lines()
    names = ('uvicorn.error', 'uvicorn.asgi', 'urllib3.connectionpool')
    loggers = [logging.getLogger(name) for name in names]
    levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.addHandler(seen)
        logger.setLevel(1)
    try:
        loggers[0].info('%s - "WebSocket %s" [accepted]', '1.2.3.4', f'/ws?token={QKEY}')
        loggers[0].debug('< %s: %s', 'Authorization', f'Bearer {HDR}')
        loggers[1].log(5, 'Started scope=%s', {'path': '/x', 'query_string': f'k={QKEY}'.encode(),
                                                  'headers': [(b'authorization', HDR.encode())]})
        loggers[2].warning('Retrying after error: %s', f'/x?api_key={QKEY}')
    finally:
        for logger, level in zip(loggers, levels):
            logger.removeHandler(seen)
            logger.setLevel(level)
    text = '\n'.join(seen.lines)
    assert 'WebSocket /ws?<hidden>' in text and QKEY not in text and HDR not in text


def test_the_logging_set_up_of_every_robot_installs_the_filters(tmp_path, monkeypatch):
    from robot_agent import logging_config
    called = []
    monkeypatch.setattr(logging_config, '_INITIALIZED', False)
    monkeypatch.setattr(access_log, 'install', lambda: called.append(True))
    root = logging.getLogger('robot_agent')
    before = root.handlers[:], root.level, root.propagate
    try:
        logging_config.setup_logging(tmp_path)
        assert called == [True]
    finally:
        for handler in root.handlers:
            handler.close()
        root.handlers[:], root.level, root.propagate = before


# ── (4) per-call headers ─────────────────────────────────────────────────────

@pytest.mark.parametrize('call', [{'headers': {'X-Api-Key': HDR}}, {'auth': ('u', HDR)}, {'cookies': {'s': HDR}}])
def test_per_call_secrets_are_not_redirected_elsewhere(serve, call):
    other = serve()
    first = serve(lambda h: (307, {'Location': f'{other.url}/there'}, ''))
    client = HttpClient(url='')
    assert client.send({}, url=f'{first.url}/x', **call) is None
    assert other.seen == []


def test_per_call_headers_follow_a_redirect_on_the_same_server(serve):
    server = serve(lambda h: (307, {'Location': '/b'}, '') if h.path == '/a' else (200, {}, '{"isdone": true}'))
    client = HttpClient(url=f'{server.url}/a')
    assert client.send({}, headers={'X-Api-Key': HDR}) == {'isdone': True}
    assert server.seen[-1][1]['X-Api-Key'] == HDR


def test_a_call_without_secrets_follows_any_redirect_as_before(serve):
    other = serve()
    first = serve(lambda h: (307, {'Location': f'{other.url}/there'}, ''))
    assert HttpClient(url=f'{first.url}/x').send({}) == {'isdone': True}


# ── SDK clients ──────────────────────────────────────────────────────────────

def test_an_sdk_error_that_quotes_the_key_is_cleaned():
    from robot_agent.connect.echo import without_key

    class SdkError(Exception):
        pass

    with pytest.raises(RuntimeError) as caught:
        with without_key(HDR):
            raise SdkError(f'Incorrect API key provided: {HDR}')
    assert HDR not in str(caught.value) and caught.value.__suppress_context__
    with pytest.raises(SdkError):
        with without_key(HDR):
            raise SdkError('server is down')


# ── review follow-ups ────────────────────────────────────────────────────────

def test_a_scheme_less_url_in_a_list_keeps_its_query_secret_on_save_back():
    stored = {'urls': [f'srv:1/x?key={QKEY}'], 'a': {'hosts': [[f'srv:2?token={QKEY}']]}}
    shown = hide(stored)[0]
    assert QKEY not in json.dumps(shown)
    assert keep(shown, stored) == stored
    assert keep(shown, stored, ['urls.0.query'])['urls'] == ['srv:1/x']


def test_a_secret_in_params_is_not_redirected_elsewhere(serve, capsys):
    other = serve()
    first = serve(lambda h: (307, {'Location': f'{other.url}/there'}, ''))
    client = HttpClient(url='')
    assert client.send({}, url=f'{first.url}/x', params={'api_key': QKEY}) is None
    assert other.seen == [] and QKEY not in capsys.readouterr().out


def test_bytes_list_and_argumentless_log_lines_are_cleaned():
    access_log.install()
    seen = _Lines()
    logger = logging.getLogger('uvicorn.error')
    level = logger.level
    logger.addHandler(seen)
    logger.setLevel(1)
    try:
        logger.info('path %s', f'/x?k={QKEY}'.encode())
        logger.info('paths %s', [f'/x?k={QKEY}', (b'authorization', HDR.encode())])
        logger.info(f'GET /x?other={QKEY} from http://u:{HDR}@s/')
        logger.warning(RuntimeError(f'failed: /x?api_key={QKEY}'))
        logger.info('ready? yes')
    finally:
        logger.removeHandler(seen)
        logger.setLevel(level)
    text = '\n'.join(seen.lines)
    assert QKEY not in text and HDR not in text and 'ready? yes' in text

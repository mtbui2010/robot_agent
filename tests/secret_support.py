"""Fakes for the secret-guard tests: only the transport of ``requests`` is faked, so headers, urls and redirect
handling are what really runs. Every value here is made up."""

import types

import requests

TOKEN = 'tok-made-up-0123456789'
HEADER = 'hdr-made-up-9876543210'
PASSWORD = 'pw-made-up-5555'


class Wire:
    """What was sent: ``sent`` holds (url, headers). ``redirects`` maps a url prefix to (status, Location)."""

    def __init__(self):
        self.sent = []
        self.redirects = {}

    def install(self, monkeypatch):
        monkeypatch.setattr(requests.adapters.HTTPAdapter, 'send', lambda adapter, request, **_: self._answer(request))
        return self

    def _answer(self, request):
        self.sent.append((request.url, dict(request.headers)))
        reply = requests.Response()
        reply.url, reply.request, reply.status_code = request.url, request, 200
        reply._content, reply._content_consumed = b'{"isdone": true}', True
        for prefix, (status, location) in self.redirects.items():
            if request.url.startswith(prefix):
                reply.status_code = status
                reply.headers['Location'] = location
        return reply

    def urls(self):
        return [url for url, _ in self.sent]


def client_of(monkeypatch, module, **state):
    """A TestClient of one api module whose ``current()`` is a namespace of *state*."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setattr(module, 'current', lambda: types.SimpleNamespace(**state))
    app = FastAPI()
    app.include_router(module.router)
    return TestClient(app)

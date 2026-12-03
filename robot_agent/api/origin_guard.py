"""ASGI middleware: every state-changing request and every websocket asks ``trusted_dashboards.refusal`` first.

Guarded by default: a route added later needs no code. Only the routes named in ``open_routes`` (stopping, and read-only
websockets) are left open. CORS does not protect websockets, and a form POST needs no preflight, so the check is here on the
server. robot_fleet holds an identical copy.
"""
import json
import re

from .trusted_dashboards import refusal

SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')     # reading: unchanged by this guard
WEBSOCKET = 'WEBSOCKET'                       # the "method" of a websocket in open_routes


def _values(scope, name: bytes) -> list:
    return [value.decode('latin-1') for key, value in scope.get('headers', ()) if key.lower() == name]


async def _reply(send, status: int, headers: list, body: bytes = b'') -> None:
    await send({'type': 'http.response.start', 'status': status,
                'headers': headers + [(b'content-length', str(len(body)).encode())]})
    await send({'type': 'http.response.body', 'body': body})


class OriginGuard:
    """``entries()``: the list as it is now. ``open_routes``: ``(method, path pattern)`` pairs that stay open.

    ``answer_preflight``: for an app whose CORS refuses unknown pages, let the browser send the request anyway, so that the
    page can read the 403 with the make line (the request itself is still refused here). ``readable_path``: one GET that any
    page may read (it only says whether that page is allowed). ``where``: where the refusal says to run the make line.
    """

    def __init__(self, app, entries, open_routes=(), answer_preflight: bool = False, readable_path: str = '',
                 where: str = 'On the robot computer'):
        self.app, self.entries, self.where = app, entries, where
        self.open_routes = [(method, re.compile(pattern)) for method, pattern in open_routes]
        self.answer_preflight, self.readable_path = answer_preflight, readable_path

    def is_open(self, method: str, path: str) -> bool:
        return any(m == method and pattern.fullmatch(path) for m, pattern in self.open_routes)

    def _refusal(self, scope):
        client = scope.get('client') or ('', 0)
        origins, hosts = _values(scope, b'origin'), _values(scope, b'host')
        return refusal(origins, hosts, client[0], self.entries(), self.where)

    async def __call__(self, scope, receive, send):
        if scope['type'] not in ('http', 'websocket'):
            return await self.app(scope, receive, send)
        method = scope['method'] if scope['type'] == 'http' else WEBSOCKET
        if method == 'OPTIONS' and self.answer_preflight and await self._preflight(scope, send):
            return None
        if method in SAFE_METHODS and self.readable_path and scope['path'] == self.readable_path:
            return await self.app(scope, receive, self._readable(scope, send))
        if method in SAFE_METHODS or self.is_open(method, scope['path']):
            return await self.app(scope, receive, send)
        refused = self._refusal(scope)
        if refused is None:
            return await self.app(scope, receive, send)
        if method == WEBSOCKET:
            await receive()                                       # websocket.connect, then refuse the handshake
            return await send({'type': 'websocket.close', 'code': 1008})
        return await self._forbid(scope, send, *refused)

    async def _forbid(self, scope, send, reason: str, command: str):
        body = json.dumps({'detail': reason, 'command': command}).encode()
        headers = [(b'content-type', b'application/json'), (b'vary', b'Origin')]
        origins = _values(scope, b'origin')
        if len(origins) == 1:                                     # so the refused page can read why
            headers.append((b'access-control-allow-origin', origins[0].encode('latin-1')))
        await _reply(send, 403, headers, body)

    async def _preflight(self, scope, send) -> bool:
        """Answer the preflight of a page that will be refused; every other preflight goes on to CORS."""
        origins, wanted = _values(scope, b'origin'), _values(scope, b'access-control-request-method')
        if len(origins) != 1 or len(wanted) != 1 or wanted[0] in SAFE_METHODS or self._refusal(scope) is None:
            return False
        headers = [(b'access-control-allow-origin', origins[0].encode('latin-1')),
                   (b'access-control-allow-methods', wanted[0].encode('latin-1')), (b'vary', b'Origin')]
        asked = ','.join(_values(scope, b'access-control-request-headers'))
        if asked:
            headers.append((b'access-control-allow-headers', asked.encode('latin-1')))
        await _reply(send, 200, headers)
        return True

    def _readable(self, scope, send):
        origins = _values(scope, b'origin')

        async def add_header(message):
            if message['type'] == 'http.response.start' and len(origins) == 1:
                headers = list(message.get('headers', ()))
                if not any(key.lower() == b'access-control-allow-origin' for key, _ in headers):
                    headers.append((b'access-control-allow-origin', origins[0].encode('latin-1')))
                    message = {**message, 'headers': headers}
            await send(message)
        return add_header

"""ASGI middleware: every state-changing request and every websocket asks ``trusted_dashboards`` first.

Guarded by default: a route added later needs no code. ``open_routes`` (stopping, and read-only websockets) are left open to
every page and address, their preflight included, and so is a request whose body says it only stops (``open_when``).
``local_only`` routes (code, keys, settings) also need a caller on the machine itself. CORS does not protect websockets, and
a form POST needs no preflight, so the check is here on the server. robot_fleet holds an identical copy.
"""
import asyncio
import json
import re

from .trusted_dashboards import local_refusal, refusal

SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')     # reading: unchanged by this guard
WEBSOCKET = 'WEBSOCKET'                       # the "method" of a websocket in the rules
BODY_LIMIT = 65536                            # a larger body is never read to decide
# no real route has one, and routers disagree with rules about them (the router's ``$`` also matches before a final newline)
CONTROL_CHARACTER = re.compile(r'[\x00-\x1f\x7f-\x9f]')


def _route_path(scope) -> str:
    """The path as the router matches it: without the ``root_path`` of a server behind a prefix."""
    path, root = scope['path'], scope.get('root_path', '')
    inside = root and (path == root or path.startswith(root + '/'))
    return path[len(root):] if inside else path


def _values(scope, name: bytes) -> list:
    return [value.decode('latin-1') for key, value in scope.get('headers', ()) if key.lower() == name]


async def _reply(send, status: int, headers: list, body: bytes = b'') -> None:
    await send({'type': 'http.response.start', 'status': status,
                'headers': headers + [(b'content-length', str(len(body)).encode())]})
    await send({'type': 'http.response.body', 'body': body})


async def _peek(receive):
    """``(receive, body)``: the JSON body (None when too long or not JSON) and a ``receive`` that gives it again."""
    seen, size, more = [], 0, True
    while more and size <= BODY_LIMIT:
        message = await receive()
        seen.append(message)
        size += len(message.get('body', b''))
        more = message.get('type') == 'http.request' and message.get('more_body', False)

    async def again():
        return seen.pop(0) if seen else await receive()

    if size > BODY_LIMIT:
        return again, None
    try:
        return again, json.loads(b''.join(m.get('body', b'') for m in seen))
    except (ValueError, RecursionError):
        return again, None


def _says(body, wanted: dict) -> bool:
    """Does the JSON object hold exactly these literals (``true`` / ``false``, not look-alikes)?"""
    return isinstance(body, dict) and all(body.get(key) is value for key, value in wanted.items())


def _compiled(rules):
    # DOTALL: a %0A in a path must not make a rule miss a route that still matches it
    return [(rule[0], re.compile(rule[1], re.DOTALL), *rule[2:]) for rule in rules]


def _match(rules, method: str, path: str):
    return next((rule for rule in rules if rule[0] == method and rule[1].fullmatch(path)), None)


class OriginGuard:
    """``entries()``: the list as it is now. Rules are ``(method, path pattern)``; those of ``open_when`` / ``local_unless``
    add ``{key: literal}`` that the JSON body must hold.

    ``answer_preflight``: for an app whose CORS refuses unknown pages, let the browser send a request that will be refused, so
    that the page can read the 403 (the request itself is still refused here). ``readable_path``: one GET that any page may
    read (it only says whether that page is allowed). ``where`` / ``machine``: words of the refusals.
    """

    def __init__(self, app, entries, open_routes=(), answer_preflight: bool = False, readable_path: str = '',
                 where: str = 'On the robot computer', open_when=(), local_only=(), local_unless=(), admin_routes=(), admins=frozenset,
                 machine: str = 'the robot computer'):
        self.app, self.entries, self.where, self.machine = app, entries, where, machine
        self.open_routes, self.open_when = _compiled(open_routes), _compiled(open_when)
        self.local_only, self.local_unless = _compiled(local_only), _compiled(local_unless)
        self.admin_routes, self.admins = _compiled(admin_routes), admins  # local-only routes some computers may use
        self.answer_preflight, self.readable_path = answer_preflight, readable_path

    def is_open(self, method: str, path: str) -> bool:
        return _match(self.open_routes, method, path) is not None

    def is_local_only(self, method: str, path: str) -> bool:
        return _match(self.local_only, method, path) is not None

    def _refusal(self, scope, method: str):
        """``(reason, command, local_only)`` or None. Reads the list file: call it off the event loop."""
        client = (scope.get('client') or ('', 0))[0]
        route = _route_path(scope)
        if self.is_local_only(method, route) and not (_match(self.admin_routes, method, route) and client in self.admins()):
            refused = local_refusal(client, self.machine)
            if refused:
                return *refused, True
        refused = refusal(_values(scope, b'origin'), _values(scope, b'host'), client, self.entries(), self.where)
        return (*refused, False) if refused else None

    async def __call__(self, scope, receive, send):
        if scope['type'] not in ('http', 'websocket'):
            return await self.app(scope, receive, send)
        method = scope['method'] if scope['type'] == 'http' else WEBSOCKET
        path = _route_path(scope)
        if method == 'OPTIONS' and await self._preflight(scope, send):
            return None
        # judged before any rule, from every caller: such a path could miss a rule and still match a route
        if method not in SAFE_METHODS and CONTROL_CHARACTER.search(scope['path']):
            return await self._turn_away(scope, receive, send, method,
                                         'a path with a control character is refused', '', False)
        if method in SAFE_METHODS and self.readable_path and path == self.readable_path:
            return await self.app(scope, receive, self._readable(scope, send))
        if method in SAFE_METHODS:
            return await self.app(scope, receive, send)
        if self.is_open(method, path):                            # no list is read: a stop never waits
            return await self.app(scope, receive, self._readable(scope, send))
        stop, exception = _match(self.open_when, method, path), _match(self.local_unless, method, path)
        body = None
        if stop or exception:
            receive, body = await _peek(receive)
        if stop and _says(body, stop[2]):
            return await self.app(scope, receive, self._readable(scope, send))
        # an excepted request is judged like any command, not as local-only
        judged_as = 'POST-EXCEPTED' if exception and _says(body, exception[2]) else method
        refused = await asyncio.to_thread(self._refusal, scope, judged_as)
        if refused is None:
            return await self.app(scope, receive, send)
        return await self._turn_away(scope, receive, send, method, *refused)

    async def _turn_away(self, scope, receive, send, method: str, reason: str, command: str, local_only: bool):
        """Refuse before the app runs: a websocket is closed unopened, a request gets a 403."""
        if method == WEBSOCKET:
            await receive()                                       # websocket.connect, then refuse the handshake
            return await send({'type': 'websocket.close', 'code': 1008})
        return await self._forbid(scope, send, reason, command, local_only)

    async def _forbid(self, scope, send, reason: str, command: str, local_only: bool):
        body = json.dumps({'detail': reason, 'command': command, 'local_only': local_only}).encode()
        headers = [(b'content-type', b'application/json'), (b'vary', b'Origin')]
        origins = _values(scope, b'origin')
        if len(origins) == 1:                                     # so the refused page can read why
            headers.append((b'access-control-allow-origin', origins[0].encode('latin-1')))
        await _reply(send, 403, headers, body)

    async def _preflight(self, scope, send) -> bool:
        """Answer the preflight of a stop (any page), and with ``answer_preflight`` of a request that will be refused; every
        other preflight goes on to CORS."""
        origins, wanted = _values(scope, b'origin'), _values(scope, b'access-control-request-method')
        if len(origins) != 1 or len(wanted) != 1 or wanted[0] in SAFE_METHODS:
            return False
        path = _route_path(scope)
        stops = self.is_open(wanted[0], path) or _match(self.open_when, wanted[0], path) is not None
        if not stops and not (self.answer_preflight and await asyncio.to_thread(self._refusal, scope, wanted[0])):
            return False
        headers = [(b'access-control-allow-origin', origins[0].encode('latin-1')),
                   (b'access-control-allow-methods', wanted[0].encode('latin-1')), (b'vary', b'Origin')]
        asked = ','.join(_values(scope, b'access-control-request-headers'))
        if asked:
            headers.append((b'access-control-allow-headers', asked.encode('latin-1')))
        await _reply(send, 200, headers)
        return True

    def _readable(self, scope, send):
        """``send`` that lets the asking page read the answer when nothing inside did."""
        origins = _values(scope, b'origin')

        async def add_header(message):
            if message['type'] == 'http.response.start' and len(origins) == 1:
                headers = list(message.get('headers', ()))
                if not any(key.lower() == b'access-control-allow-origin' for key, _ in headers):
                    headers.append((b'access-control-allow-origin', origins[0].encode('latin-1')))
                    message = {**message, 'headers': headers}
            await send(message)
        return add_header

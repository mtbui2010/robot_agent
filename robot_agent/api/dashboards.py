"""Which dashboards may command this agent (docs/safety.md "Who may command").

    GET /robot/dashboards    {allowed, reason, command, dashboards}    is the asking page allowed? (read only)

``install(app)`` puts the guard in front of every route. The list is in a hand-edited, git-ignored file at the root of the
robot_agent checkout, which both the agent in a container and ``make api-*`` on the host see; no route writes it.
"""
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Request

from . import models as M
from .origin_guard import WEBSOCKET, OriginGuard
from .trusted_dashboards import describe, admin_addresses, read_list, refusal

INFO_PATH = '/robot/dashboards'
# What stays open to every page and address: stopping, and the sockets that only send data to the viewer.
OPEN_ROUTES = (
    ('POST', r'/robot/estop'),
    ('POST', r'/agent/cancel'),
    ('POST', r'/runs/[^/]+/cancel'),
    ('POST', r'/runs/[^/]+/pause'),       # only holds a running run between two steps; resume stays guarded
    (WEBSOCKET, r'/ws/events'),
    (WEBSOCKET, r'/ws/camera/.+'),
)
# switching teleop OFF is a stop too: open when the body says exactly that
OPEN_WHEN = (('POST', r'/teleop/[^/]+/enable', {'on': False}),)
# What can define code (a connect's run_func is executed, a skill names a function), keys or the robot's settings: only the
# robot computer itself, whatever the page or the list says.
LOCAL_ONLY = tuple((method, pattern) for methods, pattern in (
    (('POST', 'PUT', 'DELETE', 'PATCH'), r'/connects(/.*)?'),
    (('POST', 'PUT', 'DELETE', 'PATCH'), r'/ai(/.*)?'),               # the AI role cards: addresses and models
    (('POST', 'PUT', 'DELETE', 'PATCH'), r'/skills(/.*)?'),           # running a skill is /skill/<name>: not here
    (('POST', 'PUT', 'DELETE', 'PATCH'), r'/skill-configs(/.*)?'),
    (('POST', 'PUT', 'DELETE', 'PATCH'), r'/config/locations(/.*)?'),
    (('POST',), r'/agent/api-key/?'),
    (('POST',), r'/agent/llm-config/?'),                             # the LLM address and key
    (('PUT',), r'/robot/languages/?'),
    (('POST',), r'/map/snapshot/?'),                                 # overwrites the site's map
) for method in methods)
LOCAL_UNLESS = (('POST', r'/map/snapshot/?', {'preview': True}),)    # a preview writes nothing
# a computer named by `admin=` (the owner's own, in api.local) may use every local-only route: all configs from its dashboard.
# Connections and skills define code, so such a computer can run code on the robot.
ADMIN_ROUTES = LOCAL_ONLY


def admins() -> frozenset:
    return admin_addresses(list_file())

router = APIRouter()
log = logging.getLogger('robot_agent')
_warned: set = set()


def list_file() -> Path:
    """The machine's file: ``ROBOT_API_FILE``, else ``api.local`` beside the package."""
    given = os.environ.get('ROBOT_API_FILE')
    return Path(given) if given else Path(__file__).resolve().parents[2] / 'api.local'


def entries() -> tuple:
    """The list as it is now; each problem of the file is logged once."""
    found, warnings = read_list(list_file())
    for warning in warnings:
        if warning not in _warned:
            _warned.add(warning)
            log.warning(warning)
    return found


def check(request: Request):
    """None when the request may command, else ``(reason, add_command)``."""
    client = request.client.host if request.client else ''
    return refusal(request.headers.getlist('origin'), request.headers.getlist('host'), client, entries())


@router.get(INFO_PATH, response_model=M.DashboardAccess, **M.OPEN)
def get_access(request: Request):
    refused = check(request)
    reason, command = refused or ('', '')
    return {'allowed': refused is None, 'reason': reason, 'command': command,
            'dashboards': describe(entries()) if refused is None else []}       # a stranger does not get the list


def install(app) -> None:
    """Guard every route and websocket of ``app``, also those added after this call."""
    log.info('dashboards allowed to control: %s (%s)', ', '.join(entries()) or 'none listed', list_file())
    app.add_middleware(OriginGuard, entries=entries, open_routes=OPEN_ROUTES, readable_path=INFO_PATH,
                       open_when=OPEN_WHEN, local_only=LOCAL_ONLY, local_unless=LOCAL_UNLESS,
                       admin_routes=ADMIN_ROUTES, admins=admins)

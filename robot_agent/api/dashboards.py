"""Which dashboards may command this agent (docs/safety.md "Who may command").

    GET /robot/dashboards    {allowed, reason, command, dashboards}    is the asking page allowed? (read only)

``install(app)`` puts the guard in front of every route. The list is a hand-edited, git-ignored file at the root of the
robot_agent checkout, which both the agent in a container and ``make dashboard-*`` on the host see; no route writes it.
"""
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Request

from . import models as M
from .origin_guard import WEBSOCKET, OriginGuard
from .trusted_dashboards import describe, read_list, refusal

INFO_PATH = '/robot/dashboards'
# What stays open to every page and address: stopping, and the sockets that only send data to the viewer.
OPEN_ROUTES = (
    ('POST', r'/robot/estop'),
    ('POST', r'/agent/cancel'),
    ('POST', r'/runs/[^/]+/cancel'),
    (WEBSOCKET, r'/ws/events'),
    (WEBSOCKET, r'/ws/camera/.+'),
)

router = APIRouter()
log = logging.getLogger('robot_agent')
_warned: set = set()


def list_file() -> Path:
    """The list: ``ROBOT_DASHBOARDS_FILE``, else ``dashboards.local`` beside the package."""
    given = os.environ.get('ROBOT_DASHBOARDS_FILE')
    return Path(given) if given else Path(__file__).resolve().parents[2] / 'dashboards.local'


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
    app.add_middleware(OriginGuard, entries=entries, open_routes=OPEN_ROUTES, readable_path=INFO_PATH)

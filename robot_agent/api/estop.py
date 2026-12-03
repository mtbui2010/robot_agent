"""The emergency stop routes (``core/estop.py``, docs/safety.md).

    GET  /robot/estop          {estopped, hook}                                      reading changes nothing
    POST /robot/estop          {ok, estopped, hook, code, msg, cancelled, errors}    latch, stop the robot, cancel the run
    POST /robot/estop/clear    the same shape; the latch stays when the robot refuses

No body, no confirmation and no run check on the stop: it must always work. The answer is HTTP 200 also when ``ok`` is false.
A clear from a page of another web site is 403 (``clear_origin.py``): the app's CORS is open and the clear needs no body,
so any page in a browser on this network could otherwise release the latch.
"""
from fastapi import APIRouter, HTTPException, Request

from ..core import estop
from ..state import current
from . import models as M
from .clear_origin import REFUSED, may_clear

router = APIRouter()


def _node():
    """The agent's ROS node, or None (a robot without ROS, or no agent state)."""
    try:
        return getattr(current().dm, '_ros_node', None)
    except Exception:                                   # noqa: BLE001 - the stop must work without it
        return None


@router.get('/robot/estop', response_model=M.EstopState, **M.OPEN)
def get_estop():
    return estop.state()


@router.post('/robot/estop', response_model=M.EstopResult, **M.OPEN)
def press_estop():
    return estop.press(_node())


@router.post('/robot/estop/clear', response_model=M.EstopResult, **M.OPEN)
def clear_estop(request: Request):
    if not may_clear(request.headers.getlist('origin'), request.headers.getlist('host')):
        raise HTTPException(403, REFUSED)
    return estop.clear(_node())

"""The emergency stop routes (``core/estop.py``, docs/safety.md).

    GET  /robot/estop          {estopped, hook}                                      reading changes nothing
    POST /robot/estop          {ok, estopped, hook, code, msg, cancelled, errors}    latch, stop the robot, cancel the run
    POST /robot/estop/clear    the same shape; the latch stays when the robot refuses

No body, no confirmation and no run check on the stop: it must always work. The answer is HTTP 200 also when ``ok`` is false.
"""
from fastapi import APIRouter

from ..core import estop
from ..state import current
from . import models as M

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
def clear_estop():
    return estop.clear(_node())

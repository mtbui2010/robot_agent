"""Teleoperation functions (see ``core/teleop.py``): show their state, switch one on / off, set its speed.

    GET  /teleop                   {functions: [{name, label, available, state?, age_s?}]}   (empty: nothing configured / no ROS)
    POST /teleop/{name}/enable     {on, confirm}   on=true needs confirm=true (a person is next to the robot), no run in flight
                                   and, for an entry marked `needs_armed`, a robot that is not disarmed (409 "the robot is disarmed")
    POST /teleop/{name}/speed      {scale}         0..1, a fraction of the function's own top speed

    POST /teleop/leader_follow/mode      {mode}      one of the modes in its state's `modes` -> command {cmd: mode, value}
    POST /teleop/leader_follow/enable    {confirm}   like enable above, sends {cmd: enable, confirm: true}
    POST /teleop/leader_follow/disable               always accepted
    POST /teleop/leader_follow/realign               disengage; the next start records the pose again
    (its state also carries `voice`: the status the voice source publishes on /teleop/trigger/voice_status)

Reading never switches anything on (GET). Switching OFF never needs a confirmation. A Disarm or a Stop at the
robot's service (the adapter's `safety_status` hook, read while a `needs_armed` function is on; docs/safety.md) switch it off.
A run starting and Cancel switch every function off.
"""
from fastapi import APIRouter, HTTPException

from ..core import estop, run_control
from ..core.teleop import bridge
from . import models as M

router = APIRouter()


def _function(name: str):
    row = next((f for f in bridge().listing() if f['name'] == name), None)
    if row is None:
        raise HTTPException(status_code=404, detail=f'no teleop function "{name}"')
    return row


@router.get('/teleop', response_model=M.TeleopList, **M.OPEN)
def list_teleop():
    return {'functions': bridge().listing()}


def _refuse_when_disarmed(name: str) -> None:
    """409 with the reason when the robot says it is disarmed (switching on would move it past the service's own refusal); not known passes."""
    why = bridge().start_refusal(name)
    if why:
        raise HTTPException(status_code=409, detail=why)


FOLLOW = 'leader_follow'       # the function that has its own routes (trigger modes, start / stop / realign)


def _follow_command(cmd: str, value=None, **fields):
    """Send one command to leader_follow; 404 when it is not configured, 503 when ROS is not up."""
    _function(FOLLOW)
    if not bridge().command(FOLLOW, cmd, value, **fields):
        raise HTTPException(status_code=503, detail='ROS is not up on this agent')
    return {'ok': True}


# The leader_follow routes come before the generic ones below so that their paths win.
@router.post('/teleop/leader_follow/mode', response_model=M.Ok, **M.OPEN)
def follow_mode(body: M.TeleopModeIn):
    modes = ((_function(FOLLOW).get('state') or {}).get('modes'))
    if isinstance(modes, list) and body.mode not in modes:
        raise HTTPException(status_code=400, detail=f'mode "{body.mode}" is not offered: {modes}')
    return _follow_command('mode', body.mode)


@router.post('/teleop/leader_follow/enable', response_model=M.Ok, **M.OPEN)
def follow_enable(body: M.TeleopStartIn):
    row = _function(FOLLOW)
    if estop.latched():
        raise HTTPException(status_code=409, detail='the emergency stop is latched: clear it first')
    _refuse_when_disarmed(FOLLOW)
    if not body.confirm:
        raise HTTPException(status_code=400, detail='confirm: following moves the robot; a person must be next to it')
    if not row['available']:
        raise HTTPException(status_code=409, detail=f'"{FOLLOW}" is not running (no state from it): start robot_teleop on the robot')
    if run_control.manager().active() is not None:
        raise HTTPException(status_code=409, detail='a run is in flight: cancel it first')
    return _follow_command('enable', confirm=True)


@router.post('/teleop/leader_follow/disable', response_model=M.Ok, **M.OPEN)
def follow_disable():
    return _follow_command('disable')           # a stop is always accepted


@router.post('/teleop/leader_follow/realign', response_model=M.Ok, **M.OPEN)
def follow_realign():
    return _follow_command('realign')


@router.post('/teleop/{name}/enable', response_model=M.Ok, **M.OPEN)
def enable(name: str, body: M.TeleopEnableIn):
    row = _function(name)
    if body.on:
        if estop.latched():
            raise HTTPException(status_code=409, detail='the emergency stop is latched: clear it first')
        _refuse_when_disarmed(name)
        if not body.confirm:
            raise HTTPException(status_code=400, detail='confirm: switching teleop on moves the robot; a person must be next to it')
        if not row['available']:
            raise HTTPException(status_code=409, detail=f'"{name}" is not running (no state from it): start robot_teleop on the robot')
        if run_control.manager().active() is not None:
            raise HTTPException(status_code=409, detail='a run is in flight: cancel it first')
    if not bridge().command(name, 'enable' if body.on else 'disable'):
        if body.on and estop.latched():         # pressed after the check above
            raise HTTPException(status_code=409, detail='the emergency stop is latched: clear it first')
        if body.on:                             # disarmed after the check above
            _refuse_when_disarmed(name)
        raise HTTPException(status_code=503, detail='ROS is not up on this agent')
    return {'ok': True}


@router.post('/teleop/{name}/speed', response_model=M.Ok, **M.OPEN)
def speed(name: str, body: M.TeleopSpeedIn):
    _function(name)
    if not bridge().command(name, 'speed', max(0.0, min(1.0, body.scale))):
        raise HTTPException(status_code=503, detail='ROS is not up on this agent')
    return {'ok': True}

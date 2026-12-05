"""The agent's software emergency stop: latched until a person clears it (docs/safety.md). It does not replace the hard button.

:func:`press` latches, sends the stop commands the running skill declared (:func:`stop_command`), calls the robot pack's
``estop(node=...)`` hook and cancels the run and the ROS work in flight. While latched every skill, robot bus send, direct
device send or client-device read, teleop switch-on (by any path) and new run is refused. :func:`clear` calls the pack's
``estop_clear(node=...)`` hook and releases the latch only when the robot accepted. The latch lives in this process: a
restarted agent starts unlatched (a robot service keeps its own latch, which :func:`clear` also reaches).

The answer of both is ``{ok, estopped, hook, code, msg, cancelled, errors, unconfirmed}``. ``ok`` False with code ``unsupported`` means the
robot pack has no hook: only the agent stopped, and the robot may still be moving.
"""
from __future__ import annotations

import contextlib
import logging
import threading
from typing import Callable, Optional

from ..connect import stop_gate
from ..contract import FailureCode, SkillResult, stop_confirmed
from . import stop_commands
from .estop_state import Announcer

log = logging.getLogger('robot_agent.estop')

HOOK_TIMEOUT_S = 5.0           # how long a stop / clear waits for the robot pack's answer
STOP_HOOK, CLEAR_HOOK = 'estop', 'estop_clear'
CANCELLED_WORDS = 'Cancelled by user'           # how the executives end a cancelled run
ENDED_WORDS = 'Stopped by the emergency stop'   # the same end when the emergency stop was the cause

_LOCK = threading.Lock()
_LATCH = threading.Event()
_PRESSES = [0]                 # counts presses, so that a clear can see one that arrived while it ran
_DECLARED: dict = {}           # token -> builder of a stop command not sent yet (under _LOCK)
_ANNOUNCER = Announcer()       # the retained /estop/state; spoken under _LOCK so that its order is the latch's


def latched() -> bool:
    return _LATCH.is_set()


def presses() -> int:
    """How often the stop was pressed: a caller compares it around a send to see a press that arrived meanwhile."""
    return _PRESSES[0]


def reset() -> None:
    """Drop the latch without asking the robot (tests, a new process)."""
    _LATCH.clear()
    _DECLARED.clear()


@contextlib.contextmanager
def stop_command(build: stop_commands.Builder):
    """While this block is open, a press calls ``build()`` once and publishes the ``(CommandChannelSpec, values)`` pairs
    it returns, once, through ``get_bus()``. For a skill that drives a command channel itself and must say what stops it.

    ``build`` reads and decides; it cannot send. A block opened while already latched sends nothing."""
    token = object()
    with _LOCK:
        if not _LATCH.is_set():
            _DECLARED[token] = build
    try:
        yield
    finally:
        with _LOCK:
            _DECLARED.pop(token, None)


stop_gate.watch(latched)       # the topic agents ask it before they publish


def announce_on(node) -> None:
    """The agent's ROS node came up (None: forget it): publish the latch there from now on. A fresh agent says nothing,
    and never "not stopped"; one already latched says so. Never raises."""
    publish = None
    if node is not None:
        try:
            from ..connect.ros.estop_state import publisher
            publish = publisher(node)
        except Exception as e:                                      # noqa: BLE001 - the agent runs without it
            log.error(f'emergency stop: no state publisher, outside controllers are not told: {e}')
    with _LOCK:
        _ANNOUNCER.use(publish)
        if latched():
            _ANNOUNCER.say(True)


def refusal(what: str) -> dict:
    """The legacy skill answer of a command that was not run because of the latch."""
    return {'isdone': False, 'code': FailureCode.ESTOP.value,
            'msg': f'{what}: the emergency stop is latched; clear it first'}


def hook(name: str) -> Optional[Callable]:
    """The running robot pack's hook ``name`` (a method of its adapter), or None."""
    from .planning.robot import current_robot
    robot = current_robot()
    found = getattr(getattr(robot, 'adapter', None), name, None)
    return found if callable(found) else None


def state() -> dict:
    return {'estopped': latched(), 'hook': hook(STOP_HOOK) is not None}


def say_why_ended(event: dict) -> dict:
    """A run's ``stopped`` / ``done`` event: when the emergency stop ended it, say that and ``code: estop`` instead of
    the words of a user's cancel. Any other event is returned as it is."""
    from .run_control import current_run
    if event.get('event') not in ('stopped', 'done') or event.get('msg') != CANCELLED_WORDS:
        return event
    # no run starts while latched; the mark covers a latch cleared before the run ended
    if not (latched() or getattr(current_run(), 'ended_by_estop', False)):
        return event
    return {**event, 'msg': ENDED_WORDS, 'code': FailureCode.ESTOP.value}


def _no_confirmation(names: list, then: str = 'check that the robot stands still') -> str:
    return f'no confirmation from {", ".join(names)}: {then}'


def _must_say(name: str, then: str = 'check that the robot stands still') -> Callable[..., SkillResult]:
    """Reads hook ``name``'s answer; one that says neither yes nor no is no confirmation (``data['silent']``)."""
    def read(raw) -> SkillResult:
        result = SkillResult.from_legacy(raw)
        if not result.ok or stop_confirmed(raw):
            return result
        return SkillResult(False, FailureCode.UNKNOWN, _no_confirmation([name], then), data={'silent': True})
    return read


def _start_hook(fn: Callable, node, read: Callable = SkillResult.from_legacy) -> Callable[[], SkillResult]:
    """Call ``fn`` in its own thread; the returned function waits for its answer (at most HOOK_TIMEOUT_S)."""
    box: list = []

    def work():
        try:
            with stop_gate.stop_path():                             # the hook's own commands go out
                box.append(read(fn(node=node)))
        except Exception as e:                                      # noqa: BLE001 - a stop must never raise
            box.append(SkillResult.failure(FailureCode.HW_FAULT, f'{type(e).__name__}: {e}'))
    thread = threading.Thread(target=work, name='estop-hook', daemon=True)
    thread.start()

    def answer() -> SkillResult:
        thread.join(HOOK_TIMEOUT_S)
        if box:
            return box[0]
        return SkillResult.failure(FailureCode.TIMEOUT, f'the robot did not answer in {HOOK_TIMEOUT_S:g} s')
    return answer


def _answer(ok: bool, has_hook: bool, code='', msg: str = '', **extra) -> dict:
    return {'ok': ok, 'estopped': latched(), 'hook': has_hook, 'code': getattr(code, 'value', code) or '', 'msg': msg,
            'cancelled': [], 'errors': {}, 'unconfirmed': [], **extra}


def press(node=None) -> dict:
    """Latch, stop the robot through its pack, cancel the run. Never raises; safe to repeat."""
    from .run_control import current_run, request_cancel
    run = current_run()
    if run is not None:
        run.ended_by_estop = True                   # before the cancel: the run reads it as it ends
    with _LOCK:
        _LATCH.set()
        _PRESSES[0] += 1
        _ANNOUNCER.say(True)
        declared = list(_DECLARED.values())
        _DECLARED.clear()                           # once: no later press repeats a command
    commanded = stop_commands.start(declared, HOOK_TIMEOUT_S)
    stop_gate.settle()                              # sends already under way end before the hook's own
    stop = hook(STOP_HOOK)
    answer = _start_hook(stop, node, _must_say(STOP_HOOK)) if stop is not None else None   # first: the robot must not wait for the cancel
    cancel = request_cancel(node)
    kept = {k: cancel[k] for k in ('cancelled', 'errors', 'unconfirmed', 'run_id') if k in cancel}
    unsent, empty = commanded()
    if empty:
        kept['unconfirmed'] = [*kept.get('unconfirmed', []), 'stop_command']
    if unsent:
        kept['errors'] = {**kept.get('errors', {}), 'stop_command': unsent}
    if answer is None:
        return _answer(False, False, FailureCode.UNSUPPORTED,
                       'this robot pack has no emergency-stop hook: the agent cancelled and refuses commands, '
                       'but the robot itself was not stopped', **kept)
    robot = answer()
    if robot.data.get('silent'):
        kept['unconfirmed'] = [STOP_HOOK, *kept.get('unconfirmed', [])]
    if not robot.ok:
        log.error(f'emergency stop: the robot did not confirm: {robot.msg}')
        return _answer(False, True, robot.code, robot.msg, **kept)
    if unsent:
        return _answer(False, True, FailureCode.HW_FAULT, f'a declared stop command did not go out: {unsent}', **kept)
    if cancel.get('errors'):
        return _answer(False, True, FailureCode.SOFTWARE, 'the robot stopped, but a cancel failed', **kept)
    if kept.get('unconfirmed'):
        return _answer(False, True, FailureCode.UNKNOWN, _no_confirmation(kept['unconfirmed']), **kept)
    return _answer(True, True, **kept)


def clear(node=None) -> dict:
    """Release the latch after the robot accepted. Reaches the robot even when this process holds no latch."""
    with _LOCK:
        presses = _PRESSES[0]
    release = hook(CLEAR_HOOK)
    if release is None:
        with _LOCK:
            _LATCH.clear()
            if hook(STOP_HOOK) is None:         # with a stop hook the robot has accepted nothing: say no "false"
                _ANNOUNCER.say(False)
        if hook(STOP_HOOK) is None:
            return _answer(True, False, msg='cleared in the agent (this robot pack has no emergency-stop hook)')
        return _answer(False, False, FailureCode.UNSUPPORTED,
                       "cleared in the agent only: clear the robot's own emergency stop on the robot")
    robot = _start_hook(release, node, _must_say(CLEAR_HOOK, 'the latch stays, clear again'))()
    silent = robot.data.get('silent', False)       # it may have released the robot: still watch for a press
    if not robot.ok and not silent:
        return _answer(False, True, robot.code, robot.msg)
    with _LOCK:
        pressed_again = _PRESSES[0] != presses
        if not (pressed_again or silent):
            _LATCH.clear()
            _ANNOUNCER.say(False)
    if pressed_again:                              # the clear may have undone that press on the robot: stop it again
        press(node)
        return _answer(False, True, FailureCode.ESTOP, 'the emergency stop was pressed again while clearing')
    if silent:
        return _answer(False, True, robot.code, robot.msg, unconfirmed=[CLEAR_HOOK])
    return _answer(True, True)

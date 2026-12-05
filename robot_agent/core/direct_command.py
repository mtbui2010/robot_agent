"""The robot pack's say on commands that go to a device agent without a skill (docs/safety.md).

``POST /agent/<name>/send``, a client agent's ``GET`` and a plan step that names a device agent do not pass a skill, so a
pack that must keep them out (a policy owns the robot) has two optional hooks: ``command_scope(name)``, a context manager
around the send that yields None or the refusal to answer instead, and ``motion_owned()``. A pack without them: no change.
A Stop (any path) stays open until a new command clears it; while ``motion_owned()`` says yes, that command is refused
(``run_control.begin_run``). The hook is read outside run_control's lock; one that raises counts as "not owned".
The emergency stop and the Stop itself ask neither.
"""
from __future__ import annotations

import contextlib
import logging

from . import estop

log = logging.getLogger('robot_agent.direct_command')

_STOPS = {'pressed': 0, 'cleared': 0}   # Stops that reached the robot / their count at the last clear (under run_control's lock)


def scope(name: str):
    """The context of one direct command to agent ``name``: yields None, or the answer that replaces the send."""
    claim = estop.hook('command_scope')
    return claim(name) if claim else contextlib.nullcontext()


def motion_owned() -> bool:
    """Does something own the robot's motion now (so that other commands are refused)? A hook that raises: no."""
    owned = estop.hook('motion_owned')
    if owned is None:
        return False
    try:
        return bool(owned())
    except Exception as err:            # a pack bug must not block every command after a Stop
        log.warning(f'motion_owned hook raised, read as not owned: {err!r}')
        return False


def stop_pressed() -> None:
    """A Stop reached the robot (button, spoken, run cancel): open until a new command clears it."""
    _STOPS['pressed'] += 1


def stop_cleared() -> None:
    """A new command cleared the cancel flags: no Stop is open any more."""
    _STOPS['cleared'] = _STOPS['pressed']


def read_owner() -> tuple:
    """Before run_control's lock: (the Stops pressed so far, does the pack's owner still move after an open Stop)."""
    pressed = _STOPS['pressed']
    return pressed, pressed != _STOPS['cleared'] and motion_owned()      # the hook only while a Stop is open


def stop_not_obeyed(seen: tuple) -> bool:
    """Under the lock: does an open Stop still wait for the owner of the motion? A Stop pressed after ``seen`` was read
    was never asked about, so it counts as not obeyed when the pack has the hook."""
    pressed, owned = seen
    if _STOPS['pressed'] == _STOPS['cleared']:
        return False
    if _STOPS['pressed'] != pressed:
        return estop.hook('motion_owned') is not None
    return owned

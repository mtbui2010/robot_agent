"""Who may still command the robot while the emergency stop is latched: only the stop path itself (docs/safety.md).

The core cannot tell a stopping message from a moving one, so every send is refused while latched, except those of the stop
path (the pack's estop / estop_clear hooks, the node's cancel hooks and cancels, the stop commands the core sends) and
what only stops by its nature (a cancel request, a controller disable). This is the one gate: the topic agents, both
RobotBus adapters and ``agent.raw`` ask it. It is not a switch for skills: only the core opens a stop path.

A thread started from a stop path belongs to it (a hook may hold the arm and switch controllers in threads it joins), and
only while that stop path is open: a worker that outlives the hook is refused like any other thread.
``core/estop.py`` registers its latch with :func:`watch`; this module imports nothing of the core and no ROS.
"""
from __future__ import annotations

import contextlib
import functools
import threading
from typing import Any, Callable

from ..contract.bus import BusEstopped

SETTLE_S = 0.2                      # how long a press waits for sends already under way
CANCEL_SERVICE = '/_action/cancel_goal'
RAW_SENDS = ('publish', 'call_async', 'send_goal_async')    # return at once
RAW_BLOCKING_SENDS = ('call', 'send_goal')                  # wait for the answer

_latched: Callable[[], bool] = lambda: False
_local = threading.local()
_SENDING = threading.RLock()        # held while an ordinary send leaves, so that a press can wait for it


class _Pass:
    """One opened stop path; the threads started inside it share it."""
    open = True


def watch(latched: Callable[[], bool]) -> None:
    global _latched
    _latched = latched


def in_stop_path() -> bool:
    return getattr(getattr(_local, 'stop_pass', None), 'open', False)


@contextlib.contextmanager
def stop_path():
    """What is sent in here, also from threads started in here, belongs to stopping the robot."""
    if in_stop_path():              # nested: the outer block closes the pass
        yield
        return
    previous, opened = getattr(_local, 'stop_pass', None), _Pass()
    _local.stop_pass = opened
    try:
        yield
    finally:
        opened.open = False         # also ends it for threads that are still running
        _local.stop_pass = previous


def refuses() -> bool:
    """True when a send from this thread must not go out."""
    return _latched() and not in_stop_path()


@contextlib.contextmanager
def passing(where: str, stops: bool = False):
    """Wraps one send to the robot: raises :class:`BusEstopped` instead of letting it out while latched.

    ``stops``: the send can only stop something (a cancel request, a disable); it is never refused and never waits."""
    if stops or in_stop_path():
        yield
        return
    with _SENDING:
        if _latched():
            raise BusEstopped(f'{where}: the emergency stop is latched; clear it first', where=where)
        yield


def settle(timeout_s: float = SETTLE_S) -> None:
    """Called after latching: wait for the sends already past the check, so that no older command follows a stop
    command. Gives up after ``timeout_s``: a stuck send never holds up the stop."""
    if _SENDING.acquire(timeout=timeout_s):
        _SENDING.release()


def is_cancel(name: str) -> bool:
    return str(name).rstrip('/').endswith(CANCEL_SERVICE)


class GatedRaw:
    """``agent.raw`` behind the gate: the sending methods ask it, everything else is the rclpy object's own."""

    def __init__(self, target: Any, where: str) -> None:
        object.__setattr__(self, '_target', target)
        object.__setattr__(self, '_where', where)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._target, name, value)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._target, name)
        if name not in RAW_SENDS and name not in RAW_BLOCKING_SENDS:
            return value
        stops = is_cancel(getattr(self._target, 'srv_name', ''))

        @functools.wraps(value, assigned=())
        def send(*args, **kwargs):
            if name in RAW_BLOCKING_SENDS:                  # not under the lock: it would stall every other send
                if not stops and refuses():
                    raise BusEstopped(f'{self._where}: the emergency stop is latched; clear it first', where=self._where)
                return value(*args, **kwargs)
            with passing(self._where, stops):
                return value(*args, **kwargs)
        return send


def _inherit_stop_path() -> None:
    """A thread started inside a stop path runs inside it (``threading.Thread`` carries no context before 3.14)."""
    start = threading.Thread.start
    if getattr(start, 'carries_stop_path', False):          # this module was reloaded
        return

    @functools.wraps(start)
    def start_with_pass(thread):
        if in_stop_path():
            handed, run = _local.stop_pass, thread.run

            def run_with_pass():
                _local.stop_pass = handed                   # closed by the opener: then it refuses again
                run()
            thread.run = run_with_pass
        start(thread)

    start_with_pass.carries_stop_path = True
    threading.Thread.start = start_with_pass


_inherit_stop_path()

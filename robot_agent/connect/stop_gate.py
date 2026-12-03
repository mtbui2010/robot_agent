"""Who may still command the robot while the emergency stop is latched: only the stop path itself (docs/safety.md).

The core cannot tell a stopping message from a moving one, so every send is refused while latched, except those of the stop
path (the pack's estop / estop_clear hooks, the node's cancel hooks and cancels, the stop commands the core sends) and
what only stops by its nature (a cancel request, a controller disable). This is the one gate: the topic agents, both
RobotBus adapters, the service / action client agents and ``agent.raw`` ask it. It is not a switch for skills: only the
core opens a stop path.

The pass of a stop path belongs to the thread that opened it. No thread, pool worker or task inherits it: stop code that
starts a thread and sends from it hands the pass over with :func:`carry` (``run_parallel`` does), and the pass is worth
nothing once its stop path closed, so a worker that outlives the hook is refused like any other thread.
``core/estop.py`` registers its latch with :func:`watch`; this module imports nothing of the core and no ROS.
"""
from __future__ import annotations

import contextlib
import functools
import threading
from typing import Any, Callable, Optional

from ..contract.bus import BusEstopped

SETTLE_S = 0.2                      # how long a press waits for sends already under way
CANCEL_SERVICE = '/_action/cancel_goal'
RAW_SENDS = ('publish', 'call_async', 'send_goal_async')            # return at once
RAW_BLOCKING_SENDS = {'call': 'call_async', 'send_goal': 'send_goal_async'}    # blocking name: how it sends

_latched: Callable[[], bool] = lambda: False
_local = threading.local()          # per thread, never inherited
_SENDING = threading.RLock()        # held while an ordinary send leaves, so that a press can wait for it


class _Pass:
    """One opened stop path; :func:`carry` hands it to other threads."""
    open = True


def watch(latched: Callable[[], bool]) -> None:
    global _latched
    _latched = latched


def in_stop_path() -> bool:
    return getattr(getattr(_local, 'stop_pass', None), 'open', False)


@contextlib.contextmanager
def stop_path():
    """What this thread sends in here belongs to stopping the robot. Every block, also a nested one, opens its own pass
    and gives the thread its previous one back."""
    previous, opened = getattr(_local, 'stop_pass', None), _Pass()
    _local.stop_pass = opened
    try:
        yield
    finally:
        opened.open = False         # also ends it for threads it was carried to
        _local.stop_pass = previous


def carry(fn: Callable) -> Callable:
    """``fn`` to run in another thread with the caller's stop pass, for that call only: stop code wraps the target of a
    thread it starts. Outside a stop path ``fn`` is returned as it is: this cannot open a pass."""
    if not in_stop_path():
        return fn
    handed = _local.stop_pass

    @functools.wraps(fn, assigned=())
    def with_pass(*args, **kwargs):
        previous = getattr(_local, 'stop_pass', None)
        _local.stop_pass = handed                       # closed by its opener: then it refuses again
        try:
            return fn(*args, **kwargs)
        finally:
            _local.stop_pass = previous                 # a pool worker keeps nothing
    return with_pass


def refuses() -> bool:
    """True when a send from this thread must not go out."""
    return _latched() and not in_stop_path()


def _latched_error(where: str) -> BusEstopped:
    return BusEstopped(f'{where}: the emergency stop is latched; clear it first', where=where)


@contextlib.contextmanager
def passing(where: str, stops: bool = False):
    """Wraps one send to the robot: raises :class:`BusEstopped` instead of letting it out while latched.

    ``stops``: the send can only stop something (a cancel request, a disable); it is never refused and never waits."""
    if stops or in_stop_path():
        yield
        return
    with _SENDING:
        if _latched():
            raise _latched_error(where)
        yield


def settle(timeout_s: float = SETTLE_S) -> None:
    """Called after latching: wait for the sends already past the check, so that no older command follows a stop
    command. Gives up after ``timeout_s``: a stuck send never holds up the stop."""
    if _SENDING.acquire(timeout=timeout_s):
        _SENDING.release()


def is_cancel(name: str) -> bool:
    return str(name).rstrip('/').endswith(CANCEL_SERVICE)


def _wait(future: Any, timeout_s: Optional[float] = None) -> bool:
    """Block until an rclpy future is done (the node spins elsewhere); False when ``timeout_s`` passed first."""
    done = threading.Event()
    future.add_done_callback(lambda _: done.set())
    return future.done() or done.wait(timeout_s)


class GatedRaw:
    """``agent.raw`` behind the gate: the sending methods ask it, everything else is the rclpy object's own.

    The blocking ``call`` / ``send_goal`` are done here as their async send plus a wait: only the send is under the gate's
    lock, so that the latch is checked and the request leaves in one step, and no other send waits for the answer."""

    def __init__(self, target: Any, where: str) -> None:
        object.__setattr__(self, '_target', target)
        object.__setattr__(self, '_where', where)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._target, name, value)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._target, name)
        if name in RAW_SENDS:
            return self._gated(value)
        if name == 'call':
            return functools.partial(self._call, self._gated(getattr(self._target, RAW_BLOCKING_SENDS[name])))
        if name == 'send_goal':
            return functools.partial(self._send_goal, self._gated(getattr(self._target, RAW_BLOCKING_SENDS[name])))
        return value

    def _gated(self, send: Callable) -> Callable:
        """``send`` (it returns at once) under the gate."""
        stops = is_cancel(getattr(self._target, 'srv_name', ''))

        @functools.wraps(send, assigned=())
        def gated(*args, **kwargs):
            with passing(self._where, stops):
                return send(*args, **kwargs)
        return gated

    def _call(self, call_async: Callable, request: Any, timeout_sec: Optional[float] = None) -> Any:
        """rclpy's ``Client.call``: the answer, None when ``timeout_sec`` passed first."""
        future = call_async(request)
        if not _wait(future, timeout_sec):
            forget = getattr(self._target, 'remove_pending_request', None)
            if forget is not None:
                forget(future)
            return None
        if future.exception() is not None:
            raise future.exception()
        return future.result()

    def _send_goal(self, send_goal_async: Callable, goal: Any, **kwargs) -> Any:
        """rclpy's ``ActionClient.send_goal``: wait for the goal to be taken, then for its result."""
        future = send_goal_async(goal, **kwargs)
        _wait(future)
        if future.exception() is not None:
            raise future.exception()
        result = future.result().get_result_async()         # asks for the result: moves nothing
        _wait(result)
        if result.exception() is not None:
            raise result.exception()
        return result.result()

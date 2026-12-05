"""Which skill calls / device sends are in flight, and which of them a Stop hit (docs/run_manager.md, "After a Stop").

A Stop must outlive the work it stopped: while a piece of work that was running when Stop was pressed has not ended,
nothing clears the cancel flags (``run_control.begin_run``) and no fresh command is taken. Pure bookkeeping, no I/O."""
from __future__ import annotations

import contextlib
import threading

REFUSED_WORDS = 'not run: what was running when Stop was pressed has not ended yet; send it again when it has'

_LOCK = threading.Lock()
_STOPPED: dict = {}                 # token of work in flight -> was a Stop pressed while it ran
_local = threading.local()          # the tokens of the calling thread, outermost first


@contextlib.contextmanager
def running():
    """Around one skill call or device send, from before it clears any flag until it has returned."""
    token = object()
    mine = _local.__dict__.setdefault('tokens', [])
    with _LOCK:
        _STOPPED[token] = False
    mine.append(token)
    try:
        yield
    finally:
        mine.pop()
        with _LOCK:
            del _STOPPED[token]


def stop_all() -> None:
    """A Stop: everything in flight now is stopped work until it ends."""
    with _LOCK:
        for token in _STOPPED:
            _STOPPED[token] = True


def pending() -> bool:
    """Is some stopped work still in flight?"""
    with _LOCK:
        return any(_STOPPED.values())


def in_this_thread() -> bool:
    """Is the calling thread inside work that a Stop hit?"""
    with _LOCK:
        return any(_STOPPED.get(token) for token in getattr(_local, 'tokens', ()))


def refusal() -> dict:
    """The legacy skill answer of a command not run because stopped work is still in flight."""
    from ..contract import FailureCode
    return {'isdone': False, 'code': FailureCode.CANCELLED.value, 'msg': REFUSED_WORDS}

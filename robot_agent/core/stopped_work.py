"""Which skill calls / device sends are in flight, and which of them a Stop hit (docs/run_manager.md, "After a Stop").

A Stop must outlive the work it stopped: while a piece of work that was running when Stop was pressed has not ended,
nothing clears the cancel flags (``run_control.begin_run``) and no fresh command is taken. Pure bookkeeping, no I/O."""
from __future__ import annotations

import contextlib
import threading

_LOCK = threading.Lock()
_WORK: dict = {}                    # token of work in flight -> [its name, was a Stop pressed while it ran]
_local = threading.local()          # the tokens of the calling thread, outermost first


@contextlib.contextmanager
def running(name: str):
    """Around one skill call or device send ``name``, from before it clears any flag until it has returned."""
    token = object()
    mine = _local.__dict__.setdefault('tokens', [])
    with _LOCK:
        _WORK[token] = [name, False]
    mine.append(token)
    try:
        yield
    finally:
        mine.pop()
        with _LOCK:
            del _WORK[token]


def stop_all() -> None:
    """A Stop: everything in flight now is stopped work until it ends."""
    with _LOCK:
        for work in _WORK.values():
            work[1] = True


def stopped_names() -> list:
    """The names of the stopped work still in flight, oldest first, each once."""
    with _LOCK:
        return list(dict.fromkeys(name for name, stopped in _WORK.values() if stopped))


def pending() -> bool:
    """Is some stopped work still in flight?"""
    return bool(stopped_names())


def in_this_thread() -> bool:
    """Is the calling thread inside work that a Stop hit?"""
    with _LOCK:
        return any(_WORK[token][1] for token in getattr(_local, 'tokens', ()))


def unanswered(raw, words: str) -> dict:
    """The answer of a call that a Stop cut or ended: failed, and marked as never answered (``contract.NoAnswer``), so
    that no caller applies a release from it. ``words`` come first in ``msg``; a code of its own is kept."""
    from ..contract import FailureCode, NoAnswer
    kept = raw if isinstance(raw, dict) else {}
    msg = '; '.join(m for m in (words, str(kept.get('msg') or '')) if m)
    return NoAnswer({**kept, 'isdone': False, 'code': kept.get('code') or FailureCode.CANCELLED.value, 'msg': msg})


def refused_words() -> str:
    """Why a fresh command is not run, naming what it waits for."""
    what = ', '.join(stopped_names()) or 'what was running'      # it may have ended since the refusal
    return f'not run: {what} was running when Stop was pressed and has not ended yet; send it again when it has'


def refusal() -> dict:
    """The legacy skill answer of a command not run because stopped work is still in flight."""
    from ..contract import FailureCode
    return {'isdone': False, 'code': FailureCode.CANCELLED.value, 'msg': refused_words()}

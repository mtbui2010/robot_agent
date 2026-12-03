"""Who may still command the robot while the emergency stop is latched: only the stop path itself (docs/safety.md).

The core cannot tell a stopping message from a moving one, so the topic agents refuse every publish while latched, except
those sent inside :func:`stop_path` (the pack's estop / estop_clear hooks and the node's cancel hooks). ``core/estop.py``
registers its latch with :func:`watch`; this module imports nothing of the core and no ROS.
"""
from __future__ import annotations

import contextlib
import threading
from typing import Callable

_latched: Callable[[], bool] = lambda: False
_local = threading.local()


def watch(latched: Callable[[], bool]) -> None:
    global _latched
    _latched = latched


def in_stop_path() -> bool:
    return getattr(_local, 'depth', 0) > 0


@contextlib.contextmanager
def stop_path():
    """What this thread sends in here belongs to stopping the robot (``run_parallel`` threads inherit it)."""
    _local.depth = getattr(_local, 'depth', 0) + 1
    try:
        yield
    finally:
        _local.depth -= 1


def refuses() -> bool:
    """True when a publish from this thread must not go out."""
    return _latched() and not in_stop_path()

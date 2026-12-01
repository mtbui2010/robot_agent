"""Which RobotBus a skill gets: `get_bus()`. An injected bus (`set_bus`) wins, then env ROBOT_AGENT_BUS (fake | ros2).

`get_bus(node)` with an agent node returns the adapter attached to that node (cached on it); `get_bus()` returns the
standalone adapter (its own node and executor), one per process. Nothing here imports ROS at import time.
"""
from __future__ import annotations

import os
import threading
from typing import Any, Optional

from robot_agent.contract.bus import BusConfigError, BusUnavailable, RobotBus

_lock = threading.Lock()
_injected: Optional[RobotBus] = None
_standalone: Optional[RobotBus] = None


def set_bus(bus: Optional[RobotBus]) -> None:
    """Inject a bus (tests, replay); None removes it."""
    global _injected
    _injected = bus


def reset_bus() -> None:
    """Forget the injected and the cached standalone bus (the standalone one is closed)."""
    global _injected, _standalone
    with _lock:
        old, _injected, _standalone = _standalone, None, None
    if old is not None:
        old.close()


def _kind() -> str:
    k = os.environ.get("ROBOT_AGENT_BUS", "").strip().lower()
    if k in ("", "ros2", "fake"):
        return k
    raise BusConfigError(f"ROBOT_AGENT_BUS={k!r}: use 'fake' or 'ros2'")


def get_bus(node: Any = None) -> RobotBus:
    global _standalone
    if _injected is not None:
        return _injected
    kind = _kind()
    if kind == "fake":
        with _lock:
            if _standalone is None:
                from .fake import FakeBus
                _standalone = FakeBus()
            return _standalone
    try:
        from .ros.bus import Ros2Bus
    except ImportError as e:
        raise BusUnavailable("ROS 2 is not importable and no bus was set") from e
    if node is not None:
        if getattr(node, "_ra_bus", None) is None:
            node._ra_bus = Ros2Bus.attached(node)
        return node._ra_bus
    with _lock:
        if _standalone is None:
            _standalone = Ros2Bus.standalone()
        return _standalone

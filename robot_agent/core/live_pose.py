"""The base pose, map and travel speed as the robot reads them now (docs/live_pose.md). Read-only and bounded.

The adapter's optional ``live_pose(node)`` is the only source. It runs on its own thread with a time limit; while one call
hangs, no second one is started.
"""

from __future__ import annotations

import math
import threading
import time
from typing import Any, Callable, Optional

HOOK_WAIT_S = 1.0                      # a reading of what is already known; a caller is not held longer
SPEED_SOURCES = ("sourced", "assumed")
_running: dict = {}                    # id(adapter) -> the call that has not returned yet
_lock = threading.Lock()


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _call(adapter: Any, node: Any, wait_s: float) -> tuple:
    """(what the hook returned, None), or (None, why there is no answer)."""
    key, box, done = id(adapter), {}, threading.Event()

    def run():
        try:
            box["said"] = adapter.live_pose(node)
        except Exception as e:                      # noqa: BLE001 - a failing read is an answer, not a server error
            box["why"] = f"live_pose failed: {type(e).__name__}: {e}"
        finally:
            with _lock:
                _running.pop(key, None)
            done.set()

    with _lock:
        if key in _running:                         # never pile up threads behind a hanging hook
            return None, "live_pose is still busy with an earlier call"
        _running[key] = threading.Thread(target=run, name="live_pose", daemon=True)
        _running[key].start()
    if not done.wait(wait_s):
        return None, f"live_pose did not answer in {wait_s:g} s"
    return box.get("said"), box.get("why")


def _answer(said: Any, now: float) -> dict:
    """The checked answer; keys the robot did not give, or gave wrongly, are left out."""
    if not isinstance(said, dict) or not (_number(said.get("x")) and _number(said.get("y"))):
        return {"supported": True, "ok": False, "why": "the robot has no position now"}
    out = {"supported": True, "ok": True, "x": float(said["x"]), "y": float(said["y"])}
    if _number(said.get("yaw_deg")):
        out["yaw_deg"] = said["yaw_deg"]
    if _number(said.get("age_s")):
        out["age_s"] = said["age_s"]
    elif _number(said.get("ts")):                   # both times are this robot's clock
        out["age_s"] = round(now - said["ts"], 3)
    out.update({k: said[k] for k in ("map_id", "site_map_id") if isinstance(said.get(k), str) and said[k]})
    speed = said.get("speed_mps")
    if _number(speed) and speed > 0:
        label = said.get("speed_source")
        out.update(speed_mps=speed, speed_source=label if label in SPEED_SOURCES else "assumed")
    return out


def read(adapter: Any, node: Any, wait_s: Optional[float] = None, now: Callable[[], float] = time.time) -> dict:
    """``{supported: False}``, ``{supported, ok: False, why}`` or ``{supported, ok: True, x, y, ...}``."""
    if not callable(getattr(adapter, "live_pose", None)):
        return {"supported": False}
    said, why = _call(adapter, node, HOOK_WAIT_S if wait_s is None else wait_s)
    if why:
        return {"supported": True, "ok": False, "why": why}
    return _answer(said, now())

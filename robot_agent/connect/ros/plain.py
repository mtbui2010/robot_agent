"""ROS message -> plain dict, for JSON (moved from api/skills.py; rosidl_runtime_py is imported only when called)."""
from __future__ import annotations

from typing import Any


def message_to_plain(msg: Any) -> dict:
    """One ROS message as a plain (nested) dict."""
    from rosidl_runtime_py.convert import message_to_ordereddict
    return dict(message_to_ordereddict(msg))

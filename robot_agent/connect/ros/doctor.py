"""ROS checks of `python -m robot_agent.diagnose` (moved out of diagnose.py so only connect/ imports rclpy)."""
from __future__ import annotations

import os
from typing import Tuple


def rclpy_status() -> Tuple[bool, str]:
    """(importable, text): the ROS_DISTRO when rclpy imports, else 'ExceptionName: message'."""
    try:
        import rclpy  # noqa: F401
        return True, os.environ.get('ROS_DISTRO', 'unknown')
    except Exception as e:
        return False, f'{type(e).__name__}: {e}'

"""rclpy start / stop / liveness for the runtime and the diagnostics (rclpy is imported only when a function is called, so
``ROBOT_AGENT_ROS=off`` boots with rclpy blocked)."""
from __future__ import annotations


def init_ros() -> None:
    """``rclpy.init()`` unless it is already up. ImportError when ROS 2 is not sourced (the caller words the hint)."""
    import rclpy
    if not rclpy.ok():
        rclpy.init()


def shutdown_ros() -> None:
    """``rclpy.shutdown()`` when rclpy is up. ImportError when ROS 2 is not importable."""
    import rclpy
    if rclpy.ok():
        rclpy.shutdown()


def ros_ok() -> bool:
    """``rclpy.ok()``; ImportError when ROS 2 is not importable."""
    import rclpy
    return bool(rclpy.ok())

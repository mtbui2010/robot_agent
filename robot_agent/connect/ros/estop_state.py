"""The e-stop latch as a retained topic for controllers outside the agent (robot_teleop reads it): ``/estop/state``,
std_msgs/String JSON ``{"estopped": true | false}``, reliable + transient_local, depth 1 (rclpy only inside functions).
"""
from __future__ import annotations

import json
from typing import Callable

TOPIC = '/estop/state'


def publisher(node) -> Callable[[bool], None]:
    """Create the retained publisher on ``node``; the returned function says whether the stop is latched."""
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from std_msgs.msg import String
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
    pub = node.create_publisher(String, TOPIC, qos)
    return lambda estopped: pub.publish(String(data=json.dumps({'estopped': bool(estopped)})))

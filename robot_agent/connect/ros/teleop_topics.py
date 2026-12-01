"""String topics on the agent's rclpy node for the teleop bridge (moved from core/teleop.py; rclpy only inside methods).

The latched QoS is the profile's `qos.string_latched` (depth 1, reliable, transient_local) as the old code built it.
"""
from __future__ import annotations


class RosTransport:
    """Subscribe / publish String topics on the agent's rclpy node."""

    def __init__(self, node):
        self._node = node
        self._pubs: dict = {}

    def subscribe(self, topic: str, callback) -> None:
        from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
        from std_msgs.msg import String
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self._node.create_subscription(String, topic, lambda m: callback(m.data), qos)

    def publish(self, topic: str, text: str) -> None:
        from std_msgs.msg import String
        if topic not in self._pubs:
            self._pubs[topic] = self._node.create_publisher(String, topic, 10)
        self._pubs[topic].publish(String(data=text))

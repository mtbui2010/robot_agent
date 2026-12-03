"""String topics on the agent's rclpy node for the teleop bridge (moved from core/teleop.py; rclpy only inside methods).

The latched QoS is the profile's `qos.string_latched` (depth 1, reliable, transient_local) as the old code built it.

A volatile publisher drops what it sends before a reader has found it, so ``publish_until_heard`` repeats such a message in
the background until a reader is there (the e-stop's "disable" may be the first message on its topic).
"""
from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger('robot_agent.teleop')

RESEND_WAIT_S = 10.0                    # how long a message waits for its first reader
RESEND_STEP_S = 0.05                    # how often the reader count is looked at
REPEAT_AFTER_MATCH_S = (0.0, 0.2, 0.8)  # pauses before the repeats: a reader matches a bit after the writer


class RosTransport:
    """Subscribe / publish String topics on the agent's rclpy node."""

    def __init__(self, node):
        self._node = node
        self._pubs: dict = {}
        self._sequence: dict = {}       # topic -> number of its newest message (a newer one ends older repeats)
        self._unheard: set = set()      # topics whose publisher has not been seen with a reader yet
        self._lock = threading.RLock()  # held to create / publish, never while waiting

    def subscribe(self, topic: str, callback) -> None:
        from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
        from std_msgs.msg import String
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
        self._node.create_subscription(String, topic, lambda m: callback(m.data), qos)

    def advertise(self, topic: str) -> None:
        """Create the publisher of ``topic`` ahead of its first message."""
        from std_msgs.msg import String
        with self._lock:
            if topic not in self._pubs:
                self._pubs[topic] = self._node.create_publisher(String, topic, 10)
                self._unheard.add(topic)

    def publish(self, topic: str, text: str) -> int:
        """Send ``text``; returns its sequence number on this topic."""
        from std_msgs.msg import String
        with self._lock:
            self.advertise(topic)
            self._sequence[topic] = number = self._sequence.get(topic, 0) + 1
            self._pubs[topic].publish(String(data=text))
        return number

    def publish_until_heard(self, topic: str, text: str) -> None:
        """Send now; when a reader may miss it, repeat in the background until one has it (never blocks the caller)."""
        with self._lock:
            self.advertise(topic)
            heard = topic not in self._unheard and self._readers(topic) > 0
            number = self.publish(topic, text)
        if not heard:
            threading.Thread(target=self._repeat, args=(topic, text, number), name='teleop-resend', daemon=True).start()

    def _readers(self, topic: str) -> int:
        # a publisher that cannot count its readers (a fake) is taken to have one
        count = getattr(self._pubs[topic], 'get_subscription_count', None)
        return 1 if count is None else count()

    def _repeat(self, topic: str, text: str, number: int) -> None:
        end = time.monotonic() + RESEND_WAIT_S
        while self._readers(topic) == 0:
            if self._sequence[topic] != number:
                return
            if time.monotonic() > end:
                log.warning('nobody subscribed to %s within %g s: %s may not have arrived', topic, RESEND_WAIT_S, text)
                return
            time.sleep(RESEND_STEP_S)
        for pause in REPEAT_AFTER_MATCH_S:
            time.sleep(pause)
            with self._lock:
                if self._sequence[topic] != number:         # a newer command: this one is out of date
                    return
                from std_msgs.msg import String
                self._pubs[topic].publish(String(data=text))
        self._unheard.discard(topic)

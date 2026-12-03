"""Says the latch to the outside, in order and from its own thread: the stop never waits for a publisher, nor fails with one.
Without a ROS node there is no publisher and nothing happens. ``core/estop.py`` calls it under its lock.
"""
from __future__ import annotations

import logging
import queue
import threading

log = logging.getLogger('robot_agent.estop')


class Announcer:
    def __init__(self):
        self._publish = None                    # fn(estopped), None without a ROS node
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._thread = None

    def use(self, publish) -> None:
        self._publish = publish
        if publish is not None and self._thread is None:
            self._thread = threading.Thread(target=self._run, name='estop-state', daemon=True)
            self._thread.start()

    def say(self, estopped: bool) -> None:
        """Queue one message; returns at once."""
        if self._publish is not None:
            self._queue.put((self._publish, estopped))

    def _run(self) -> None:
        while True:
            publish, estopped = self._queue.get()
            try:
                publish(estopped)
            except Exception as e:                  # noqa: BLE001 - a broken publisher must not end the thread
                log.error(f'emergency stop: could not publish estopped={estopped}: {e}')

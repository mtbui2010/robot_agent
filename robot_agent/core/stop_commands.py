"""The stop commands a running skill declares for the emergency stop (``estop.stop_command``, docs/safety.md).

A skill that drives a command channel itself (a forward controller) is the only one that knows what stops it. It cannot
send while latched, so it declares a builder; the core runs it once at the press and publishes what it returns. The builder
runs outside the stop path (it can read, not send); the core sends only finite vectors on bus command channels.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from typing import Callable, Iterable, Sequence, Tuple

from ..connect import stop_gate
from ..connect.bus_factory import get_bus
from ..contract.bus import CommandChannelSpec

log = logging.getLogger('robot_agent.estop')

Builder = Callable[[], Iterable[Tuple[CommandChannelSpec, Sequence[float]]]]


def _send(build: Builder) -> str | None:
    """Build and publish one declared stop command; '' when it went out, None when the builder gave no command, else
    why not."""
    try:
        commands = [(spec, [float(v) for v in values]) for spec, values in build()]
        if not commands:
            return None                                          # nothing to send: no confirmation, not a failure
        for spec, values in commands:                            # all or nothing: check before the first send
            if not all(math.isfinite(v) for v in values):
                return f'{spec.name}: not sent, the stop command is not finite'
        stop_gate.settle()                                       # no older command may follow this one
        with stop_gate.stop_path():
            for spec, values in commands:
                get_bus().command(spec).publish(values)
        return ''
    except Exception as e:                                       # noqa: BLE001 - a stop must never raise
        return f'{type(e).__name__}: {e}'


def start(builders: Sequence[Builder], timeout_s: float) -> Callable[[], Tuple[str, bool]]:
    """Send every stop command, each in its own thread; the returned function waits and says what failed ('' = nothing)
    and whether a builder gave no command at all."""
    runs = []
    for build in builders:
        box: list = []
        thread = threading.Thread(target=lambda b=build, out=box: out.append(_send(b)), name='estop-command', daemon=True)
        thread.start()
        runs.append((thread, box))

    def answer() -> Tuple[str, bool]:
        until, problems = time.monotonic() + timeout_s, []
        for thread, box in runs:
            thread.join(max(0.0, until - time.monotonic()))
            problems.append(box[0] if box else f'the stop command was not ready in {timeout_s:g} s')
        failed = '; '.join(p for p in problems if p)
        empty = None in problems
        if empty:
            log.error('emergency stop: no confirmation from stop_command: a builder gave no command')
        if failed:
            log.error(f'emergency stop: a declared stop command did not go out: {failed}')
        return failed, empty
    return answer

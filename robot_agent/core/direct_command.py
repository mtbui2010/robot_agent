"""The robot pack's say on commands that go to a device agent without a skill (docs/safety.md).

``POST /agent/<name>/send``, a client agent's ``GET`` and a plan step that names a device agent do not pass a skill, so a
pack that must keep them out (a policy owns the robot) has two optional hooks: ``command_scope(name)``, a context manager
around the send that yields None or the refusal to answer instead, and ``motion_owned()``. A pack without them: no change.
The emergency stop asks neither.
"""
from __future__ import annotations

import contextlib

from . import estop


def scope(name: str):
    """The context of one direct command to agent ``name``: yields None, or the answer that replaces the send."""
    claim = estop.hook('command_scope')
    return claim(name) if claim else contextlib.nullcontext()


def motion_owned() -> bool:
    """Does something own the robot's motion now (so that other commands are refused)?"""
    owned = estop.hook('motion_owned')
    return bool(owned and owned())

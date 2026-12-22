"""Per-connection guard: a named check a robot pack registers and a connection selects with its ``guard`` config key.

A guard is a callable ``guard(data, agent) -> GuardResult``: :func:`allow` (the data, possibly clipped or changed) or
:func:`refuse` (a code and a message). ``TopicAgent.send`` runs it right after the stop gate and never before it. It is
a limit on what a user-added connection may send, NOT a replacement for ``stop_gate``: a send of the stop path skips it.
Pure Python: no ROS, no robot names; the pack decides what a guard checks (docs/safety.md "Connection guard").
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

NO_GUARD = ('', 'none')             # config values that mean "no guard"


@dataclass(frozen=True)
class GuardResult:
    """What a guard decided: ``ok`` with the data to send, or a refusal with its code and message."""
    ok: bool
    data: Any = None
    code: str = ''
    message: str = ''


def allow(data: Any) -> GuardResult:
    """Let ``data`` go out (it may differ from what was asked: clipped, limited)."""
    return GuardResult(True, data)


def refuse(code: str, message: str) -> GuardResult:
    """Send nothing; ``code`` is a short machine word, ``message`` the reason for the person."""
    return GuardResult(False, code=str(code), message=str(message))


Guard = Callable[[Any, Any], GuardResult]
GuardFactory = Callable[[dict], Guard]
_REGISTRY: dict[str, GuardFactory] = {}


def register_guard(name: str, factory: GuardFactory) -> None:
    """Make ``name`` selectable; ``factory(connection_config)`` returns the guard of one connection."""
    _REGISTRY[str(name)] = factory


def make_guard(name: Optional[str], config: dict) -> Optional[Guard]:
    """The guard named ``name`` for a connection with ``config``; None for no name or 'none'.

    An unknown name is an error: a connection that asked for a limit never starts without it."""
    if name is None or str(name).strip().lower() in NO_GUARD:
        return None
    factory = _REGISTRY.get(str(name))
    if factory is None:
        known = ', '.join(sorted(_REGISTRY)) or 'none registered'
        raise ValueError(f"unknown guard '{name}' (registered: {known})")
    return factory(config)


def judge(guard: Guard, data: Any, agent: Any) -> GuardResult:
    """Run ``guard``; an exception or a non-GuardResult answer is a refusal (fail closed)."""
    try:
        result = guard(data, agent)
    except Exception as exc:        # noqa: BLE001 - whatever a guard raises, nothing is sent
        return refuse('guard_error', f'{type(exc).__name__}: {exc}')
    if not isinstance(result, GuardResult):
        return refuse('guard_error', f'guard returned {type(result).__name__}, not allow() or refuse()')
    return result

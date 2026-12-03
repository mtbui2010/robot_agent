"""FakeBus: the RobotBus without ROS, threads or wall clock (tests, replay). See docs/bus.md.

Scripted answers per camera / joint stream / service / action / transform / switch; every call is logged as a `BusCall` row
(JSON-able), so the same rows are a golden trace (`dump_log`) and, replayed (`from_log`), a bus that answers as recorded.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from robot_agent.connect import stop_gate
from robot_agent.contract.bus import (ActionResult, BUS_API_VERSION, BusConfigError, BusError, BusRejected, BusTimeout,
                                      BusUnavailable, CameraFrame, CameraSpec, CommandChannelSpec,
                                      ControllerGroupSpec, JointState, JointStateSpec, SwitchRequest, Transform)

_ERRORS = {c.__name__: c for c in (BusUnavailable, BusTimeout, BusRejected, BusConfigError, BusError)}


@dataclass(frozen=True)
class BusCall:
    """One row of the call log."""
    seq: int
    t: float
    role: str          # camera | joints | command | switch | service | action | tf | bus
    op: str            # latest | snapshot | wait_ready | publish | switch | call | send | get | open | close
    target: str
    args: Mapping[str, Any] = field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None     # "BusTimeout: <message>" when it raised

    def as_dict(self) -> Dict[str, Any]:
        return {"seq": self.seq, "t": self.t, "role": self.role, "op": self.op, "target": self.target,
                "args": dict(self.args), "result": self.result, "error": self.error}


class ScriptedClock:
    """now() = start + ticks*tick_s + advanced; every logged call is one tick; advance(dt) moves it by hand."""

    def __init__(self, start: float = 1000.0, tick_s: float = 0.001) -> None:
        self._start, self._tick, self._n, self._adv = float(start), float(tick_s), 0, 0.0

    def now(self) -> float:
        return self._start + self._n * self._tick + self._adv

    def tick(self) -> None:
        self._n += 1

    def advance(self, dt: float) -> None:
        self._adv += float(dt)


def _jsonable(v: Any) -> Any:
    """Arrays become {"shape", "sha1"}; dataclasses / tuples / mappings become plain JSON values."""
    if isinstance(v, np.ndarray):
        return {"shape": list(v.shape), "sha1": hashlib.sha1(np.ascontiguousarray(v).tobytes()).hexdigest()}
    if isinstance(v, CameraFrame):
        return {"camera": v.camera, "rgb": _jsonable(v.rgb), "stamp_s": v.stamp_s, "seq": v.seq}
    if hasattr(v, "__dataclass_fields__"):
        return {k: _jsonable(getattr(v, k)) for k in v.__dataclass_fields__}
    if isinstance(v, Mapping):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return repr(v)


class _Script:
    """A list of answers handed out one per call; `exhaust` decides what follows the last one."""

    def __init__(self, items: Sequence[Any], exhaust: str) -> None:
        self.items, self.exhaust, self.i = list(items), exhaust, 0

    def next(self) -> Any:
        if not self.items:
            return None
        if self.i < len(self.items):
            self.i += 1
            return self.items[self.i - 1]
        return self.items[-1] if self.exhaust == "repeat_last" else None

    def has(self) -> bool:
        return bool(self.items)


class _FakeCamera:
    def __init__(self, bus: "FakeBus", spec: CameraSpec) -> None:
        self._bus, self.spec = bus, spec
        self._script = _Script(bus._wrap_frames(spec.name, bus._cameras.get(spec.name, ())), bus._exhaust)
        self._last: Optional[CameraFrame] = None

    def latest(self, max_age_s: Optional[float] = None) -> Optional[CameraFrame]:
        return self._bus._do("camera", "latest", self.spec.name, {"max_age_s": max_age_s}, self._latest, self.spec.name)

    def _latest(self, max_age_s: Optional[float]) -> Optional[CameraFrame]:
        f = self._script.next()
        if f is not None and max_age_s is not None and self._bus.now_s() - f.stamp_s > max_age_s:
            return None
        return f

    def wait_ready(self, timeout_s: float = 5.0) -> bool:
        return self._bus._do("camera", "wait_ready", self.spec.name, {"timeout_s": timeout_s},
                             lambda timeout_s: self._script.has(), self.spec.name)


class _FakeJoints:
    def __init__(self, bus: "FakeBus", spec: JointStateSpec) -> None:
        self._bus, self.spec = bus, spec
        self._script = _Script(bus._joint_states, bus._exhaust)
        self._q: Dict[str, float] = {}

    def latest(self) -> Optional[JointState]:
        return self._bus._do("joints", "latest", self.spec.topic, {}, self._pull, self.spec.topic)

    def _pull(self) -> Optional[JointState]:
        m = self._script.next()
        if m is not None:
            self._q.update(zip(m.names, m.position))
        return m

    def snapshot(self) -> Mapping[str, float]:
        return self._bus._do("joints", "snapshot", self.spec.topic, {}, lambda: dict(self._q), self.spec.topic)

    def wait_ready(self, names: Sequence[str] = (), timeout_s: float = 5.0) -> bool:
        def run(names: Sequence[str], timeout_s: float) -> bool:
            while self._script.i < len(self._script.items) and not all(n in self._q for n in names):
                self._pull()
            return bool(self._q) and all(n in self._q for n in names)
        return self._bus._do("joints", "wait_ready", self.spec.topic, {"names": list(names), "timeout_s": timeout_s},
                             run, self.spec.topic)


class _FakeCommand:
    def __init__(self, bus: "FakeBus", spec: CommandChannelSpec) -> None:
        self._bus, self.spec = bus, spec

    def publish(self, values: Sequence[float]) -> None:
        vec = [float(v) for v in values]
        with stop_gate.passing(self.spec.topic):
            self._bus._do("command", "publish", self.spec.name, {"topic": self.spec.topic, "values": vec},
                          lambda topic, values: None, self.spec.name)


class _FakeSwitch:
    def __init__(self, bus: "FakeBus", group: ControllerGroupSpec) -> None:
        self._bus, self.group = bus, group

    def switch(self, request: SwitchRequest) -> None:
        a = {"activate": list(request.activate), "deactivate": list(request.deactivate), "strict": request.strict,
             "activate_asap": request.activate_asap}
        with stop_gate.passing(self.group.name, stops=not request.activate):
            self._bus._do("switch", "switch", self.group.name, a, lambda **kw: self._answer(request), self.group.name)

    def _answer(self, request: SwitchRequest) -> None:
        s = self._bus._switch
        if callable(s):
            s = s(request)
        if isinstance(s, Exception):
            raise s
        if s is False:
            raise BusRejected(f"switch {self.group.name}: activate {list(request.activate)} / deactivate "
                              f"{list(request.deactivate)} failed", where=self.group.name)


class FakeBus:
    """Satisfies `RobotBus`. Deterministic: no threads, no wall clock."""
    name = "fake"
    api_version = BUS_API_VERSION

    def __init__(self, *, clock: Optional[ScriptedClock] = None,
                 cameras: Mapping[str, Sequence[Any]] = (), joint_states: Sequence[JointState] = (),
                 services: Mapping[str, Any] = (), actions: Mapping[str, Any] = (),
                 transforms: Mapping[Tuple[str, str], Transform] = (), switch: Any = True,
                 missing: Sequence[str] = (), exhaust: str = "repeat_last", replay: Optional[Sequence[Mapping]] = None,
                 strict: bool = True) -> None:
        self.clock = clock or ScriptedClock()
        self._cameras, self._joint_states = dict(cameras), list(joint_states)
        self._services, self._actions, self._transforms = dict(services), dict(actions), dict(transforms)
        self._switch, self._missing, self._exhaust = switch, set(missing), exhaust
        self._ports: Dict[Any, Any] = {}
        self._seq: Dict[str, int] = {}
        self._replay, self._strict, self._closed = list(replay) if replay is not None else None, strict, False
        self.log: List[BusCall] = []

    # -- log -----------------------------------------------------------------------------------------------------------
    def calls(self, role: Optional[str] = None, op: Optional[str] = None, target: Optional[str] = None) -> List[BusCall]:
        return [c for c in self.log if (role is None or c.role == role) and (op is None or c.op == op)
                and (target is None or c.target == target)]

    def dump_log(self) -> str:
        return "\n".join(json.dumps(c.as_dict(), sort_keys=True) for c in self.log) + "\n"

    @classmethod
    def from_log(cls, rows: Sequence[Mapping], arrays: Optional[Path] = None, strict: bool = True) -> "FakeBus":
        """A bus whose answers are those recorded. With strict=True a call that differs from the log raises
        AssertionError('replay diverged at seq N: ...'). Camera frames need `arrays` (a folder of `<sha1>.npz`, key 'a')."""
        bus = cls(replay=rows, strict=strict)
        bus._arrays = Path(arrays) if arrays else None
        return bus

    def _record(self, role: str, op: str, target: str, args: Mapping[str, Any], result: Any, error: Optional[str]) -> None:
        self.clock.tick()
        self.log.append(BusCall(len(self.log) + 1, self.clock.now(), role, op, target, _jsonable(args),
                                _jsonable(result), error))

    def _do(self, role: str, op: str, target: str, args: Dict[str, Any], fn, where: str = ""):
        if self._closed and role != "bus":
            raise BusUnavailable("the bus is closed", where=where)
        if self._replay is not None:
            return self._replayed(role, op, target, args)
        try:
            if f"{role}:{target}" in self._missing:
                raise BusUnavailable(f"{role} {target} not available", where=where)
            result = fn(**args)
        except BusError as e:
            self._record(role, op, target, args, None, f"{type(e).__name__}: {e}")
            raise
        self._record(role, op, target, args, result, None)
        return result

    def _replayed(self, role: str, op: str, target: str, args: Mapping[str, Any]):
        n = len(self.log)
        want = self._replay[n] if n < len(self._replay) else None
        got = {"role": role, "op": op, "target": target, "args": _jsonable(args)}
        if want is None or (self._strict and {k: want[k] for k in got} != got):
            raise AssertionError(f"replay diverged at seq {n + 1}: expected {want}, got {got}")
        err = want.get("error")
        self._record(role, op, target, args, want.get("result"), err)
        if err:
            name, _, msg = err.partition(": ")
            raise _ERRORS.get(name, BusError)(msg, where=target)
        return self._decode(role, op, want.get("result"))

    def _decode(self, role: str, op: str, r: Any):
        if r is None or role == "command":
            return None
        if role == "camera" and op == "latest":
            return CameraFrame(r["camera"], self._load(r["rgb"]), r["stamp_s"], r["seq"])
        if role == "joints" and op == "latest":
            return JointState(tuple(r["names"]), tuple(r["position"]), tuple(r["velocity"]), tuple(r["effort"]), r["stamp_s"])
        if role == "action":
            return ActionResult(r["status"], r["result"], r["message"])
        if role == "tf":
            return Transform(r["target"], r["source"], tuple(r["translation"]), tuple(r["rotation_xyzw"]), r["stamp_s"])
        return r

    def _load(self, ref: Mapping[str, Any]) -> np.ndarray:
        if getattr(self, "_arrays", None) is None:
            raise AssertionError("replaying a camera frame needs from_log(rows, arrays=<folder>)")
        a = np.load(self._arrays / f"{ref['sha1']}.npz")["a"]
        a.flags.writeable = False
        return a

    # -- scripts -------------------------------------------------------------------------------------------------------
    def _wrap_frames(self, name: str, items: Sequence[Any]) -> List[CameraFrame]:
        out = []
        for i, it in enumerate(items):
            if isinstance(it, CameraFrame):
                out.append(it)
                continue
            a = np.ascontiguousarray(it, dtype=np.uint8)
            a.flags.writeable = False
            out.append(CameraFrame(name, a, self.clock.now(), i + 1))
        return out

    def _port(self, key: Any, make):
        if key not in self._ports:
            self._ports[key] = make()
            name = getattr(key[1], "name", None) or getattr(key[1], "topic")
            if self._replay is None:
                self._record("bus", "open", name, {"role": key[0]}, None, None)
            else:
                self._replayed("bus", "open", name, {"role": key[0]})
        return self._ports[key]

    # -- ports ---------------------------------------------------------------------------------------------------------
    def camera(self, spec: CameraSpec) -> _FakeCamera:
        return self._port(("camera", spec), lambda: _FakeCamera(self, spec))

    def joint_states(self, spec: JointStateSpec = JointStateSpec()) -> _FakeJoints:
        return self._port(("joints", spec), lambda: _FakeJoints(self, spec))

    def command(self, spec: CommandChannelSpec) -> _FakeCommand:
        return self._port(("command", spec), lambda: _FakeCommand(self, spec))

    def controllers(self, group: ControllerGroupSpec) -> _FakeSwitch:
        return self._port(("switch", group), lambda: _FakeSwitch(self, group))

    # -- generic -------------------------------------------------------------------------------------------------------
    def call_service(self, name: str, request: Mapping[str, Any], *, srv_type: str, wait_service_s: float = 1.0,
                     timeout_s: float = 5.0) -> Mapping[str, Any]:
        def run(request, srv_type, wait_service_s, timeout_s):
            if name not in self._services:
                raise BusUnavailable(f"service {name} not available", where=name)
            s = self._services[name]
            s = s(request) if callable(s) else s
            if isinstance(s, Exception):
                raise s
            return s
        if callable(request):                       # built only once the service is there (as the ros2 adapter does)
            request = request() if name in self._services else {}
        a = {"request": dict(request), "srv_type": srv_type, "wait_service_s": wait_service_s, "timeout_s": timeout_s}
        with stop_gate.passing(name, stops=stop_gate.is_cancel(name)):
            return self._do("service", "call", name, a, run, name)

    def send_action(self, name: str, goal: Mapping[str, Any], *, action_type: str, timeout_s: Optional[float] = None,
                    on_feedback=None) -> ActionResult:
        def run(goal, action_type, timeout_s):
            if name not in self._actions:
                raise BusUnavailable(f"action {name} not available", where=name)
            s = self._actions[name]
            s = s(goal) if callable(s) else s
            if isinstance(s, Exception):
                raise s
            return s
        args = {"goal": dict(goal), "action_type": action_type, "timeout_s": timeout_s}
        with stop_gate.passing(name):
            return self._do("action", "send", name, args, run, name)

    def get_transform(self, target: str, source: str, *, timeout_s: float = 1.0) -> Transform:
        def run(target, source, timeout_s):
            if (target, source) not in self._transforms:
                raise BusUnavailable(f"no transform {source} -> {target}", where=f"{target}<-{source}")
            return self._transforms[(target, source)]
        return self._do("tf", "get", f"{target}<-{source}", {"target": target, "source": source, "timeout_s": timeout_s},
                        run, f"{target}<-{source}")

    def now_s(self) -> float:
        return self.clock.now()

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._record("bus", "close", self.name, {}, None, None)

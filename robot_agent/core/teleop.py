"""Teleoperation functions the dashboard may show and command (``/teleop`` API).

A teleop *function* is a node outside this package (the ``robot_teleop`` repo: an arm servo driven by a SpaceMouse today) that
speaks two JSON-in-String ROS topics, by convention ``/teleop/<name>/state`` (latched) and ``/teleop/<name>/command``:

    state    {name, label, state: inactive|hold|active, ready, gripper_open, speed, input_age_s, stalled, t}
    command  {"cmd": "enable" | "disable" | "speed", "value": 0..1}

This module names no device and no robot: the functions come from the ``TELEOP`` config group (the robot package's
``configs/tasks.py`` or a site override)::

    TELEOP = {'functions': [{'name': 'arm', 'label': 'Arm + gripper', 'state_topic': '/teleop/arm/state',
                             'command_topic': '/teleop/arm/command'}]}      # the two topics default to the convention above

No group, or no ROS node: no functions, and the dashboard shows nothing. The bridge subscribes lazily, on the first request.
"""
from __future__ import annotations

import json
import logging
import threading
import time

from . import estop
from .config_readers import declare_reader

declare_reader('TELEOP', 'core/teleop.py: the teleop functions')   # read by name in node_transport

log = logging.getLogger('robot_agent.teleop')

STALE_S = 3.0          # a state older than this means the function is not running (it publishes ~2 Hz)
LATCH_SAFE = ('disable', 'speed', 'mode', 'realign')      # cannot start motion; any other command is refused while e-stopped
# A function may relay more topics into its state: {key: topic}. leader_follow's voice source publishes its status apart from it.
DEFAULT_EXTRAS = {'leader_follow': {'voice': '/teleop/trigger/voice_status'}}


class RosTransport:
    """Subscribe / publish String topics on the agent's node; the ROS code lives in connect/ros/teleop_topics.py."""

    def __init__(self, node):
        from ..connect.ros.teleop_topics import RosTransport as _Impl
        self._impl = _Impl(node)

    def subscribe(self, topic: str, callback) -> None:
        self._impl.subscribe(topic, callback)

    def publish(self, topic: str, text: str) -> None:
        self._impl.publish(topic, text)

    def advertise(self, topic: str) -> None:
        self._impl.advertise(topic)

    def publish_until_heard(self, topic: str, text: str) -> None:
        self._impl.publish_until_heard(topic, text)


def _functions(cfg) -> list:
    """The valid entries of the TELEOP group: [{name, label, state_topic, command_topic}]."""
    out, seen = [], set()
    for f in (cfg or {}).get('functions') or []:
        name = str(f.get('name') or '').strip() if isinstance(f, dict) else ''
        if not name or name in seen:
            continue
        seen.add(name)
        row = {'name': name, 'label': str(f.get('label') or name),
               'state_topic': str(f.get('state_topic') or f'/teleop/{name}/state'),
               'command_topic': str(f.get('command_topic') or f'/teleop/{name}/command')}
        extras = f.get('extras') or DEFAULT_EXTRAS.get(name)
        if extras:                      # only a function that relays side topics carries the key
            row['extras'] = dict(extras)
        out.append(row)
    return out


class TeleopBridge:
    def __init__(self, get_cfg, get_transport, get_group=None):
        """``get_cfg()`` -> the TELEOP group (or None); ``get_transport()`` -> a transport (or None when ROS is not up);
        ``get_group`` is unused (kept so older callers still work)."""
        self._get_cfg, self._get_transport = get_cfg, get_transport
        self._lock = threading.Lock()
        self._state: dict = {}          # name -> (decoded state, monotonic receive time)
        self._extra: dict = {}          # (name, key) -> the latest decoded extra status (e.g. the voice source's)
        self._subscribed: set = set()
        self._transport = None

    def functions(self) -> list:
        return _functions(self._get_cfg())

    def _ensure(self, fn: dict):
        tr = self._get_transport()
        if tr is None:
            return None
        if tr is not self._transport:           # a new ROS node (the agent restarted its ROS side): subscribe again
            self._transport, self._subscribed = tr, set()
        if fn['name'] not in self._subscribed:
            self._subscribed.add(fn['name'])
            tr.subscribe(fn['state_topic'], lambda text, n=fn['name']: self._on_state(n, text))
            for key, topic in fn.get('extras', {}).items():     # side topics shown inside the function's state
                tr.subscribe(topic, lambda text, n=fn['name'], k=key: self._on_extra(n, k, text))
            # create the command publisher now: a reader needs time to find it, an e-stop cannot wait
            getattr(tr, 'advertise', lambda topic: None)(fn['command_topic'])
        return tr

    def _on_state(self, name: str, text: str) -> None:
        try:
            d = json.loads(text)
        except (TypeError, ValueError):
            return
        if isinstance(d, dict):
            with self._lock:
                self._state[name] = (d, time.monotonic())

    def _on_extra(self, name: str, key: str, text: str) -> None:
        try:
            d = json.loads(text)
        except (TypeError, ValueError):
            return
        if isinstance(d, dict):
            with self._lock:
                self._extra[(name, key)] = d

    def listing(self) -> list:
        """[{name, label, available, state?}]: ``available`` False until a fresh state has arrived (function not running)."""
        out = []
        for fn in self.functions():
            self._ensure(fn)
            with self._lock:
                got = self._state.get(fn['name'])
                extras = {k: self._extra[(fn['name'], k)] for k in fn.get('extras', {}) if (fn['name'], k) in self._extra}
            if got is not None and extras:
                got = ({**got[0], **extras}, got[1])        # the state as sent, plus the relayed statuses
            age = None if got is None else time.monotonic() - got[1]
            ok = got is not None and age <= STALE_S
            out.append({'name': fn['name'], 'label': fn['label'], 'available': ok,
                        **({'state': got[0], 'age_s': round(age, 2)} if got is not None else {})})
        return out

    def command(self, name: str, cmd: str, value=None, **fields) -> bool:
        """Publish a command to function ``name``. False when there is no such function or no ROS, and for a command that
        could start motion while the emergency stop is latched: every path that enables a function comes through here.
        ``fields`` are more keys of the message (``confirm=True`` for a function that asks for it)."""
        guarded, presses = cmd not in LATCH_SAFE, estop.presses()
        if guarded and estop.latched():
            return False
        fn = next((f for f in self.functions() if f['name'] == name), None)
        if fn is None:
            return False
        tr = self._ensure(fn)
        if tr is None:
            return False
        self._send(tr, fn['command_topic'], cmd, value, **fields)
        # a press while this was being sent: its "disable" may have gone out first, so send another after ours
        if guarded and (estop.latched() or estop.presses() != presses):
            self._send(tr, fn['command_topic'], 'disable')
            return False
        return True

    @staticmethod
    def _send(tr, topic: str, cmd: str, value=None, **fields) -> None:
        # a "disable" must arrive even when nobody hears this publisher yet
        send = getattr(tr, 'publish_until_heard', tr.publish) if cmd == 'disable' else tr.publish
        send(topic, json.dumps({'cmd': cmd, **({} if value is None else {'value': value}), **fields}))

    def stop_all(self) -> None:
        """Switch every function off (a run starts, Cancel, the e-stop): best effort, never raises."""
        try:
            functions = self.functions()
        except Exception as e:
            log.warning('teleop stop_all: %s', e)
            return
        for fn in functions:
            try:                            # one failing function must not keep the others on
                self.command(fn['name'], 'disable')
            except Exception as e:
                log.warning('teleop stop_all %s: %s', fn['name'], e)

    def is_active(self) -> bool:
        """Some function is hold / active (and its state is fresh)."""
        return any(f['available'] and f['state'].get('state') in ('hold', 'active') for f in self.listing())


_BRIDGE: TeleopBridge | None = None


def bridge() -> TeleopBridge:
    """The process-wide bridge on the running robot's config and ROS node."""
    global _BRIDGE
    if _BRIDGE is None:
        def cfg():
            from ..state import current
            return current().cm.get('TELEOP')

        _BRIDGE = TeleopBridge(cfg, node_transport())
    return _BRIDGE


def node_transport():
    """A getter of the String transport on the agent's ROS node, None without one (also used by the recorder)."""
    cache: dict = {}

    def transport():
        from ..state import current
        node = getattr(current().dm, '_ros_node', None)
        # a sim without ROS keeps a node of its own for the robot's reads: it has no topics
        if not hasattr(node, 'create_subscription'):
            return None
        if cache.get('node') is not node:       # one transport per ROS node (it holds the publishers)
            cache['node'], cache['tr'] = node, RosTransport(node)
        return cache['tr']
    return transport

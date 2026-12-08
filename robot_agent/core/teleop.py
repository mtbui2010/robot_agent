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

Safety status (job FX): a function that publishes to the controllers moves the robot past the robot service's own refusal of moves, so a
Disarm or a Stop at the service cannot stop it. The robot pack marks such an entry ``'needs_armed': True``. When its adapter has the hook
``safety_status(node=None) -> {'armed': bool, 'stops': int}``, the bridge reads it (every ``SAFETY_POLL_S``, only while a marked function is
on) and switches the marked functions off when the robot is disarmed or its stop count rose; a marked function is not switched on while
the robot says it is disarmed. An unmarked function (the default) is never touched by this. No hook = nothing is cut or refused.
An unreadable status (``{}``, an error, a timeout) is not an alarm at once, but it fails CLOSED (job RV1): after
``SAFETY_UNREADABLE_POLLS`` consecutive unreadable polls (50 = 5 s at 10 Hz) the marked functions that are on are switched off, with the
reason ``safety status unreadable`` (``last_cut_reason``, the log); one readable poll resets the count, and a start is still not refused
for an unreadable status. A robot pack marks a function ``needs_armed`` only when its service answers ``/safety``.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import weakref

from . import estop
from .config_readers import declare_reader

declare_reader('TELEOP', 'core/teleop.py: the teleop functions')   # read by name in node_transport

log = logging.getLogger('robot_agent.teleop')

STALE_S = 3.0          # a state older than this means the function is not running (it publishes ~2 Hz)
LATCH_SAFE = ('disable', 'speed', 'mode', 'realign')      # cannot start motion; any other command is refused while e-stopped
OFF_STATES = ('inactive', 'off')    # the `state` of a function that is not running (arm: inactive; leader_follow: off)
SAFETY_POLL_S = 0.1                 # how often the robot's safety status is read while a function is on (a disarm must cut within ~0.3 s)
SAFETY_RESEND_S = 0.5               # a disarm that goes on repeats the switch-off at most this often
SAFETY_UNREADABLE_POLLS = 50        # consecutive unreadable polls that switch the marked functions off: 50 x SAFETY_POLL_S = 5 s (fail closed)
UNREADABLE_REASON = 'safety status unreadable'
SAFETY_HOOK = 'safety_status'       # the adapter's optional hook: (node=None) -> {'armed': bool, 'stops': int}; keys optional, {} = not known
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
        if f.get('needs_armed') is True:    # the function publishes to the controllers, past the service: a start needs the robot armed
            row['needs_armed'] = True
        extras = f.get('extras') or DEFAULT_EXTRAS.get(name)
        if extras:                      # only a function that relays side topics carries the key
            row['extras'] = dict(extras)
        out.append(row)
    return out


class TeleopBridge:
    def __init__(self, get_cfg, get_transport, get_group=None, get_safety=None):
        """``get_cfg()`` -> the TELEOP group (or None); ``get_transport()`` -> a transport (or None when ROS is not up);
        ``get_group`` is unused (kept so older callers still work); ``get_safety()`` -> the robot's safety status
        ``{'armed', 'stops'}`` (raises or ``{}`` = not known), None = this robot offers none."""
        self._get_cfg, self._get_transport = get_cfg, get_transport
        self._get_safety = get_safety
        self._stops_seen = None         # the service's stop count at the last reading while a function was on (None = no baseline)
        self._last_cut = float('-inf')  # monotonic time of the last switch-off made because of the safety status
        self._unreadable = 0            # consecutive polls whose status was unreadable while a marked function was on
        self.last_cut_reason = None     # why the last switch-off was made: 'robot disarmed', 'stop at the service' or UNREADABLE_REASON
        self._watch = None              # the polling thread (start_watch)
        self._watch_end = threading.Event()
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
        self.start_watch()                      # a disarm at the service must reach a function the service cannot stop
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
        if guarded and self.start_refusal(name):                        # a function that needs the robot armed is not started disarmed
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

    # ── the robot's safety status: a disarm or a stop at the service ends the functions that move the robot past it ──────
    def safety(self) -> dict:
        """The robot's safety status ``{'armed', 'stops'}``; ``{}`` when this robot offers none or it cannot be read now."""
        if self._get_safety is None:
            return {}
        try:
            got = self._get_safety()
        except Exception as e:                  # noqa: BLE001 - an unreadable status is "not known", never a fault of the caller
            log.debug('teleop safety status: %s', e)
            return {}
        return got if isinstance(got, dict) else {}

    def start_refusal(self, name: str) -> str | None:
        """Why function ``name`` may not be switched on now, else None: the robot pack marked it ``needs_armed`` and the robot says it is
        disarmed. Not known, or a function without the mark (the default) = None."""
        fn = next((f for f in self.functions() if f['name'] == name), None)
        if fn is None or not fn.get('needs_armed') or self.safety().get('armed') is not False:
            return None
        return f'the robot is disarmed: arm it first ({fn["label"]} moves it past the service\'s own refusal)'

    def _guarded_on(self) -> list:
        """The names of the ``needs_armed`` functions that show a state other than off (fresh), from what the state topics last said."""
        now = time.monotonic()
        marked = [f['name'] for f in self.functions() if f.get('needs_armed')]
        with self._lock:
            return [n for n in marked if n in self._state and now - self._state[n][1] <= STALE_S
                    and self._state[n][0].get('state') not in OFF_STATES]

    def check_safety(self) -> bool:
        """One reading of the safety status while a ``needs_armed`` function is on: disarmed, or a stop at the service since the last reading,
        switches those functions off (True). Nothing is asked while none is on. Not known = no cut. A function without the mark (it
        does not move the robot past the service, e.g. the leader recorder) is never touched here."""
        running = self._guarded_on() if self._get_safety is not None else []
        if not running:
            self._stops_seen, self._unreadable = None, 0    # nothing runs: the next reading is a new baseline, the count starts again
            return False
        got = self.safety()
        self._unreadable = 0 if _readable(got) else self._unreadable + 1
        stops = got['stops'] if isinstance(got.get('stops'), int) else None
        stopped = stops is not None and self._stops_seen is not None and stops > self._stops_seen
        if stops is not None:
            self._stops_seen = stops
        now = time.monotonic()
        disarmed = got.get('armed') is False and now - self._last_cut >= SAFETY_RESEND_S
        unreadable = self._unreadable >= SAFETY_UNREADABLE_POLLS and now - self._last_cut >= SAFETY_RESEND_S    # fail closed, repeated like a disarm
        if not (stopped or disarmed or unreadable):
            return False
        self.last_cut_reason = 'stop at the service' if stopped else 'robot disarmed' if disarmed else UNREADABLE_REASON
        if unreadable and self._unreadable == SAFETY_UNREADABLE_POLLS:     # said once, not at every repeat
            log.warning('teleop safety cut %s: %s (%d polls in a row)', running, UNREADABLE_REASON, self._unreadable)
        self._last_cut = now
        for name in running:                    # one failing function must not keep the others on
            try:
                self.command(name, 'disable')
            except Exception as e:              # noqa: BLE001
                log.warning('teleop safety cut %s: %s', name, e)
        return True

    def start_watch(self) -> None:
        """Poll the safety status in the background (once; only when the robot offers one)."""
        if self._get_safety is None or self._watch is not None:
            return
        self._watch_end.clear()
        # the thread holds only a weak reference: a bridge that is dropped (a new ROS node, a test) ends its watch
        self._watch = threading.Thread(target=_watch_loop, args=(weakref.ref(self), self._watch_end), name='teleop-safety', daemon=True)
        self._watch.start()

    def stop_watch(self) -> None:
        self._watch_end.set()
        if self._watch is not None:
            self._watch.join(1.0)
        self._watch = None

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


def _readable(got: dict) -> bool:
    """True when a safety answer carries a usable ``armed`` (bool) or ``stops`` (int); ``{}`` and the like are unreadable."""
    return isinstance(got.get('armed'), bool) or (isinstance(got.get('stops'), int) and not isinstance(got.get('stops'), bool))


def _watch_loop(ref, end: threading.Event) -> None:
    """The body of the safety watch thread: one ``check_safety`` per ``SAFETY_POLL_S`` until stopped or the bridge is gone."""
    last_error = None
    while not end.wait(SAFETY_POLL_S):
        bridge = ref()
        if bridge is None:
            return
        try:
            bridge.check_safety()
            last_error = None
        except Exception as e:                  # noqa: BLE001 - the watch must outlive any one bad reading
            if str(e) != last_error:            # said once per kind of failure, not ten times a second
                log.warning('teleop safety watch: %s', e)
            last_error = str(e)
        del bridge                              # do not keep the bridge alive between two readings


_BRIDGE: TeleopBridge | None = None


def bridge() -> TeleopBridge:
    """The process-wide bridge on the running robot's config and ROS node."""
    global _BRIDGE
    if _BRIDGE is None:
        def cfg():
            from ..state import current
            return current().cm.get('TELEOP')

        _BRIDGE = TeleopBridge(cfg, node_transport(), get_safety=read_safety)
    return _BRIDGE


def read_safety() -> dict:
    """The running robot pack's safety status through its adapter hook ``safety_status``; ``{}`` when it has none, fails or answers
    nonsense (not known: nothing is refused or cut because of it)."""
    read = estop.hook(SAFETY_HOOK)
    if read is None:
        return {}
    try:
        got = read(node=None)
    except Exception as e:                      # noqa: BLE001 - the pack's service may be down
        log.debug('safety_status hook: %s', e)
        return {}
    return got if isinstance(got, dict) else {}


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

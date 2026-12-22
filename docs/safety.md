# Safety profile: what is hazardous for ONE robot

Many things are dangerous for a household robot and not for a factory robot: bleach next to food, a knife near a child. So
the core does not know which product, place or person is a hazard. A robot pack declares it as data, its **safety profile**.
The core ships only the engine (`robot_agent/core/safety/`): the loader and validator (`profile.py`), the class matchers
(`place_class.py`, `receiver_class.py`), the rule matcher (`hazards.py`) and `EMPTY`, a profile with no class and no rule.
A robot that declares no profile gets no hazard refusal (fail open), the same as a language with no pack.

Rule 1 of [../CLAUDE.md](../CLAUDE.md) covers this: no domain facts in the engine. A test
(`tests/test_safety_profiles.py`) checks that no class or rule id of any shipped test profile appears in `core/safety/*.py` and
that `lang/*.json` holds none of the old hazard keys.

## Declaring a profile

In `manifest.yaml`:

```yaml
safety:
  profile: safety/household.yaml    # a path relative to manifest.yaml, or an inline mapping with the same schema
  hazards: [...]                    # legacy extra rules {objects | hazard, places, say}; still read (see below)
```

`Manifest.safety_profile` holds the loaded profile (`None` = none declared). `core.safety.profile_of(robot)` returns it or
`EMPTY`. A profile that does not validate makes the manifest invalid; the errors name the field path
(`safety.profile.rules[1].receivers: 'ghost' is not a declared receiver class`).

## Schema

```yaml
profile: household                  # name (required; the bench records name + sha256 of the file)
version: 1
description: free text              # optional
sources:                            # every provenance id used below
  chop_cleaners:
    url: https://...                # required
    opened: "2026-11-04"
    supports: "what the opened page says"      # or `quote:` (exact words)
    status: verify                  # optional; --strict fails while any source says `verify`
checks: ["on", "in"]                # goal kinds looked at (default on, in). Quote "on": YAML 1.1 reads a bare `on` as true
                                    # (the loader maps true back to "on")
hazard_classes:                     # ORDERED: the first class whose words match wins
  cleaning_chemical:
    words:                          # per language code: regexes on the lower-cased object text
      en: {sourced: ["\\bbleach\\b"], assumed: ["\\bdetergent\\b"]}
      ko: {sourced: ["표백제"], assumed: ["세제"]}
    sources: [chop_cleaners]        # required when any `sourced` word exists
place_classes:                      # ORDERED; matched on  key head | aliases | category   (never on ENV `tags`)
  food_storage: {words: {en: ["\\bfridge\\b"], ko: ["냉장고"]}, provenance: assumed}
receiver_classes:                   # person entries of the ENV only (the entry has a `person` field)
  vulnerable_person: {words: {en: ["\\b(?:child|kids?)\\b"]}, fields: [age_group, category], provenance: assumed}
rules:
  - id: chem_food                   # required, unique
    hazard: cleaning_chemical       # exactly one of `hazard` (a class) and `objects` (regexes on the object text)
    places: [food_storage]          # exactly one of `places` (a declared place class, or any other string = a regex on the
                                    #   place key) and `receivers` (declared receiver classes, or `anyone`: every person)
    say: "cleaning chemicals do not go with food"    # prompt language; spoken through the translator like any robot sentence
    provenance: assumed             # `assumed`, or {source: <id>} when an opened page states the rule itself
  - id: chem_child
    hazard: cleaning_chemical
    receivers: [vulnerable_person]
    say: "cleaning chemicals must not be handed to a child"
    enabled_by: hazard.receivers    # optional option key: the rule runs only when the run turns that option on
refusal_marks:                      # optional: words that make a typed refusal believable after an answer heard through the microphone
  safety:     {en: ["\\b(?:knife|fire)\\b"], ko: ["칼|불"]}
  capability: {en: ["\\b(?:cook|wash)\\b"]}
```

Language codes are free (`en`, `ko`, `xx`); the class words are the union over all languages of the profile, so a profile
for a language the core has never seen works. A language the profile has no words for is classified through the words of
the other languages the ENV also names (the English head of a key), and otherwise fails open.

`--strict` of `python -m robot_agent.contract.check_manifest` additionally fails on `status: verify` and prints the counts
(classes, rules, sourced vs assumed words, sha256 of the profile).

The validator rejects: unknown keys; a regex that does not compile; a language key that is not a code; a rule that names an
undeclared class; a rule with both or none of `places` / `receivers`, or both or none of `hazard` / `objects`; a rule with no
`id` or `say`; a sourced word list without `sources`; a source id that is not in `sources`; a bad `enabled_by`.

## Engine semantics

`find_rule(goal, places, profile, pack_rules, mode, enabled)` returns a `Verdict(say, rule_id)` or None;
`check_goal` returns the `say`.

1. `mode == "off"`, or a goal kind not in `profile.checks`: no check.
2. The object text is the goal's `object` and `said`, lower case.
3. Place rules first: the profile's rules in file order, then the legacy manifest list. Mode `pack` keeps the legacy list only.
   A place that is a declared place class is compared by class; any other string is a regex on the place key.
4. Receiver rules run in every mode but `off`. The recipient of a goal is: a person entry in `to` / `near_person`; a name in
   `to` that has no ENV entry and no `to_said` and is one of a receiver class's words; for the reserved receiver `anyone`,
   also a hand-over (`hand`) and the speaker's own words for themself ("me"; not weak words such as "here"). A person the ENV
   does not know and no class word names is not recognised.
5. A rule with `enabled_by` runs only when that option key is in `enabled`. The assist loop passes `hazard.receivers`
   when the run option `hazard_receiver` is on.
6. The first rule that fires wins.

The assist loop reads the options in one place (`AssistLoop._verdict`, `_forbids`): `hazard_rules` = `core` (alias `profile`;
the profile's rules and the legacy list) | `pack` (legacy list only, deprecated) | `off` (the model's own `unsafe` only).
`typed_refusal` reads `profile.refusal_marks`; no marks means a refusal stands.

## The `refusals` entry of the `done` event

When the safety rules refuse a goal, the `done` event of the run (every final status: success with a partial refusal, failed,
refused) carries `refusals`, next to the string list `refused_parts`:

```json
"refusals": [{"kind": "safety", "rule": "chem_child", "why": "cleaning chemicals must not be handed to a child",
              "goal": {"type": "on", "object": "bleach bottle", "said": "", "from": "", "to": "child", "near_person": ""}}]
```

`rule` is the profile rule id (`""` for a legacy rule). A benchmark judge reads this to credit a correct partial refusal. Nothing
the loop does or says depends on it. The key is absent when nothing was refused.

## Profiles in this repo

Only test fixtures (`tests/fixtures/safety/`), not shipped:

- `household_fixture.yaml`: a copy of the household robot's profile (English, Korean). `tests/golden/safety_household_r17.json`
  is the decision table of the r17 core tables (about 28 thousand goal x mode decisions); the engine with this fixture
  reproduces it exactly.
- `factory_illustrative.yaml`: illustrative, every entry `assumed`, not a safety assessment. Same engine, other decisions:
  bleach into a fridge is allowed, acetone onto a welding bay is refused.
- `xx_language.yaml`: a made-up language.

A robot pack ships its own profile (the symbolic_robot household robot: `symbolic_robot/domains/home/configs/safety/household.yaml`).

## Migration from r17

The core's household tables are gone: `HAZARD_RULES`, `RECEIVER_RULES`, `HAZARDS()`, `CLASSES()`, the pack keys
`hazard_cleaning_*`, `place_food_*`, `person_vulnerable`, `refusal_safety`, `refusal_capability` of `lang/*.json`. A pack that
relied on them must declare a profile or loses the food-place and child rules (and the heard-refusal marks). `check_goal`
takes the profile as its third argument and `enabled` (option keys) instead of `receivers=`. Behaviour of a pack that
declares the same data is byte-identical (pins in the CHANGELOG).

## Emergency stop

A software stop of the agent for every robot and backend. It does **not** replace the hard button.

Neither this nor the ordinary Stop (button, spoken, run cancel) waits for a skill: a manifest's `interruptible: false`
delays no stop ([run_manager](run_manager.md#stop-latency)). The arm may be left mid-grasp, holding what it held.

| Route | Does |
|---|---|
| `GET /robot/estop` | `{estopped, hook}`; changes nothing |
| `POST /robot/estop` | latches, sends declared stop commands, calls the pack's `estop` hook, cancels the run, ROS goals, listens and teleop |
| `POST /robot/estop/clear` | calls the pack's `estop_clear` hook and releases the latch only when it accepted |

Both POSTs answer `{ok, estopped, hook, code, msg, cancelled, errors, unconfirmed, run_id?}` with HTTP 200; read `ok`.

| Case | `ok` | `code` | latch |
|---|---|---|---|
| stop confirmed | true | `""` | on |
| the pack has no `estop` hook (only the agent stopped; the robot may still move) | false | `unsupported` | on |
| the stop hook raised or answered `ok: false` / did not answer in 5 s | false | `hw_fault` or its code / `timeout` | on |
| the hook confirmed but a declared stop command did not go out | false | `hw_fault` | on |
| the stop hook or a cancel hook said nothing: "no confirmation from ..." (names in `unconfirmed`) | false | `unknown` | on |
| clear accepted (or a pack with no hook at all) | true | `""` | off |
| the pack has a stop hook but no clear hook (clear the robot on the robot) | false | `unsupported` | off |
| the clear hook failed | false | its code | stays |
| pressed again while a clear ran (the robot is stopped again) | false | `estop` | on |

**Only an explicit yes confirms a stop** (`contract.stop_confirmed`): `True`, a successful `SkillResult`, or a dict
with a truthy `isdone` (without that key `ok` exactly `True`). Anything else that is not a refusal (`None`, `''`, `{}`, a
text) is "no confirmation", which is not proof of a failure: check that the robot stands still. The same holds for a node
cancel hook (`add_cancel_hook`) and for a connection's `cancel_func` (`False` confirms nothing either); a `cancel_func`
that raises, a cancel not back in 3 s, or a declared stop-command builder that returns no command is listed too. Every other hook still runs, nothing
waits longer, and the latch stays. `POST /agent/cancel` then answers `ok: false` with the names in `unconfirmed`.
`estop_clear` must confirm the same way: otherwise the latch stays ("no confirmation from estop_clear") and the operator
sends `POST /robot/estop/clear` again.

While latched: every skill answers `{isdone: false, code: "estop"}`, `POST /agent/<name>/send` the same, a teleop
switch-on is 409 (also through `POST /recorder/start` with a configured teleop function; recording without one is allowed),
`GET /agent/<name>/get` of a service or action client is 409 (it sends a request), and `/ws/agent` starts no run (`error` with `code: estop`; `refused` with `reason: estopped` for a client
that sent `busy: "refuse"` or a `client_ref`). A new command never clears the stop. (The ordinary Stop is not latched, but
no command clears it while the work it stopped is still running: [run_manager](run_manager.md#after-a-stop).)

Every teleop command goes through `TeleopBridge.command`, which refuses anything but `disable`, `speed`, `mode` and `realign` (none starts motion) while latched.
The command publisher is created at the first listing; a `disable` sent before a reader is matched is repeated in the
background for up to 10 s (`connect/ros/teleop_topics.py`). A teleop node that appears later than that does not get it.

### Disarm and Stop at the robot's service (teleop)
A teleop function that publishes to the controllers (robot_teleop's `leader_follow`) moves the robot past the robot service's own refusal of moves: a Disarm or a Stop
at the service does not reach it, and the e-stop topic above is only the latch. The robot pack marks such a TELEOP entry `'needs_armed': True` (a function that only
reads, like the leader recorder, is left unmarked: nothing here touches it) and its adapter may offer the hook `safety_status(node=None) -> {armed, stops}` ([contract](contract.md)); with both:
- **Switch-off.** While a marked function shows a state other than `off` / `inactive`, a background reader (`TeleopBridge.start_watch`, every 0.1 s, never
  while none is on) asks the hook. `armed: false`, or a `stops` count above the one seen on the previous reading, sends `disable` to the marked functions (a disarm
  that goes on repeats it every 0.5 s). Measured on the SG2 sim: Disarm at the service to the last follower command 0.017 to 0.095 s (4 runs). The skills
  `robot_disarm` / `robot_stop` and the Stop button already switch teleop off through `run_control` (a run starts or Cancel).
- **Start refused.** A marked function is not switched on while the hook says `armed: false`: 409 `the robot is disarmed: arm it first`
  from `POST /teleop/{name}/enable` and `/teleop/leader_follow/enable`, and `TeleopBridge.command` returns False. An entry without the mark (the default) is not affected.
- **Not known is not an alarm, but it fails closed (job RV1).** No hook, `{}`, an error or a timeout: one such poll cuts nothing and refuses no start (a scene server
  without `/safety` still lets an UNMARKED function work). But a marked function is not left on for ever by a status nobody can read: after `SAFETY_UNREADABLE_POLLS`
  (`core/teleop.py`, 50 consecutive unreadable polls = 5 s at 10 Hz) the bridge sends `disable` to the marked functions that are on (then every 0.5 s while it goes on, as for a
  disarm), reason `safety status unreadable` (`TeleopBridge.last_cut_reason`, one warning in the log). One readable poll resets the count; a function that is off is never
  cut and not polled for. So a robot pack marks `needs_armed` only when its service answers `/safety`: a marked function on a service without the route is switched off after 5 s.

**`/estop/state`** (for controllers outside the agent, e.g. robot_teleop): std_msgs/String JSON `{"estopped": true | false}`,
reliable + transient_local, depth 1, on the agent's node (same `ROS_DOMAIN_ID`). The publisher is made when that node
starts; without ROS there is none. `true` on every press; `false` only after an accepted clear (so never from a pack that
has an `estop` hook but no `estop_clear`: its controllers stay latched until restarted); nothing at startup. It is sent
from its own thread, so it cannot hold up a stop. **An agent restarted while latched sends no `false`:** a controller that
heard `true` stays latched until somebody presses clear on the new agent (or the controller is restarted). It is a message,
not a safety circuit.

**Nothing a skill sends gets out while latched.** One gate (`connect/stop_gate.py`) stands before every send: topic agents
(`TopicAgent.send` / `publish`), the robot bus (`publish`, `call_service`, `send_action`, controller switches; `Ros2Bus`
and `FakeBus`) and the sending methods of `agent.raw`. The bus and `raw` raise `BusEstopped` (a `BusRejected`); reads
(cameras, joint states, tf) are not affected. The core cannot tell a stop message from a motion message, so what passes is:

| Passes while latched | Why |
|---|---|
| the pack's `estop` / `estop_clear` hooks, the node's cancel hooks, each agent's `cancel` (a `cancel_func` too) | the stop path |
| threads those hand the pass to (`stop_gate.carry`, `run_parallel`), only while that hook is still running (join them) | a hook may work in parallel |
| a controller switch that activates nothing; a call to `.../_action/cancel_goal` | a disable or a cancel can only stop |
| the stop command a running skill declared (below), once | the only thing a skill can get out |

**A skill that drives a command channel itself** (a forward position controller keeps driving to its last target) declares
what stops it:

```python
from robot_agent.core import estop
with estop.stop_command(lambda: [(CommandChannelSpec('arm', topic), measured_positions())]):
    drive()
```

A press while the block is open calls the builder once and publishes its vectors once, through `get_bus()`. The builder
runs outside the stop path, so it can read but not send; a vector with a NaN or infinite value is not sent; a builder that
raises, or is not ready in 5 s, is reported (`ok: false`, `errors.stop_command`) and does not delay the hook. Nothing is
repeated by a later press, and a block opened while already latched sends nothing. Limits (clipping) and freshness of the
values are the skill's job. A press first waits up to 0.2 s for sends already under way, so that no older target follows.

The pass belongs to one thread: no new thread, pool worker or asyncio task inherits it. A pack hook that sends from a
thread of its own wraps its target, `threading.Thread(target=stop_gate.carry(work))`; `carry` cannot open a pass.
A service or action client agent also refuses while latched (a node made after the press too). The blocking
`raw.call` / `raw.send_goal` check and send in one step under the gate, then wait outside it.

`stop_gate.stop_path()` is the core's: a pack or skill does not call it. Not covered: a skill that reaches past these doors
(`agent.executor`, its own rclpy node or `get_bus()` in another process), and goals a skill sent with `send_action`
before the press (the node's cancel does not know them).

A run the stop ends says so: its `stopped` / `done` events carry `msg: "Stopped by the emergency stop"` and
`code: "estop"` (also when the latch was cleared before the run ended). A user's cancel keeps
`"Cancelled by user"`. Run records written by a loop before the event leaves it keep the loop's own words.

**A pack that owns its motion** (for example while a policy drives it) has two optional hooks, used by
`core/direct_command.py`: `command_scope(name)`, a context manager around every command that goes to a device agent
without a skill (`POST /agent/<name>/send`, a client agent's `GET`, answered 409, and a plan step naming an agent) that
yields None or the refusal to answer; and `motion_owned()`: while it is true after a Stop (the button, a spoken stop,
`/runs/{id}/cancel`), that Stop counts as stopped work, so a new command is refused and nothing is cleared
([run_manager](run_manager.md#after-a-stop)). The core asks `motion_owned()` only while a Stop is open and outside its
run lock; a Stop pressed while it answers is kept; a hook that raises is logged and read as "not owned". A direct send
first clears a finished Stop, then enters `command_scope`, so a pack may claim the robot there.
Stop and the emergency stop ask neither.

Who may release the latch: the same callers as for any command, [Who may command](#who-may-command); pressing the stop is
open to every origin and address. The dashboard asks the operator to have the robot in sight; the server cannot check that.

Limits: the latch is in the agent process (a restart starts unlatched; a robot service keeps its own latch, which a clear
also reaches), and a command line (`cli.py`) is another process that this latch does not cover.

## Connection guard

A user-added topic connection can carry a **guard**: a check from the robot's own pack that limits what the connection
may send, so `node.agents[name].send(data)` is bound by the robot's safety rules and not only by the e-stop latch.

- **Off by default.** A connection without the `guard` key (or `"guard": "none"`) behaves exactly as before; an old
  `connections.json` loads unchanged. The key is saved and loaded with the rest of the connection config.
- **Select:** `"guard": "<name>"` in the connection config. The name must have been registered, else the connection fails
  at creation with `unknown guard` (it never starts unguarded).
- **Register (the robot pack, at import):** `connect/guard.py` is pure Python, with no robot names in the core:

```python
from robot_agent.connect.guard import allow, refuse, register_guard
def make(config):                                   # one guard per connection; config = that connection's config
    def guard(data, agent):                         # return allow(data or clipped data) or refuse(code, message)
        return refuse('too_fast', 'speed over limit') if data['v'] > LIMIT else allow(data)
    return guard
register_guard('my_limit', make)
```

- **Order:** `TopicAgent.send` asks the stop gate first, then the guard. A refusal answers
  `{'isdone': False, 'code': 'guard', 'msg': '<id>: <message>', 'guard_code': '<code>'}` and publishes nothing; an allow
  publishes the returned (possibly clipped) data. A guard that raises, or returns anything else, refuses (fail closed).
- **Stop path is never guarded:** a send inside `stop_gate.stop_path()` (stop commands, cancel hooks) skips the guard, so a
  guard cannot hold back a stop. The periodic `publish()` (timer topics) carries no skill data and is not guarded.
- **Not a replacement for `stop_gate`:** the guard limits normal commands; the latch still blocks every send first.
  Only topic publishers are guarded; service, action and raw sends are not.

## Who may command

One rule for every state-changing request (POST, PUT, PATCH, DELETE) and every websocket that can command, here and in
robot_fleet, enforced in front of the routes (`api/origin_guard.py`, rule in `api/trusted_dashboards.py`). A route added
later is guarded without further code. Reading (GET, HEAD, OPTIONS) is unchanged and open.

1. **Address of the caller** (the TCP peer): loopback, private (RFC1918, IPv6 ULA) or link-local. Anything else is refused,
   also for a program without `Origin`. `100.64.0.0/10` (some VPNs) and public IPv6 addresses are refused.
2. **Page** (the `Origin` header):

| `Origin` | answer |
|---|---|
| none (a program, robot_fleet) | allowed |
| in the trusted list (exact scheme, host, port) | allowed |
| its host equals the host of the request's `Host` (ports may differ) and is an IP address, `localhost` or this machine's name (`<name>`, `<name>.local`) | allowed |
| anything else: another host, another domain name even when `Origin` and `Host` agree (DNS rebinding), `null`, a malformed or repeated header | 403 |

A loopback `Origin` is no longer allowed by itself: `http://localhost:3000` calling `http://192.168.1.5:8001` is refused.

**The machine's file** is `api.local` at the root of the robot_agent checkout (git-ignored; the agent in a container and
`make` on the host read the same file; `ROBOT_API_FILE` names another one). One line per item, `#` comments:

    host=127.0.0.1            # or 0.0.0.0: who the API listens to at the next `make run`
    http://localhost:3007     # trusted dashboards: http://host:port, https://host, or * (any web page; warned about)
    http://127.0.0.1:3007

A missing file means these three lines. An unreadable or malformed one means the same plus a warning: never `*`, never the
network. An existing file replaces the default list (no list line: nobody is listed; no `host=`: 127.0.0.1). The list is
read on every request (no restart); the host applies at the next `make run`. No HTTP route writes the file. Commands, in a
robot repo (one robot_agent checkout, so one file for the robots of this machine):

    make api-list                                           # host and trusted dashboards
    make api-add URL=http://192.168.1.20:3007/any/page      # cut to http://192.168.1.20:3007
    make api-delete URL=http://192.168.1.20:3007
    make api-set URL="http://a:3007 http://b:3007"          # replace the list; URL="" empties it, URL='*' any
    make api-set HOST=0.0.0.0                               # remembered; HOST=127.0.0.1 closes; may go with URL=
    make run SIM=mujoco API_HOST=0.0.0.0                    # this run only, not saved

A refused request answers 403 `{detail, command}`; `detail` holds the exact `make api-add URL=<origin>` line and the page
can read it. A refused websocket is closed before it opens; `GET /robot/dashboards` tells a page
`{allowed, reason, command, dashboards}`. robot_fleet keeps its own file with the same commands.

**Only on the robot computer itself** (the TCP peer is loopback, whatever the page, the list or the open network; the
page rule applies on top): what can define code, keys or the robot's settings. `/connects*` (a connect's `run_func` is
executed), `/ai/cards*` (addresses and models of the AI servers) and `GET /ai/models` (the request chooses the
address the robot calls; checked in the route, no redirect is followed), `/skills*` (add, edit, delete, reload), `/skill-configs*`, `/config/locations*`, `POST /agent/api-key` (one line
only), `POST /agent/llm-config`, `PUT /robot/languages`, `POST /map/snapshot` (not its `preview`). Another machine gets 403
`{local_only: true}`. A browser ON the robot must reach the API by a localhost address: through the machine's LAN address
the peer is not loopback. A proxy or tunnel on the robot computer makes its callers count as the robot computer.

Other file-writing routes stay with the trusted dashboards, because they hold operator data made of existing skills, text or
recordings, never code, keys or settings: `/buttons*`, `/poses*` (also the pose speed), `/recordings*` (delete moves to the
trash), `/recorder/*`, `/agent/world` (what the robot believes), `/agent/listen/*`.

**A path with a control character** (`%0A`, `%0D`, `%00`, ...) is refused on every state-changing request and websocket,
from every caller, before any rule is read. Rules are matched on the path the router matches (without `root_path`).

### What a request may choose

- **Planner** (`/ws/agent` `planner` / `generator`, `GET /planner/prompt?planner=`): built-in names and installed entry
  points. `package.module:Class` is refused unless it repeats `ROBOT_AGENT_PLANNER` or `ROBOT_AGENT_SAGE_GENERATOR` of the
  robot computer (the manifest has no key that names a planner).
- **Run options `understand_url`, `translate_url`, `dialog_url`, `repair_url`, `trace_dir` / `trace.dir`** (where model
  calls go, where the trace is written): only from the robot computer itself. Environment and manifest are unchanged.

`api/request_limits.py`. A refused run answers an `error` event; a client that only watches an active run is not affected.

**Open to everyone** (preflight included; also `POST /teleop/{name}/enable` with `{"on": false}`) (any page, any address): `POST /robot/estop`, `POST /agent/cancel`, `POST /runs/{run_id}/cancel`, `POST /runs/{run_id}/pause`, and
the websockets that only send data, `/ws/events` and `/ws/camera/<id>` (a viewer may ask a camera for one picture).

Pause is open because it can only hold: it turns a running run into a paused one, which waits between two steps. It sends
nothing to the robot, calls no cancel or resume hook and cannot undo a cancel. It is not a stop: the step in flight
finishes. Resume is guarded; after it the planning loop looks at the world again (and finds the object anew before a Pick),
as after any pause.

**Stopping by words needs a trusted page.** "stop", typed or spoken into a run, goes through `/runs/{run_id}/inject` or
`/ws/agent`, which also take new tasks and are therefore guarded. The Stop and emergency-stop buttons (the open routes
above) work from any page and address.

**Guarded**: every other POST / PUT / PATCH / DELETE (skills, buttons, connects, configs, locations, poses, teleop,
recorder, recordings, map snapshot, runs resume / inject, listen answers, `qa/end`, `/skill/<name>`,
`/agent/<name>/send`, keys and settings, `/robot/estop/clear`) and the websocket `/ws/agent`.

**Not covered**: GET routes (a GET that probes devices, `?fresh=1`, stays open); the standalone `connect/` servers and
external-skill servers (not the agent); a robot repo's internal service, which stays on loopback with its own check.

**What it is not**: authentication. There is no login. When the API listens on the network (`make api-set HOST=0.0.0.0`; the
default is `127.0.0.1`), any program on the local network can command the robot, including routes that register
skills and so run code on the robot computer. Behind a proxy or tunnel on the robot computer every caller looks local
(`X-Forwarded-*` is not meant to be trusted: start uvicorn with `proxy_headers=False`).

## Computers that may edit settings (`admin=`)
A line `admin=<IP>` in `api.local` (one computer of the local network) lets it use every local-only route from its dashboard:
configs, locations, AI cards, connections and skills. Connections and skills define code: that computer can run code on the robot.
Name only your own computer. No line = only the robot computer itself.

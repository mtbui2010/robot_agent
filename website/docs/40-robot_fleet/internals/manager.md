# Internals: the manager (orchestrator, scheduler, spoke)

**Level: Internals.** Read the [overview](../overview.md) and [Concepts](../concepts.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** the `Orchestrator` runs one loop per approved plan; each pass it asks the pure `Scheduler` which ready goals go to which free robot, takes the places in the pure `LockTable`, and starts one asyncio task per goal that talks to the robot through an `HttpSpoke`.

## 1. The parts

Roughly 10 000 lines in `robot_fleet/robot_fleet/`. The core is small; most files serve the dashboard (presets, voice, map, event log). Rule 5 of `CLAUDE.md`: pure logic has no IO and no clock.

| Module (lines) | Job | Pure? |
|---|---|---|
| `orchestrator.py` (920) | the only owner of state: plans, active goals, lost robots; start, finish, liveness, stop | no (asyncio, injected `clock`) |
| `scheduler.py` (247) | goal state machine and the choice of a robot | yes |
| `graph.py` (102) | goal footprints and the `after` edges | yes |
| `assign.py` (157) | tiers, `first_idle`, `earliest_finish` | yes |
| `locks.py` (40) | exclusive places, all or nothing | yes |
| `models.py` (144) | `Goal`, `GoalNode`, `Plan`, `Outcome`, `Release`, `RobotInfo`, states | yes |
| `config.py` (187) | `fleet.yaml` to `FleetConfig` ([next page](fleet-yaml.md)) | no (reads a file) |
| `spoke.py` (246), `ports.py` (45) | the `Spoke` protocol and `HttpSpoke`, one per robot | no (HTTP, WebSocket) |
| `registry.py` (66) | one spoke per robot, the manifests, the `lost` set | no |
| `api.py` (260) and `api_*.py` | FastAPI routes, `WS /ws/fleet` | no |
| `events.py` (47) | `EventHub`: every published event, one queue per WebSocket client | no |

**Is there a task queue?** Not as an object. The queue is the set of goals in state `READY` inside each `Plan`, walked in `plan.order`. A goal leaves it when `next_releases` gives it a robot (`scheduler.py:86`, in section 4).

## 2. Wiring at start: `main` (`__main__.py:12`)

=== "Idea"

    **In one line:** read the file, build five objects, hand them to one `Orchestrator`, serve the API.

    ![How the manager is put together](../img/fleet-manager-wiring.svg)

    *Teal border: the object that owns the state. Example: `make run` on `robot_fleet/fleet.yaml` starts `serve --config fleet.yaml --port 8100`.*

    | Step | What happens | Where |
    |---|---|---|
    | 1. Read | `load` turns `fleet.yaml` into a `FleetConfig` or raises `ConfigError` | `load`:40 |
    | 2. Hub | an `EventHub` keeps every event and feeds each WebSocket client | `EventHub`:41 |
    | 3. Orchestrator | built with a `Registry`, a `Scheduler`, a `LockTable` and the hub | `Orchestrator`:42 |
    | 4. Event log | a tap on the hub; writes nothing unless `policy.event_log` is set | `attach_event_log`:43 |
    | 5. Serve | `create_app` adds the routes; `proxy_headers=False` so the caller's address is the real TCP peer | `create_app`:46 |

    ??? note "Details: what the Orchestrator keeps"
        `__init__`:74 lists the state: `plans`, `_rstate` (idle, busy, lost, per robot), `_active` (robot to its running goal), `_holding` (what a robot still holds), `_drained`, `_goal_tasks`, `_drivers` (one task per approved plan) and the injected `clock`. Nothing is persisted except the robot list in `fleet.yaml`, the optional history file and the presets file.

=== "Real code"

    ```python linenums="29" title="robot_fleet/robot_fleet/__main__.py, lines 29-47 (the wiring in main)"
    --8<-- "robot_fleet/robot_fleet/__main__.py:29:47"
    ```

    ```python linenums="74" title="robot_fleet/robot_fleet/orchestrator.py, lines 74-117 (Orchestrator.__init__)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:74:117"
    ```

## 3. From a request to a checked plan: `submit` and `_understand`

=== "Idea"

    **In one line:** store the request, ask one idle robot to turn it into goals (without moving), order the goals, and refuse the plan if any goal has no robot.

    ![From text to an awaiting plan](../img/fleet-manager-plan.svg)

    *Example: the request of task `c05` (three sentences) becomes goals `g1, g2, g3`. Orange border: the refusal. Teal border: the plan waits for a person.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Store | a new id `p1, p2, ...`, state `understanding`; the work runs in a background task | `submit`:363 |
    | 2. Choose who reads | idle robots only, not one already reading another request; on `refused` the next robot is tried | `_understand`:444 |
    | 3. Read the events | the `understand` event holds the goals; a robot's own read-back after it is ignored; a real question goes to the person | `_ask_robot`:412 |
    | 4. Order | ids `g1..gN`; goal j comes after goal i when they share an object or place; a cycle raises `GraphError` | `_build`:58 |
    | 5. Make the plan | root goals start `READY`, the rest `PENDING`; plan state `awaiting_approval` | `build_plan`:90 |
    | 6. Preview and gate | `feasible_robots` for each goal; none means `REFUSED`; `approval: auto` approves at once only if no robot is real | `_understand`:444 |

    ??? note "Details: a question is not a read-back"
        After the goals arrive, a `clarify` event that looks like "Is that right?" is the robot's own read-back. The manager closes the socket and makes its own read-back. Any other `clarify` (for example "Where is it?") is a real question: it is stored in `plan.questions`, published as a `question` event, and answered through `POST /fleet/plans/{id}/answer`. The comment inside `_ask_robot` records the 2026-11-23 run that got this wrong.

=== "Real code"

    ```python linenums="363" title="robot_fleet/robot_fleet/orchestrator.py, lines 363-374 (submit)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:363:374"
    ```

    ```python linenums="412" title="robot_fleet/robot_fleet/orchestrator.py, lines 412-442 (_ask_robot)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:412:442"
    ```

    ```python linenums="444" title="robot_fleet/robot_fleet/orchestrator.py, lines 444-490 (_understand)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:444:490"
    ```

    ```python linenums="58" title="robot_fleet/robot_fleet/graph.py, lines 58-81 (_build)"
    --8<-- "robot_fleet/robot_fleet/graph.py:58:81"
    ```

    ```python linenums="90" title="robot_fleet/robot_fleet/graph.py, lines 90-102 (build_plan)"
    --8<-- "robot_fleet/robot_fleet/graph.py:90:102"
    ```

## 4. One scheduling pass: `_drive`

=== "Idea"

    **In one line:** after the person approves, one loop per plan wakes (every 0.2 s or when something changes), and for each ready goal picks a free robot and takes its places.

    ![One scheduling pass](../img/fleet-manager-pass.svg)

    *Orange border: why a ready goal may not start now. It is tried again at the next pass.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. The loop | refresh manifests if unknown, call the scheduler, start each release, sleep until woken or `POLL_S` | `_drive`:555 |
    | 2. Ready goals | walk `plan.order`; only `READY` goals; skip the rest once no free robot is left | `next_releases`:72 |
    | 3. Candidates | feasible robots, narrowed to the robot of an earlier goal that shares the object (sticky), minus drained ones | `_pick`:148 |
    | 4. Choose | tier first (holding, failing), then `first_idle` or `earliest_finish`; may answer "wait" | `choose`:92 |
    | 5. Take the places | the goal's `exclusive` places, all or nothing, in sorted order so two goals cannot deadlock | `try_acquire`:12 |
    | 6. Release | state `RELEASED`, robot and `Choice` stored, attempt plus one | `next_releases`:72 |

    ??? note "Details: waiting for a better robot"
        With `earliest_finish`, `choose` may return no robot but a *wait*. `next_releases` then records `waiting_since` and adds the promised time to that robot's queue, so the next goal sees it as busier. A goal waits at most `max_wait_s` (120 s, an assumption), then goes to the idle robot (`mode: waited_out`). With no measured duration for some feasible robot, it falls back to `first_idle`: never a guess.

=== "Real code"

    ```python linenums="555" title="robot_fleet/robot_fleet/orchestrator.py, lines 555-582 (_drive)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:555:582"
    ```

    ```python linenums="72" title="robot_fleet/robot_fleet/scheduler.py, lines 72-109 (next_releases)"
    --8<-- "robot_fleet/robot_fleet/scheduler.py:72:109"
    ```

    ```python linenums="148" title="robot_fleet/robot_fleet/scheduler.py, lines 148-160 (_pick)"
    --8<-- "robot_fleet/robot_fleet/scheduler.py:148:160"
    ```

    ```python linenums="92" title="robot_fleet/robot_fleet/assign.py, lines 92-112 (choose)"
    --8<-- "robot_fleet/robot_fleet/assign.py:92:112"
    ```

    ```python linenums="12" title="robot_fleet/robot_fleet/locks.py, lines 12-27 (try_acquire, release)"
    --8<-- "robot_fleet/robot_fleet/locks.py:12:27"
    ```

## 5. Running a goal and settling its outcome: `_run_goal`, `_finish`

=== "Idea"

    **In one line:** one asyncio task streams the robot's events; the last event decides the outcome; the scheduler then frees the places, frees or cancels the goals that come after, and the plan state follows.

    ![What happens when a goal ends](../img/fleet-manager-outcome.svg)

    *Orange border: the two ways a goal does not simply finish. Teal border: the plan state is always computed from the goals, never set by hand.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Start | the robot is marked busy and a task is created | `_start_goal`:616 |
    | 2. Stream | the goal is sent with `client_ref` and `busy: refuse`; a `refused` event means "not started" | `run_goal`:212 |
    | 3. First event | `RELEASED` becomes `RUNNING`; from here the goal is never reassigned | `_run_goal`:631 |
    | 4. Last event | `done` gives `success`, `failed` or `aborted`; a stream that ends without `done` is `failed` with code `lost` | `_run_goal`:631 |
    | 5. Settle | busy refusal returns the goal to `READY`; success `DONE`; otherwise `FAILED` and the dependents `CANCELED` | `on_outcome`:199 |
    | 6. Bookkeeping | locks are kept only for a `lost` robot; measured history, issues and robot state are updated (what the robot still holds is noted earlier, in `_run_goal`); waiting loops are woken | `_finish`:687 |

    ??? note "Details: a refusal for a stop is not retried"
        `refused` with reason `stopping` or `estopped` becomes a *failed* goal with code `cancelled` or `estop` (`models.py::STOP_REFUSALS`), so a robot that was stopped never starts by itself. Only `busy` returns the goal to `READY`, and that robot gets a one-second cooldown (`BUSY_COOLDOWN_S`).

=== "Real code"

    ```python linenums="616" title="robot_fleet/robot_fleet/orchestrator.py, lines 616-625 (_start_goal)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:616:625"
    ```

    ```python linenums="631" title="robot_fleet/robot_fleet/orchestrator.py, lines 631-661 (_run_goal, first half)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:631:661"
    ```

    ```python linenums="662" title="robot_fleet/robot_fleet/orchestrator.py, lines 662-685 (_run_goal, second half)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:662:685"
    ```

    ```python linenums="212" title="robot_fleet/robot_fleet/spoke.py, lines 212-232 (run_goal)"
    --8<-- "robot_fleet/robot_fleet/spoke.py:212:232"
    ```

    ```python linenums="199" title="robot_fleet/robot_fleet/scheduler.py, lines 199-221 (on_outcome)"
    --8<-- "robot_fleet/robot_fleet/scheduler.py:199:221"
    ```

    ```python linenums="687" title="robot_fleet/robot_fleet/orchestrator.py, lines 687-721 (_finish)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:687:721"
    ```

## 6. A robot that vanishes, and Stop

=== "Idea"

    **In one line:** a running robot that stops answering is marked `lost` and its goal fails; Stop cancels every robot at the same moment.

    ![Two ways a goal ends early](../img/mg-lost-stop.svg)

    *Caption: top row, the liveness check (default `liveness_s` is 10 s, so a probe every 5 s). Bottom row, `POST /fleet/stop` (`stop`:194, last block of the Real code tab). Orange border: the one case that leaves locks behind. Teal border: the plan state after a Stop.*

    | Rule | Detail | Where |
    |---|---|---|
    | Probe | every `liveness_s / 2` seconds, each robot with a running goal (or already lost) is asked `GET /runs`; no answer for `liveness_s` (10 s) means lost | `_liveness`:731 |
    | Lose | the goal is cancelled and finished as `failed`, code `lost`, **keeping its locks**: only an operator frees them | `_lose`:748 |
    | Stop all | `cancel` is sent to every robot in parallel with a 5 s limit each; while it waits no goal can start | `stop_all`:772 |
    | After the answers | the `stop` event lists the robots; goals become `CANCELED`; plans become `STOPPED`; warnings are kept as plan warnings and open `stop_warning` issues | `stop_all`:772 |
    | Scheduler part | every unfinished goal is `CANCELED`; locks are freed except those of lost robots (`keep`) | `stop_all`:223 |
    | The robot's call | `POST /agent/cancel`; a failed call or an empty `cancelled` list while a goal ran becomes a warning | `cancel`:127 |

    ??? note "Details: a robot that is still planning"
        A goal can be `RUNNING` before the robot made its first step (no `step_start`). Stop then cancels nothing, which is normal. `still_planning` clears that warning and the `stop` event lists the robot under `planning` (`worldnote.py`), so a person is not told a cancel failed when nothing had moved.

=== "Real code"

    ```python linenums="731" title="robot_fleet/robot_fleet/orchestrator.py, lines 731-746 (_liveness)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:731:746"
    ```

    ```python linenums="748" title="robot_fleet/robot_fleet/orchestrator.py, lines 748-759 (_lose)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:748:759"
    ```

    ```python linenums="772" title="robot_fleet/robot_fleet/orchestrator.py, lines 772-802 (stop_all, first half)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:772:802"
    ```

    ```python linenums="803" title="robot_fleet/robot_fleet/orchestrator.py, lines 803-831 (stop_all, second half)"
    --8<-- "robot_fleet/robot_fleet/orchestrator.py:803:831"
    ```

    ```python linenums="223" title="robot_fleet/robot_fleet/scheduler.py, lines 223-234 (Scheduler.stop_all)"
    --8<-- "robot_fleet/robot_fleet/scheduler.py:223:234"
    ```

    ```python linenums="127" title="robot_fleet/robot_fleet/spoke.py, lines 127-145 (HttpSpoke.cancel)"
    --8<-- "robot_fleet/robot_fleet/spoke.py:127:145"
    ```

    ```python linenums="193" title="robot_fleet/robot_fleet/api.py, lines 193-202 (the Stop and Emergency stop routes)"
    --8<-- "robot_fleet/robot_fleet/api.py:193:202"
    ```

## 7. Where to extend

- **A new rule for choosing a robot:** a tier or a policy in `assign.py::choose`, plus a key in `PolicyCfg` ([fleet.yaml](fleet-yaml.md)). Keep it pure: facts come in through `Facts`.
- **A new kind of goal:** no code. Robots report `goal_kinds` in their manifest; `kinds.py` reads them (and `compat/needs_v1.json` for old robots).
- **A new event:** `Orchestrator._pub(...)`; clients read it on `WS /ws/fleet`.
- **A test without robots:** `fakes.py::FakeSpoke` answers with scripted latency and outcomes (`tests/test_scheduler.py`, `tests/test_orchestrator.py`).

## Sources and status

| Claim | File |
|---|---|
| Wiring | `robot_fleet/robot_fleet/__main__.py` |
| Plan, pass, run, finish, liveness, stop | `robot_fleet/robot_fleet/orchestrator.py`, `scheduler.py`, `graph.py`, `assign.py`, `locks.py`, `spoke.py` |
| Intended behaviour (where it differs, the code wins) | `robot_fleet/docs/SPEC.md` sections 4 to 6 |

**Run:** nothing (read from code). **Not run:** the manager, the tests (`make test`), the replay. Line numbers were checked with `sed -n` on 2026-12-23.
**Doubt:** `docs/SPEC.md` section 9 lists an older constructor signature (`Orchestrator(cfg, registry, scheduler, locks, sink, *, clock)`); the code also takes `wall` (`orchestrator.py:74`). The code is the truth here.

# robot_fleet: how it thinks

**Level: Understand.** Read the [overview](overview.md) first. After this page: [the manager](internals/manager.md) and [fleet.yaml](internals/fleet-yaml.md).

**In one sentence:** the manager turns one request into a small graph of goals, a person approves it, then each ready goal goes to one free robot, and a started goal is never taken back.

## 1. Two tiers: who and when, then how

| Question | One `robot_agent` | The fleet manager |
|---|---|---|
| Who reads the request text? | its own planner | **one** idle robot reads it and returns goals; the manager uses no LLM |
| Who decides how to move, grasp, retry? | the robot | still the robot |
| Who decides which robot does which goal? | nobody (there is one) | the manager, by rules |
| What runs in parallel? | nothing: one thing at a time | goals that share no object and no place |
| What does a robot see of the others? | nothing | nothing; only the manager sees all (`docs/traffic.md`) |
| Where are the places? | the robot's own map | `fleet.yaml` maps a *logical* place name to each robot's own key |

The manager uses place *names*, never coordinates. So robots with different maps can share one fleet (`docs/SPEC.md` header).

## 2. A task becomes a graph of goals

![One request through the manager](img/fo-task-flow.svg)

*Real run: task `c05` of the two-robot demo (2026-11-21). Teal border: the human gate. Orange border: where a plan can be refused. Times are the robots' own `duration_s`.*

The text (`robot_fleet/demos/tasks_symbolic.json`, task `c05`): "Take the red mug from the counter in the kitchen and put it on the coffee table. Then move the red mug from the coffee table to the side table. Also put the brown glasses from the nightstand in the bedroom on the bed."

What the manager made of it (`robot_fleet/demos/results_symbolic/two/task_05.json`):

| Goal | What | `after` | Robot | Result |
|---|---|---|---|---|
| `g1` | red mug: counter@kitchen to coffee_table@living | none | `a` | done, 77.2 s |
| `g2` | red mug: coffee_table@living to side_table@living | `g1` | `a` | done, 24.3 s |
| `g3` | brown glasses: nightstand@bedroom to bed@bedroom | none | `b` | done, 38.8 s, same time as `g1` |

`g2` waits for `g1` because both name the red mug. `g3` shares nothing, so it runs at once on the other robot.

??? note "Details: why `g2` stays on robot `a`"
    In that demo the robots live in two separate worlds. The mug moved in world `a` does not exist in world `b`. So `sticky_chains` (default on, `robot_fleet/config.py:71`) keeps a goal that shares an object on the robot that ran the earlier goal.

## 3. Eight rules pick the robot

![The checks before a goal starts](img/fo-rules.svg)

*The checks for one goal, here `g2`. Teal border: the choice. Orange border: no robot is free, so the goal waits.*

| # | Rule | Real file |
|---|---|---|
| 1 | Goals that share an **object** or a **place** are ordered. Others are independent. "then" adds order only if listed in `order_words` (default: none). | `graph.py::_build` |
| 2 | A goal is **ready** when every goal it comes after is `done`. | `scheduler.py::refresh` |
| 3 | A robot is **feasible** if it can do that kind of goal and has a key for every place of the goal. | `scheduler.py::feasible_robots` |
| 4 | Only **free** robots count: idle, not drained, not lost. | `orchestrator.py::_idle` |
| 5 | Places listed in `exclusive` are held by one goal at a time (all or nothing). | `locks.py::LockTable` |
| 6 | A robot that still holds an object, or keeps failing this kind of goal (`avoid_failing`), is chosen last. | `assign.py::choose` |
| 7 | Among the rest: `first_idle` (fewest goals so far, then id; the default) or `earliest_finish` (measured medians). | `assign.py` |
| 8 | A goal that has **started** is never given to another robot. | `scheduler.py::on_outcome` |

The manager records why it chose (`Choice.why`). The default is `"first idle"` (`assign.py::_first_idle`).

??? note "Details: when parallel helps, and when a goal fails"
    From `demos/results_symbolic/summary.md` (same tasks, wall seconds):

    | Task | Shape | 2 robots | 1 robot |
    |---|---|---|---|
    | 01 | two independent goals | 115.2 | 149.8 |
    | 02 | a chain of 3 goals on one object | 140.9 | 138.9 |
    | 05 | a chain of 2 plus one independent goal | 153.5 | 152.2 |

    A chain cannot be split; the long chain sets the time. Parallel runs only help independent goals.

    Task `07`: `g1` ended `failed` with code `blocked` ("no free spot on nightstand@bedroom"). `g2` (after `g1`) became `canceled`. `g3` (independent) on robot `b` was `done`. The plan state was `failed`. That is the default `on_fail: continue_independent`; `stop_all` would cancel every pending goal.

    **Stop:** a person can always press Stop. The manager sends `cancel` to every robot in parallel; each stops in place. An empty or failed cancel is shown as a warning (`CLAUDE.md` rule 4).

## 4. What the manager knows about each robot

| Source | Facts | Used for |
|---|---|---|
| `fleet.yaml` (declared) | `id`, `url`, `real`, `start_hint`, `travel`; its row in each `places` entry | where to call; real or simulated; which places it reaches |
| `GET /robot/manifest` (asked) | `plan_actions`, `places`, `goal_kinds`, `backend`, ... (`models.py::RobotInfo`) | which goals it can take |
| the manager's memory (measured) | state `idle/busy/lost`, `active_goal`, `holding`, `health`, drain flag, `estop` | who is free, who is chosen last |

Two facts to remember:

| Fact | What happens | Where |
|---|---|---|
| **`real` is declared, not asked** | a robot's answer never overrides it; no `real` means real | `registry.py:46-47` |
| **No answer is `lost`** | after `liveness_s` (default 10 s, an assumption) the running goal fails with code `lost`; it is not reassigned; its exclusive places stay locked until an operator calls `POST /fleet/locks/{resource}/release` | `config.py:67` |

## 5. How it talks to robot_agent

![What the manager asks a robot](img/fo-spoke.svg)

*One `HttpSpoke` (the manager's side of one robot) per robot. Orange border: the call that stops motion.*

Everything is HTTP and WebSocket. The manager imports only `robot_agent.contract`, never the robot's engine (`CLAUDE.md` rule 1). The robot's side is in `robot_agent/docs/fleet_seams.md`.

| Call | Meaning | In `spoke.py` |
|---|---|---|
| `GET /robot/manifest` | who are you, what can you do | `manifest`:76 |
| `GET /runs` | are you alive, is a run active | `status`:113 |
| `WS /ws/agent` with `goals_only` | read this text, return goals, do not move | `understand`:191 |
| `WS /ws/agent` with `goals` and `client_ref` | run exactly this goal | `run_goal`:212 |
| `POST /agent/cancel` | stop now | `cancel`:127 |
| `POST /robot/estop`, `/robot/estop/clear` | emergency stop and its release | `estop`:93, `estop_clear`:96 |

??? note "Details: the first message of a goal run (read from code, not captured from a live socket)"
    ```python linenums="212" title="robot_fleet/robot_fleet/spoke.py, lines 212-232 (run_goal)"
    --8<-- "robot_fleet/robot_fleet/spoke.py:212:232"
    ```

    - `"busy": "refuse"` makes a busy robot answer `refused` instead of mixing the goal into its running work.
    - `client_ref` (`plan_id`, `goal_id`, `attempt`, `hash`) lets the robot answer `duplicate` to a goal it already saw. A retry never runs twice.
    - A connection that drops gives a failed `done` with code `lost` (`spoke.py::_stream`).

## Check yourself

1. Why does the manager use place *names* and not coordinates?
2. A goal has started on robot `a`, then `a` stops answering. Does robot `b` get the goal?
3. What does a robot that never declared `real` need before it moves?

??? success "Answers"
    1. Robots can have different maps. A logical name in `places` maps to each robot's own key.
    2. No. After `liveness_s` the goal fails with code `lost`. A started goal is never reassigned.
    3. A person must approve the plan. `approval: auto` is refused while any robot is real (`config.py:125`).

## Sources and status

Read from `robot_fleet/docs/SPEC.md`, `CLAUDE.md`, `graph.py`, `scheduler.py`, `assign.py`, `locks.py`, `orchestrator.py`, `spoke.py`, `registry.py`, `config.py`, and the saved results `demos/results_symbolic/two/task_05.json`, `task_07.json`, `summary.md`. **Run:** only `python3 -I` scripts that print result files. **Not run:** the manager and any robot. The times come from a run of 2026-11-21 stored in the repository; I did not repeat it. The demo used two *symbolic* robots (simulated, no physics), so the times show the shape of the schedule, not real motion.

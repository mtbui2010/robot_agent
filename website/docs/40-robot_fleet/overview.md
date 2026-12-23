# robot_fleet: the manager of several robots

**Level: Use.** New here? Read [Home](../index.md) first. Next: [Concepts](concepts.md).

**In one sentence:** `robot_fleet` is one program (the *manager*) above several `robot_agent` robots. It decides **who** does each task and **when**. Each robot still decides **how**.

![The manager between the person and the robots](img/fo-overview.svg)

*Teal border: the manager. The two robots and their ports come from the real `robot_fleet/fleet.yaml`. Arrows read "talks to".*

!!! warning "Real robots"
    The manager can approve motion of real robots and has no login. It listens on `127.0.0.1` on purpose. A robot that does not say `real: false` is treated as real, and every motion waits for a person to approve the plan.

## What it does, and what it does not

| It does | It does not |
|---|---|
| Turn one request into a small graph of goals | Move a robot itself, or use coordinates |
| Give each ready goal to one free robot | Plan how to grasp, retry or stay safe (that is [robot_agent](../30-robot_agent/overview.md)) |
| Wait for a person to approve the plan | Start the robots (you start them first) |
| Stop every robot in place, all at once | Show a screen (that is [robotapp](../50-robotapp/overview.md)) |

Words used here: a **goal** is one typed job such as `{type: on, object: red mug, from: ..., to: ...}`. A **plan** is the goals of one request plus their order. `fleet.yaml` is the one file that lists the robots, the shared places and the rules.

## Start here

| I want to | Go to |
|---|---|
| Run a fleet in simulation | [Run a fleet in simulation](../10-quick-start/fleet-sim.md) |
| Understand how it thinks | [Concepts](concepts.md) |
| Read the manager code | [Internals: the manager](internals/manager.md) |
| Edit the fleet file | [Internals: fleet.yaml](internals/fleet-yaml.md) |
| Make a new fleet repository | [fleet_pangyo7f](../60-demos/fleet-pangyo7f.md) |

Commands, all run in the `robot_fleet` folder (`make -n` only prints them):

| Command | What it does |
|---|---|
| `make run [FLEET=name] [CONFIG=file] [PORT=8100] [HOST=127.0.0.1]` | start the manager in the background |
| `make fleets` | list the preset configs in `demos/` |
| `make status` / `make logs` | ask `GET /fleet/robots` / follow the log |
| `make terminate` | stop the manager this Makefile started on `PORT` |
| `make ci` | architecture lint, then tests |

??? note "Details: what `make run` does, from `make -n run FLEET=symbolic` (2026-12-23)"
    The dry run prints only commands; none was run. Trimmed output:

    ```
    echo "config: fleet.yaml (FLEET=symbolic is ignored while fleet.yaml exists)"
    .../envs/sym/bin/python -m robot_fleet preflight --config "fleet.yaml" || true
    if ss -ltn 2>/dev/null | grep -q ":8100 "; then
    echo "port 8100 is already in use by another process (not started by this Makefile): choose another PORT=..."; exit 1; fi
    setsid nohup ".../envs/sym/bin/python" -m robot_fleet serve --config "fleet.yaml" --host 127.0.0.1 --port 8100 > "run/fleet-8100.log" 2>&1 & echo $! > "run/.fleet-8100.pid"
    ```

    Five steps:

    1. Stop the old manager this Makefile started (pid file only; `RESTART=0` skips).
    2. Pick the config: `fleet.yaml` if it exists, else `demos/fleet.<FLEET>.yaml`, else an empty `fleet.yaml` (robots are added later in the dashboard).
    3. Preflight: one warning per robot that does not answer. It never blocks.
    4. Refuse a busy port (`8100` by default).
    5. Start `python -m robot_fleet serve`, then wait up to 20 s until `GET /fleet/robots` answers.

    `HOST=0.0.0.0` is opt-in. The robots must run before you give a task; a fleet repository such as `fleet_pangyo7f` starts both with one `make run`.

??? note "Details: the usual calls for one task"
    The full API list is `robot_fleet/docs/API.md`. The dashboard makes these calls for you.

    | Step | Call | Answer |
    |---|---|---|
    | 1. Ask | `POST /fleet/requests` `{text, lang}` | `{plan_id: "p1", state: "understanding"}` |
    | 2. Read the plan | `GET /fleet/plans/p1` | goals, who gets each, `state: awaiting_approval` |
    | 3. Say yes | `POST /fleet/plans/p1/approve` `{operator}` | the plan, `state: running` |
    | 4. Stop | `POST /fleet/stop` | one result per robot |
    | Watch | `WS /ws/fleet` | every plan, goal and robot event as JSON |

    Who may command is a list in the file `api.local` (`make api-list`, `make api-add URL=...`). Stop, emergency stop and the event socket are open to everyone (`robot_fleet/dashboards.py:22`).

??? note "Details: the real fleet.yaml in the picture (lines 1-32)"
    Two robots, no shared places, default rules. Every key is in [Internals: fleet.yaml](internals/fleet-yaml.md).

    ```yaml title="robot_fleet/fleet.yaml, lines 1-32"
    --8<-- "robot_fleet/fleet.yaml:1:32"
    ```

## Where in the code

| Folder or file | What is there | Page |
|---|---|---|
| `robot_fleet/robot_fleet/graph.py`, `scheduler.py`, `assign.py`, `locks.py` | goal graph, ready goals, choice of robot, place locks (no IO) | [Concepts](concepts.md) |
| `robot_fleet/robot_fleet/orchestrator.py`, `api.py` | the manager and its REST and WebSocket API | [Internals: the manager](internals/manager.md) |
| `robot_fleet/robot_fleet/spoke.py` | the manager's side of one robot (HTTP and WebSocket) | [Concepts](concepts.md) |
| `robot_fleet/robot_fleet/config.py`, `fleet.yaml` | the file and how it is read | [Internals: fleet.yaml](internals/fleet-yaml.md) |
| `robot_fleet/demos/` | preset configs, task lists, saved results | [Concepts](concepts.md) |
| `robot_fleet/docs/SPEC.md`, `API.md` | the repository's own design and API notes | not copied here |

## Sources and status

Written from `robot_fleet/CLAUDE.md` (rules 1 to 4), `docs/SPEC.md`, `Makefile`, `robot_fleet/dashboards.py:22`, `robot_fleet/config.py:125` and `fleet.yaml`. **Run:** `make -n run FLEET=symbolic` (prints only). **Not run:** the manager, `make run`, `make status`, `make ci`. The repository has no `README.md`; `CLAUDE.md` and `docs/SPEC.md` are the entry points.

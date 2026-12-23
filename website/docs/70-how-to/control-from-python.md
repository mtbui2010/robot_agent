# How to control a robot from Python

**Level: Use.** Read the [robot_agent overview](../30-robot_agent/overview.md) first. The calls used here are listed on [Interact and API](../30-robot_agent/internals/interact-api.md).

**Goal:** send a command to a running `robot_agent` from a Python script, from the robot computer or any computer on its network. The example is one file, `robot_agent/examples/robot_control.py` (107 lines). It uses plain HTTP and one WebSocket, not a Python library of `robot_agent`.

!!! warning "There is no login, and a plan moves the robot"
    - Anyone on the robot's network can send these commands. The script says so itself (`examples/robot_control.py:10-12`).
    - Only `--plan` and `--skill` can move the robot. Start with the read-only modes.
    - Keep a hand on the physical emergency stop. A cancel sent over the network is **not** an emergency stop.

![Control a robot from Python](img/ht-control-python.svg)

*Teal: the HTTP call. Orange: the only two ways the robot moves. The default address is `127.0.0.1:8210`.*

Every section below has two tabs. **Idea** says what happens. **Real code** shows the lines that run today: the script on your side, and the server routes in `robot_agent/robot_agent/api/` that answer.

## Pick a mode

=== "Idea"

    **In one line:** one script, five modes; `main` reads your option and calls exactly one route.

    ![The five modes and the route each one calls](img/ht3-mode.svg)

    *Teal: the script. Orange: the two modes that can move the robot. The example is `--skill arm_pose arm=left`, the one in the script's own help text.*

    | Mode | Command (after `python examples/robot_control.py --robot <host:port>`) | Moves the robot? | Chosen in | Route (server) |
    |---|---|---|---|---|
    | List the skills | *(no option)* | No | `main`:101 | `GET /skills` (`api/skills.py:46`) |
    | Check a plan | `--check 'movel::arm="left", dz=0.05'` | No | `main`:94-95 | `POST /plan/check` (`api/plan_check.py:33`) |
    | Run one skill | `--skill arm_pose arm=left` | **Yes** | `main`:96-97 | `POST /skill/{name}` (`api/skills.py:229`) |
    | Run a plan | `--plan 'skill_a::x\nskill_b::y'` | **Yes** | `main`:92-93 | WebSocket `/ws/agent` (`api/agent.py:441`) |
    | Stop the run | `--cancel` | Stops it | `main`:98-99 | `POST /agent/cancel` (`api/agent.py:194`) |

    A plan is written as in the dashboard: one step per line, and `&&` between steps that run at the same time. In a shell, use `$'...'` to write a new line.

    ??? note "Details: who may call these routes (read from code, not run)"
        There is no login, but there is a guard in front of every route. A call that changes something (`POST`, a WebSocket) must come from the robot computer or its local network. A script sends no `Origin` header, so the page check lets it through (`trusted_dashboards.py:226-227`). A caller from another network gets HTTP 403, or a refused WebSocket (`origin_guard.py:137-150`).

        `POST /agent/cancel` is on the list of routes that stay open to every page and address (`dashboards.py:22`). So "any computer on its network" is the right limit for the other modes, and a stop is never blocked by the guard.

=== "Real code"

    The script: how `main` picks a mode.

    ```python linenums="82" title="robot_agent/examples/robot_control.py, lines 82-103 (main)"
    --8<-- "robot_agent/examples/robot_control.py:82:103"
    ```

    The server: the line that makes each route (the decorator above each handler).

    ```python linenums="46" title="robot_agent/robot_agent/api/skills.py, lines 46-49 (GET /skills)"
    --8<-- "robot_agent/robot_agent/api/skills.py:46:49"
    ```

    ```python linenums="33" title="robot_agent/robot_agent/api/plan_check.py, lines 33-35 (POST /plan/check)"
    --8<-- "robot_agent/robot_agent/api/plan_check.py:33:35"
    ```

    ```python linenums="229" title="robot_agent/robot_agent/api/skills.py, lines 229-230 (POST /skill/{name})"
    --8<-- "robot_agent/robot_agent/api/skills.py:229:230"
    ```

    ```python linenums="194" title="robot_agent/robot_agent/api/agent.py, lines 194-195 (POST /agent/cancel)"
    --8<-- "robot_agent/robot_agent/api/agent.py:194:195"
    ```

    ```python linenums="441" title="robot_agent/robot_agent/api/agent.py, lines 441-443 (WebSocket /ws/agent)"
    --8<-- "robot_agent/robot_agent/api/agent.py:441:443"
    ```

    The guard: which routes stay open to every caller.

    ```python linenums="19" title="robot_agent/robot_agent/api/dashboards.py, lines 19-27 (OPEN_ROUTES)"
    --8<-- "robot_agent/robot_agent/api/dashboards.py:19:27"
    ```

    ```python linenums="226" title="robot_agent/robot_agent/api/trusted_dashboards.py, lines 226-227 (page_allowed)"
    --8<-- "robot_agent/robot_agent/api/trusted_dashboards.py:226:227"
    ```

    ```python linenums="137" title="robot_agent/robot_agent/api/origin_guard.py, lines 137-150 (turn a caller away)"
    --8<-- "robot_agent/robot_agent/api/origin_guard.py:137:150"
    ```

## Steps

=== "Idea"

    **In one line:** list, then check, then run, then stop if needed; each step is one small function that calls one route.

    ![The five steps](img/ht3-steps.svg)

    *Teal: the safe check before you run. Orange: the step where the robot moves.*

    | # | Do this | Check it worked | Client function | Server handler |
    |---|---|---|---|---|
    | 1 | Start a robot, in simulation first ([Run one robot in simulation](../10-quick-start/one-robot-sim.md)) | the log shows `RUNNING ... API http://127.0.0.1:<port>` | n/a | n/a |
    | 2 | List the skills: `python examples/robot_control.py --robot 127.0.0.1:<port>` | a JSON list of skill names | `list_skills`:28-30 | `list_skills` in `skills.py`:46-49 |
    | 3 | Ask if a plan works: add `--check '<plan>'` | the answer has `ok`, `problems` and `missing_skills`; nothing moves | `check_plan`:38-40 | `post_plan_check` in `plan_check.py`:33-35 |
    | 4 | Run one skill, or a plan (**the robot moves**): `--skill <name> key=value` or `--plan '<plan>'` | one skill prints `isdone`; a plan prints events until `done: ...` | `skill`:33-35, `parse_params`:68-79 | `execute_skill` in `skills.py`:229-240 |
    | 5 | Stop it if needed: `--cancel` from a second terminal | the run ends; the exit code is 1 when a plan fails | `cancel`:43-45 | `cancel_run` in `agent.py`:194-205 |

    Replace `<port>` with the one your robot printed. For `aiworker_robot` in simulation the API port is 8211 (see [Ports](../80-reference/ports.md)).

    ??? note "Details: two small facts that the code shows"
        - `parse_params` reads each `key=value` with `json.loads`, so `dz=0.05` is a number and `grip=true` is a boolean. A word that is not JSON, like `arm=left`, stays a string (`robot_control.py:75-78`).
        - `--check` is read-only on the server: it builds a view of the running robot and calls `check_plan`. The module says "Read only: no motion, no LLM, no run, no world change" in its first lines.

=== "Real code"

    **Step 2: list the skills.**

    ```python linenums="28" title="robot_agent/examples/robot_control.py, lines 28-30 (list_skills)"
    --8<-- "robot_agent/examples/robot_control.py:28:30"
    ```

    ```python linenums="46" title="robot_agent/robot_agent/api/skills.py, lines 46-49 (GET /skills)"
    --8<-- "robot_agent/robot_agent/api/skills.py:46:49"
    ```

    **Step 3: check a plan (moves nothing).**

    ```python linenums="38" title="robot_agent/examples/robot_control.py, lines 38-40 (check_plan)"
    --8<-- "robot_agent/examples/robot_control.py:38:40"
    ```

    ```python linenums="20" title="robot_agent/robot_agent/api/plan_check.py, lines 20-35 (POST /plan/check)"
    --8<-- "robot_agent/robot_agent/api/plan_check.py:20:35"
    ```

    ```python linenums="100" title="robot_agent/robot_agent/core/planning/plan_check.py, lines 100-103 (the answer fields)"
    --8<-- "robot_agent/robot_agent/core/planning/plan_check.py:100:103"
    ```

    **Step 4: run one skill (the robot moves).**

    ```python linenums="33" title="robot_agent/examples/robot_control.py, lines 33-35 (skill)"
    --8<-- "robot_agent/examples/robot_control.py:33:35"
    ```

    ```python linenums="68" title="robot_agent/examples/robot_control.py, lines 68-79 (parse_params)"
    --8<-- "robot_agent/examples/robot_control.py:68:79"
    ```

    ```python linenums="229" title="robot_agent/robot_agent/api/skills.py, lines 229-240 (POST /skill/{name})"
    --8<-- "robot_agent/robot_agent/api/skills.py:229:240"
    ```

    **Step 5: cancel.**

    ```python linenums="43" title="robot_agent/examples/robot_control.py, lines 43-45 (cancel)"
    --8<-- "robot_agent/examples/robot_control.py:43:45"
    ```

    ```python linenums="194" title="robot_agent/robot_agent/api/agent.py, lines 194-205 (POST /agent/cancel)"
    --8<-- "robot_agent/robot_agent/api/agent.py:194:205"
    ```

    ```python linenums="310" title="robot_agent/robot_agent/core/run_control.py, lines 310-338 (request_cancel)"
    --8<-- "robot_agent/robot_agent/core/run_control.py:310:338"
    ```

## The code that does the work

=== "Idea"

    **In one line:** `call` sends one HTTP request and returns the JSON; `run_plan` sends the plan once over a WebSocket and reads events until the run ends.

    ![What the server decides when a plan arrives](img/ht3-work.svg)

    *Teal: the server's decision. Orange: the two ways a plan stops early. The example is a plan sent with `direct: true` and `busy: 'refuse'`, as in `run_plan`.*

    | Part | What it does | Where |
    |---|---|---|
    | `call` | GET, or POST with a JSON body; returns the decoded JSON | `call`:20-25 |
    | `run_plan` | sends `prompt`, `direct`, `busy`; prints one line per event; `True` on `done` with `success` | `run_plan`:48-65 |
    | server: first message | the handler reads `prompt` and `direct` from it | `agent_ws`:447-450 |
    | server: start or refuse | `busy: 'refuse'` and an active run gives a `refused` event with reason `busy` | `decide`:76-79 |
    | server: run as written | `direct` runs the plan with no planner | `agent_ws`:493-494 |
    | server: client gone | a closed socket calls `request_cancel` | `_watch_client`:345-376 |

    `run_plan` sends the plan once and then reads one JSON event per message until `done`, `error` or `refused`.

    ??? note "Details: three behaviours to know before you use `--plan`"
        - **Closing the connection cancels the run.** Ctrl-C, a crash or a lost network stops the robot's plan (docstring of `run_plan`, `robot_control.py:51`; server side `_watch_client`:345-376). Keep the script alive until it ends.
        - **`direct: True`** runs the plan as written, with no planner. **`busy: 'refuse'`** means it never joins a run that somebody else started (`robot_control.py:55-56`). Without it a second client only watches the active run.
        - **Other refusals.** With `busy` set, a latched emergency stop gives `refused` with reason `estopped`, and work still stopping gives `stopping` (`run_start.py:84-90`). Without `busy` the same cases come as an `error` event.
        - **Only `--plan` needs a package:** `pip install websockets`. Everything else uses the standard library.

=== "Real code"

    **The script.**

    ```python linenums="20" title="robot_agent/examples/robot_control.py, lines 20-25 (call)"
    --8<-- "robot_agent/examples/robot_control.py:20:25"
    ```

    ```python linenums="48" title="robot_agent/examples/robot_control.py, lines 48-65 (run_plan)"
    --8<-- "robot_agent/examples/robot_control.py:48:65"
    ```

    **The server: reads the first message, then decides.**

    ```python linenums="447" title="robot_agent/robot_agent/api/agent.py, lines 447-450 (first message)"
    --8<-- "robot_agent/robot_agent/api/agent.py:447:450"
    ```

    ```python linenums="64" title="robot_agent/robot_agent/api/run_start.py, lines 64-95 (decide)"
    --8<-- "robot_agent/robot_agent/api/run_start.py:64:95"
    ```

    **The server: runs the plan as written, and cancels when the client goes away.**

    ```python linenums="490" title="robot_agent/robot_agent/api/agent.py, lines 490-497 (watch the client, run direct)"
    --8<-- "robot_agent/robot_agent/api/agent.py:490:497"
    ```

    ```python linenums="345" title="robot_agent/robot_agent/api/agent.py, lines 345-376 (_watch_client)"
    --8<-- "robot_agent/robot_agent/api/agent.py:345:376"
    ```

## If it did not work

=== "Idea"

    **In one line:** each symptom comes from one place in the code; find the place, then the fix.

    ![Where each failure comes from](img/ht3-fail.svg)

    *Orange: the two cases where the call never reaches a route. Teal: the answer you read.*

    | You see | Likely cause | Fix | Where it comes from |
    |---|---|---|---|
    | `Connection refused` | no robot_agent on that address (`urlopen` has no `try`) | check `--robot`, and `make status` in the robot repo | `call`:23-25 |
    | `ModuleNotFoundError: websockets` | `--plan` without the package | `pip install websockets` | `run_plan`:52 |
    | HTTP 403, or a refused WebSocket | the caller is not on the robot computer or its local network | run the script from the robot's network | `refusal`:253-255 |
    | `refused` event on `--plan` | another run is active (`busy: refuse`) | `--cancel`, or wait for it to end | `decide`:78-79 |
    | `missing_skills` in a check | the plan names a skill the robot does not have | compare with the list from step 2 | `plan_check.py`:102 |
    | exit code 1 with `isdone: false` | the skill failed; `msg` says why | read `msg`, then [Debug a run](debug.md) | `main`:103, `step_answer`:79-81 |
    | exit code 1 on `--check` | the answer has `ok: false` (a problem, or a missing skill), so `main` returns 1 | read `problems` | `main`:103 |

    ??? note "Details: the exit code is one line"
        `main` returns 0 when the answer is a list, or a dict whose `isdone` (else `ok`, else true) is true. So a plan that ended with `success: false` exits 1 through `run_plan`, and a check with `ok: false` exits 1 through line 103. The check case is read from code, not seen.

    The rows are read from code, not seen: nothing on this page was run.

=== "Real code"

    **The script's side.**

    ```python linenums="20" title="robot_agent/examples/robot_control.py, lines 20-25 (call)"
    --8<-- "robot_agent/examples/robot_control.py:20:25"
    ```

    ```python linenums="52" title="robot_agent/examples/robot_control.py, lines 52-54 (the websockets import)"
    --8<-- "robot_agent/examples/robot_control.py:52:54"
    ```

    ```python linenums="98" title="robot_agent/examples/robot_control.py, lines 98-103 (the exit code)"
    --8<-- "robot_agent/examples/robot_control.py:98:103"
    ```

    **The server's side.**

    ```python linenums="250" title="robot_agent/robot_agent/api/trusted_dashboards.py, lines 250-256 (refusal)"
    --8<-- "robot_agent/robot_agent/api/trusted_dashboards.py:250:256"
    ```

    ```python linenums="77" title="robot_agent/robot_agent/api/run_start.py, lines 77-79 (busy)"
    --8<-- "robot_agent/robot_agent/api/run_start.py:77:79"
    ```

    ```python linenums="100" title="robot_agent/robot_agent/core/planning/plan_check.py, lines 100-103 (ok and missing_skills)"
    --8<-- "robot_agent/robot_agent/core/planning/plan_check.py:100:103"
    ```

    ```python linenums="70" title="robot_agent/robot_agent/contract/verdict.py, lines 70-81 (step_answer)"
    --8<-- "robot_agent/robot_agent/contract/verdict.py:70:81"
    ```

## Sources and status

- Read: `robot_agent/examples/robot_control.py` (whole file); the routes in `robot_agent/robot_agent/api/{skills,plan_check,agent,run_start,dashboards,origin_guard,trusted_dashboards}.py`; `core/run_control.py::request_cancel`, `core/planning/plan_check.py`, `contract/verdict.py::step_answer`.
- **Not run:** the script, against a simulator or a robot. Nothing on this page was executed. The "If it did not work" rows are read from the code, not seen.
- The default `127.0.0.1:8210` is the script's own default (`--robot`); a simulated `aiworker_robot` uses 8211.
- Correction of an older version of this page: the "no login" sentence is at `robot_control.py:10-12`, not `3-9`. The guard on who may call (local network only) is new on this page; the script's own text does not mention it.

## Check yourself

1. Which two modes can move the robot, and which can never?
2. You press Ctrl-C while `--plan` runs. What happens to the robot's plan?
3. Why is `--cancel` not a replacement for the emergency stop?
4. Which route does `--check` call, and does it run a skill?

??? success "Answers"
    1. `--skill` and `--plan` can. The list, `--check` and the default mode only read.
    2. The connection closes, and that cancels the run (`_watch_client` calls `request_cancel`).
    3. It is a network call that the software handles; a hard emergency stop cuts power by hardware, and the script's docstring says to keep a hand on it.
    4. `POST /plan/check`. It judges the plan against the running robot and runs nothing.

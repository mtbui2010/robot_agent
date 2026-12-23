# Internals: the interact and api layers

**Level: Internals.** Read the [robot_agent overview](../overview.md) first. Each block has two tabs: **Idea** and **Real code** (embedded from the repository).

**In one sentence:** the `api` layer is a FastAPI web server that [robot_fleet](../../40-robot_fleet/overview.md) and [robotapp](../../50-robotapp/overview.md) call; every command becomes one `Run` held by the `interact` layer, which allows one active run per robot and takes anything said during it as an event.

![From a first message to a run](../img/api-request-to-run.svg)

*Real shape: the first message robot_fleet sends to start one goal. Teal border: the decision. Orange border: the answers that start nothing. Function names are in the tables below.*

The message robot_fleet really sends (`robot_fleet/robot_fleet/spoke.py`, `run_goal`, lines 214-216, trimmed):

```python
first = {"prompt": " ".join(str(g.get(k)) for k in ("type", "object", "from", "to") if g.get(k)),
         "goals": [g], "planner": PLANNER, "options": {"accept_goals": "1"}, "client_ref": ref, "busy": "refuse"}
```

`PLANNER = "sage"` there (`spoke.py:20`). The robot still accepts that old name as `assist` and logs a deprecation warning (`core/planning/planner_names.py`, bridge B6). What `decide` answered in a demo run, as printed in the repository's own doc (`robot_agent/docs/explain/02_one_command_end_to_end.md`, lines 51-53; quoted, **not run by the author of this page**):

```text
[api     ] decide -> kind='start', message=None, started=True
[api     ] a second client sends a prompt while the run is active -> kind='observe' (it watches, its text goes in as an event)
[api     ] same with busy='refuse' -> kind='answer', message={'event': 'refused', 'reason': 'busy', 'run_id': '20261207-112441-c8719a'}
```

**Gap:** no log of a full robot_fleet run is quoted here; the behaviour below is read from code.

## 1. Where the two layers sit

| Layer | Folder | Holds | May import |
|---|---|---|---|
| `contract` | `robot_agent/contract/` | types shared with robots | nothing below it |
| engine | `robot_agent/core/` | planning, safety, `run_control` | `contract` |
| **`interact`** | `robot_agent/interact/` | `run_manager.py` (622 lines), `intent_router.py` (222), `dialog.py` (220) | `contract`, engine |
| **`api`** | `robot_agent/api/` | 24 router modules, one per area | `contract`, engine, `interact` |

The rule is `CLAUDE.md` rule 2 (`contract <- model <- plan/execute <- interact <- api`) and `docs/architecture.md`. `interact` has three parts: the **run manager** (who is running, who may stop it), the **intent router** (what a sentence during a run means) and the **dialog** (the robot's questions, answered by voice or by any client; not covered further here).

## 2. Building the server: `create_app` (`app_factory.py:79`)

=== "Idea"

    **In one line:** a robot package calls `create_app(robot_pkg)`; it boots the agent state, puts a guard in front, and mounts every router.

    ![From a robot package name to a ready app](../img/ia-create-app.svg)

    *Real call: `create_app('aiworker_robot', config_dir=..., location=...)` in `aiworker_robot/tests/test_sim_agent.py:292`; `robot_body/launch/serve.py:135` makes the same call for a real launch. Teal border: the guard. Orange border: what is not supported.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Boot, devices later | `bootstrap(load_devices=False)` returns at once; devices load in a background thread | `create_app`:93 |
    | 2. Build the app | a FastAPI app whose JSON also accepts numpy values | `FastAPI(...)`:123 |
    | 3. CORS wide open | any page may read; who may *change* something is the guard's job | `add_middleware`:131 |
    | 4. Guard | `dashboards.install(app)` puts an origin check in front of every route | `install`:138 |
    | 5. Mount the routers | all 24, with no URL prefix; plus `GET /` returning `{"status": "ok", ...}` | `include_router`:140-142, `root`:144 |

    ??? note "Details: robot_agent has no server of its own"
        The module says running `uvicorn` on it directly is unsupported: the robot package must call the factory (docstring at the top of `app_factory.py`). The same `bootstrap()` serves the CLI and the Python API.

=== "Real code"

    ```python linenums="89" title="robot_agent/app_factory.py, lines 89-100 (create_app, boot)"
    --8<-- "robot_agent/robot_agent/app_factory.py:89:100"
    ```

    ```python linenums="123" title="robot_agent/app_factory.py, lines 123-148 (create_app, second half)"
    --8<-- "robot_agent/robot_agent/app_factory.py:123:148"
    ```

## 3. The route map

The code has 113 HTTP routes and 3 WebSockets in `api/*.py` (counted with `grep` on `@router.<verb>`), plus `GET /` in `app_factory.py`. FastAPI publishes the OpenAPI description itself; WebSockets are not part of OpenAPI.

| Area | Module | Real routes (a sample) | Used by |
|---|---|---|---|
| Runs | `agent.py` | `GET /runs`, `GET /runs/{run_id}`, `POST /runs/{run_id}/cancel`, `/pause`, `/resume`, `/inject`, `GET /runs/{run_id}/record`, `/metrics` | fleet (`GET /runs`, `GET /runs/{id}`); robotapp: no call found |
| Run socket | `agent.py` | `WS /ws/agent` | fleet, robotapp |
| Stop | `agent.py`, `estop.py` | `POST /agent/cancel`; `GET/POST /robot/estop`, `POST /robot/estop/clear` | fleet, robotapp |
| What the robot is | `robot_info.py`, `live_pose.py` | `GET /robot/manifest`, `GET /robot/live-pose` | fleet; robotapp reads the manifest |
| Plan check | `plan_check.py` | `POST /plan/check` | fleet |
| Events | `event_stream.py`, `events.py` | `WS /ws/events` (read-only), `GET /schema/events` | robotapp (`ws/events`); no caller found for `/schema/events` |
| Skills | `skills.py`, `configs.py` | `GET /skills`, `POST /skill/{name}`, `PUT /skill-configs/{name}` | robotapp |
| Settings | `agent.py`, `locations.py`, `devices.py`, `ai.py` | `GET /agent/world`, `POST /agent/llm-config`, `POST /config/locations`, `GET /connects`, `GET /ai/cards` | robotapp |
| Body and media | `poses.py`, `teleop.py`, `camera.py`, `recordings.py`, `buttons.py` | `POST /poses/{pid}/run`, `POST /teleop/{name}/enable`, `WS /ws/camera/{connect_id}` | robotapp |

*Used by* is read from the callers: robot_fleet `spoke.py` calls `GET /robot/manifest`, `GET /runs`, `GET /runs/{id}`, `POST /agent/cancel`, `/robot/estop*` and `WS /ws/agent`; `spoke_plan.py` calls `POST /plan/check` and `GET /agent/world`. `spoke_travel.py` calls `GET /robot/live-pose`. robotapp's `frontend/lib/api.ts` opens `WS /ws/agent` and `WS /ws/events`, posts `/agent/cancel` and `/robot/estop`, and reads `/robot/manifest`; it has no call to `/runs` (a `run_id` reaches it inside socket events).

**OpenAPI snapshot (disagreement).** robotapp keeps a copy in `frontend/lib/generated/openapi.json`, written by `scripts/dump_openapi.py`, which mounts a fixed list of routers (it leaves out `plan_check`, `dashboards` and `live_pose`). Read with `python3`, the file has 83 paths (title `robot_agent`, version `0.1.0`, file dated 2026-12-08). robotapp's own page `website/docs/modules/generated-contract.md` says 66. The file wins.

## 4. A first message becomes a run: `/ws/agent` (`agent.py:442`)

=== "Idea"

    **In one line:** the socket reads one JSON message, asks `run_start.decide` whether to start, refuse or observe, then streams the engine's events while a watcher cancels the run if the client vanishes.

    ![Inside the run socket, step by step](../img/ia-ws-agent.svg)

    *Same real example as the figure at the top: a prompt such as "Bring the apple from the desk to the dining table." (`docs/explain/02_one_command_end_to_end.md`). Teal border: the decision. Orange border: the answers that start nothing. The extra block here is the watcher task, which turns a closed socket into a cancel.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Read fields | `prompt`, `lang`, `planner`, `options`, `user_id`, `role` (a missing role means owner) | `agent_ws`:463-465 |
    | 2. Typed goals | `goals` go into `options["goals"]`; no prompt: the prompt is written from them | `with_goals`:470 |
    | 3. Decide | a bad `client_ref`, a seen key, `busy: "refuse"`, an empty prompt, a latched e-stop, work still stopping: each answered without a run | `decide`:64 |
    | 4. Start | otherwise `mgr.start(...)` opens the one run of this robot | `decide`:92 |
    | 5. Limits | a request may not name a module to import or a model server | `run_refusal`:480 |
    | 6. Watch | a task cancels the run when the socket closes or sends `{"cancel": true}` | `_watch_client`:490 |
    | 7. Run | `ua.run(...)` is a generator; each event gets the `run_id` and is sent | `agent_ws`:492-502 |
    | 8. Finish | the `finally` block ends the run with `ok` and an outcome | `agent_ws`:527 |

    ??? note "Details: the answers that start nothing"
        `decide` returns `kind` = `start`, `observe`, `attach`, `answer` or `empty`. The refusals are events with a `reason`: `bad_ref`, `stale`, `conflict`, `busy`, `estopped`, `stopping`; a resend of a known key is `duplicate`. Without `busy: "refuse"`, a second client does not start a second plan: it is attached as an observer and its text goes into the active run (see section 6). Rules and the table of cases: `docs/fleet_seams.md` in robot_agent.

=== "Real code"

    ```python linenums="463" title="robot_agent/api/agent.py, lines 463-506 (agent_ws, middle)"
    --8<-- "robot_agent/robot_agent/api/agent.py:463:506"
    ```

    ```python linenums="507" title="robot_agent/api/agent.py, lines 507-527 (agent_ws, end)"
    --8<-- "robot_agent/robot_agent/api/agent.py:507:527"
    ```

    ```python linenums="64" title="robot_agent/api/run_start.py, lines 64-96 (decide)"
    --8<-- "robot_agent/robot_agent/api/run_start.py:64:96"
    ```

## 5. One active run per robot: `RunManager` (`run_manager.py:382`)

=== "Idea"

    **In one line:** a `Run` is the unit everyone agrees on (the API, the dashboard, the engine); the manager keeps at most one active per robot and a short history.

    ![Life of one run](../img/ia-run-life.svg)

    *Real shape: the run `20261207-112441-c8719a` in the demo output quoted at the top of this page. Teal border: where a run is born. Orange border: the answer when one is already active.*

    | Piece | What it is | Where |
    |---|---|---|
    | `run_id` | a time prefix `YYYYmmdd-HHMMSS`, then 6 random hex characters; stamped on every event | `_new_run_id`, `publish`:346 |
    | `state` | `running`, `paused`, `cancelling`, `done`, `failed` | `RunState`:48 |
    | `start` | a second call while a run is active starts nothing and returns that run with `decision='busy'` | `start`:407 |
    | `publish` | adds `run_id`, keeps the last 1000 events, calls every subscriber | `publish`:346 |
    | `finish` | `done` (also after a cancel, outcome `aborted`) or `failed`; frees the robot; idempotent | `finish`:432 |
    | history | the last 50 finished runs stay for `GET /runs` | `MAX_FINISHED`:45 |

    ??? note "Details: the engine cooperates, it is not interrupted"
        A cancel sets a flag; the engine checks it between steps (`Run.check_cancel`) and the manager's `on_cancel` hook stops the robot's goals at once. A pause holds only at the next step boundary. The longer story is in `docs/run_manager.md`.

=== "Real code"

    ```python linenums="44" title="robot_agent/interact/run_manager.py, lines 44-56 (limits and RunState)"
    --8<-- "robot_agent/robot_agent/interact/run_manager.py:44:56"
    ```

    ```python linenums="346" title="robot_agent/interact/run_manager.py, lines 346-359 (Run.publish)"
    --8<-- "robot_agent/robot_agent/interact/run_manager.py:346:359"
    ```

    ```python linenums="407" title="robot_agent/interact/run_manager.py, lines 407-422 (RunManager.start)"
    --8<-- "robot_agent/robot_agent/interact/run_manager.py:407:422"
    ```

    ```python linenums="432" title="robot_agent/interact/run_manager.py, lines 432-453 (RunManager.finish)"
    --8<-- "robot_agent/robot_agent/interact/run_manager.py:432:453"
    ```

## 6. Saying something during a run: `inject` and the intent router

=== "Idea"

    **In one line:** a sentence typed or spoken during a run is classified (stop words first, an LLM only for goal changes), then the manager acts on it if the caller's role allows.

    ![From a sentence to an action on the run](../img/api-inject-flow.svg)

    *Read it with "stop": `IntentRouter.classify` sees a control word, so no LLM is used; the manager cancels the run. Teal border: the role check. Orange border: the refusal.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Control words | STOP, PAUSE, RESUME by keyword, never through an LLM; only in a short utterance (at most 4 words) and not under a negation | `_control`:147, `MAX_CONTROL_WORDS`:56 |
    | 2. Answer | if the run is waiting on a question, the text is an ANSWER | `classify`:190 |
    | 3. LLM, else keywords | MODIFY, ADD, DROP, NEW, STATUS come from the LLM; it fails or says something else: a keyword fallback | `classify`:192-199 |
    | 4. Role | owner > member > guest; a lower role than the run's starter is refused; STATUS is open to all | `inject`:588 |
    | 5. Act | cancel, pause, resume, answer, or queue on `Run.pending` for the engine to take at a step boundary | `inject`:598-601 |

    ??? note "Details: the stop words are data, not code"
        The words come from the language packs (`dialogue` block, read through `langdata`), not from the code. With no pack there is no keyword command; the module header says so (`intent_router.py:58-67`). The old doc says English and Korean; that is what the packs hold today, not something the code fixes.

=== "Real code"

    ```python linenums="55" title="robot_agent/interact/intent_router.py, lines 55-68 (word limit and where the words live)"
    --8<-- "robot_agent/robot_agent/interact/intent_router.py:55:68"
    ```

    ```python linenums="147" title="robot_agent/interact/intent_router.py, lines 147-156 (_control)"
    --8<-- "robot_agent/robot_agent/interact/intent_router.py:147:156"
    ```

    ```python linenums="185" title="robot_agent/interact/intent_router.py, lines 185-199 (classify)"
    --8<-- "robot_agent/robot_agent/interact/intent_router.py:185:199"
    ```

    ```python linenums="565" title="robot_agent/interact/run_manager.py, lines 565-601 (RunManager.inject)"
    --8<-- "robot_agent/robot_agent/interact/run_manager.py:565:601"
    ```

## 7. REST controls and who may stop

=== "Idea"

    **In one line:** the `/runs/{id}/...` routes are thin: they call the same manager methods and turn a refusal into an HTTP status.

    ![From a page's cancel to an HTTP answer](../img/ia-rest-control.svg)

    *Read it with `POST /runs/{run_id}/cancel`, a route the guard leaves open. Teal border: the page check. Orange border: the two ways to be refused, one before the route runs (guard) and one after (manager).*

    | Refusal | HTTP status | Where |
    |---|---|---|
    | run id unknown (`not_found`) | 404 | `_result_or_raise`:239 |
    | run already ended (`not_active`) | 409 | `_result_or_raise`:239 |
    | role too low (`refused`) | 403 | `_result_or_raise`:239 |

    `_control` (line 285) maps `cancel`, `pause`, `resume` to `RunManager` methods; `POST /runs/{id}/inject` calls `inject` (line 311). The body is `{"user_id", "role"[, "text"]}`. `POST /agent/cancel` is different: it stops the whole robot and checks no role.

    **What the guard leaves open.** `OriginGuard` blocks every state-changing request and every socket from a page not on the machine's trusted list, except stopping and read-only sockets (`dashboards.py:20-27`). `run_refusal` adds that a request cannot name a module to import (`request_limits.py:28-37`).

    ??? note "Details: stopping stays possible for everyone"
        The open list is `POST /robot/estop`, `POST /agent/cancel`, `POST /runs/<id>/cancel`, `POST /runs/<id>/pause`, `WS /ws/events` and `WS /ws/camera/...`. `resume` stays guarded. Code, keys and settings (`/skills`, `/connects`, `/skill-configs`, `/agent/api-key`, ...) are local-only.

    ??? note "Details: a refusal is an error, an ignored action is not"
        Only `action == 'refused'` becomes an HTTP error (`_result_or_raise`, lines 237-241 of `agent.py`). A pause sent to a run that is already `cancelling` is `ignored`: `RunManager._control` returns `ok: false` with the reason "cannot pause a run that is cancelling" (lines 514-516 of `run_manager.py`), and the route still answers **HTTP 200**. A client must read `ok` in the body, not only the status. Read from code; **Not run**.

=== "Real code"

    ```python linenums="237" title="robot_agent/api/agent.py, lines 237-262 (_result_or_raise and the run list)"
    --8<-- "robot_agent/robot_agent/api/agent.py:237:262"
    ```

    ```python linenums="285" title="robot_agent/api/agent.py, lines 285-313 (_control and the run routes)"
    --8<-- "robot_agent/robot_agent/api/agent.py:285:313"
    ```

    ```python linenums="20" title="robot_agent/api/dashboards.py, lines 20-27 (the open routes)"
    --8<-- "robot_agent/robot_agent/api/dashboards.py:20:27"
    ```

    ```python linenums="28" title="robot_agent/api/request_limits.py, lines 28-37 (run_refusal)"
    --8<-- "robot_agent/robot_agent/api/request_limits.py:28:37"
    ```

## 8. Where to extend

- **A new route:** a module in `robot_agent/api/` with `router = APIRouter()`, then add it to the import list and the tuple in `create_app`. Add it to `scripts/dump_openapi.py` in robotapp if the dashboard should see it in the snapshot.
- **A new thing a person can say mid-run:** a member of `Intent`, a keyword or LLM rule in `intent_router.py`, and a branch in `RunManager.inject`.
- **A new refusal on start:** a case in `run_start.decide`, and a line in `docs/fleet_seams.md` so fleet clients know the new `reason`.

## Sources and status

| Claim | File |
|---|---|
| App factory, router list | `robot_agent/robot_agent/app_factory.py` |
| Routes, the run socket, run routes | `robot_agent/robot_agent/api/*.py`, `agent.py` |
| How a first message becomes a run | `api/run_start.py`, `api/request_limits.py` |
| Run, manager, router | `robot_agent/robot_agent/interact/run_manager.py`, `intent_router.py` |
| Callers | `robot_fleet/robot_fleet/spoke.py`, `spoke_plan.py`; `robotapp/frontend/lib/api.ts`, `robotapp/scripts/dump_openapi.py` |
| Old text that was checked against the code | `robot_agent/docs/run_manager.md`, `docs/fleet_seams.md`, `docs/architecture.md` |

**Run:** `grep` counts of the route decorators; `python3 -c` that read `openapi.json` (83 paths). **Not run:** the server, any route, the tests. No real run log is quoted. The claims about behaviour are read from code.

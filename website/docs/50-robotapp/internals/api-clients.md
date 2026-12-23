# Internals: how robotapp talks to the robots

**Level: Internals.** Read the [dashboard overview](../overview.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** the dashboard has exactly two HTTP clients (`lib/api.ts` for one robot, `lib/fleet.ts` for the fleet manager), a lint rule keeps it that way, and one saved copy of the robot's OpenAPI description is used to check the addresses the client builds.

## 1. How the app is organised

Everything lives in `robotapp/frontend/` (Next.js 14, App Router, TypeScript, Tailwind). Counts are from `ls` on the main folder.

| Folder | What is in it | Size today |
|---|---|---|
| `app/` | `page.tsx` (the whole dashboard page), `layout.tsx`, `globals.css` | 3 files |
| `components/` | one React component per panel: `DevicePanel`, `PlanPanel`, `CameraFeed`, `MapPanel`, `FleetPanel`, `EstopControl`, ... and `ai/` | 75 files + 10 in `ai/` |
| `lib/` | the two clients, types, and plain helper modules without React (`estop.ts`, `planView.ts`, ...) and hooks (`use*.ts`) | 101 `.ts` files |
| `lib/generated/` | the saved OpenAPI description of robot_agent | `openapi.json` only |
| `../scripts/` | `lint.mjs`, `gen_types.sh`, `dump_openapi.py`, `dev_server.sh`, 29 `test_*.mjs` | outside `frontend/` |

A component stays thin: it calls a `lib/` function and shows the answer. Deciding functions (for example `lib/estop.ts`) import no React, so a plain `node --test` file can run them with a fake `fetch` (`scripts/test_caps.mjs`). The production build is a **static export** (`next.config.js`: `output: 'export'`): the browser calls the robot directly.

## 2. Two clients, one rule

=== "Idea"

    **In one line:** only two files may call `fetch` or open a WebSocket; a script fails the build when any other file does.

    ![A new call must go through an api method](../img/ac-two-clients.svg)

    *Read it with a panel that needs the robot manifest: the allowed path adds a method to `lib/api.ts`. Teal border: the lint scan (`scripts/lint.mjs`). Orange border: the failure when a component calls `fetch` itself.*

    | Rule | What enforces it | Where |
    |---|---|---|
    | `lib/api.ts` is the only robot_agent client; `lib/fleet.ts` the only robot_fleet client | the allow-list of two names | `HTTP_ALLOWED`:27 |
    | The script reads every `.ts` and `.tsx` under `app`, `components`, `lib` | a recursive folder walk | `walk`:31, `sources`:40 |
    | Any other file that calls `fetch(` or `new WebSocket(` must pass a URL that starts with `api.` | a regular expression per file | lint loop:75-80 |

    A component that needs a new call therefore adds a **method** to `api` (or `fleet`) and calls that. This is rule 1 of `robotapp/CLAUDE.md`. The same script also refuses a bundled `.json` of robot data that is not on its short list, and a `BACKEND-WORKAROUND(<id>)` tag with no entry in `docs/backend_coupling.md`.

=== "Real code"

    ```js linenums="24" title="robotapp/scripts/lint.mjs, lines 24-41 (allow-list and file walk)"
    --8<-- "robotapp/scripts/lint.mjs:24:41"
    ```

    ```js linenums="71" title="robotapp/scripts/lint.mjs, lines 71-81 (HTTP outside the two files)"
    --8<-- "robotapp/scripts/lint.mjs:71:81"
    ```

## 3. Which robot does a call go to?

=== "Idea"

    **In one line:** the client does not keep a fixed address; it asks the browser for the active robot each time.

    ![Where a call is sent](../img/ac-which-robot.svg)

    *Real method: `api.cancelRun()` builds `${getAgentUrl()}/agent/cancel` (`api.ts:621-623`); `cancelRunAt(baseUrl)` is its twin that takes the address (`api.ts:1052`). Teal border: the lookup done at every call.*

    | Client | How the base address is chosen | Where |
    |---|---|---|
    | `api.ts` | the active robot's URL from the list in `localStorage`; with no list, port 8001 on the host that served the page | `getAgentUrl`:139 |
    | `fleet.ts` | the chosen fleet's URL; else the URL saved in this tab; else `NEXT_PUBLIC_FLEET_URL`; else `http://localhost:8100` | `getFleetUrl`:23 |

    Many `api` methods come in a second form `...At(baseUrl)` (for example `pressEstopAt`). They take the address as an argument. The Fleet view needs them: it talks to several robots at once, and a page that shows robot A must never send to robot B (the comment above `cancelRunAt` in `api.ts` says "per-robot sessions").

    `getAgentUrl` runs inside each method, not once at start-up, so switching robot in the drop-down changes the very next call.

=== "Real code"

    ```ts linenums="137" title="robotapp/frontend/lib/api.ts, lines 137-147 (getAgentUrl)"
    --8<-- "robotapp/frontend/lib/api.ts:137:147"
    ```

    ```ts linenums="20" title="robotapp/frontend/lib/fleet.ts, lines 20-28 (getFleetUrl)"
    --8<-- "robotapp/frontend/lib/fleet.ts:20:28"
    ```

## 4. The schema: dumped, saved, checked

=== "Idea"

    **In one line:** `make gen-types` writes the robot's OpenAPI description to one JSON file; `make lint` compares the paths the client builds with that file.

    ![From the robot's routers to a checked client](../img/app-gen-types.svg)

    *Teal border: the saved file everything else uses. Orange border: a step that is not done today. Real example: `frontend/lib/generated/openapi.json`.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Import the routers | `dump_openapi.py` mounts the same routers as `create_app`, in the same order, on a bare FastAPI app: no robot, no ROS | `ROUTERS`:17, `main`:24 |
    | 2. Write the file | `app.openapi()` is dumped as JSON (the shell script `gen_types.sh` calls it) | `main`:24 |
    | 3. Optional types | `openapi.d.ts` is made only if `openapi-typescript` is installed; it is not | `gen_types.sh` (not embedded) |
    | 4. Check the client | each `${getAgentUrl()}/path` in `api.ts` must match a path of the file | `checkEndpoints`:44 |
    | 5. Fleet | the same check for `fleet.ts` is **skipped** because no `fleet_openapi.json` exists | `checkEndpoints`:44 (first lines) |

    The saved file, counted with `python3 -I` (read-only): **83 paths and 69 schemas**. WebSocket routes (`/ws/agent`, `/ws/camera/<id>`) are not in OpenAPI, so the check skips paths that start with `/ws/`.

    ??? note "Details: two old notes that the code contradicts, and a gap"
        1. `docs/backend_coupling.md` says 38 paths and "no route declares a `response_model`" (read on 2026-10-30). The saved file now has 83 paths, and `/robot/estop` answers with a named schema `EstopResult`. The message printed by `gen_types.sh` repeats the old claim. The code wins: both are out of date.
        2. The URL check only matches addresses written as `${getAgentUrl()}/...` or `${getWsBase()}/...`. A method that builds `${baseUrl}/...` (11 lines in `api.ts`, including all three E-STOP calls) is **not** compared with the file. This is read from the regular expression at `lint.mjs:68`; it was not run.

=== "Real code"

    ```python linenums="17" title="robotapp/scripts/dump_openapi.py, lines 17-36 (ROUTERS and main)"
    --8<-- "robotapp/scripts/dump_openapi.py:17:36"
    ```

    ```js linenums="44" title="robotapp/scripts/lint.mjs, lines 44-69 (checkEndpoints)"
    --8<-- "robotapp/scripts/lint.mjs:44:69"
    ```

## 5. Types: written by hand, next to the backend model

=== "Idea"

    **In one line:** the TypeScript types of the answers are copied by hand from the backend models, so a change in the backend does not fail the build.

    ![From the backend model to a hand-written type](../img/ac-hand-types.svg)

    *Real example: the E-STOP answer. The backend `EstopResult` has 9 fields (`models.py:86-98`); the dashboard copy has 5 (`types.ts:335-344`). Teal border: the hand-written copy. Orange border: the generation step that does not exist today.*

    | Side | Type | Where |
    |---|---|---|
    | Dashboard | `EstopState`, `EstopResult` (`estopped`, `hook`, `ok`, `code?`, `msg?`) | `EstopState`:335 |
    | robot_agent | pydantic `EstopState`, `EstopResult` (same fields, plus `cancelled`, `errors`, ...) | `EstopResult`:91 |
    | Dashboard (fleet) | `FleetEstopAnswer`, hand-written from the fleet SPEC | `fleet_types.ts` |

    Rule 1 says types should be generated. Today they are not: `openapi.d.ts` does not exist (section 4), and `lib/fleet_types.ts` states in its first lines that it is "hand-written from robot_fleet docs/SPEC.md". The inventory of what is still hand-written is `docs/backend_coupling.md`. The dashboard type is a **subset**: it names only the fields the screen uses.

=== "Real code"

    ```ts linenums="335" title="robotapp/frontend/lib/types.ts, lines 335-344 (EstopState, EstopResult)"
    --8<-- "robotapp/frontend/lib/types.ts:335:344"
    ```

    ```python linenums="86" title="robot_agent/robot_agent/api/models.py, lines 86-98 (the backend models)"
    --8<-- "robot_agent/robot_agent/api/models.py:86:98"
    ```

## 6. One screen, from the click to the HTTP call: E-STOP

The red **E-STOP** button has one click, one request and a refusal path. Cancel has the same shape (`api.cancelRunAt`, `api.ts:1052`).

=== "Idea"

    **In one line:** the button calls `source.press()`; the source is built for one robot or for the fleet; the robot client turns it into `POST {robot}/robot/estop`.

    ![E-STOP from the click to the request](../img/app-estop-trace.svg)

    *Teal border: where the target is chosen (one robot or a fleet). Top row: one robot. Bottom row: a fleet. The function names are in the table below.*

    | Step | What happens | Where |
    |---|---|---|
    | 1. Mount | the page gives the button a **source**: `fleetEstop()` on the Fleet view, else `robotEstop(robot URL)` | `page.tsx`:1090 |
    | 2. Click | `onClick={press}`; `press` calls `source.press()` and then `onPressed` (it ends this tab's own run; no question is asked) | `press`:48 |
    | 4. Source | `robotEstop(url).press` calls `api.pressEstopAt(url)` and turns the answer into a plain report | `robotEstop`:31 |
    | 5. Client | `pressEstopAt` calls `jsonCall(url + '/robot/estop', 'POST')` | `pressEstopAt`:1064 |
    | 6. One request | `jsonCall` does the `fetch`; a non-2xx becomes an `Error` with the backend's `detail` | `jsonCall`:209 |
    | 6b. Fleet | `fleet.estopAll()` posts `/fleet/estop` to the manager instead | `estopAll`:248 |
    | 7. Backend | the route of robot_agent that answers | `press_estop`:35 |

    After the answer, `press` calls `read()` and shows a red line if `ok` is false: "Stop NOT confirmed (code): msg". If the request never arrives, the text is "Stop NOT sent: ... Use the hard button." (`lib/estop.ts`, `notSent`).

    **A real check of this path** is the test `test_caps.mjs`:96. It replaces `fetch` by a fake, presses and clears, and asserts that exactly these two calls were made: `POST <robot>/robot/estop` and `POST <robot>/robot/estop/clear`. **Not run** here (it needs Node).


=== "Real code"

    ```tsx linenums="1083" title="robotapp/frontend/app/page.tsx, lines 1083-1092 (Cancel and E-STOP in the tab row)"
    --8<-- "robotapp/frontend/app/page.tsx:1083:1092"
    ```

    ```tsx linenums="48" title="robotapp/frontend/components/EstopControl.tsx, lines 48-67 (press and the button)"
    --8<-- "robotapp/frontend/components/EstopControl.tsx:48:67"
    ```

    ```ts linenums="28" title="robotapp/frontend/lib/estop.ts, lines 28-39 (robotEstop)"
    --8<-- "robotapp/frontend/lib/estop.ts:28:39"
    ```

    ```ts linenums="1051" title="robotapp/frontend/lib/api.ts, lines 1051-1069 (the estop methods)"
    --8<-- "robotapp/frontend/lib/api.ts:1051:1069"
    ```

    ```ts linenums="208" title="robotapp/frontend/lib/api.ts, lines 208-216 (jsonCall)"
    --8<-- "robotapp/frontend/lib/api.ts:208:216"
    ```

    ```ts linenums="244" title="robotapp/frontend/lib/fleet.ts, lines 244-254 (the fleet side)"
    --8<-- "robotapp/frontend/lib/fleet.ts:244:254"
    ```

    ```python linenums="28" title="robot_agent/robot_agent/api/estop.py, lines 28-42 (the route that answers)"
    --8<-- "robot_agent/robot_agent/api/estop.py:28:42"
    ```

    ```js linenums="96" title="robotapp/scripts/test_caps.mjs, lines 96-103 (the test of this path)"
    --8<-- "robotapp/scripts/test_caps.mjs:96:103"
    ```

## Sources and status

- Rules, layout: `robotapp/CLAUDE.md`, `docs/rules.md`, `docs/architecture.md`. Lint and schema: `scripts/lint.mjs`, `dump_openapi.py`, `gen_types.sh`, `frontend/lib/generated/openapi.json`.
- E-STOP path: `components/EstopControl.tsx`, `lib/estop.ts`, `lib/api.ts`, `lib/fleet.ts`, `app/page.tsx`; backend `robot_agent/robot_agent/api/estop.py`, `api/models.py`. Old notes: `docs/backend_coupling.md`.

**Run:** `python3 -I` that only reads `openapi.json` (83 paths, 69 schemas); `ls` and `grep`. **Not run:** `make gen-types`, `make lint`, `make ci`, any Node test, the page in a browser. The claim that `${baseUrl}` URLs are not checked comes from reading the regular expression, not from running lint.

## Check yourself

1. Why can a component not call `fetch` for a robot URL on its own?
2. Where does the base address of the robot come from at the moment of a call?
3. Which step turns "Stop NOT sent" into text, and when does it appear?
4. Why does the dashboard not have generated TypeScript types for the robot's answers today?
5. Which E-STOP URLs does `make lint` not compare with `openapi.json`, and why?

??? success "Answers"
    1. `scripts/lint.mjs` fails when `fetch(` or `new WebSocket(` appears outside `lib/api.ts` and `lib/fleet.ts`, unless the URL starts with `api.` (section 2).
    2. `getAgentUrl` reads the active robot from the browser list each time (`api.ts:139`); the `...At(baseUrl)` methods take it as an argument.
    3. `notSent` in `lib/estop.ts`; it appears when the request throws (no answer from the robot), and it says to use the hard button.
    4. `openapi-typescript` is not installed, so only `openapi.json` is made; the types in `lib/types.ts` and `lib/fleet_types.ts` are written by hand (section 5).
    5. All three use `${baseUrl}/...`, and the lint pattern only matches `${getAgentUrl()}` and `${getWsBase()}` (section 4, note 2).

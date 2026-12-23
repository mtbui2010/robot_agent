# robotapp: the dashboard

**Level: Use.** New here? Read [Home](../index.md) first.

**In one sentence:** `robotapp` is a web page (Next.js, a React framework) that shows the cameras, the plan and the stop buttons of one robot or of a whole fleet. It does this only through the HTTP interfaces of [robot_agent](../30-robot_agent/overview.md) and [robot_fleet](../40-robot_fleet/overview.md).

![The dashboard and the two services it calls](img/ao-overview.svg)

*Teal border: this page. The browser runs the page and the page calls the services directly; it has no server of its own. The fleet manager talks to each robot itself, not the dashboard. Ports are defaults read from the code.*

!!! warning "Safety"
    **E-STOP is a software stop. It "does not replace the hard button"** (`robotapp/docs/features/emergency-stop.md:3`). If the page says `Stop NOT sent`, use the hard button.
    Two clients must not drive one robot at once: Cancel stops both (`robotapp/CLAUDE.md`, rule 7).

## What it does, and what it does not

| It does | It does not |
|---|---|
| Show cameras, map, plan and the state of each step | Move anything itself: every tab only sends HTTP calls to a service |
| Send Cancel, E-STOP and "go to this place" | Keep robot data (skills, settings, cameras all come from the backend, rule 2) |
| Show a fleet: robots idle, busy or lost, and Stop all | Plan or run skills (that is [robot_agent](../30-robot_agent/overview.md)) |
| Keep your list of robots in the browser | Need to run for a robot to work: the dashboard is optional |

## What you see

| Area | What it shows | File in `frontend/` |
|---|---|---|
| Left column "Connections" | robots (name + URL), devices, settings | `components/DevicePanel.tsx` |
| Second column "Logs" | Cancel, Chat, the plan with each step's state | `PlanPanel.tsx`, `ChatPanel.tsx` |
| Tab **Cameras** | live streams, RGB and depth | `CameraFeed.tsx` |
| Tab **Map** | the map; a click sends the robot there | `MapPanel.tsx` |
| Tab **Data** | recorded episodes (only if the robot has a recorder) | `DataPanel.tsx` |
| **Fleet view** | robots of a fleet, fleet plan, Stop all | `FleetPanel.tsx` |
| Red buttons | **Cancel** and **E-STOP** | `app/page.tsx`, `EstopControl.tsx` |

??? note "Details: three things the page does"
    - The Fleet view is not a tab. It appears when a fleet is chosen in the robot drop-down (`app/page.tsx:105`, `fleetChosen`).
    - The Data tab is offered only when the robot reports a recorder (`app/page.tsx:721` and `:1025`). Most robots have none.
    - Below 768 px only one column shows at a time (`docs/architecture.md`, "Page columns").

## Ports and URLs

| What | Default | Comes from |
|---|---|---|
| The dashboard (`make run`) | `http://localhost:3007` | `Makefile:36` (`PORT ?= 3007`) |
| The dashboard (`npm run dev`) | port `3001` | `frontend/package.json:6` |
| One robot, `robot_agent` | port `8001` on the host that served the page | `frontend/lib/api.ts:139` (`getAgentUrl`) |
| Fleet manager, `robot_fleet` | `http://localhost:8100` | `frontend/lib/fleet.ts:21`; `Makefile:40` |

The two dashboard ports differ. `make run` passes `-p 3007` itself, so use `make run`.

??? note "Details: where your robot list lives"
    - The list is kept in the browser (`localStorage` key `robotapp_robots`, `frontend/lib/api.ts:32`). You change it in the **Device** panel; nothing is written on the robot.
    - Each tab remembers its own active robot.
    - Cameras and the plan stream use WebSocket on the robot URL (`/ws/camera/<id>`, `/ws/agent`). The page needs no other service.

## Start here

| I want to | Do this | Page |
|---|---|---|
| Start the dashboard | `make run` in `robotapp/` | below |
| Start it for a fleet | start the manager, then `make run FLEET=1` | [Fleet demo](../60-demos/fleet-pangyo7f.md) |
| See how it calls the services | read the clients | [API clients](internals/api-clients.md) |
| See every make command and port | look it up | [Make commands](../80-reference/make-commands.md), [Ports](../80-reference/ports.md) |

| Command | What it does |
|---|---|
| `make run` | make the `rapp` conda env (Node 20) if missing, `npm install` if needed, stop our old run, start the dev server |
| `make status` | read-only: is our dev server running, which pid, which HTTP code |
| `make logs` / `make terminate` | follow `run/dev-3007.log` / stop our dev server (by pid file only) |
| `make ci` | lint, types, unit tests, static build; needs no robot and no network |
| `make gen-types` | refresh the saved robot_agent API description |

Needs Node 18.17 or newer. Useful variables: `PORT=3010`, `FLEET_PORT=8101`, `FLEET_NAME=...`, `CONDA_ENV=name`, `USE_CURRENT=1`, `AUTO_INSTALL=0`.

??? note "Details: what `make -n run` prints (nothing was started)"
    ```text
    $ make -n run          # in robotapp/, path shortened to <root>
    <root>/scripts/ensure_env.sh ensure
    test -x <root>/frontend/node_modules/.bin/tsc || { echo "frontend/node_modules missing: run 'make install' ..."; exit 1; }
    <root>/scripts/dev_server.sh stop 3007
    cd <root>/frontend && PATH="$(<root>/scripts/ensure_env.sh bin)$PATH"  <root>/scripts/dev_server.sh start 3007 <root>/frontend/node_modules/.bin/next dev -p 3007
    ```
    With `FLEET=1` there are two extra steps: a 2 s read-only check of the manager, and two env variables.
    ```text
    $ make -n run FLEET=1
    curl -s -o /dev/null -m 2 http://127.0.0.1:8100/fleet/robots || echo "fleet manager not answering on 127.0.0.1:8100: start it first: ..."
    cd <root>/frontend && ... NEXT_PUBLIC_FLEET_URL=http://127.0.0.1:8100 NEXT_PUBLIC_FLEET_NAME=fleet <root>/scripts/dev_server.sh start 3007 ... next dev -p 3007
    ```
    If the manager does not answer, `make run` prints a hint and still starts.
    `make deploy` builds a static copy (`next.config.js` has `output: 'export'`) and uploads it to Cloudflare Pages. This guide does not cover it.
    `frontend/out/index.html` and `.run.3007.pid` exist in the repository. Whether a server runs now was **not checked**.

## Where in the code

| Folder | What is there | Page |
|---|---|---|
| `frontend/app/page.tsx` | the whole page: columns, tabs, Cancel | this page |
| `frontend/components/` | one file per panel | table "What you see" |
| `frontend/lib/api.ts`, `fleet.ts` | the two HTTP/WebSocket clients | [API clients](internals/api-clients.md) |
| `Makefile`, `scripts/` | run, status, ci, deploy | [Make commands](../80-reference/make-commands.md) |
| `docs/` (in `robotapp/`) | architecture, commands, features | `docs/architecture.md`, `docs/commands.md` |

## Sources and status

Written from `robotapp/CLAUDE.md`, `docs/architecture.md`, `docs/commands.md`, `docs/features/emergency-stop.md`, `Makefile`, `frontend/lib/api.ts`, `frontend/lib/fleet.ts` and `frontend/app/page.tsx`. **Run:** `make -n run`, `make -n run FLEET=1` (output above). **Not run:** the dev server, `make status`, any page in a browser, `make ci`. The screen list is read from code, not seen on a screen.

## Check yourself

1. Which two services does the dashboard call, and which file holds each client?
2. On which port does `make run` serve the page, and why does `package.json` say another one?
3. Does the dashboard have to run for a robot to work, and does E-STOP replace the hard button?

??? success "Answers"
    1. `robot_agent` (one robot) in `frontend/lib/api.ts`, and `robot_fleet` (the manager) in `frontend/lib/fleet.ts`.
    2. 3007 (`Makefile:36`). The 3001 in `package.json` only applies to `npm run dev`; `make run` passes `-p 3007`.
    3. No to both. The dashboard is optional; E-STOP is a software stop and does not replace the hard button.

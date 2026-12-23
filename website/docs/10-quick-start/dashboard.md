# Open the dashboard

**Level: Use.** Read [Run one robot in simulation](one-robot-sim.md) or [Run the simulated fleet](fleet-sim.md) first: the dashboard needs something to talk to.

**In one sentence:** start the `robotapp` web page with `make run`, then point it at one `robot_agent` (type its URL) or at a `robot_fleet` manager (`make run FLEET=1`).

All commands run in the `robotapp` folder. The dashboard is optional: the robot works without it.

## Before you start

- Something must already listen: a `robot_agent` of one robot (default port 8001) or a fleet manager (default port 8100).
- The first `make run` creates a conda environment `rapp` with Node 20 and runs `npm install` if `frontend/node_modules` is missing. It needs conda and the network for that step. `AUTO_INSTALL=0` turns it off; `USE_CURRENT=1` uses the `node` already on your PATH (needs Node 18.17 or newer).
- Nothing here needs `sudo`.

## The picture

![The dashboard and what it talks to](img/qs-dashboard.svg)

*Teal border: what `make run` starts. The dev server only serves the page. The page's code in your browser then calls the robot or the fleet manager directly (read from `frontend/lib/api.ts` and `frontend/lib/fleet.ts`).*

| Part | Port | Started by |
|---|---|---|
| Dashboard (Next.js dev server) | 3007 (`PORT=`) | `make run` in `robotapp` |
| Fleet manager | 8100 (`FLEET_PORT=`) | `make run` in the fleet repo, for example `fleet_pangyo7f` |
| One robot's `robot_agent` | 8001 if you type nothing; a sim robot has its own, for example 8211 for the AI Worker in MuJoCo | the robot repo's `make run` |

## Step 1: see what is available

```bash
make help        # the header of the Makefile: targets and variables
```

## Step 2: see what a run would do, without starting anything

```bash
make -n run
```

On this machine it printed, in order (paths shortened):

```
robotapp/scripts/ensure_env.sh ensure
test -x robotapp/frontend/node_modules/.bin/tsc || { echo "frontend/node_modules missing: run 'make install' ..."; exit 1; }
robotapp/scripts/dev_server.sh stop 3007
cd robotapp/frontend && PATH="$(.../ensure_env.sh bin)$PATH"  .../dev_server.sh start 3007 .../node_modules/.bin/next dev -p 3007
```

So: check the Node environment, check that `tsc` exists, stop **our own** previous dev server on 3007 (by the pid file `.run.3007.pid`; a foreign process on the port is reported and never killed), then start `next dev -p 3007` in the foreground. `Ctrl+C` stops it.

## Step 3a: point it at one robot

```bash
make run          # then open http://localhost:3007
```

In the page, find the drop-down `robot or fleet` at the top of the Connections column (the **Device** panel). Click the plus button (`Add a robot`), type a name and the robot's `robot_agent` URL (the field shows `http://192.168.1.10:8001` as an example), and save. The URL is kept in your browser (`localStorage` key `robotapp_robots`).

If you have added no robot, the page uses `http://<host you opened the page on>:8001` (`getAgentUrl` in `frontend/lib/api.ts`).

![The dashboard connected to the simulated AI Worker](img/ui-dashboard-connected.png)

*Real screenshot, 2026-12-23: robot `aiworker-sim` (MuJoCo, API 8211) is selected; the four camera tiles show the simulated cameras. Nothing was started from the page.*

## Step 3b: point it at a fleet

Start the fleet first ([Run the simulated fleet](fleet-sim.md)), then:

```bash
make run FLEET=1
```

`make -n run FLEET=1` printed two extra things. A read-only check of the manager, and two variables given to `next dev`:

```
curl -s -o /dev/null -m 2 http://127.0.0.1:8100/fleet/robots || echo "fleet manager not answering on 127.0.0.1:8100: start it first: cd fleet_pangyo7f && make run SIM=mujoco (see its README)"
... NEXT_PUBLIC_FLEET_URL=http://127.0.0.1:8100 NEXT_PUBLIC_FLEET_NAME=fleet ... next dev -p 3007
```

If the manager is silent, `make run` prints the hint and still starts the page. In the drop-down, pick the group **Fleets**, entry `fleet`. The page then shows the Fleet view.

| Variable | Default | Meaning |
|---|---|---|
| `FLEET=1` | 0 | fleet mode |
| `FLEET_PORT=` | 8100 | port of the manager on `127.0.0.1` |
| `FLEET_NAME=` | `fleet` | the name shown in the drop-down (not the fleet's own name) |
| `PORT=` | 3007 | port of the dashboard |

`fleet_pangyo7f/README.md` says `FLEET=1` exists "after robotapp has the branch `fleet-switch`". In the `robotapp` Makefile on disk it is already there (`ifeq ($(FLEET),1)`), so that sentence is out of date; the Makefile wins.

## A real start

`robotapp/run/dev-3007.log` (file time 2026-12-22 15:48) holds the output of an earlier `make run`:

```
 ▲ Next.js 14.2.35
 - Local:        http://localhost:3007

 ✓ Starting...
 ✓ Ready in 985ms
 ○ Compiling / ...
 ✓ Compiled / in 1082ms (818 modules)
 GET / 200 in 1265ms
```

## Step 4: check and stop

```bash
make status      # running (pid N) on http://localhost:3007, HTTP 200 ... / not running / a foreign process
make logs        # follow run/dev-3007.log
make terminate   # stop our dev server on the port, nothing else
```

`status` is read-only (`scripts/dev_server.sh`, case `status`).

## Careful

- The dashboard can move a robot. Do not run two clients on one robot at the same time: there is no arbitration, and Cancel stops both (`robotapp/CLAUDE.md` rule 7).
- `make run` never starts or changes a fleet or a robot; reading never starts a run (rule 6).
- Do not run `make deploy`: it publishes the page to Cloudflare Pages and needs a token.

## Check yourself

1. Which process listens on 3007, and which on 8100?
2. What does `FLEET=1` change in the command that starts `next dev`?
3. What happens if the manager does not answer when you run `make run FLEET=1`?
4. Where is the URL of the robot you added stored?

## Sources and status

| Claim | File |
|---|---|
| Targets, variables, `FLEET=1` | `robotapp/Makefile` (header and `run`), `robotapp/docs/commands.md` |
| Start, stop, status by pid file | `robotapp/scripts/dev_server.sh` |
| Node environment | `robotapp/scripts/ensure_env.sh` |
| Fleet variables read by the page | `robotapp/frontend/lib/fleetConfig.ts` |
| Robot list, default `:8001` | `robotapp/frontend/lib/api.ts` (header comment, `getAgentUrl`) |
| Drop-down and Add button | `robotapp/frontend/components/DevicePanel.tsx` (`aria-label="robot or fleet"`, `Add a robot`) |
| Real start log | `robotapp/run/dev-3007.log` |

**Run:** `make -n run`, `make -n run FLEET=1`, `make -n run FLEET=1 FLEET_PORT=8101 FLEET_NAME=pangyo7f`, `make -n status|logs|terminate` (dry runs, 2026-12-23).
**Not run:** `make run`, `make install`, `make status`, `make terminate`, `make ci`, `make deploy`. The page itself was never opened for this guide, so the drop-down steps are read from `DevicePanel.tsx`, not seen on screen.

<details><summary>Answers</summary>

1. The Next.js dev server (started by `make run`) on 3007; the fleet manager (`python -m robot_fleet serve`) on 8100.
2. It adds `NEXT_PUBLIC_FLEET_URL=http://127.0.0.1:$(FLEET_PORT)` and `NEXT_PUBLIC_FLEET_NAME=$(FLEET_NAME)` before the command.
3. It prints the hint `fleet manager not answering ...` and still starts the page (the page then shows the robot as unreachable).
4. In the browser's `localStorage`, key `robotapp_robots` (the active one in `robotapp_active_robot`).

</details>

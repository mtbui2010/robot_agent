# Run the simulated fleet

**Level: Use.** Read [Run one robot in simulation](one-robot-sim.md) first (same idea, one robot). Then come back here.

**In one sentence:** start the five simulated robots of `fleet_pangyo7f` and their fleet manager with `make run SIM=mujoco`, check them with `make status`, and stop them with `make stop`.

All commands run in the `fleet_pangyo7f` folder.

!!! warning "The README says this fleet was not run yet"
    `fleet_pangyo7f/README.md` ends with a section "Known gaps (nothing of this fleet was run)". Read it as: the goals, routes and ports in that README were computed from the map and the files, not measured.
    The folder `run/` holds start-up logs from 2026-12-17 and 2026-12-18 that end with `RUNNING ...` (shown below), so the *start* did work on one machine. I found no record in the repository of a finished goal of this five-robot fleet. The two sources do not contradict each other, but treat the fleet as a demo, not as a tested product.

## Before you start

- The repositories sit side by side: `robot_fleet`, `robot_body`, `robot_agent`, `gocart_robot`, `omni_robot` and `fleet_pangyo7f`. `fleet_pangyo7f/Makefile` finds `robot_fleet` by `ROBOT_FLEET_DIR` (default is a fixed path on this machine; change it with `make ... ROBOT_FLEET_DIR=../robot_fleet`).
- `SIM=mujoco` needs the Docker box `sim_humble` (the five brains run in it; read from `site/site.yaml`, key `box.container`).
- `SIM=isaac` needs a free GPU and the box `sim_jazzy`. This page uses MuJoCo.
- Only ONE world runs at a time: every mode uses the same ports.

## The picture

![What make run SIM=mujoco starts](img/qs-fleet-run.svg)

*Teal border: the process everything else talks to (the manager). The dashboard is a different repository and is started separately.*

| Part | What it is | Port |
|---|---|---|
| World | one MuJoCo world with all five robots, on the host | 8232, 8242, 8252, 8262, 8272 (one per robot) |
| Brains | one `robot_agent` per robot, in the box `sim_humble` | 8332, 8342, 8352, 8362, 8372 (service port + 100) |
| Manager | `robot_fleet`, reads `fleet.yaml` | 8100 |
| Camera | the top-down camera of the world | 8199 |

## Step 1: see what is available

```bash
make help        # how to run it, and the ports
```

On this machine it printed:

```
Fleet pangyo7f: how to run it (one world at a time: every mode uses the same ports)
  make run SIM=mujoco   one MuJoCo world on the host + the five agents in the box sim_humble;
                        first stops the Isaac world in the box (isaac-world-clear)
  ...
Ports: manager 8100; world services 8232..8272; agents 8332..8372 (service port + 100).
```

## Step 2: see what a run would do, without starting anything

```bash
make -n run SIM=mujoco
```

`-n` prints the commands and runs none. On this machine it printed, in order (paths shortened):

1. stop the Isaac world, if any: `make -C robot_body IN=box ... stop-world` (the leading `-` of the recipe, which ignores a failure, is hidden by `-n`)
2. make sure the manager's Python exists: `.../robot_fleet/install/ensure_env.sh ensure`
3. install the missing libraries of the brains in the box: `python -m robot_fleet.box_brains install --fleet-dir .`
4. stop what *this* fleet started before: `fleet_cli terminate ... --port 8100`, `box_brains stop`
5. start the world if the robot services do not answer yet, and wait up to 90 s: `box_brains world-up ... || MUJOCO_GL=egl make -C robot_body run-world ...`
6. start the five brains: `box_brains start --fleet-dir .`
7. check `fleet.yaml` (`fleet_cli guard`), refuse if port 8100 is taken, then start the manager in the background: `python -m robot_fleet serve --config fleet.yaml --presets presets.json --host 127.0.0.1 --port 8100`

The manager listens on `127.0.0.1` on purpose: it can approve real motion.

## Step 3: start it

```bash
make run SIM=mujoco
make status          # asks the manager on :8100
```

A good start ends with a checked verdict. This is the real last line of `run/last-run-mujoco.log` (file time 2026-12-18 16:21):

```
RUNNING fleet_pangyo7f mujoco: API http://127.0.0.1:8100, 5 robots, approval in fleet.yaml, log <workdir>/fleet_pangyo7f/run/fleet-8100.log, stop: make stop SIM=mujoco
```

and a few lines above it, one line per brain:

```
brain gocart1000 up on 8362 (box pid 10222, service 8262)
brain gocart1500 up on 8372 (box pid 10289, service 8272)
brain gocart180 up on 8342 (box pid 10362, service 8242)
brain gocart250 up on 8352 (box pid 10429, service 8252)
brain omni300 up on 8332 (box pid 10501, service 8232)
```

The manager's own log (`run/fleet-8100.log`) then shows the dashboard reading the robot list:

```
INFO:     Uvicorn running on http://127.0.0.1:8100 (Press CTRL+C to quit)
INFO:     127.0.0.1:59704 - "GET /fleet/robots HTTP/1.1" 200 OK
```

Older logs in `run/` say `SIM=world` and `fleet_pangyo7f world:`. `SIM=world` is the old name of `SIM=mujoco` and still works (`mk/fleet.mk` in `robot_fleet`, the `ifeq ($(SIM),world)` line).

## Step 4: stop it

```bash
make stop SIM=mujoco
```

`make -n stop SIM=mujoco` printed three actions: stop the manager (`fleet_cli terminate`), stop the MuJoCo world on the host (`robot_body ... IN=host stop-world`), stop the five brains (`box_brains stop`). So in this repo `stop` also stops the world. The generic header of `robot_fleet/mk/fleet.mk` says it "never touches the world"; the Makefile of `fleet_pangyo7f` adds `mujoco-world-stop`, and the repo's own Makefile wins.

## Other modes

| Command | Meaning |
|---|---|
| `make run SIM=procs` | one simulator process per robot, started by each robot's own `make run SIM=mujoco` (`gocart_robot` x4, `omni_robot` x1; seen in `make -n run SIM=procs`) |
| `make run SIM=isaac OMNI_KIT_ACCEPT_EULA=YES` | the Isaac world in the box `sim_jazzy`; needs a free GPU |
| `make run CONFIRM_REAL=1` | the REAL fleet: only the manager starts. Without `CONFIRM_REAL=1` it prints `refused: this starts the REAL fleet` |
| `make list`, `make add`, `make edit ID=x`, `make delete ID=x` | change the robots; a running manager gets the same change |

## Next step

Open the dashboard on this fleet: [Open the dashboard](dashboard.md).

## Check yourself

1. Why can `make run SIM=mujoco` and `make run SIM=isaac` not run at the same time?
2. Which port does the brain of `omni300` listen on, and which one its simulator service?
3. What does `make run` (no `SIM`, no `CONFIRM_REAL`) do?
4. Where do you read why a start failed?

## Sources and status

| Claim | File |
|---|---|
| How to run, ports, one world at a time, "nothing was run" | `fleet_pangyo7f/README.md` |
| Targets, world start and stop | `fleet_pangyo7f/Makefile`, `robot_fleet/mk/fleet.mk` (`run`, `stop`, `SERVE`) |
| Ports of brains and services | `fleet_pangyo7f/site/robots.mk` (`API_*`, `SCENE_*`), `fleet_pangyo7f/worlds/README.md` |
| Box `sim_humble` | `fleet_pangyo7f/site/site.yaml` (`box.container`) |
| Real log lines | `fleet_pangyo7f/run/last-run-mujoco.log`, `run/fleet-8100.log` |

**Run:** `make help`, `make -n run SIM=mujoco`, `make -n run SIM=procs`, `make -n run SIM=isaac ...`, `make -n run`, `make -n status`, `make -n stop SIM=mujoco`, `make -n list` (all dry runs, 2026-12-23).
**Not run:** `make run`, `make status`, `make stop` and every other target that starts or stops something. The `RUNNING` line and the log excerpts are quoted from files left in `run/` by earlier runs, not from a run made for this page. Nothing about the real fleet was run.

<!-- answers below -->
<details><summary>Answers</summary>

1. They use the same ports (README, "Only ONE world runs at a time"); each mode first stops the other world.
2. Brain 8332; simulator service 8232 (`site/robots.mk`: `API_omni300 := 8332`).
3. It refuses: `refused: this starts the REAL fleet; run again with CONFIRM_REAL=1 ...` (the dry run shows the line).
4. In `run/last-run-<mode>.log` (the card of the run) and `run/fleet-8100.log` (the manager).

</details>

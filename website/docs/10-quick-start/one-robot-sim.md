# Run one robot in simulation

**In one sentence:** start the ROBOTIS AI Worker in the MuJoCo simulator with `make`, check that it is up, and stop it.

All commands run in the `aiworker_robot` folder.

## Before you start

- The repositories `robot_body`, `robot_agent`, `embodiplan` and `aiworker_robot` sit side by side (the simulator mounts all four).
- The simulator runs in a Docker container. `make run` creates the container and the Python environments when they are missing.
- Nothing here needs `sudo`.

## Step 1: see what is available

```bash
make help        # every target, with its ports
make test        # unit tests; no Docker, no ROS needed
```

## Step 2: see what a run would do, without starting anything

```bash
make -n run SIM=mujoco ROS_DISTRO=jazzy DOCKER=echo
```

`-n` prints the commands and runs none. On this machine it printed, in order (shortened):

1. check the robot declaration: `python3 -m robot_body.unified.declaration robot.yaml --robot ffw_sg2 --backend mujoco`
2. fetch the robot models: `bash sim/scripts/fetch_models.sh`
3. check ports **9012** and **8211**; if another process holds one, it asks before freeing it
4. start the scene server in the container `aiworker_jazzy`

So: the API listens on **8211** and the scene server on **9012** (jazzy; **9011** with `humble`).

## Step 3: start the simulator

```bash
make sim            # MuJoCo; the quickest way
make sim-status     # is it up?
```

The last line of `make run` is a checked verdict. A good start ends with:

```
RUNNING aiworker mujoco: API ..., scene ...
```

It appears only after the API answers `/skills` and the scene answers `/health`. A bad start ends with `FAILED` and a reason; the whole log is `run/last-run-mujoco.log`.

## Step 4: stop it

```bash
make terminate-mujoco
```

## Careful: `make run` without `SIM=` is the real robot

`make run`, `make status` and `make logs` **without** `SIM` talk to the real FFW-SG2 (API port 8210). It starts *disarmed*. Do not run it on a machine that is not connected to the robot, and ask the robot's owner before you move it.

## Ports to remember

| Service | Port |
|---|---|
| Real robot API | 8210 |
| MuJoCo API | 8211 |
| Isaac API | 8212 |
| Scene server | 9011 (humble), 9012 (jazzy) |

## Sources

| Claim | File |
|---|---|
| Targets, ports, `terminate-mujoco`, "no SIM = real robot" | `aiworker_robot/Makefile` (`help`), `aiworker_robot/docs/commands.md` |
| `RUNNING` / `FAILED` verdict and the log file | `aiworker_robot/docs/commands.md` ("The last line of `make run`") |
| Dry run output | `make -n run SIM=mujoco ROS_DISTRO=jazzy DOCKER=echo`, run on 2026-12-23 |

**Run:** only the dry run in step 2 (it starts nothing).
**Not run:** `make sim`, `make sim-status`, `make test`, `make terminate-mujoco`, and everything on the real robot. The `RUNNING` line is quoted from the docs, not from a run for this page.

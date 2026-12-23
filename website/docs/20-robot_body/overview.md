# robot_body: the body (overview)

**Level: Use.** New here? Read [Home](../index.md) first. Then continue with [Concepts](concepts.md).

**In one sentence:** `robot_body` is the shared *body* of every robot. It holds the robot's facts, drives a simulator or the real robot, and refuses any command outside the robot's limits.

![Who calls robot_body](img/bo-where.svg)

*One real thread: `aiworker_robot`, target `-9.0` for `lift_joint` (limits `-0.5` to `0.0`). Teal border: where a command is checked. Orange border: the real robot, which starts disarmed.*

!!! warning "Real robot"
    With no `SIM=`, `make run` talks to the **real** robot. It starts disarmed. This page ran nothing against it.

## What it does, and what it does not

| It does | It does not |
|---|---|
| Hold the facts of a robot in one YAML profile | Plan or choose skills (that is [robot_agent](../30-robot_agent/overview.md)) |
| Drive MuJoCo, Isaac, a symbolic world, a fake, or the real robot | Import `robot_agent` (`robot_body/CLAUDE.md`, Permissions) |
| Clip or reject any target outside the limits | Hold a robot name: robots are data (`CLAUDE.md`, Code rules) |
| Give every robot a port slot and one container format | Decide which robot does a task (that is [robot_fleet](../40-robot_fleet/overview.md)) |
| Offer shared `make run`, `terminate`, `install` | Listen outside `127.0.0.1` unless told (`unified/service.py:366`) |

The package needs only the standard library and `pyyaml`.

## Start here

| I want to | Go to |
|---|---|
| Know why the body is apart from the brain | [Concepts](concepts.md) |
| See how a profile is loaded and checked | [Profile](internals/profile.md) |
| See how a backend is chosen | [Backends](internals/backends.md) |
| Read the port plan and the container format | [Ports and container](internals/ports-and-container.md) |
| Add a new robot | [Add a robot](../70-how-to/add-a-robot.md) |

A robot repository (for example `aiworker_robot`) does not copy this code. It holds its own profile and skills, and includes the shared `mk/robot.mk`.

| Command (from a robot repo) | What it does |
|---|---|
| `make run SIM=mujoco` | start the MuJoCo sim of that robot |
| `make terminate 8211` | stop whatever listens on port 8211 |
| `python -m robot_body.profile check <file>` | list every broken profile rule |
| `python -m robot_body.ports show --slot 1 --distro humble --mode mujoco` | print the ports of a slot |

## Where in the code

| Folder (in `robot_body/`) | What is there | Page |
|---|---|---|
| `robot_body/profile/` | `RobotProfile`: schema, loader, checker | [Profile](internals/profile.md) |
| `robot_body/backend/` | `SimBackend`, MuJoCo, Isaac, symbolic, Fake, `HardwareBackend` | [Backends](internals/backends.md) |
| `robot_body/unified/` | the Robot API: one behaviour for every robot | `robot_body/docs/contract.md` |
| `robot_body/ports/` | the slot formula | [Ports and container](internals/ports-and-container.md) |
| `docker/`, `mk/` | one Dockerfile and compose file; shared make fragments | [Ports and container](internals/ports-and-container.md) |

??? note "Details: a real run (read-only, 2026-12-23)"
    Run in the `robot_body` folder:

    ```bash
    PYTHONPATH=. python3 -B -m robot_body.profile check tests/fixtures/profiles/aiworker.yaml
    PYTHONPATH=. python3 -B -m robot_body.ports show --slot 1 --distro humble --mode mujoco
    PYTHONPATH=. python3 -B -m robot_body.ports show --slot 10 --distro humble
    ```
    ```
    ok aiworker: 19 joints
    real=8210 api=8211 proof=8111 scene=9011 ros_domain=51 proof_domain=61
    error: slot must be an int in 0..9, got 10
    ```

    The fixture profile is valid and has 19 joints. Slot 1 in MuJoCo gives the sim API on `8211`. Slot 10 does not exist, so the tool refuses instead of guessing. With `--distro jazzy --mode issac` the same slot gives `api=8212`.

    The shared make words, dry run (`make -n` prints and runs nothing), from `aiworker_robot`, trimmed:

    ```bash
    make -n check-deps SIM=mujoco
    ```
    ```
    DOCKER="docker" ROS_DISTRO="humble" SIM_CONTAINER="aiworker_humble" IMAGE="aiworker:humble" ...
    ```

    The robot repo only *declares* names (`BOX_VENV`, `BOX_PIP`, ...). `robot_body` turns them into one call of `mk/sh/container.sh`.

??? note "Details: rules written in `robot_body/CLAUDE.md`"
    - Raising a limit, effort or gain needs the owner's confirmation. Tightening is free.
    - No limit means refuse.
    - A sim is chosen only by `SIM=<mode>` or a `sim-*` goal (`mk/robot.mk`, header comment).

## Sources and status

Written from `robot_body/CLAUDE.md`, `README.md`, `mk/robot.mk` (header), `unified/service.py:366`, `docs/contract.md`. **Run:** the three Python commands above and `make -n check-deps SIM=mujoco`. **Not run:** `make run`, `make terminate`, `make test`, any simulator, container or the real robot.

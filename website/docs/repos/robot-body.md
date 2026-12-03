---
sources: [robot_body:README.md, robot_body:CLAUDE.md, robot_body:docs/backend.md, robot_body:docs/hardware.md, robot_body:docs/profile.md, robot_body:docs/service.md, robot_body:docs/ports.md, robot_body:docs/makefile.md, robot_body:docs/mujoco.md, robot_body:docs/isaac.md, robot_body:docs/symbolic.md, robot_body:docs/http_door.md]
verified_at: {robot_body: 7704fe7 (local main, no remote), robot_agent: 047f973}
---

# Robot body (robot_body)

`robot_body` is the part of a robot that does not depend on which robot it is: the robot written as data, one interface to the thing that moves (a simulator or the real robot), the safety clip, a shared simulator service, and the rules for ports and `make run`. It is the BODY block of the [map](../start/map.md#body).

!!! abstract "In this page"
    - **The brain commands, the body clips.** `robot_body` never imports `robot_agent`; it limits every target to the robot's profile.
    - **A robot is data.** One `RobotProfile` file per robot is the single source for the simulator and the real robot. Every value is `sourced` (with a reference) or `assumed` (with a note).
    - **One backend interface**: MuJoCo, Isaac, symbolic, a fake, and for the real robot a `HardwareBackend` with an injected `Transport`. The real transport is not in this repo.
    - **Shared run rules**: a ports registry and `mk/robot.mk`, so every robot repo answers to `make run`, `terminate`, `status`, `logs`.
    - The code links on this page point at `main`, not at a pinned commit, and their line numbers were not checked again. Nothing here touched a real robot.

!!! code "Where in the code"
    - Package `robot_body/` (stdlib and `pyyaml` only): `profile/`, `backend/`, `service/`, `ports/`, `door/`; shared make fragments in `mk/`; tests in `tests/`; docs in `docs/*.md`.
    - Rules: [`CLAUDE.md`](https://github.com/mtbui2010/robot_body/blob/main/CLAUDE.md). Ports: [`docs/ports.md`](https://github.com/mtbui2010/robot_body/blob/main/docs/ports.md). Make: [`docs/makefile.md`](https://github.com/mtbui2010/robot_body/blob/main/docs/makefile.md).

## Role

The brain (`robot_agent`) decides what to do. The robot repos (`kcare_robot`, `aiworker_robot`) hold the skills, the config, the real profile and the containers. The body sits between them and the world, and its rules say:

| Rule | Meaning |
|---|---|
| Brain commands body | the body knows nothing about the brain: no `robot_agent` import |
| Body is the last line of defence | it clips every target to the profile limits; no limit means refuse |
| Loosening needs the owner | raising a limit, effort or gain needs the owner's confirmation; tightening is free |
| Services listen on 127.0.0.1 | any robot-commanding service binds localhost by default |
| Containers belong to robot repos | no Dockerfile or compose file here |

Source: [`CLAUDE.md`](https://github.com/mtbui2010/robot_body/blob/main/CLAUDE.md). The code rules are lint-tested: no robot names in `robot_body/`, no engine import at import time, no `robot_agent` import.

## Parts

| Part | Does | Doc |
|---|---|---|
| `profile/` | loads and checks a `RobotProfile`: joints in order, limits, home, poses, cameras, the ROS contract, the ports slot | `docs/profile.md` |
| `backend/` | `Backend` > `SimBackend` (`load_world`, `step`, `sim_time`, `reset`) and `HardwareBackend`; `FakeBackend`, `MuJoCoBackend`, `IsaacBackend`, `SymbolicBackend` | `docs/backend.md` |
| `backend/hardware.py`, `safety.py` | the real robot behind a safety layer | `docs/hardware.md` |
| `service/` | the sim-service core: command in, clip, step, state out; a timed motion manager and ROS-free action runner | `docs/service.md` |
| `door/` | an HTTP door for scene and camera routes, any backend | `docs/http_door.md` |
| `ports/` | the slot formula and "terminate by port, ours only" | `docs/ports.md` |
| `mk/` | `robot.mk` (dispatch of `make run`), `sim_ctl.mk` (container sims), `sim_guard.mk` | `docs/makefile.md` |

### A robot as data

Each value of a profile is a fact: `{value, source, ref}`. `value: null` means unknown, and the feature stays off instead of guessing. The real-robot backend refuses an `assumed` limit unless the profile sets `allow_assumed_limits: true`. Real output, captured on 2026-12-03 (read-only checks of the two profiles in the robot repos):

```text
$ python -m robot_body.profile check ../aiworker_robot/profile/ffw_bg2.yaml
ok aiworker: 19 joints
$ python -m robot_body.profile check ../kcare_robot/profile/kcare.yaml
ok kcare: 11 joints
```

### The real robot behind a safety layer

`HardwareBackend` never connects to anything itself; it talks through a `Transport` that a robot repo injects. This repo ships only `FakeTransport`. Its rules, each with a test in `tests/hardware/test_safety.py`:

- It starts **disarmed**; every command is refused until `arm()`.
- Every target is clipped to the profile limits, then to a per-command step `min(max_step, max_velocity * dt)` measured from the real current position. A missing limit is refused.
- A **watchdog**: no command or fresh state within `watchdog_s` while armed sends a hold and disarms.
- `estop()` disarms at once and is latched; re-arming needs `clear_estop()` and then `arm()`.

Code: [`backend/hardware.py:105-131`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L105-L131). The doc's own list of what the real transport must do is in `docs/hardware.md`; the real transport and a launcher for the real robot do not exist yet (`make run` without `SIM=` is refused by `aiworker_robot`, see below).

### The sim-service core

`ServiceCore(backend, ros_port, profile).tick(dt)` takes the newest command, clips it by the profile, steps the backend and publishes the state in profile order. It imports neither ROS nor an engine ([`service/core.py:20-33`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/service/core.py#L20-L33)).

### Ports and `make run`

See [the map, picture 3](../start/map.md#make-run). In short: a slot per robot (`kcare` 0, `aiworker` 1), real API `8200 + 10*slot`, sim API `8201 + 10*slot + mode`; and `make run` without `SIM=` is the real robot, the simulator needs `SIM=mujoco|issac|symbolic` or `make sim`.

## How a robot repo uses it

A robot repo's Makefile sets `ROBOT`, `SIM_MODES`, the container and the commands, then includes `$(ROBOT_BODY_DIR)/mk/robot.mk`. In the files read for this page, `kcare_robot` and `aiworker_robot` both do this. Beyond the Makefile, use varies: `aiworker_robot` reads the ports registry and its sim scene server moves the model through the body's HTTP door and motion manager (local `main`, not yet on GitHub), and `kcare_robot` routes the house joints through the service core only with `HOUSE_CORE=1` (default off). Whether every robot repo is fully wired is **not checked**.

## What it needs

Python with `pyyaml`; `make test` runs pytest (`PY=` selects a python with pytest). Engines (MuJoCo, Isaac Lab, ROS) are imported lazily inside their own backends and are not needed to import the package. The Isaac backend is **unproven** here (its runtime is the only code that imports `isaaclab`; tests use a fake runtime). Tests were not run for this page.

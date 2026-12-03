---
sources: [aiworker_robot:README.md, aiworker_robot:CLAUDE.md, aiworker_robot:docs/commands.md, aiworker_robot:docs/api.md, aiworker_robot:docs/scenes.md, aiworker_robot:docs/containers.md, aiworker_robot:docs/isaac.md, aiworker_robot:docs/motion_sim.md, aiworker_robot:docs/motion_skills.md, aiworker_robot:docs/pick_place.md, aiworker_robot:aiworker_robot/configs/skills_config.py, aiworker_robot:mk/mujoco.mk, aiworker_robot:aiworker_robot/configs/manifest.yaml, aiworker_robot:profile/ffw_bg2.yaml, aiworker_robot:Makefile]
verified_at: {aiworker_robot: 701c456 (local main - not yet on GitHub), robot_body: 7704fe7, robot_agent: 047f973}
---

# Robot package (aiworker_robot)

`aiworker_robot` is the robot repo for the ROBOTIS AI Worker FFW-BG2, a two-armed robot on a lift column with a head and two wrist cameras and no mobile base. It holds the robot package (manifest, adapter, skills), a MuJoCo simulation with three workshop scenes, the robot's profile, and the containers. It is one of the three blocks of ROBOT REPOS on the [map](../start/map.md#robot-repos).

!!! abstract "In this page"
    - It plugs into `robot_agent` like [kcare_robot](kcare-robot.md): `python -m aiworker_robot.serve` starts the brain's API for this robot. It has 16 skills: read the scene, move the arms, grippers, lift and head, find, pick and place. They work in the simulation only.
    - The simulation is MuJoCo with three scenes: `workbench_pick_place`, `shelf_to_cart_box`, `bin_sorting`. Motion is on by default for `make run SIM=mujoco`; `MOTION=0` turns it off. The Isaac flow is a view only: no API and no control.
    - It uses [robot_body](robot-body.md) for `make run` and the ports. `make run` without `SIM=` is the **real robot**, and it is refused here because there is no launcher yet.
    - This page describes the local `main` (`701c456`), which is **not yet on GitHub**: the files are named, not linked. Nothing was run on a real robot, and no container was started for this page.

!!! code "Where in the code"
    - Package: `aiworker_robot/` (`serve.py`, `skills/`, `configs/skills_config.py`, `configs/manifest.yaml`); profile: `profile/ffw_bg2.yaml`; scenes and scripts: `sim/`; make files: `Makefile`, `mk/`.
    - Docs in the repo: `docs/commands.md`, `api.md`, `motion_sim.md`, `motion_skills.md`, `pick_place.md`, `scenes.md`, `containers.md`, `isaac.md`.
    - Not yet on GitHub, so there are no links. The [repository](https://github.com/mtbui2010/aiworker_robot) holds an older state.

## Role

The brain knows no robot by name. This repo gives it what it needs for the AI Worker: a manifest, an adapter, skills, the numbers of the real robot as a profile, and a simulator that the dashboard can drive. Its manifest says what the model reports: two arms, two hands, a lift, a head, no base and no drawer. The manifest follows the profile, and a test keeps them equal (`docs/api.md`).

## Commands

Run `make help` for the list. The rule is the same as in every robot repo ([map, picture 3](../start/map.md#make-run)):

| Command | Means |
|---|---|
| `make run`, `terminate`, `status`, `logs` | the real robot; refused here (no launcher yet) |
| `make run SIM=mujoco` or `make sim` | the MuJoCo simulation, in a container, with motion on (`MOTION=0` turns it off) |
| `make run SIM=issac` | the Isaac Lab view of the scene: no API, no control |
| `ROS_DISTRO=jazzy` | only picks the ROS release; it never starts a sim |

Real output, captured on 2026-12-03 (`make -n`: nothing was started):

```text
$ make -n run
.../robot_body/mk/robot.mk:43: *** real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac> or make sim.  Stop.
$ make -n run SIM=bogus
.../robot_body/mk/robot.mk:35: *** unknown SIM=bogus: valid: mujoco issac.  Stop.
```

## Ports

The robot is slot 1 of the robot_body registry. Real robot API 8210; sim API 8211 (mujoco); 8212 is reserved for issac, and nothing listens there; scene server 9011 (humble) or 9012 (jazzy); ROS domain 51 (humble) or 52 (jazzy). Real output of the registry on 2026-12-03: `python -m robot_body.ports show --slot 1 --distro jazzy --mode issac --json` gives `{"api": 8212, "proof": 8112, "proof_domain": 62, "real": 8210, "ros_domain": 52, "scene": 9012}`.

## The simulation

`make run SIM=mujoco` starts two servers in the container: the MuJoCo **scene server** and the **brain's API**. The dashboard talks to the API; the scene server renders the cameras.

```text
dashboard --> API :8211 (python -m aiworker_robot.serve)  --16 skills--> scene server :9011
dashboard <-- /ws/camera  <-- API <-- ROS 2 topics /aiworker/<camera>/image_raw (10 Hz) <-- scene server
```

Source: `docs/api.md`. Connect the dashboard by adding the robot `http://localhost:8211`. It then shows 16 skills and four cameras: `head_cam`, `wrist_l_cam`, `wrist_r_cam` and `overview`. The camera topic names are `assumed` in the repo (the real robot's topics are not in its documents).

### The skills

| Skills | Needs |
|---|---|
| `scene_info`, `look`, `find` (simulator's own positions, not vision) | the scene server |
| `arm_joints`, `arm_pose`, `movej`, `movel`, `movet`, `grip`, `lift`, `dlift`, `moveh`, `init_arm` | motion on |
| `pick`, `place`, `grasp_succeed` | motion on |

With motion on, the scene server listens on `127.0.0.1` only, and so does the API unless `API_HOST` is given on the make line or in `env.local.mk`. There is **no stop route** and **no collision check**. Calling `run_scene.sh` or `scene_server.py` by hand keeps motion off unless `MOTION=1`. Sources: `mk/mujoco.mk`, `docs/motion_sim.md`, `docs/api.md`.

Three scenes (plain MJCF in `sim/scenes/`), from `docs/scenes.md`:

| Scene | Task |
|---|---|
| `workbench_pick_place` | pick a small part, put it on the green mat |
| `shelf_to_cart_box` | lift the tote from the upper shelf board to the cart |
| `bin_sorting` | red cylinders to the left bin, blue boxes to the right bin |

The robot model is downloaded by `bash sim/scripts/fetch_models.sh` (ROBOTIS `robotis_mujoco_menagerie`, Apache-2.0). In the model the base is welded to the world, so the scenes put the cart and shelf within arm reach. The camera poses are assumptions.

![The workbench scene rendered in MuJoCo: the robot at the bench with two arms folded forward over three items and a green mat](../assets/img/aiworker-workbench.png)

Rendered by the repo's own `sim/scripts/render_scene.py` (the repo's image `docs/img/scene_workbench_pick_place.png`, copied here on 2026-12-03; not re-rendered).

## Containers and installs

One image, one container and three venvs per ROS release: container `aiworker_<distro>` with `aiworker_venv` (robot software and the API), `mujoco_venv` and `issac_venv` inside it (`docs/containers.md`). `make install` makes them; `make install USE_CURRENT=1` installs into a python you already have. The robot owns its container; `robot_body` has no Dockerfile.

## What it needs

Docker (for the container flow), network for the first run (image build, pip, about 85 MB of robot model), a GPU only for Isaac. `make test` needs no docker and no ROS; it needs `robot_body` (`ROBOT_BODY_DIR`), else the Makefile tests skip. **Not run** for this page: the container flow, the scene server and the API.

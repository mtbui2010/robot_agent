---
sources: [aiworker_robot:README.md, aiworker_robot:CLAUDE.md, aiworker_robot:docs/commands.md, aiworker_robot:docs/api.md, aiworker_robot:docs/scenes.md, aiworker_robot:docs/containers.md, aiworker_robot:docs/isaac.md, aiworker_robot:aiworker_robot/configs/manifest.yaml, aiworker_robot:profile/ffw_bg2.yaml, aiworker_robot:Makefile]
verified_at: {aiworker_robot: d1fa280 (local main, no remote), robot_body: 7704fe7, robot_agent: 047f973}
---

# Robot package (aiworker_robot)

`aiworker_robot` is the robot repo for the ROBOTIS AI Worker FFW-BG2, a two-armed robot on a lift column with a head and two wrist cameras and no mobile base. It holds the robot package (manifest, adapter, skills), a MuJoCo simulation with three workshop scenes, the robot's profile, and the containers. It is one of the three blocks of ROBOT REPOS on the [map](../start/map.md#robot-repos).

!!! abstract "In this page"
    - It plugs into `robot_agent` like [kcare_robot](kcare-robot.md): `python -m aiworker_robot.serve` starts the brain's API for this robot. Today it has two skills, `scene_info` and `look`.
    - The simulation is MuJoCo with three scenes: `workbench_pick_place`, `shelf_to_cart_box`, `bin_sorting`. Isaac Lab is written but **unverified** by its authors.
    - It uses [robot_body](robot-body.md) for `make run` and the ports. `make run` without `SIM=` is the **real robot**, and it is refused here because there is no launcher yet.
    - The repo has no GitHub remote yet; code links point at `main` and are **not checked on GitHub**. Nothing was run on a real robot, and no container was started for this page (no docker).

!!! code "Where in the code"
    - Package: `aiworker_robot/` (`serve.py`, `skills/scene.py`, `configs/manifest.yaml`); profile: [`profile/ffw_bg2.yaml`](https://github.com/mtbui2010/aiworker_robot/blob/main/profile/ffw_bg2.yaml); scenes and scripts: `sim/`; make files: `Makefile`, `mk/`.
    - Docs in the repo: [`docs/commands.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/commands.md), [`api.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/api.md), [`scenes.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/scenes.md), [`containers.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/containers.md), [`isaac.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/isaac.md).

## Role

The brain knows no robot by name. This repo gives it what it needs for the AI Worker: a manifest, an adapter, skills, the numbers of the real robot as a profile, and a simulator that the dashboard can drive. Its manifest says what the model reports: two arms, two hands, a lift, a head, no base and no drawer. The manifest follows the profile, and a test keeps them equal ([`docs/api.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/api.md)).

## Commands

Run `make help` for the list. The rule is the same as in every robot repo ([map, picture 3](../start/map.md#make-run)):

| Command | Means |
|---|---|
| `make run`, `terminate`, `status`, `logs` | the real robot; refused here (no launcher yet) |
| `make run SIM=mujoco` or `make sim` | the MuJoCo simulation, in a container |
| `make run SIM=issac` | the Isaac Lab flow (unverified) |
| `ROS_DISTRO=jazzy` | only picks the ROS release; it never starts a sim |

Real output, captured on 2026-12-03 (`make -n`: nothing was started):

```text
$ make -n run
.../robot_body/mk/robot.mk:43: *** real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac> or make sim.  Stop.
$ make -n run SIM=bogus
.../robot_body/mk/robot.mk:35: *** unknown SIM=bogus: valid: mujoco issac.  Stop.
```

## Ports

The robot is slot 1 of the robot_body registry. Real robot API 8210; sim API 8211 (mujoco) or 8212 (issac); scene server 9011 (humble) or 9012 (jazzy); ROS domain 51 (humble) or 52 (jazzy). Real output of the registry on 2026-12-03: `python -m robot_body.ports show --slot 1 --distro jazzy --mode issac --json` gives `{"api": 8212, "proof": 8112, "proof_domain": 62, "real": 8210, "ros_domain": 52, "scene": 9012}`.

## The simulation

`make run SIM=mujoco` starts two servers in the container: the MuJoCo **scene server** and the **brain's API**. The dashboard talks to the API; the scene server renders the cameras.

```text
dashboard --> API :8211 (python -m aiworker_robot.serve)  --skills scene_info, look--> scene server :9011
dashboard <-- /ws/camera  <-- API <-- ROS 2 topics /aiworker/<camera>/image_raw (10 Hz) <-- scene server
```

Source: [`docs/api.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/api.md). Connect the dashboard by adding the robot `http://localhost:8211`. It then shows two skills and four cameras: `head_cam`, `wrist_l_cam`, `wrist_r_cam` and `overview`. The camera topic names are `assumed` in the repo (the real robot's topics are not in its documents).

Three scenes (plain MJCF in `sim/scenes/`), from [`docs/scenes.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/scenes.md):

| Scene | Task |
|---|---|
| `workbench_pick_place` | pick a small part, put it on the green mat |
| `shelf_to_cart_box` | lift the tote from the upper shelf board to the cart |
| `bin_sorting` | red cylinders to the left bin, blue boxes to the right bin |

The robot model is downloaded by `bash sim/scripts/fetch_models.sh` (ROBOTIS `robotis_mujoco_menagerie`, Apache-2.0). In the model the base is welded to the world, so the scenes put the cart and shelf within arm reach. The camera poses are assumptions.

![The workbench scene rendered in MuJoCo: the robot at the bench with two arms folded forward over three items and a green mat](../assets/img/aiworker-workbench.png)

Rendered by the repo's own `sim/scripts/render_scene.py` (the repo's image `docs/img/scene_workbench_pick_place.png`, copied here on 2026-12-03; not re-rendered).

## Containers and installs

One image, one container and three venvs per ROS release: container `aiworker_<distro>` with `aiworker_venv` (robot software and the API), `mujoco_venv` and `issac_venv` inside it ([`docs/containers.md`](https://github.com/mtbui2010/aiworker_robot/blob/main/docs/containers.md)). `make install` makes them; `make install USE_CURRENT=1` installs into a python you already have. The robot owns its container; `robot_body` has no Dockerfile.

## What it needs

Docker (for the container flow), network for the first run (image build, pip, about 85 MB of robot model), a GPU only for Isaac. `make test` needs no docker and no ROS; it needs `robot_body` (`ROBOT_BODY_DIR`), else the Makefile tests skip. **Not run** for this page: the container flow, the scene server and the API.

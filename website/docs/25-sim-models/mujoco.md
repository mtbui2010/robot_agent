# MuJoCo simulation of the AI Worker

**Level: Internals.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repositories). A **Config** tab appears only where a real `.yaml` file is shown. The robot is the AI Worker (`aiworker_robot`, robot `ffw_sg2`, the SG2 variant); the shared engine is `robot_body`.

**In one sentence:** `make sim` starts one container that runs a MuJoCo scene of the SG2 and the same motion service as the real robot, but on a simulated link.

!!! warning "Read from code, nothing was run"
    No simulator, container, `make sim`, model download or test was started for this page. Every fact is read from the repositories. Where only a doc says it, the text says "the docs say". The list of what was not found is in "Sources and status".

## 1. The files that make the sim

=== "Idea"

    **In one line:** a scene is an XML file that includes the robot model and a shared floor-and-light file; `scene_loader.py` compiles it and adjusts the robot.

    ![From the model lock to the loaded scene](img/sm-mj-files.svg)

    *Top row: the lock fixes the commit, the script fetches it, the scene includes the robot XML, the loader compiles the scene. Teal border: the code that changes the robot after loading. Dashed: `models.yaml` only names the file.*

    | File (under `aiworker_robot/sim/`) | What it does |
    |---|---|
    | `scenes/sg2/workbench_pick_place.xml` | The default SG2 scene: bench, target mat, three `pick_*` items. |
    | `scenes/sg2/mapping_room.xml`, `mapping_room_box.xml` | A closed 5 m x 4 m room for SLAM, and the same room with one box. |
    | `scenes/_common.xml` | Floor, lights, materials, offscreen size 1280x960. |
    | `models.yaml` | Robot variant to MJCF file (`ffw_sg2`: status `available`, base `fixed`). |
    | `assets.lock` | The ROBOTIS repo URL and the locked commit. |
    | `scripts/fetch_models.sh` | Clones that commit into `third_party/` (about 240 MB, git-ignored). |
    | `scripts/scene_loader.py` | `load_scene`, welds the base, adds three cameras, sets the ready pose. |

    The robot MJCF `ffw_sg2.xml` is **not** made from the URDF. It comes from the ROBOTIS repository (`models.yaml`). `scene_loader.py` only moves the torso to `TORSO_X_OF_URDF = -0.0199` so it agrees with the URDF.

    ??? note "Details: what scene_loader.py does"
        `list_scenes` skips files that start with `_` (shared parts). `_weld_base` deletes the free joint of the base and makes the base a mocap body. `ROBOT_CAMERAS` adds `head_cam`, `wrist_l_cam`, `wrist_r_cam`. `READY_POSE` sets lift, head and arm joints (radians, lift in metres).

=== "Real code"

    The SG2 scene, the whole file (read, not run). `include` pulls in the robot and `_common.xml`; the `pick_*` bodies are the graspable items.

    ```xml linenums="1" title="aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml, lines 1-40"
    --8<-- "aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml:1:40"
    ```

    The shared part:

    ```xml linenums="1" title="aiworker_robot/sim/scenes/_common.xml, lines 1-32"
    --8<-- "aiworker_robot/sim/scenes/_common.xml:1:32"
    ```

    The model lock (one line of data, the commit of the ROBOTIS repo):

    ```text linenums="1" title="aiworker_robot/sim/assets.lock, lines 1-3"
    --8<-- "aiworker_robot/sim/assets.lock:1:3"
    ```

    The loader's constants (cameras, ready pose) and the base weld:

    ```python linenums="26" title="aiworker_robot/sim/scripts/scene_loader.py, lines 26-38 (cameras, ready pose)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:26:38"
    ```

    ```python linenums="74" title="aiworker_robot/sim/scripts/scene_loader.py, lines 74-83 (_weld_base)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:74:83"
    ```

=== "Config"

    The real model map (read, not run). The lock file is in the Real code tab.

    ```yaml linenums="1" title="aiworker_robot/sim/models.yaml, lines 1-25"
    --8<-- "aiworker_robot/sim/models.yaml:1:25"
    ```

## 2. How to start it

=== "Idea"

    **In one line:** `make sim` (same as `make run SIM=mujoco`) starts the container, the scene service and the API; `make sim-sg2` starts only the motion service on your own Python.

    <!-- no-diagram: the start chain is the diagram of section 3; this section is a command table -->

    | Command | What it does | Where |
    |---|---|---|
    | `make sim` | Alias of `run`; `SIM_DEFAULT = mujoco`; robot defaults to `ffw_sg2`. | `robot_body/mk/robot.mk`:101, `Makefile`:81 |
    | `make run SIM=mujoco` | The same, with the sim chosen by name. | `Makefile`:78 |
    | `make sim SCENE=mapping_room` | Another scene; a bare name gets the `sg2/` prefix. | `run_scene.sh`:103 |
    | `make sim VIEW=1` | Opens the sim window (needs `DISPLAY`). | `Makefile`:85 |
    | `make sim SIM_RATE=2` | Sim speed word; reaches the sim as `ROBOT_BODY_SIM_RATE` only when set. | `mk/mujoco.mk`:34-35 |
    | `SIM_SPEED=3` | Robot pace for the SG2 (default 3 in `run_scene.sh`:138). | see the warning below |
    | `make sim-sg2` | No docker: the motion service on `--link mujoco`, port 9013. Needs `PY=<python with mujoco>`. | `mk/mujoco.mk`:53-59 |
    | `make terminate-mujoco` | Stops the sim (named in `Makefile`:81). | pidfile `out/scene_<port>.pid` |

    | Item | Value | Where |
    |---|---|---|
    | API port | 8211 | `Makefile`:80 |
    | Scene port | 9011 (humble), 9012 (jazzy) | `Makefile`:80 |
    | `sim-sg2` port | 9013 (`SG2_PORT`) | `mk/mujoco.mk`:55 |
    | Container | `aiworker_<ROS_DISTRO>` | `mk/container.mk`:15 |
    | Rendering | `MUJOCO_GL=egl` (headless) | `mk/container.mk`:35 |
    | Model download | `fetch-models` runs first unless `FETCH_MODELS=0` | `mk/mujoco.mk`:75 |

    !!! warning "Read from code, nothing was run"
        `SIM_SPEED` is listed in `robot_body/mk/box_part.mk`:28 as a forwarded word, but `SCENE_CALL` in `mk/mujoco.mk`:36 passes only `SIM_RATE` by name. Whether `make sim SIM_SPEED=5` reaches `run_scene.sh` was not confirmed. No GPU flag was found in `mk/container.mk` or `mk/mujoco.mk`.

=== "Real code"

    The SG2 branch of the scene script (read, **not run**):

    ```bash linenums="133" title="aiworker_robot/sim/scripts/run_scene.sh, lines 133-139 (SG2 branch)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:133:139"
    ```

    The standalone target, no docker (read, **not run**):

    ```make linenums="53" title="aiworker_robot/mk/mujoco.mk, lines 53-59 (sim-sg2)"
    --8<-- "aiworker_robot/mk/mujoco.mk:53:59"
    ```

    The words and defaults behind the table (read, **not run**):

    ```make linenums="101" title="robot_body/mk/robot.mk, line 101 (sim is run)"
    --8<-- "robot_body/mk/robot.mk:101:101"
    ```

    ```bash linenums="78" title="aiworker_robot/Makefile, lines 78-85 (help text: SIM, ports, VIEW)"
    --8<-- "aiworker_robot/Makefile:78:85"
    ```

    ```bash linenums="101" title="aiworker_robot/sim/scripts/run_scene.sh, lines 101-103 (SG2 and scene name)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:101:103"
    ```

    ```make linenums="34" title="aiworker_robot/mk/mujoco.mk, lines 34-36 (SIM_RATE word, exec call)"
    --8<-- "aiworker_robot/mk/mujoco.mk:34:36"
    ```

    ```make linenums="75" title="aiworker_robot/mk/mujoco.mk, line 75 (fetch-models first)"
    --8<-- "aiworker_robot/mk/mujoco.mk:75:75"
    ```

    ```make linenums="15" title="aiworker_robot/mk/container.mk, line 15 (container name)"
    --8<-- "aiworker_robot/mk/container.mk:15:15"
    ```

    ```make linenums="35" title="aiworker_robot/mk/container.mk, line 35 (MUJOCO_GL=egl)"
    --8<-- "aiworker_robot/mk/container.mk:35:35"
    ```

    ```make linenums="28" title="robot_body/mk/box_part.mk, line 28 (forwarded words)"
    --8<-- "robot_body/mk/box_part.mk:28:28"
    ```

## 3. What starts where

=== "Idea"

    **In one line:** `make` runs `docker exec` into the container; `run_scene.sh` starts the scene service (the SG2 motion service on a simulated link) and, separately, the API.

    ![From make to the scene service and the API](img/sm-mj-start.svg)

    *One thread: `make sim` on the humble container. Teal border: the process that owns the MuJoCo world. The API (port 8211) is started by the same script as a second process; it talks to the scene over HTTP on port 9011.*

    | Step | What happens | Where |
    |---|---|---|
    | 1 | `SCENE_CALL` runs `bash sim/scripts/run_scene.sh` inside the container. | `mk/mujoco.mk`:36 |
    | 2 | The script sets `SG2=1` when `ROBOT=ffw_sg2` and the backend is not Isaac. | `run_scene.sh`:101 |
    | 3 | It runs `python -m aiworker_robot.real --link mujoco --profile ffw_sg2` on `127.0.0.1`. | `run_scene.sh`:133-139 |
    | 4 | The API `aiworker_robot.serve` starts on `$PORT` with `--scene-port`. | `run_scene.sh`:175 |
    | 5 | `make run` sets `MOTION=1`, so the scene binds loopback only. | `mk/mujoco.mk`:82 |

    ??? note "Details: the same page for the BG2"
        With `ROBOT=ffw_bg2` the script takes the other branch (`scene_server.py`). This page covers only the SG2.

=== "Real code"

    ```bash linenums="168" title="aiworker_robot/sim/scripts/run_scene.sh, lines 168-176 (the API process)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:168:176"
    ```

    ```make linenums="33" title="aiworker_robot/mk/mujoco.mk, lines 33-36 (the exec call)"
    --8<-- "aiworker_robot/mk/mujoco.mk:33:36"
    ```

    ```make linenums="82" title="aiworker_robot/mk/mujoco.mk, line 82 (MOTION for make run)"
    --8<-- "aiworker_robot/mk/mujoco.mk:82:82"
    ```

    ```bash linenums="101" title="aiworker_robot/sim/scripts/run_scene.sh, line 101 (SG2 flag)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:101:101"
    ```

    ```bash linenums="133" title="aiworker_robot/sim/scripts/run_scene.sh, lines 133-139 (SG2 branch, see section 2)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:133:139"
    ```

## 4. How the sim talks to the framework

=== "Idea"

    **In one line:** a ROS bridge from `robot_body` publishes the same topics as the real robot and turns a trajectory message into a call on `MujocoSimBackend`, which hands it to `MujocoLink`.

    ![A trajectory from topic to MuJoCo](img/sm-mj-link.svg)

    *One thread: a command message. The bridge refuses it (orange) when the e-stop is latched, a joint is not owned by the controller, a value is NaN or outside the profile limits. Teal border: the class this robot repo adds.*

    | Piece | Role | Where |
    |---|---|---|
    | `MujocoLink(RosLink)` | Holds the world; physics at 100 Hz; `send_trajectory` refuses an unknown controller or unowned joint. | `real/mujoco_link.py`:86, `TICK_S`:32, `send_trajectory`:269 |
    | `MujocoSimBackend` | What the bridge needs: `joint_positions`, `apply_joint_trajectory`, `camera_rgb`, `odom`, `scan`, `estop`. | `real/sim_ros_backend.py`:42-115 |
    | simros bridge | Creates publishers and one subscription per controller. | `robot_body/simros/bridge.py`:117-124 |
    | Streams | `/joint_states`, `/odom`, `/scan`; cameras `head_cam`, `wrist_l_cam`, `wrist_r_cam`. | `profile/ffw_sg2.yaml`:555-578 |
    | Command topic | `/<controller>/joint_trajectory` | `simros/contract.py`:27 |
    | HTTP scene routes | `/scene`, `/rgbd`, `/camera/<name>.png`, served by the world. | `real/mujoco_world.py`:57-73 |

    **Gotcha: two command paths.** The real robot takes goals at `/<controller>/follow_joint_trajectory` (an action). The sim bridge listens on a plain topic `/<controller>/joint_trajectory`. A client written for the real robot's action does not reach the sim by that name.

    | | Real robot | Sim |
    |---|---|---|
    | Command name | action `follow_joint_trajectory` | topic `joint_trajectory` |
    | Declared in | `real/controllers.yaml` header (comment) | `DEFAULT_COMMAND_PATTERN` |

    Where: `ros2_link.py`:26-28, `contract.py`:27 and `controllers.yaml`:4.

    !!! warning "Read from code, nothing was run"
        The bridge rules (rejections, "publishes only while a topic has subscribers") are read from `robot_body/docs/simros.md`; the docs say them, and no ROS node was started. Whether the SG2 path also uses `MuJoCoBackend` in `robot_body/backend/mujoco.py` was not confirmed; the SG2 path shown here goes through `MujocoLink`.

=== "Real code"

    ```python linenums="32" title="aiworker_robot/real/mujoco_link.py, line 32 (TICK_S)"
    --8<-- "aiworker_robot/aiworker_robot/real/mujoco_link.py:32:32"
    ```

    ```python linenums="86" title="aiworker_robot/real/mujoco_link.py, line 86 (MujocoLink)"
    --8<-- "aiworker_robot/aiworker_robot/real/mujoco_link.py:86:86"
    ```

    ```python linenums="42" title="aiworker_robot/real/sim_ros_backend.py, lines 42-73 (MujocoSimBackend)"
    --8<-- "aiworker_robot/aiworker_robot/real/sim_ros_backend.py:42:73"
    ```

    ```python linenums="117" title="robot_body/simros/bridge.py, lines 117-124 (publishers, command subscriptions)"
    --8<-- "robot_body/robot_body/simros/bridge.py:117:124"
    ```

    ```python linenums="25" title="robot_body/simros/contract.py, lines 25-29 (command pattern)"
    --8<-- "robot_body/robot_body/simros/contract.py:25:29"
    ```

    ```python linenums="26" title="aiworker_robot/real/ros2_link.py, lines 26-28 (the real robot's action name)"
    --8<-- "aiworker_robot/aiworker_robot/real/ros2_link.py:26:28"
    ```

    ```python linenums="269" title="aiworker_robot/real/mujoco_link.py, lines 269-282 (send_trajectory)"
    --8<-- "aiworker_robot/aiworker_robot/real/mujoco_link.py:269:282"
    ```

=== "Config"

    The stream topics of the profile (read, not run). The comment above them says the sim publishes the same names as the robot.

    ```yaml linenums="555" title="aiworker_robot/profile/ffw_sg2.yaml, lines 555-578 (joint_states, odom, scan)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:555:578"
    ```

    ```yaml linenums="1" title="aiworker_robot/real/controllers.yaml, lines 1-5 (the real robot's action name)"
    --8<-- "aiworker_robot/aiworker_robot/real/controllers.yaml:1:5"
    ```

## 5. Choosing a scene and resetting objects

=== "Idea"

    **In one line:** `SCENE=<name>` picks the XML; an item starts where its `body pos` says; a body named `pick_*` is graspable.

    <!-- no-diagram: a rule table; the load path is in section 1 -->

    | Rule | Detail | Where |
    |---|---|---|
    | Choose | `SCENE=<name>`; a bare name gets `sg2/`; default `sg2/workbench_pick_place`. | `run_scene.sh`:103, `real/mujoco_world.py`:26 |
    | Direct | `--scene` of `python -m aiworker_robot.real`. | `real/__main__.py`:50 |
    | Start position | The `pos` of the body in the XML (for example `pick_cube` at `0.68 0.22 0.76`). | scene XML |
    | Graspable | A body named `pick_*`, with a free joint. | `scene_loader.py`:12 |
    | Reset command | `reset(what)` with `objects`, `scene` or `all` calls `restore_objects` / `restore_all` on the driver. | `sim_command.py`:12, 73-95 |

    !!! warning "Read from code, nothing was run"
        `restore_objects` and `restore_all` exist in `aiworker_robot/mujoco_driver.py`:213 and :224, and in test fakes. The explorer report said "not found outside tests"; a re-grep found them in `mujoco_driver.py`. Whether the SG2 scene service (`real/mujoco_world.py`, no reset code there) or the API process uses that driver for the reset was **not confirmed**. If the driver lacks the method, `sim_command.py` answers "this backend cannot put the objects back". The result for the SG2 is therefore not confirmed.

=== "Real code"

    ```bash linenums="103" title="aiworker_robot/sim/scripts/run_scene.sh, line 103 (sg2/ prefix)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:103:103"
    ```

    ```python linenums="26" title="aiworker_robot/real/mujoco_world.py, line 26 (default scene)"
    --8<-- "aiworker_robot/aiworker_robot/real/mujoco_world.py:26:26"
    ```

    ```python linenums="50" title="aiworker_robot/real/__main__.py, lines 50-51 (--scene)"
    --8<-- "aiworker_robot/aiworker_robot/real/__main__.py:50:51"
    ```

    ```python linenums="12" title="aiworker_robot/sim/scripts/scene_loader.py, line 12 (pick_ prefix)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:12:12"
    ```

    ```python linenums="12" title="aiworker_robot/sim_command.py, line 12 (RESET_WHAT)"
    --8<-- "aiworker_robot/aiworker_robot/sim_command.py:12:12"
    ```

    ```python linenums="73" title="aiworker_robot/sim_command.py, lines 73-95 (reset)"
    --8<-- "aiworker_robot/aiworker_robot/sim_command.py:73:95"
    ```

    ```python linenums="213" title="aiworker_robot/mujoco_driver.py, lines 213-231 (restore_objects, restore_all)"
    --8<-- "aiworker_robot/aiworker_robot/mujoco_driver.py:213:231"
    ```

## 6. Limits and gotchas

=== "Idea"

    **In one line:** the SG2 sim is a kinematic-base, radian, sped-up model with guessed cameras; do not read its numbers as robot measurements.

    <!-- no-diagram: a list of limits as a table -->

    | Limit | Detail | Where |
    |---|---|---|
    | Base is welded | The swerve base is a mocap body; a link moves it by writing the pose, wheels do not drive. | `scene_loader.py`:74-83 |
    | Radians and metres | The MJCF must use radians (`<compiler angle="radian"/>`); MuJoCo's default is degrees. | `robot_body/docs/mujoco.md`:23-25 |
    | Sim rate | Default `SIM_RATE` is 2; a real link is 1; the maximum is 10. | `robot_body/sim_rate.py`:12-17 |
    | Robot pace | `SIM_SPEED` default 3 in `run_scene.sh`:138. | `run_scene.sh`:138 |
    | E-stop | While the e-stop is latched, trajectories are refused. | `robot_body/docs/simros.md`:18 |
    | Cameras | Poses are assumptions, not measured; size 640x480. | `scene_loader.py`:23, `mujoco_world.py`:28 |
    | Models | Downloaded once from the net; not in git. | `fetch_models.sh`, `assets.lock` |

    ??? note "Details: sim rate vs. sim speed"
        The docs say `SIM_RATE` is the speed of the sim clock and that the sim moves `SIM_SPEED` times the robot's pace (rule R16 in the comment at `run_scene.sh`:138). The two words were read in separate files; how they combine at run time was not confirmed.

=== "Real code"

    ```python linenums="74" title="aiworker_robot/sim/scripts/scene_loader.py, lines 74-83 (_weld_base, see section 1)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:74:83"
    ```

    ```bash linenums="138" title="aiworker_robot/sim/scripts/run_scene.sh, line 138 (SIM_SPEED default)"
    --8<-- "aiworker_robot/sim/scripts/run_scene.sh:138:138"
    ```

    ```python linenums="28" title="aiworker_robot/real/mujoco_world.py, line 28 (camera size)"
    --8<-- "aiworker_robot/aiworker_robot/real/mujoco_world.py:28:28"
    ```

    ```python linenums="12" title="robot_body/sim_rate.py, lines 12-18 (rates)"
    --8<-- "robot_body/robot_body/sim_rate.py:12:18"
    ```

    ```python linenums="21" title="aiworker_robot/sim/scripts/scene_loader.py, lines 21-26 (urdf torso, camera note)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:21:26"
    ```

## Check yourself

1. Where does the robot XML come from, and why is it not in the git repository?
2. You write a client for the real robot that sends a `follow_joint_trajectory` goal. Why does it not move the sim?
3. You run `make sim SCENE=mapping_room`. Which file is loaded, and which three ports can be in use?

??? note "Answers"
    1. From the ROBOTIS repo, fetched by `fetch_models.sh` at the commit in `assets.lock` into `sim/third_party/` (git-ignored, about 240 MB). It is not made from the URDF.
    2. The sim bridge listens on the plain topic `/<controller>/joint_trajectory`; the action name `/<controller>/follow_joint_trajectory` belongs to the real robot.
    3. `sim/scenes/sg2/mapping_room.xml` (a bare name gets `sg2/`). Ports: API 8211, scene 9011 (humble) or 9012 (jazzy), and 9013 only for `make sim-sg2`.

## Sources and status

| Claim | File |
|---|---|
| Scene, loader, lock, models | `aiworker_robot/sim/scenes/`, `sim/scripts/scene_loader.py`, `fetch_models.sh`, `models.yaml`, `assets.lock` |
| Start chain | `aiworker_robot/Makefile`, `mk/mujoco.mk`, `mk/container.mk`, `sim/scripts/run_scene.sh`, `robot_body/mk/robot.mk` |
| Link and bridge | `aiworker_robot/real/mujoco_link.py`, `sim_ros_backend.py`, `ros2_link.py`, `robot_body/simros/`, `docs/simros.md` |
| Reset | `aiworker_robot/sim_command.py`, `mujoco_driver.py` |
| Rates | `robot_body/sim_rate.py`, `docs/sim_rate.md`, `docs/mujoco.md` |

**Read:** the files above, and the explorer report for this page.
**Run:** nothing. No sim, container, robot or test was started; `make -n` was not needed.
**Not found / not verified:**

- GPU flags: none found; headless is `MUJOCO_GL=egl` only.
- `robot_body/backend/mujoco.py` (`MuJoCoBackend`) is a separate path; not confirmed whether the SG2 uses it.
- `robot_body/worlds/` has only `example/`; not read.
- `multi_world.md`, `container_contract.md`, `ports.md` beyond the port table: not read in full.
- No XML compile check. The SG2 reset result is not confirmed (see section 5).
- Whether `SIM_SPEED` set on the `make` line reaches `run_scene.sh`: not confirmed.

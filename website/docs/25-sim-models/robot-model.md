# The robot model: URDF, profile and 3D meshes

**Level: Internals.** One robot, the AI Worker (`ffw_sg2`, repo `aiworker_robot`). This page shows what its model files are, who reads them and where the 3D meshes come from. Each block has tabs: **Idea**, **Real code** (embedded from the repo) and **Config** (only when a real `.yaml` is shown).

**In one sentence:** the URDF is the robot's own description; the profile `ffw_sg2.yaml` copies its joint limits and adds speed caps; `robot_body` clips every target with the profile; the 3D meshes are not in the repo.

![From URDF to backend](img/sm-rm-flow.svg)

*Left to right: the URDF is copied into the repo, the profile repeats its limits, `robot_body` loads the profile and clips, then a backend moves the robot or the sim. The URDF is also read by the kinematics code.*

!!! warning "Read from code, nothing was run"
    Counts come from `grep`, the URDF XML was not parsed. No test, sim, container or robot was started. Where only a document says something, the text says "the docs say".

## 1. What a URDF is, and what the AI Worker's contains

=== "Idea"

    **In one line:** a URDF is one XML file with the links (rigid parts) and joints (how parts move) of a robot, with limits and mesh names.

    The AI Worker file is `aiworker_robot/profile/ffw_sg2/ffw_sg2_follower.urdf`. Its header says it came out of xacro from `ffw_description`. It has 50 top-level links, 49 top-level joints, root link `base_link` and robot name `ffw_sg2_follower`. The 19 joints the profile uses are movable; the rest are fixed (cameras, lidar, imu, gripper tip) or belong to the swerve base (3 steer, 3 drive) and to the mimic finger joints.

    ![The URDF limit and the profile limit](img/sm-rm-limits.svg)

    *Used again in section 4.*

    | Group | Joints | Type | Axis | Limits (lower to upper) | URDF line |
    |---|---|---|---|---|---|
    | lift | `lift_joint` | prismatic | z | -0.5 to 0.0 m | 648 |
    | head | `head_joint1` | revolute | y | -0.2317 to 0.6951 | 678 |
    | head | `head_joint2` | revolute | z | -0.35 to 0.35 | 708 |
    | arm_l | `arm_l_joint1`, `3`, `5` | revolute | y, z, z | -3.14 to 3.14 | 790, 850, 910 |
    | arm_l | `arm_l_joint2` | revolute | x | 0.0 to 3.14 | 820 |
    | arm_l | `arm_l_joint4` | revolute | y | -2.9361 to 1.0786 | 880 |
    | arm_l | `arm_l_joint6` | revolute | y | -1.57 to 1.57 | 940 |
    | arm_l | `arm_l_joint7` | revolute | x | -1.5804 to 1.8201 | 970 |
    | arm_r | `arm_r_joint1`, `3`, `5` | revolute | y, z, z | -3.14 to 3.14 | 1034, 1094, 1154 |
    | arm_r | `arm_r_joint2` | revolute | x | -3.14 to 0 | 1064 |
    | arm_r | `arm_r_joint4` | revolute | y | -2.9361 to 1.0786 | 1124 |
    | arm_r | `arm_r_joint6` | revolute | y | -1.57 to 1.57 | 1184 |
    | arm_r | `arm_r_joint7` | revolute | x | -1.8201 to 1.5804 | 1214 |
    | gripper | `gripper_l_joint1`, `gripper_r_joint1` | revolute | x | 0.0 to 1.1 | 1307, 1482 |

    All arm, head and lift joints: velocity 4.8, effort 1000. Grippers: velocity 6.5, effort 1000. That is 1 + 2 + 7 + 7 + 2 = 19.

    ??? note "Details: what is not in the 19"
        The swerve base has `left/right/rear_wheel_steer` (revolute, +-18.85, lines 1628, 1692, 1756) and `*_wheel_drive` (continuous). The base is driven by a velocity, never joint by joint (`ffw_sg2.yaml` header). Fingers 2 to 4 of each gripper are mimic joints of `gripper_*_joint1` (lines 1334 to 1582). Three `ros2_control` blocks are in the file (lines 1815, 2455, 2560).

=== "Real code"

    One real joint, `lift_joint`: type, parent and child link, origin, axis, `<limit>`.

    ```xml linenums="643" title="aiworker_robot/profile/ffw_sg2/ffw_sg2_follower.urdf, lines 643-650 (lift_joint)"
    --8<-- "aiworker_robot/profile/ffw_sg2/ffw_sg2_follower.urdf:643:650"
    ```

## 2. The profile yaml and how it matches the URDF

=== "Idea"

    <!-- no-diagram: the tables below hold the facts; diagrams are at the top and in sections 1, 4 and 5 -->

    **In one line:** the profile is robot_body's `RobotProfile`: the same 19 joints, in the same order, each limit marked `sourced` with a `ref` that points at the URDF line.

    | Part of the profile | What it holds | Where |
    |---|---|---|
    | `joints:` list | 19 joint names, `kind`, `unit`, `lower`, `upper`, `home`, `max_velocity`, `max_step` | `ffw_sg2.yaml:13-427` |
    | `source: sourced` | taken from the URDF (limits) or from the robot | per value |
    | `source: assumed` | our own number: speed caps, step caps, poses, finger angles | per value |
    | `contract.controllers` | which ROS controller drives which joints | `ffw_sg2.yaml:603-608` |
    | `command_dim: 19` | 1 lift + 2 head + 2 x (7 arm + 1 gripper) | `ffw_sg2.yaml:595` |

    | Controller | Joints |
    |---|---|
    | `lift_controller` | `lift_joint` |
    | `head_controller` | `head_joint1`, `head_joint2` |
    | `arm_l_controller` | `arm_l_joint1` to `arm_l_joint7`, `gripper_l_joint1` |
    | `arm_r_controller` | `arm_r_joint1` to `arm_r_joint7`, `gripper_r_joint1` |

    The controller names come from a config file on the robot; the profile says it was read on 2026-12-08. That file was not checked here.

=== "Real code"

    `load_profile` reads the yaml (and the parents named by `extends`), builds a `RobotProfile`, then checks it.

    ```python linenums="14" title="robot_body/robot_body/profile/loader.py, lines 14-27 (load_profile)"
    --8<-- "robot_body/robot_body/profile/loader.py:14:27"
    ```

=== "Config"

    The joint `lift_joint`: the limits are `sourced` and point at URDF line 648; the speed and step caps are `assumed`.

    ```yaml linenums="13" title="aiworker_robot/profile/ffw_sg2.yaml, lines 13-35 (lift_joint)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:13:35"
    ```

    The `controllers` block:

    ```yaml linenums="603" title="aiworker_robot/profile/ffw_sg2.yaml, lines 603-608 (controllers)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:603:608"
    ```

## 3. Who reads the URDF

=== "Idea"

    <!-- no-diagram: the tables below hold the facts; diagrams are at the top and in sections 1, 4 and 5 -->

    **In one line:** the URDF is read by the kinematics code and by the (old) Isaac path; the real and MuJoCo services get limits from the profile, not from the URDF.

    | Reader | What it takes | Where |
    |---|---|---|
    | `UrdfModel` | joint tree, forward kinematics, a kinematics-only MJCF; limits become the MJCF `range` | `aiworker_robot/aiworker_robot/urdf_kinematics.py:120`, :220 |
    | `build(profile)` | the profile names `tool.urdf`; builds a `UrdfModel` for tool poses | `aiworker_robot/aiworker_robot/real/sg2_kinematics.py:18-26` |
    | `load_profile` | the yaml profile (not the URDF) | `robot_body/robot_body/profile/loader.py:14` |
    | `urdf_limits`, `home_pose` | OLD Isaac path: URDF limits, home clamped into them | `robot_body/robot_body/backend/isaac_pose.py:11`, :23 |
    | `UrdfConverter` | OLD Isaac path: URDF converted to USD | `robot_body/robot_body/backend/isaac_runtime.py:89-95` |
    | `_vla_io.py` | a hard-coded copy of the follower limits "from the SG2 URDF" | `aiworker_robot/aiworker_robot/skills/_vla_io.py:36` |

    !!! warning "Read from code, nothing was run"
        The old URDF-based `IsaacBackend` (`isaac.py`, `isaac_pose.py`, `isaac_runtime.py`) is unproven: `robot_body/docs/isaac_service.md` calls it an older path, and the live Isaac service is built from the MuJoCo model instead (see `isaac.md`). It was not started here.

=== "Real code"

    The kinematics reader: the profile gives the URDF path and the tool links, the URDF gives the joint tree.

    ```python linenums="18" title="aiworker_robot/aiworker_robot/real/sg2_kinematics.py, lines 18-26 (build)"
    --8<-- "aiworker_robot/aiworker_robot/real/sg2_kinematics.py:18:26"
    ```

## 4. URDF limits, profile limits, and what the backend clips

=== "Idea"

    <!-- no-diagram: the tables below hold the facts; diagrams are at the top and in sections 1, 4 and 5 -->

    **In one line:** position limits are the same in the URDF and the profile (a test checks it); speed and step caps exist only in the profile, so they are tighter than the URDF's 4.8.

    | Value | URDF | Profile | Clipped by the backend |
    |---|---|---|---|
    | Position lower, upper | yes | yes, equal, `sourced` | yes, from the profile |
    | Max velocity | 4.8 (arm), 6.5 (gripper) | `max_velocity`, `assumed`, lower (lift 0.05) | yes, `max_velocity * dt` |
    | Max step per command | none | `max_step`, `assumed` | yes, the smaller of step and speed |
    | Effort | 1000 | not used | not found |

    The real backend: clip to the profile limits, then to `min(max_step, max_velocity * dt)`; the position limit has the last word. An `assumed` limit is refused unless `allow_assumed_limits: true` (`robot_body/docs/hardware.md:18-21`, :42). The docs say this; the code below is the position check.

    ??? note "Details: gripper angles and Isaac"
        `aiworker_robot/aiworker_robot/real/api.py:425` refuses gripper motion while the gripper angles are `assumed`. The old Isaac path clamps the home pose into the URDF limits and prints the mismatches (`isaac_pose.py:23-35`, `isaac.py:100`). `robot_body/docs/kinematics.md:33` says the model's limits win in kinematics and tells you to keep the two equal.

=== "Real code"

    The guard holds a value on the profile's limits and refuses one that is past them by more than `SLACK`.

    ```python linenums="125" title="robot_body/robot_body/skill/trajectory_guard.py, lines 125-130 (_inside)"
    --8<-- "robot_body/robot_body/skill/trajectory_guard.py:125:130"
    ```

## 5. 3D models and meshes

=== "Idea"

    **In one line:** the URDF names 74 mesh files that are not in the repo; the sim uses STL meshes from a separate ROBOTIS repo that is downloaded and git-ignored.

    ![Where the meshes come from](img/sm-rm-mesh.svg)

    *Dashed: the URDF meshes are not used by the sim. Solid: the real path of the sim meshes.*

    | Question | Answer | Where |
    |---|---|---|
    | What does the URDF reference? | 74 `<mesh>` tags: 34 `package://ffw_description/meshes/common/follower/ffw/`, 13 `.../ffw_swerve/`, 20 `package://ffw_description/meshes/common/rh_p12_rn_a/`, 3 `${swerve_meshes_dir}/`, 2 `file:///root/ros2_ws/...realsense2_description/...`, 2 other `.../follower/` | `ffw_sg2_follower.urdf` (grep) |
    | Why no copies? | "The `package://` mesh files are NOT copied: only the joint tree, limits and origins are used." (`profile/ffw_sg2/SOURCE.md`) | `SOURCE.md:4-6` |
    | Which meshes does the sim use? | STL files of ROBOTIS `robotis_mujoco_menagerie`, Apache-2.0 (`sim/models.yaml`) | `models.yaml:4-7` |
    | How are they fetched? | `bash sim/scripts/fetch_models.sh`, at the commit in `sim/assets.lock`; into `sim/third_party/` (git-ignored) | `fetch_models.sh:1-5` |
    | How big? | about 240 MB (the script notice; 236 MB on disk here) | `fetch_models.sh:24` |
    | Counts per folder | `ffw_s` 25 STL, `ffw_b` 18, `rh_p12_rn` 5, `hx5_d20` 2 (in `sim/third_party/.../robotis_ffw/assets/`) | counted on disk |

    **No CAD-to-mesh converter was found** in `aiworker_robot` or `robot_body`. Only STL meshes are used here; a sibling project has `.stl` and `.step` files, but nothing in these repos turns STEP into a sim mesh.

    !!! warning "Read from code, nothing was run"
        The URDF meshes were not compared with the menagerie meshes. Whether other formats (OBJ, MSH) work was not checked. The fetch script was not run; the folder counts are from a download that already existed on disk.

=== "Real code"

    The fetch script: it refuses to run without a locked commit and downloads only that commit.

    ```bash linenums="14" title="aiworker_robot/sim/scripts/fetch_models.sh, lines 14-27 (locked commit, shallow fetch)"
    --8<-- "aiworker_robot/sim/scripts/fetch_models.sh:14:27"
    ```

=== "Config"

    The model map: the `ffw_sg2` entry names the MJCF and the mesh folder.

    ```yaml linenums="16" title="aiworker_robot/sim/models.yaml, lines 16-21 (ffw_sg2 entry)"
    --8<-- "aiworker_robot/sim/models.yaml:16:21"
    ```

## 6. Keeping the URDF and the profile equal

=== "Idea"

    <!-- no-diagram: the tables below hold the facts; diagrams are at the top and in sections 1, 4 and 5 -->

    **In one line:** unit tests read both files and fail when a joint name, order, limit or source differs.

    - `test_19_joints_in_the_bg2_order` (`test_sg2_profile.py:61`): the 19 names and their order.
    - `test_the_controllers_cover_exactly_the_profile_joints` (`test_sg2_profile.py:64`): each joint in exactly one controller.
    - `test_limits_are_the_urdf_limits_and_sourced` (`test_sg2_profile.py:70-76`): profile limit = URDF limit, `sourced`, and `ref` names the URDF.
    - `test_speed_caps_and_steps_are_our_assumed_values_below_the_urdf_speed` (`test_sg2_profile.py:84`): the caps are `assumed` and below the URDF speed.
    - `test_limits_and_kinds_are_read_from_the_urdf` (`test_urdf_kinematics.py:42-48`): `UrdfModel` reads kind, limits and axis.

    The command is `make test` in `aiworker_robot` ("unit tests (no docker, no ROS)"). It was **not run** here. There is no URDF-vs-profile check inside `robot_body`; the check lives in the `aiworker_robot` tests.

=== "Real code"

    The limit test compares the profile value with the URDF value for each of the 19 joints.

    ```python linenums="70" title="aiworker_robot/tests/test_sg2_profile.py, lines 70-76 (limits equal the URDF)"
    --8<-- "aiworker_robot/tests/test_sg2_profile.py:70:76"
    ```

## Check yourself

1. Which values exist only in the profile and not in the URDF?
2. The sim shows the robot with meshes. Where do the STL files come from, and why are they not in git?
3. Someone changes `arm_l_joint4` lower in the URDF copy but not in the profile. What catches it?

??? note "Answers"
    1. Speed caps (`max_velocity`), step caps (`max_step`), the poses and the finger angles; all are marked `assumed`.
    2. From the ROBOTIS menagerie repo, fetched by `sim/scripts/fetch_models.sh` into `sim/third_party/`, which is git-ignored (about 240 MB).
    3. `test_limits_are_the_urdf_limits_and_sourced` in `tests/test_sg2_profile.py` (run with `make test`).

## Sources and status

| File | Used for |
|---|---|
| `aiworker_robot/profile/ffw_sg2/ffw_sg2_follower.urdf`, `SOURCE.md` | joints, limits, mesh tags, why meshes are missing |
| `aiworker_robot/profile/ffw_sg2.yaml` | joint entries, controllers |
| `aiworker_robot/aiworker_robot/urdf_kinematics.py`, `real/sg2_kinematics.py` | URDF readers |
| `robot_body/robot_body/profile/loader.py`, `skill/trajectory_guard.py`, `backend/isaac_*.py` | profile loading, clipping, old Isaac path |
| `robot_body/docs/hardware.md`, `kinematics.md`, `isaac_service.md` | written rules (claims of docs) |
| `aiworker_robot/sim/models.yaml`, `sim/scripts/fetch_models.sh`, `Makefile`, `tests/` | meshes, fetch, tests |

**Run:** nothing. No sim, container, robot or test was started; `make test` was not run. Also the meshes under `sim/third_party/` were only counted, not opened. Not found: a CAD-to-mesh converter; a URDF-vs-profile check in `robot_body`.

# Sim and models: overview

**Level: Overview.** This is the map of the tab. Each section has two tabs, **Idea** (short) and **Real code** (embedded lines); a third tab, **Config**, shows a real `.yaml` file where the section has one.

**In one sentence:** the AI Worker (`ffw_sg2` in `aiworker_robot`) is described by three kinds of file (URDF and profile for the facts, MJCF for MuJoCo, USD for Isaac), and the sim runs from the MJCF, not from the URDF.

!!! warning "Read from code, nothing was run"
    No sim, container, robot or test was started. Line numbers were checked in the repositories. Where a statement comes only from a document (for example the Isaac run results), the page says "the docs say". Counts of URDF links and joints came from `grep`, not from a parser.

## 1. Three kinds of robot description

=== "Idea"

    <!-- no-diagram: the table says it all -->

    **In one line:** one robot has several description files; each one has its own reader, and they are only compared, not converted into each other.

    | Kind | File (AI Worker) | What it holds | Read by |
    |---|---|---|---|
    | URDF | `profile/ffw_sg2/` `ffw_sg2_follower.urdf` | joint tree, limits, origins (no meshes in the repo) | `UrdfModel`, `urdf_limits` |
    | Profile yaml | `profile/ffw_sg2.yaml` | 19 joints with limits, controllers, poses; each number has `source` and `ref` | `load_profile` |
    | MJCF | `sim/third_party/` `.../ffw_sg2.xml` (fetched, git-ignored) | the physics model MuJoCo loads | `compile_model` |
    | USD | none on disk in the repo | the Isaac stage, built at start from the compiled MJCF | `author.py` |

    ??? note "Details: where each reader lives"
        `UrdfModel` is in `aiworker_robot/urdf_kinematics.py` (also used by `real/sg2_kinematics.py`); `urdf_limits` is in `robot_body/backend/isaac_pose.py`; `load_profile` is in `robot_body/profile/loader.py`; `compile_model` is in `aiworker_robot/sim/scripts/scene_loader.py`; `author.py` is in `robot_body/unified/isaac/`. The Real code tab shows the reader lines.

    !!! warning "Two honest facts"
        - The sim MJCF is **not** generated from the URDF. It comes from the ROBOTIS MuJoCo menagerie (`sim/models.yaml`).
        - The URDF has **no meshes** in the repo. `profile/ffw_sg2/SOURCE.md` says the `package://` mesh files are not copied: only the joint tree, limits and origins are used.

    ??? note "Details: how the URDF and the profile stay equal"
        The 19 joint names and limits of the profile equal the URDF ones; a test in `aiworker_robot/tests/test_sg2_profile.py` checks this (read, not run). Each limit in the profile points back with a `ref`, for example `profile/ffw_sg2/ffw_sg2_follower.urdf:648`. Speed and step caps are not in the URDF; the profile marks them `assumed`.

=== "Real code"

    The URDF reader class:

    ```python linenums="120" title="aiworker_robot/urdf_kinematics.py, lines 120-122 (UrdfModel)"
    --8<-- "aiworker_robot/aiworker_robot/urdf_kinematics.py:120:122"
    ```

    Isaac helper that reads the URDF limits:

    ```python linenums="11" title="robot_body/backend/isaac_pose.py, lines 11-19 (urdf_limits)"
    --8<-- "robot_body/robot_body/backend/isaac_pose.py:11:19"
    ```

    The scene compiler for the MJCF:

    ```python linenums="94" title="aiworker_robot/sim/scripts/scene_loader.py, lines 94-102 (compile_model)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:94:102"
    ```

=== "Config"

    The first joint of the profile, with the URDF line as its source:

    ```yaml linenums="13" title="aiworker_robot/profile/ffw_sg2.yaml, lines 13-23 (lift_joint)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:13:23"
    ```

## 2. From a description to a running sim

=== "Idea"

    **In one line:** the facts (URDF, profile) are checked against the model; the sim itself is built from the MJCF, a scene XML that includes it, and the engine.

    ![URDF and profile, MJCF and meshes, scene XML, sim engine, framework](img/sm-ov-path.svg)

    *Read left to right. Teal border: the files that are fetched or new on this page's path. The dashed arrow means the URDF is only compared, never converted.*

    | Step | AI Worker file or code |
    |---|---|
    | MJCF + meshes | listed in `sim/models.yaml`, fetched by `sim/scripts/fetch_models.sh` (pinned by `sim/assets.lock`) |
    | Scene XML | `sim/scenes/sg2/workbench_pick_place.xml` (default) |
    | Engine | MuJoCo: `MujocoLink` in `aiworker_robot/real/mujoco_link.py:86`; Isaac: a stage built from the compiled MJCF |
    | Framework | `robot_body` serves the same HTTP routes for both engines |

    ??? note "Details: what the loader adds"
        `scene_loader.py` moves the torso to match the URDF (`TORSO_X_OF_URDF = -0.0199`, line 18-21), welds the base to the world and adds the cameras `head_cam`, `wrist_l_cam`, `wrist_r_cam` (the MJCF has none). The camera poses are assumptions, not measured.

=== "Real code"

    The SG2 scene file: it includes the robot MJCF, sets the mesh folder and includes the shared floor and lights.

    ```xml linenums="5" title="aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml, lines 5-8"
    --8<-- "aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml:5:8"
    ```

    The loader builds one model from it:

    ```python linenums="94" title="aiworker_robot/sim/scripts/scene_loader.py, lines 94-102 (compile_model)"
    --8<-- "aiworker_robot/sim/scripts/scene_loader.py:94:102"
    ```

=== "Config"

    The model list: the `ffw_sg2` entry names the MJCF and the mesh folder.

    ```yaml linenums="16" title="aiworker_robot/sim/models.yaml, lines 16-21 (ffw_sg2)"
    --8<-- "aiworker_robot/sim/models.yaml:16:21"
    ```

## 3. MuJoCo or Isaac

=== "Idea"

    <!-- no-diagram: one comparison table -->

    **In one line:** MuJoCo is the main path and runs on a CPU; Isaac is a second engine that needs an NVIDIA GPU and builds its stage from the same MJCF.

    | Question | MuJoCo | Isaac |
    |---|---|---|
    | Role | main path (`robot_body/docs/explain/26_physics_mujoco_vs_isaac.md:27`) | comes after MuJoCo |
    | Hardware | CPU | NVIDIA GPU, one Isaac at a time |
    | Cameras | needs GL or EGL (`MUJOCO_GL=egl` in the container) | RTX, costs GPU time |
    | Scene file | one MJCF | no Isaac scene file; USD derived from the compiled MJCF, with a parity check at every start |
    | Speed | not stated in the repo | real-time factor 1.0 on the AI Worker (the docs say) |
    | Status | working path | live service measured on the AI Worker 2026-12-03/04 (the docs say); `robot_body` itself never ran it |
    | Start | `make run` (default `SIM=mujoco`) | `make run SIM=issac ROS_DISTRO=jazzy` |

    !!! warning "Isaac and the SG2: unknown"
        With `SIM=issac` the default robot is the **BG2**, not the SG2 (`ROBOT ?= ffw_bg2`). Whether the SG2 runs on Isaac is not found in the code: `aiworker_robot/isaac_driver.py` has no `ffw_sg2` reference. The docs also say the old URDF-based `IsaacBackend` is unproven and not used. Note the spelling: `SIM=issac` in the repos, "isaac" for the engine and the files.

=== "Real code"

    The default robot changes with the sim:

    ```make linenums="35" title="aiworker_robot/mk/common.mk, lines 35-36 (ROBOT default)"
    --8<-- "aiworker_robot/mk/common.mk:35:36"
    ```

=== "Config"

    The two backends of the robot declaration (note: both name the BG2 scene file `sim/scenes/workbench_pick_place.xml`; the SG2 scene is chosen by `SCENE` or `SG2_SCENE`):

    ```yaml linenums="82" title="aiworker_robot/robot.yaml, lines 82-90 (mujoco and issac backends)"
    --8<-- "aiworker_robot/robot.yaml:82:90"
    ```

## 4. Where each file lives in `aiworker_robot`

=== "Idea"

    <!-- no-diagram: a folder table -->

    **In one line:** the facts live in `profile/` and `variants/`; the sim files live in `sim/`, and what is fetched is not in git.

    | Folder or file | What is in it | In git? |
    |---|---|---|
    | `profile/ffw_sg2.yaml` | the RobotProfile of the SG2 (19 joints) | yes |
    | `profile/ffw_sg2/` | the URDF, `SOURCE.md` (where it came from), the startup pose yaml | yes |
    | `variants/ffw_sg2.yaml` | the variant: `extends: ../robot.yaml`, names the profile, the tool points | yes |
    | `sim/scenes/` | `_common.xml`, BG2 scenes, and `sg2/` with 3 SG2 scenes | yes |
    | `sim/models.yaml` | variant name to MJCF and mesh folder | yes |
    | `sim/assets.lock`, `sim/scripts/fetch_models.sh` | the pinned commit and the fetch script | yes |
    | `sim/third_party/` | the ROBOTIS MJCF files and the STL meshes | **no** (git-ignored, fetched) |
    | `sim/isaac/` | Isaac helper scripts (evidence, live suite) | yes |

    ??? note "Details: the fetched files"
        `fetch_models.sh` clones the ROBOTIS repository at the commit in `sim/assets.lock` (about 240 MB, from the explorer's reading of the script header). `mk/mujoco.mk` runs it before `make run` unless `FETCH_MODELS=0`. The meshes (STL) sit in `.../robotis_ffw/assets/`.

=== "Real code"

    <!-- the git-ignore rule is a plain text file, shown below as a config-free excerpt -->

    ```text linenums="1" title="aiworker_robot/sim/assets.lock"
    --8<-- "aiworker_robot/sim/assets.lock"
    ```

=== "Config"

    The header of the model list says where the files come from and that they are git-ignored:

    ```yaml linenums="1" title="aiworker_robot/sim/models.yaml, lines 1-8 (source)"
    --8<-- "aiworker_robot/sim/models.yaml:1:8"
    ```

## 5. Which page to read next

=== "Idea"

    <!-- no-diagram: a link table -->

    **In one line:** read the page that matches your question.

    | You want to know | Read |
    |---|---|
    | what is in the URDF, the profile and the limits | [robot-model.md](robot-model.md) |
    | how the MuJoCo sim starts and runs | [mujoco.md](mujoco.md) |
    | how the Isaac sim differs | [isaac.md](isaac.md) |
    | how to add a model and a scene | [add-model-and-scene.md](add-model-and-scene.md) |
    | the profile format of `robot_body` | [Profile](../20-robot_body/internals/profile.md) |
    | how to add a whole robot | [Add a robot](../70-how-to/add-a-robot.md) |

=== "Real code"

    The variant file ties the profile to the robot declaration:

    ```yaml linenums="11" title="aiworker_robot/variants/ffw_sg2.yaml, lines 11-12"
    --8<-- "aiworker_robot/variants/ffw_sg2.yaml:11:12"
    ```

## Check yourself

1. Is the MuJoCo MJCF of the AI Worker generated from its URDF?
2. Which folder of `aiworker_robot` holds the MJCF and the meshes, and are they in git?
3. You run `make run SIM=issac`. Which robot do you get by default?

??? note "Answers"
    1. No. It is fetched from the ROBOTIS menagerie (`sim/models.yaml`); the URDF is used for limits and kinematics and only compared with the model.
    2. `sim/third_party/` (under `robotis_mujoco_menagerie/robotis_ffw`); it is git-ignored and fetched by `fetch_models.sh`.
    3. The BG2 (`ROBOT ?= ffw_bg2` when `SIM=issac`); the SG2 on Isaac is not found in the code.

## Sources and status

| File | Used for |
|---|---|
| `aiworker_robot/profile/ffw_sg2.yaml`, `profile/ffw_sg2/SOURCE.md`, `variants/ffw_sg2.yaml` | the facts of the SG2 |
| `aiworker_robot/sim/models.yaml`, `sim/scenes/`, `sim/scripts/scene_loader.py` | the MJCF, the scene and the loader |
| `aiworker_robot/robot.yaml`, `mk/common.mk` | the backends and the default robot |
| `robot_body/robot_body/backend/isaac_pose.py`, `unified/isaac/author.py` | the Isaac side |

**Read** these files and the notes of the explorers. **Run:** nothing. No sim, container, robot or test was started, and no XML was compiled. Not found: a converter from the URDF to the sim MJCF; the SG2 on Isaac.

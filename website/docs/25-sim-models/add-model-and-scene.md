# How to add a robot model and a scene

**Level: Use.** This page is the simulation side of [How to add a robot](../70-how-to/add-a-robot.md). That page covers `make new-robot` and the first checks. Here you get what is **new**: the variant overlay, a third-party robot model with its meshes, a hand-written scene, and the wiring. The example is the AI Worker (`aiworker_robot`, robot `ffw_sg2`). Each step has one goal, the file to write, a check to run and what a pass looks like.

![The 8 steps to add a robot model and a scene](img/sm-add-steps.svg)

*Row 1 (steps 1 to 4) describes the robot. Row 2 (steps 5 to 8) is the scene, the wiring and the checks; read it after row 1. Teal: the first and the last step.*

!!! warning "Read from code, nothing was run"
    Every command below is read from the repositories. No make target, test, simulator or container was started. A "pass" line is what the docs or tests say should appear, marked **not run**. Not read: how `scene_loader.py` treats a model other than the ROBOTIS ones (see step 4).

## 1. Make the repo

=== "Idea"

    **In one line:** one command writes a thin, sim-only robot repo with a placeholder robot; you then replace the guesses.

    <!-- no-diagram: the overview diagram at the top of the page shows all steps; this step is one command -->

    | | |
    |---|---|
    | Command (in `robot_body`) | `make new-robot NAME=<name> [DIR=<parent>] [SLOT=<0..9>] [KIND=mobile]` |
    | Full steps and refusals | [How to add a robot](../70-how-to/add-a-robot.md) (not repeated here) |
    | Check | `git init` ran, nothing is committed |

    The generated `Makefile` is only a few lines: the package name, the port slot, two box files, and one `include` of robot_body's `mk/thin_robot.mk`.

=== "Real code"

    ```make linenums="13" title="robot_body/robot_body/newrobot/templates/Makefile.tmpl, lines 13-19 (the Makefile of a new repo)"
    --8<-- "robot_body/robot_body/newrobot/templates/Makefile.tmpl:13:19"
    ```

## 2. Declare the robot and the variant

=== "Idea"

    **In one line:** `robot.yaml` says what the robot is and what it may do; `variants/<name>.yaml` is a small overlay that points at one profile.

    ![The 8 steps](img/sm-add-steps.svg)

    *Step 2 of 8.*

    | File | What goes in it | AI Worker |
    |---|---|---|
    | `robot.yaml` | `robot:` name, `default_variant`, `capabilities`, `safety`, `behaviours`, `backends` | `robot: aiworker`, `default_variant: ffw_sg2` |
    | `variants/<name>.yaml` | starts with `extends: ../robot.yaml`; no joint facts; `joints.profile` names the profile; the tool point of each arm | `joints.profile: ../profile/ffw_sg2.yaml` |

    **Check:** the declaration is read when you run step 8. A value without `source` and `ref` is not a fact.

    ??? note "Details: what the overlay does not hold"
        The header of the variant says: no joint facts here, and the named poses come from the profile, so the SG2 never gets a BG2 pose.

=== "Config"

    ```yaml linenums="11" title="aiworker_robot/robot.yaml, lines 11-12 (the name and the default variant)"
    --8<-- "aiworker_robot/robot.yaml:11:12"
    ```

    ```yaml linenums="11" title="aiworker_robot/variants/ffw_sg2.yaml, lines 11-12 (the overlay starts here)"
    --8<-- "aiworker_robot/variants/ffw_sg2.yaml:11:12"
    ```

    ```yaml linenums="26" title="aiworker_robot/variants/ffw_sg2.yaml, lines 26-34 (profile link and tool point)"
    --8<-- "aiworker_robot/variants/ffw_sg2.yaml:26:34"
    ```

## 3. Write the profile and check it

=== "Idea"

    **In one line:** the profile is the one file of facts for the sim and the real robot; every number is `{value, source, ref}`.

    <!-- no-diagram: the rule is a table of the three fields -->

    | Field | Meaning |
    |---|---|
    | `value` | the number (`null` = unknown; the feature stays off, never guessed) |
    | `source` | `sourced` (read from a file or URL) or `assumed` (a note says why) |
    | `ref` | file:line or URL for `sourced`; the reason for `assumed` |

    Units are SI: `rad` for `revolute`, `m` for `prismatic`; anything else is rejected. In the AI Worker profile the joint limits are `sourced` from the robot's URDF; `max_velocity` is `assumed`.

    | Check | Pass (not run) |
    |---|---|
    | `python -m robot_body.profile check profile/<name>.yaml` | prints `ok <name>: N joints`, exit 0 |

    ??? note "Details: where the other blocks of the AI Worker profile start"
        `poses:` L450, `cameras:` L521, `contract:` L549, `ports:` L615, `hardware_facts:` L627, `tool:` L893 of `profile/ffw_sg2.yaml`.

=== "Config"

    ```yaml linenums="10" title="aiworker_robot/profile/ffw_sg2.yaml, lines 10-27 (name and the first joint)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:10:27"
    ```

## 4. Put the robot model in `sim/`

=== "Idea"

    **In one line:** the robot's MJCF file and its mesh folder are not in the repo; `models.yaml` names them, `fetch_models.sh` downloads them, `assets.lock` pins the commit.

    ![The 8 steps](img/sm-add-steps.svg)

    *Step 4 of 8.*

    | File | Job |
    |---|---|
    | `sim/models.yaml` | one entry per variant: `mjcf:`, `mesh_dir:`, `status:`, `base:`, `cameras:` (paths relative to `sim/`) |
    | `sim/scripts/fetch_models.sh` | shallow-fetches the repo at the locked commit into `sim/third_party/` (git-ignored); about 240 MB |
    | `sim/assets.lock` | one line: name, url, commit, license, date |
    | `sim/third_party/` | the downloaded files; **not** in git |

    **Where meshes come from.** In the AI Worker they are STL files of the ROBOTIS MuJoCo model repo (Apache-2.0), fetched, not committed. A repo made by `make new-robot` has primitives only. **Not found:** a converter from CAD (STEP) to meshes in these repos, and a written how-to from URDF or CAD to MJCF. MuJoCo reads OBJ and MSH too according to general MuJoCo knowledge; this was **not verified** in these repos.

    **Check (not run):** `bash sim/scripts/fetch_models.sh --check` prints `present: <path>` and exits 0 when the folder exists, else `missing: ...` and exit 1.

    ??? note "Details: limits of this page"
        Not read: whether `scene_loader.py` loads a new MJCF without edits. It names the torso body `arm_base_link` and a `base_link` weld for the SG2, and `models_available()` tests one ROBOTIS file only. A model of another maker may need edits there.

=== "Real code"

    ```bash linenums="1" title="aiworker_robot/sim/scripts/fetch_models.sh, lines 1-5 (what the script does)"
    --8<-- "aiworker_robot/sim/scripts/fetch_models.sh:1:5"
    ```

    ```text linenums="1" title="aiworker_robot/sim/assets.lock, lines 1-3 (the pin)"
    --8<-- "aiworker_robot/sim/assets.lock:1:3"
    ```

=== "Config"

    ```yaml linenums="16" title="aiworker_robot/sim/models.yaml, lines 16-21 (the ffw_sg2 entry)"
    --8<-- "aiworker_robot/sim/models.yaml:16:21"
    ```

## 5. Write the scene XML

=== "Idea"

    **In one line:** a scene is one MJCF file that includes the robot, includes the shared floor and lights, and adds a bench with `pick_*` items and a camera.

    <!-- no-diagram: a table of the five rules is clearer than a figure -->

    | Rule | Where it shows |
    |---|---|
    | Include the robot model first | `<include file=".../ffw_sg2.xml"/>` |
    | Override `meshdir`, because the model's own `meshdir` is relative to the model file | `<compiler meshdir="..."/>` |
    | Include the shared file (floor, sky, lights, materials) | `<include file="../_common.xml"/>` |
    | A body named `pick_*` with a free joint and a mass under 3 kg is graspable | `pick_cube`, `pick_cylinder`, `pick_block` |
    | A flat target is visual only | `contype="0" conaffinity="0"` |
    | Robot at the origin, facing +x; an `overview` camera | the last lines of the file |

    **Check (not run):** `tests/test_scenes.py` loads each required scene and fails when there is no `pick_*` body or a mass is not between 0 and 3 kg. Its render test fails on a blank picture.

    ??? note "Details: the scene lives in a subfolder"
        The SG2 scene is `sim/scenes/sg2/workbench_pick_place.xml`, so the BG2 scene list stays unchanged. `tests/test_sg2_scene.py` keeps it equal to the BG2 bench.

=== "Real code"

    ```xml linenums="1" title="aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml, lines 1-10 (header, includes, worldbody)"
    --8<-- "aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml:1:10"
    ```

    ```xml linenums="25" title="aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml, lines 25-38 (items and camera)"
    --8<-- "aiworker_robot/sim/scenes/sg2/workbench_pick_place.xml:25:38"
    ```

## 6. Wire the scene

=== "Idea"

    **In one line:** the scene name is the file path under `sim/scenes/` without `.xml`; you give it to the run in one of three places.

    <!-- no-diagram: three places in a table -->

    | Where | How | AI Worker |
    |---|---|---|
    | `robot.yaml` | `backends.mujoco.scene:` | `sim/scenes/workbench_pick_place.xml` |
    | One run | `SCENE=<name>` on the make line | `make run SIM=mujoco SCENE=<name>` |
    | Direct SG2 run | `SG2_SCENE ?= sg2/workbench_pick_place`, used by `make sim-sg2` | `--scene $(SG2_SCENE)` |

    **Check (not run):** `make -n sim-sg2` prints the `python -m aiworker_robot.real --link mujoco --profile ffw_sg2 ... --scene sg2/workbench_pick_place` line. `make sim-sg2` itself starts the service on 127.0.0.1:9013 and needs a Python with MuJoCo; do not run it to check wiring.

    ??? note "Details: an unknown scene"
        `load_scene` raises `FileNotFoundError("unknown scene ...; have [...]")` and lists the scenes it found.

=== "Real code"

    ```make linenums="55" title="aiworker_robot/mk/mujoco.mk, lines 55-59 (SG2_SCENE and sim-sg2)"
    --8<-- "aiworker_robot/mk/mujoco.mk:55:59"
    ```

=== "Config"

    ```yaml linenums="80" title="aiworker_robot/robot.yaml, lines 80-85 (backends.mujoco)"
    --8<-- "aiworker_robot/robot.yaml:80:85"
    ```

## 7. Declare behaviour exceptions

=== "Idea"

    **In one line:** robot_body has common behaviours; if your robot does one differently, say so in `behaviours:` with a reason, a source and a ref.

    <!-- no-diagram: a table of the three AI Worker exceptions -->

    | Behaviour | Mode | Why (AI Worker) |
    |---|---|---|
    | `command_guard` | `partial` | joint commands ask the shadow when a URL is set; gripper commands are not asked |
    | `estop_latch` | `override` | `RealApi` keeps its own latch file |
    | `sim_rate` | `override` | the SG2 sim is its own `MujocoLink`, not robot_body's driver |

    Modes: `override`, `partial`, `none`; none means inherited. A reason is required for an exception. The robot card item `behaviours.declared` reads this block.

    **Check (not run):** `make check-robot PY=<python with mujoco>` prints one PASS/FAIL/WAIVED/MANUAL line per item.

=== "Config"

    ```yaml linenums="63" title="aiworker_robot/robot.yaml, lines 63-68 (command_guard: partial)"
    --8<-- "aiworker_robot/robot.yaml:63:68"
    ```

    ```yaml linenums="74" title="aiworker_robot/robot.yaml, lines 74-78 (sim_rate: override)"
    --8<-- "aiworker_robot/robot.yaml:74:78"
    ```

## 8. Test and run

=== "Idea"

    **In one line:** run the profile check, the unit tests and the robot card first; start the simulator last.

    <!-- no-diagram: the table lists the commands in order -->

    | # | Command | Pass looks like (all **not run**) |
    |---|---|---|
    | 1 | `python -m robot_body.profile check profile/<name>.yaml` | `ok <name>: N joints` |
    | 2 | `make test` (in `aiworker_robot`: no docker, no ROS) | unittest ends with OK; scene tests are skipped when MuJoCo or the fetched models are missing |
    | 3 | `make check-robot PY=<python with mujoco>` (a generated repo) | all PASS except `owner.screenshots` and `owner.video`: a person must take those |
    | 4 | `make -n run SIM=mujoco ROS_DISTRO=jazzy DOCKER=echo` | prints what would run: container `aiworker_jazzy`, API port 8211, scene port 9012 |
    | 5 | `make run SIM=mujoco` | last line `RUNNING <name> mujoco: API http://127.0.0.1:<port>`; this starts a simulator |

    `make ci` is `REQUIRE_ROBOT_BODY=1 make test`: a missing robot_body is a failure there, not a skip. A real robot is a different path (`make run` with no `SIM`, starts disarmed); see [How to add a robot](../70-how-to/add-a-robot.md).

    ??? note "Details: the scene tests"
        `tests/test_scenes.py`: three required scene files exist; each scene loads with the robot and a graspable item; robot cameras exist; the scene runs; the render is not blank.

=== "Real code"

    ```make linenums="104" title="aiworker_robot/Makefile, lines 104-107 (the test target)"
    --8<-- "aiworker_robot/Makefile:104:107"
    ```

    ```python linenums="27" title="aiworker_robot/tests/test_scenes.py, lines 27-32 (the scene files must exist)"
    --8<-- "aiworker_robot/tests/test_scenes.py:27:32"
    ```

## Common mistakes

| Mistake | What happens | Where it is stated |
|---|---|---|
| A joint in degrees | the profile reader accepts only `rad` (revolute) and `m` (prismatic) | `robot_body/docs/profile.md` (Units); MJCF `angle="radian"` in the SG2 model |
| A number without `source` and `ref` | not a fact; the check names the leaf | `robot_body/docs/profile.md` (`hardware_facts` rule) |
| Assumed gripper angles on a real robot | refused until measured and `sourced`, or `allow_assumed_limits: true` | `aiworker_robot/real/api.py` (`_check_gripper_may_move`) |
| An unknown controller name | `MujocoLink` raises a `LinkError` | `aiworker_robot/real/mujoco_link.py` docstring; `tests/test_mujoco_link.py` |
| A scene name with a typo | `FileNotFoundError: unknown scene ...` | `sim/scripts/scene_loader.py` (`load_scene`) |
| A graspable body not named `pick_*` | the scene test finds no item | `scene_loader.graspable_bodies`, `tests/test_scenes.py` |

## Check yourself

1. Which file holds the joint limits, and what three fields does every number have?
2. Why does the SG2 scene override `meshdir`, and where do the mesh files come from?
3. Which three places can name the scene of a run?

??? note "Answers"
    1. `profile/<name>.yaml` (the RobotProfile); every number is `{value, source, ref}`.
    2. The scene file is in another folder than the robot model, so `meshdir` is set again to the `assets` folder; the meshes are fetched by `sim/scripts/fetch_models.sh` into `sim/third_party/` (git-ignored) at the commit in `sim/assets.lock`.
    3. `backends.mujoco.scene` in `robot.yaml`, `SCENE=<name>` on the make line, and `SG2_SCENE` for `make sim-sg2`.

## Sources and status

| Claim | File |
|---|---|
| Steps, template | `robot_body/docs/new_robot.md`, `newrobot/templates/Makefile.tmpl` |
| Overlay, profile | `aiworker_robot/variants/ffw_sg2.yaml`, `profile/ffw_sg2.yaml`, `robot_body/docs/profile.md` |
| Model, fetch, pin | `sim/models.yaml`, `sim/scripts/fetch_models.sh`, `sim/assets.lock` |
| Scene, loader | `sim/scenes/sg2/workbench_pick_place.xml`, `sim/scenes/_common.xml`, `sim/scripts/scene_loader.py` |
| Wiring, tests | `robot.yaml`, `mk/mujoco.mk`, `Makefile`, `docs/commands.md`, `tests/test_scenes.py` |

**Read:** the files above. **Run:** nothing (no sim, container, robot, make target or test; the diagram was built from JSON). **Not found:** a converter from CAD to meshes; a how-to from URDF to MJCF. **Not read:** how a model of another maker loads in `scene_loader.py`; the full `mk/thin_robot.mk`.

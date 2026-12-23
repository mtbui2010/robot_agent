# Isaac simulation (GPU)

**Level: Internals.** Read [MuJoCo simulation](mujoco.md) first. Each block has an **Idea** tab and a **Real code** tab; a **Config** tab appears only where a real `.yaml` is embedded.

**In one sentence:** Isaac is the second, GPU-only simulator: it builds its world from the same single MuJoCo model and answers the same HTTP routes.

!!! warning "Read from code, nothing was run"
    This page was written by reading files. No simulator, container, GPU or robot was started. Every status below is what "the docs say" (dated notes in the repos), not something checked here.

## 1. What Isaac is here, and when to choose it

=== "Idea"

    **In one line:** use MuJoCo by default; choose Isaac when you need RTX pictures or PhysX on an NVIDIA GPU.

    <!-- no-diagram: the comparison is one table -->

    | | MuJoCo | Isaac |
    |---|---|---|
    | Role | The main path; Isaac comes after it (`robot_body/docs/explain/26_physics_mujoco_vs_isaac.md:27`). | A second engine on the same model (`isaac_service.md:3-5`). |
    | Cameras | Need GL or EGL (`robot_body/docs/mujoco.md:9`). | RTX pictures; they cost GPU time (`multi_world.md:198`). |
    | Speed | Not stated in the repo. | The docs say real-time factor 1.0 on the AI Worker (`isaac_service.md:97`). |
    | Hardware | CPU. | NVIDIA GPU; one Isaac at a time (`gpu_free.sh:2-7`). |
    | Scenes | One MJCF file. | No Isaac scene file; a USD stage is derived from that MJCF (`isaac_service.md:44`). |
    | Status | The working path. | The docs say a live run was measured on 2026-12-03 and 2026-12-04; `robot_body` says it is "not verified here". |

    ??? note "Details: Isaac in robot_body"
        `robot_body/Makefile` has no Isaac target; Isaac targets live in the robot repos. Several robots in one world can opt in with `world.engine: isaac` (`multi_world.md:229-233`); not read in depth here.

=== "Real code"

    ```make linenums="1" title="robot_body/mk/isaac.mk, lines 1-3 (shared by every robot with a container sim)"
    --8<-- "robot_body/mk/isaac.mk:1:3"
    ```

## 2. How it is selected and started

=== "Idea"

    **In one line:** one word picks it, `SIM=issac`; the shared make files force jazzy, check the licence and the pins, then check that the GPU is free.

    ![From make run SIM=issac to the service](img/sm-is-select.svg)

    *One thread: `make run SIM=issac ROS_DISTRO=jazzy`. Teal border: the new part. Orange border: a refusal; nothing is started.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | Spelling | `SIM=issac` (one s fewer). `SIM=isaac` is refused. Names of the engine and files say `isaac`. | `robot.mk:57` |
    | Jazzy | `SIM=issac` picks `ROS_DISTRO=jazzy` unless you name another. | `distro.mk:4-5` |
    | Refusals | No `ISSAC_SPEC`, or the EULA not accepted: `FAILED ... nothing was started`. `OMNI_KIT_ACCEPT_EULA` defaults to `YES`. | `isaac.mk:8`, `36-37` |
    | GPU gate | One Isaac at a time; only speaches and ollama may share the GPU. `GPU_SHARE=1` overrides. | `gpu_free.sh:2-7` |
    | Ports | API 8212, scene port 9012 (jazzy) on the AI Worker. | `aiworker_robot/Makefile:80` |
    | Pins | isaacsim 6.2.0.0, isaaclab 3.0.0, torch 2.11.0 (cu128), python 3.12; "about 29 GB". | `pins.env:5-12` |

    Commands from the AI Worker docs (**not run**):

    ```bash
    make run SIM=issac ROS_DISTRO=jazzy      # ends with RUNNING aiworker issac: ... or FAILED ...
    make check SIM=issac ROS_DISTRO=jazzy    # the one-shot test
    ```

    ??? note "Details: time and container"
        The first start in a new container takes 4 minutes or more (shader cache; `isaac_service.md:59`); `run` waits up to 900 s (`aiworker_robot/docs/isaac.md:27`). The container is `aiworker_<distro>` with the venv `/venv/issac_venv`. `make check SIM=issac` ends with `FAILED` if the live service is still running (`aiworker_robot/docs/isaac.md:49-51`). Ports: see [Ports](../80-reference/ports.md).

=== "Real code"

    ```make linenums="36" title="robot_body/mk/isaac.mk, lines 36-37 (refusal: no ISSAC_SPEC, no EULA)"
    --8<-- "robot_body/mk/isaac.mk:36:37"
    ```

    ```text linenums="5" title="robot_body/mk/isaac/pins.env, lines 5-12 (the release pins)"
    --8<-- "robot_body/mk/isaac/pins.env:5:12"
    ```

    ```bash linenums="2" title="robot_body/mk/isaac/gpu_free.sh, lines 2-7 (the GPU gate)"
    --8<-- "robot_body/mk/isaac/gpu_free.sh:2:7"
    ```

## 3. How the model gets in

=== "Idea"

    **In one line:** there is no Isaac scene file; the one MJCF is compiled, a USD stage is built from it, and the stage is read back and compared before the first step.

    ![From one MJCF to the Isaac service](img/sm-is-model.svg)

    *One thread: the AI Worker scene `workbench_pick_place.xml`. Teal border: the new part. Orange border: a failed comparison stops the start and names the differences.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | One source | The robot's MuJoCo driver is the base class; commands and result words are inherited. `mj_step` is never called. | `isaac_service.md:7-10` |
    | Build | `plan.py` makes the stage as plain data; `author.py` and `shapes.py` write the USD. | `isaac_service.md:13-17` |
    | Read back | `readback.py` reads the stage; a parity check at every start fails on any difference. | `isaac_service.md:44-48` |
    | Entry | The robot builds `isaac_class(AiworkerMujocoDriver)(declaration, scene=scene)`. | `isaac_driver.py:22` |
    | Old path | `IsaacBackend` (the URDF is the world) is "not used here" and marked "UNPROVEN here". | `isaac_service.md:4-5`, `robot_body/docs/isaac.md:12` |

    ??? note "Details: what the parity check covers"
        Geometry, sizes, poses, colours, texture pixels, mesh points, which geoms collide and are visible, cameras and sky. Lighting is not compared (`isaac_service.md:45-48`). Only the main thread talks to Kit and PhysX (`isaac_service.md:58`).

=== "Real code"

    ```python linenums="16" title="aiworker_robot/aiworker_robot/isaac_driver.py, lines 16-25 (build)"
    --8<-- "aiworker_robot/aiworker_robot/isaac_driver.py:16:25"
    ```

=== "Config"

    The `issac` backend of the AI Worker `robot.yaml` (read, not run). The scene is the one MJCF.

    ```yaml linenums="86" title="aiworker_robot/robot.yaml, lines 86-90 (the issac backend)"
    --8<-- "aiworker_robot/robot.yaml:86:90"
    ```

## 4. Does the AI Worker SG2 run on Isaac?

=== "Idea"

    **In one line:** unknown for the SG2; the Isaac path of this repo is the BG2 variant.

    <!-- no-diagram: the answer is one table -->

    | Question | Answer from the files | Where |
    |---|---|---|
    | Which robot does `SIM=issac` pick? | `ffw_bg2`, not the SG2. | `aiworker_robot/mk/common.mk:36` |
    | Is the SG2 named in the Isaac driver? | Not found; only a test mentions `ffw_sg2`. | `isaac_driver.py`, `tests/test_issac_live.py:343` |
    | Is there a SG2 scene for Isaac? | Not found; one shared scene is named. | `robot.yaml:86-90` |
    | Did a live run happen? | The docs say yes, on `aiworker_jazzy`: parity 100 compared / 0 differences, behaviour suite 10/10, dated 2026-12-03 and 2026-12-04. Self-reported. | `aiworker_robot/docs/isaac.md:40-44` |
    | Verified by `robot_body`? | No; its doc says "not verified here". | `isaac_service.md:35-37` |

    ??? note "Details: how to read this"
        The measured run is from AI Worker notes, not from a check made for this page. Whether it covers the SG2 is not found in the code. Treat Isaac as proven for the BG2 only by the docs' word.

=== "Real code"

    ```make linenums="34" title="aiworker_robot/mk/common.mk, lines 34-36 (the default robot)"
    --8<-- "aiworker_robot/mk/common.mk:34:36"
    ```

## 5. Known differences from MuJoCo

=== "Idea"

    **In one line:** the same commands give the same words, but pictures and a few contacts differ; do not compare pixels or friction between the two.

    <!-- no-diagram: the differences are one table -->

    | Area | Difference the docs list | Line |
    |---|---|---|
    | Surfaces | Two-sided for RTX: a box face seen from inside is drawn dark. | `isaac_service.md:131` |
    | Light | Other lighting, shadows and exposure; no distance fall-off. | `isaac_service.md:133` |
    | Reflection | MuJoCo's floor `reflectance` and sharp shadow edges are not drawn. | `isaac_service.md:136` |
    | Friction | PhysX dry friction sticks; position drives get none on the stage, so no creep. | `isaac_service.md:141` |
    | Contacts | Resting arm joints end close, not equal. | `isaac_service.md:140` |
    | Start pose | A pose that overlaps the world is not comparable. | `isaac_service.md:145` |

    ??? note "Details: the friction case"
        With friction, the AI Worker's lift stopped 10 mm short: "lift to the top" was `aborted` in Isaac and `succeeded` in MuJoCo (`isaac_service.md:142-144`). The docs say the speed of MuJoCo's creep is not reproduced.

=== "Real code"

    ```text linenums="130" title="robot_body/docs/isaac_service.md, lines 130-137 (where it still differs)"
    --8<-- "robot_body/docs/isaac_service.md:130:137"
    ```

## Check yourself

1. Why do you type `SIM=issac` but see `isaac` in file names?
2. What does the start do when the USD stage differs from the compiled MuJoCo model?
3. Which robot variant does `SIM=issac` use, and why is the SG2 answer "unknown"?

??? note "Answers"
    1. The robot repos spell the make word `issac`; the engine, package and file names keep `isaac`. `SIM=isaac` is refused.
    2. The start fails and names the differences (parity check at every start, `parity.json`).
    3. The BG2 (`ROBOT ?= ffw_bg2` when `SIM=issac`). No SG2 scene or driver code for Isaac was found; the live-run notes name the BG2 path only by implication.

## Sources and status

| Claim | File |
|---|---|
| Selection, EULA, pins, GPU gate | `robot_body/mk/isaac.mk`, `mk/distro.mk`, `mk/isaac/pins.env`, `mk/isaac/gpu_free.sh` |
| Service, parity, differences | `robot_body/docs/isaac_service.md`, `docs/isaac.md` |
| AI Worker flow and ports | `aiworker_robot/docs/isaac.md`, `Makefile`, `mk/common.mk`, `robot.yaml` |

**Read:** the files above. **Run:** nothing. **Not run:** no simulator, container, GPU gate, `make run` or `make check`; every run number is "the docs say".

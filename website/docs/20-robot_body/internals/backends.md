# Internals: the backends

**Level: Internals.** Read [Concepts](../concepts.md) and [Profile](profile.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** a backend is a small class with a fixed set of calls that moves one kind of world (MuJoCo, Isaac, symbolic, a fake, or the real robot) using only the limits of the `RobotProfile`.

![Where a backend sits](../img/body-overview.svg)

*The "Pick a backend" and "Simulate / Drive the robot" blocks are this page.*

**Two layers say "backend".** The older layer, `robot_body/backend/`, defines `Backend`, `SimBackend` and `HardwareBackend` and is used by `service/` (`ServiceCore` takes a `SimBackend`, `service/core.py:6`). The newer layer, `robot_body/unified/`, defines `Driver` and serves the Robot API; a thin robot's `make run` starts it (`mk/sh/service_pair.sh:36`, called from `mk/thin_robot.mk`). Blocks 1 and 3 to 7 are the older layer, blocks 2 and 8 are the newer one. `docs/isaac_service.md` says so for Isaac: the URDF-based `IsaacBackend` is an older path and is not what `make run SIM=issac` starts.

## 1. The interface: `Backend`, `SimBackend`, `HardwareBackend` (`backend/base.py:59`)

=== "Idea"

    **In one line:** every backend reports joint positions in profile order, accepts targets by joint name, and refuses what it cannot do instead of faking it.

    ![A target passes the checks of every backend](../img/bk-interface.svg)

    *One thread: the joint `lift_joint` (limits -0.5 to 0.0, the fixture of block 3) gets the target -9.0. Teal border: the clip, shared by all backends. Orange border: a refusal; nothing changes. The checks are `validate_targets` and `clip_to_limits`; the last block is the part that differs per backend (blocks 3 to 7).*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | Check the numbers | A target must be a dict of known names to finite real numbers. A string such as `'0.1'`, a bool or `nan` is refused, never converted. All or nothing. | `validate_targets`:24 |
    | Clip to the profile | Limits come only from the profile. | `clip_to_limits`:46 |
    | Capabilities | A backend lists what it can do (`camera`, `physics`, `skills`, ...). Asking for more raises `Unsupported`. | `Backend`:59, `require`:64 |
    | Profile needs | `load_world` refuses a profile that asks for a capability the backend lacks. | `require_profile_needs`:69 |
    | Sim extras | `load_world`, `step(dt)`, `sim_time`, `reset`. `step` returns the time that *really* passed. | `SimBackend`:99, `step`:107 |
    | Hardware extras | `connect`, `arm`, `disarm`, `estop`, `is_armed`. | `HardwareBackend`:122 |

    ??? note "Details: the errors"
        `BackendError` is the base; `Unsupported` (missing capability), `NotLoaded` (used before `load_world` or `connect`) and `Refused(reason)` come from `backend/errors.py`. Every refusal is also logged by `refusal()` (`base.py:53`).

=== "Real code"

    ```python linenums="24" title="robot_body/backend/base.py, lines 24-50 (validate_targets, clip_to_limits)"
    --8<-- "robot_body/robot_body/backend/base.py:24:50"
    ```

    ```python linenums="59" title="robot_body/backend/base.py, lines 59-96 (Backend)"
    --8<-- "robot_body/robot_body/backend/base.py:59:96"
    ```

    ```python linenums="99" title="robot_body/backend/base.py, lines 99-144 (SimBackend, HardwareBackend)"
    --8<-- "robot_body/robot_body/backend/base.py:99:144"
    ```

## 2. How a backend is chosen (`robot.mk`, `load_driver`)

=== "Idea"

    **In one line:** you choose with one word, `SIM=<mode>`; the mode names a section of `robot.yaml`, and that section names the driver to build.

    ![From make run to a driver](../img/body-backend-choice.svg)

    *One thread: `make run SIM=mujoco`. The first two steps are shared by every robot repo (`robot.mk`). The start step is shown for a thin robot (`service_pair.sh`); `aiworker_robot` starts its service through its own `sim/scripts/run_scene.sh` (not read in detail). Teal border: where the driver is built. Orange border: what is refused.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. SIM or nothing | A sim is chosen only by `SIM=` or a `sim-*` goal. No `SIM` means the real robot. | `SIM_SEL`, `robot.mk`:46 |
    | 2. Valid mode only | A `SIM` that is not in `SIM_MODES` stops with the valid list. | `robot.mk`:57 |
    | 3. Start the service | The shared script of thin robots runs `robot_body.unified.service robot.yaml --backend <mode>`. | `service_pair.sh`:36 |
    | 4. Environment only | A backend section may hold only environment keys; a robot fact there is a load error. | `BACKEND_KEYS`:35, `_read_backend`:357 |
    | 5. Name to code | A short name (`fake`, `mujoco`, `isaac`) or `module:factory` becomes a driver. | `BUILTIN_DRIVERS`:22, `load_driver`:219 |
    | 6. Check before serving | The built driver is checked against its own description; a problem means `FAILED robot service`. | `main`:376 |

    ??? note "Details: the spelling `issac`"
        Robot repos spell the Isaac mode `issac` in `SIM=` and in `backends:` (`aiworker_robot/robot.yaml`, `backends:` section). The short driver name in `BUILTIN_DRIVERS` and in the ports table is `isaac`; `MODE_OFFSET` accepts both (`ports/slots.py:9`). `make run SIM=isaac` is refused with "(spelled issac in this repo)" (`robot.mk`:57).

    ??? note "Details: a real backend section"
        From `aiworker_robot/robot.yaml` (read, not run):
        ```yaml
        backends:  # environment only; SCENE=<name> picks another file of sim/scenes
          mujoco:
            driver: "aiworker_robot.mujoco_driver:build"
            transport: inproc
            scene: sim/scenes/workbench_pick_place.xml
          fake: {driver: fake, transport: inproc}
        ```
        The robot repo may name its own `module:factory`; the shared `mujoco` and `fake` names are for robots without their own driver.

=== "Real code"

    ```make linenums="45" title="robot_body/mk/robot.mk, lines 45-59 (which sim)"
    --8<-- "robot_body/mk/robot.mk:45:59"
    ```

    ```bash linenums="30" title="robot_body/mk/sh/service_pair.sh, lines 30-42 (start the service)"
    --8<-- "robot_body/mk/sh/service_pair.sh:30:42"
    ```

    ```python linenums="30" title="robot_body/unified/declaration.py, lines 30-39 (the keys)"
    --8<-- "robot_body/robot_body/unified/declaration.py:30:39"
    ```

    ```python linenums="351" title="robot_body/unified/declaration.py, lines 351-363 (_read_backend)"
    --8<-- "robot_body/robot_body/unified/declaration.py:351:363"
    ```

    ```python linenums="21" title="robot_body/unified/driver.py, lines 21-33 (builtin names)"
    --8<-- "robot_body/robot_body/unified/driver.py:21:33"
    ```

    ```python linenums="219" title="robot_body/unified/driver.py, lines 219-229 (load_driver)"
    --8<-- "robot_body/robot_body/unified/driver.py:219:229"
    ```

    ```python linenums="371" title="robot_body/unified/service.py, lines 371-384 (main)"
    --8<-- "robot_body/robot_body/unified/service.py:371:384"
    ```

## 3. Fake: `FakeBackend` (`backend/fake.py:22`)

=== "Idea"

    **In one line:** an ideal, deterministic backend with no physics, used by tests; joints jump to the clipped target at the next `step`.

    ![Fake backend: target, step, state](../img/bk-fake.svg)

    *The numbers are the real run in the Details box below: target -9.0, limit -0.5, step 0.1. Teal border: the state after the step. Orange border: a refusal. Read the state before the step and you still see 0.0.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | Capabilities | `physics`, plus `camera` only when built with `with_camera=True`. | `FakeBackend`:22 |
    | Load | Refuses a profile that needs a capability it lacks; joints start at `home`, time 0. | `load_world`:48 |
    | Targets | Validated, clipped, held until the next step; each call is recorded in `calls`. | `set_joint_targets`:69 |
    | Time | `fixed_dt` models an engine with one physics step: `step` returns what really passed. | `step`:75 |
    | Camera | A gray gradient; an unknown size in the profile raises `Unsupported`. | `camera_frame`:96 |

    ??? note "Details: a real run (read-only, `python3 -I`, 2026-12-23)"
        Fixture `tests/fixtures/profiles/aiworker.yaml`; joint `lift_joint` has limits -0.5 to 0.0. The profile lists `camera` as a need.
        ```
        Unsupported backend lacks capability 'camera'      # FakeBackend() without camera
        after target -9.0, before step: 0.0                # FakeBackend(with_camera=True)
        step returns 0.1
        after step: -0.5 lower limit -0.5
        Refused: unknown joint 'no_such_joint'
        Refused: joint 'lift_joint': target must be a real number, got '0.1'
        ```

=== "Real code"

    ```python linenums="22" title="robot_body/backend/fake.py, lines 22-54 (class, init, load_world)"
    --8<-- "robot_body/robot_body/backend/fake.py:22:54"
    ```

    ```python linenums="65" title="robot_body/backend/fake.py, lines 65-94 (state, targets, step, reset)"
    --8<-- "robot_body/robot_body/backend/fake.py:65:94"
    ```

    ```python linenums="96" title="robot_body/backend/fake.py, lines 96-105 (camera_frame)"
    --8<-- "robot_body/robot_body/backend/fake.py:96:105"
    ```

## 4. Symbolic: `SymbolicBackend` (`backend/symbolic.py:27`)

=== "Idea"

    **In one line:** ideal joints plus a symbolic world of named objects; skills take simulated time, and nothing waits in real time.

    ![Symbolic backend: a skill advances the clock](../img/bk-symbolic.svg)

    *One thread: the test world `TinyWorld` (`tests/symbolic/tiny_world.py`): the robot is at the door, `move` takes 2 s. The result is read from the test `test_skill_duration_advances_sim_time_only_through_call_skill` (read from code, **Not run**). Teal border: the clock. Orange border: an unknown skill returns `ok=False`; it does not raise.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | The world is injected | The backend needs only `call`, `snapshot`, `reset`; it imports no world code. | `SymbolicWorld`:14 |
    | Capabilities | `skills` and `symbolic_state`; never `physics` or `camera`. | `SymbolicBackend`:27, `capabilities`:30 |
    | Load | A world is required (or a factory that builds one); joints go home. | `load_world`:46 |
    | Skills | `call_skill` runs a skill; its `duration_s` advances `sim_time`. | `call_skill`:89 |
    | State | `symbolic_state()` returns `{"world": snapshot}`, plain data. | `symbolic_state`:96 |

    ??? note "Details: what is not in this repository"
        The real symbolic world (`symbolic_robot`) is another repository; `docs/symbolic.md` calls the adapter "R2, not done here". The conformance factory is `tests/conformance/factories_symbolic.py`.

=== "Real code"

    ```python linenums="14" title="robot_body/backend/symbolic.py, lines 14-30 (world protocol, class)"
    --8<-- "robot_body/robot_body/backend/symbolic.py:14:30"
    ```

    ```python linenums="46" title="robot_body/backend/symbolic.py, lines 46-57 (load_world)"
    --8<-- "robot_body/robot_body/backend/symbolic.py:46:57"
    ```

    ```python linenums="89" title="robot_body/backend/symbolic.py, lines 89-99 (call_skill, symbolic_state)"
    --8<-- "robot_body/robot_body/backend/symbolic.py:89:99"
    ```

## 5. MuJoCo: `MuJoCoBackend` (`backend/mujoco.py:50`)

=== "Idea"

    **In one line:** joints follow position actuators of an MJCF model; `step(dt)` runs whole physics steps and returns the time that passed.

    ![MuJoCo backend: target to motor to steps](../img/bk-mujoco.svg)

    *A tick is one physics step of the engine. The time step 0.002 s is the real `timestep` of `robot_body/tests/behaviour/kinematic/room.xml`; the request of 0.0105 s is an example worked by hand (`round(0.0105 / 0.002)` is 5, so 0.01 s passes). No simulator was started. Teal border: the double clip. Orange border: a refusal.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | Engine is lazy | `mujoco` is imported only when a method needs it. | `MuJoCoBackend`:50 |
    | Find the joints | Every profile joint must exist in the model, else one refusal names them all. | `_map_joints`:96 |
    | Load | A missing file is a clear refusal, not an engine traceback. | `load_world`:69 |
    | Host-owned world | `attach` wraps a model that another program steps; then `step` moves nothing. | `attach`:83 |
    | Targets | Profile clip first, then the actuator's own range; the tighter one wins. | `set_joint_targets`:125, `_clip_to_ctrl_range`:138 |
    | Time | Whole physics steps only. | `step`:147 |

    ??? note "Details: not run here"
        MuJoCo is imported only inside methods, and this page ran no simulator. The tests are in `tests/mujoco/` and the shared suite `tests/conformance/factories_mujoco.py` (**Not run**).

=== "Real code"

    ```python linenums="50" title="robot_body/backend/mujoco.py, lines 50-81 (class, load_world)"
    --8<-- "robot_body/robot_body/backend/mujoco.py:50:81"
    ```

    ```python linenums="83" title="robot_body/backend/mujoco.py, lines 83-105 (attach, _map_joints)"
    --8<-- "robot_body/robot_body/backend/mujoco.py:83:105"
    ```

    ```python linenums="125" title="robot_body/backend/mujoco.py, lines 125-160 (targets, step)"
    --8<-- "robot_body/robot_body/backend/mujoco.py:125:160"
    ```

## 6. Isaac: `IsaacBackend` (`backend/isaac.py:21`)

=== "Idea"

    **In one line:** Isaac Lab behind the same interface; the robot comes from the profile, the URDF is the world, and the engine calls live in a swappable runtime.

    ![Isaac backend: loading a world](../img/bk-isaac.svg)

    *One thread: the stand-in robot of `tests/isaac/test_isaac_backend.py`, whose URDF says `pan` is -1.0 to 1.0 while the profile says -1.5 to 1.5. The mismatch is logged and the profile limit still clips (target 1.4 stays 1.4). Read from the test with a fake runtime, **Not run**. Teal border: the joint check. Orange border: a refusal.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | No engine import | The engine sits behind `runtime`; tests give a fake one. Cameras add the `camera` capability. | `IsaacBackend`:21, `capabilities`:24 |
    | Load | Start the app once, read the URDF limits, build the world, require every profile joint. A second load only resets. | `load_world`:69 |
    | Plan | Home and PD gains come from the profile; differences with the URDF are logged, never used to clip. | `_plan`:91 |
    | Targets | All or nothing, clipped by the profile limits. | `set_joint_targets`:120 |
    | Time | Whole physics steps; a smaller `dt` is carried to the next call. | `step`:128 |

    ??? note "Details: what is proven"
        `docs/isaac.md` says "No Isaac run happened in this repo" and marks `isaac_runtime.py` as unproven here. This page did not run it either (**Not run**). The live Isaac service of `make run SIM=issac` is the driver in `unified/isaac/` (block 8).

=== "Real code"

    ```python linenums="21" title="robot_body/backend/isaac.py, lines 21-41 (class, init)"
    --8<-- "robot_body/robot_body/backend/isaac.py:21:41"
    ```

    ```python linenums="69" title="robot_body/backend/isaac.py, lines 69-89 (load_world)"
    --8<-- "robot_body/robot_body/backend/isaac.py:69:89"
    ```

    ```python linenums="91" title="robot_body/backend/isaac.py, lines 91-104 (_plan)"
    --8<-- "robot_body/robot_body/backend/isaac.py:91:104"
    ```

    ```python linenums="120" title="robot_body/backend/isaac.py, lines 120-143 (targets, step)"
    --8<-- "robot_body/robot_body/backend/isaac.py:120:143"
    ```

## 7. Hardware: `HardwareBackend` (`backend/hardware.py:13`)

=== "Idea"

    **In one line:** the real robot behind a safety layer: it starts disarmed, clips every target from the position it just read, and disarms itself when the link goes silent.

    ![One command to the real robot](../img/body-hardware-send.svg)

    *One real number: the joint is at 0.2, the target is 9.0, 0.5 s passed, the speed limit is 1.0, so 0.7 leaves. Teal border: the clip. Orange border: a refusal; nothing is sent.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | Build | Limits and the watchdog time are re-checked; the link is injected, never opened here. | `HardwareBackend`:13 |
    | Arm | Commands are refused until `arm()`, and while an e-stop is latched. | `arm`:66 |
    | E-stop | Disarms at once, tells the robot to hold, stays latched until `clear_estop()`. | `estop`:83 |
    | Send | Validate, clip, then send; any refusal sends nothing. | `set_joint_targets`:105 |
    | Clip from reality | The step is measured from the position read now, never from the last command; no state means refuse. | `_clip_all`:120, `clip_target`:56 |
    | Assumed limits | An `assumed` limit is refused unless `allow_assumed_limits` is a real `True`. | `_limit_value`:18 |
    | Watchdog | Silence longer than `watchdog_s` while armed: hold, disarm, refuse. | `_enforce_watchdog`:157, `Watchdog`:71 |
    | Link | `Transport` has five calls; `FakeTransport` is the in-memory one for tests. | `Transport`:6, `FakeTransport`:30 |

    ??? note "Details: the real numbers (`python3 -I`, stand-in joint, 2026-12-23)"
        ```
        clip real 0.2 target 9.0 dt 0.5 vel 1.0 -> 0.7
        clip dt 0.0 -> 0.2
        ```
        With no time passed, no motion is allowed: the result stays at the real position. The real transport is not in this repository; it lives in the robot repo (`docs/hardware.md`, "Who owns what"). A repo with no `REAL_*` hook gets the refusal `real robot: no launcher wired yet` from the shared make words (`robot.mk`, `NO_LAUNCHER`).

=== "Real code"

    ```python linenums="13" title="robot_body/backend/hardware.py, lines 13-34 (class, init)"
    --8<-- "robot_body/robot_body/backend/hardware.py:13:34"
    ```

    ```python linenums="66" title="robot_body/backend/hardware.py, lines 66-92 (arm, disarm, estop)"
    --8<-- "robot_body/robot_body/backend/hardware.py:66:92"
    ```

    ```python linenums="105" title="robot_body/backend/hardware.py, lines 105-130 (send, clip)"
    --8<-- "robot_body/robot_body/backend/hardware.py:105:130"
    ```

    ```python linenums="151" title="robot_body/backend/hardware.py, lines 151-164 (hold, watchdog)"
    --8<-- "robot_body/robot_body/backend/hardware.py:151:164"
    ```

    ```python linenums="18" title="robot_body/backend/safety.py, lines 18-44 (limit checks)"
    --8<-- "robot_body/robot_body/backend/safety.py:18:44"
    ```

    ```python linenums="47" title="robot_body/backend/safety.py, lines 47-68 (step and clip)"
    --8<-- "robot_body/robot_body/backend/safety.py:47:68"
    ```

    ```python linenums="71" title="robot_body/backend/safety.py, lines 71-85 (Watchdog)"
    --8<-- "robot_body/robot_body/backend/safety.py:71:85"
    ```

    ```python linenums="6" title="robot_body/backend/transport.py, lines 6-27 (Transport)"
    --8<-- "robot_body/robot_body/backend/transport.py:6:27"
    ```

    ```python linenums="30" title="robot_body/backend/transport.py, lines 30-62 (FakeTransport)"
    --8<-- "robot_body/robot_body/backend/transport.py:30:62"
    ```

## 8. The newer layer: `Driver` (`unified/driver.py:111`)

=== "Idea"

    **In one line:** the Robot API talks to a `Driver` that only translates names, units and frames; it never judges success. Sim and hardware extras are separate interfaces.

    ![The API asks the driver; the driver only moves](../img/bk-driver.svg)

    *One thread: an emergency stop, read from `_stop_latched` (`unified/api.py:370`). The API calls `stop()` on every driver and `estop()` only on a driver that has `HardwareControls`. Then the API, not the driver, decides if it worked. Teal border: the hardware-only call.*

    | Piece | The rule to remember | Where |
    |---|---|---|
    | Core calls | `describe`, `now`, `sleep`, `state`, `stop`, `health`, `close`. | `Driver`:111 |
    | Sim extras | `load`, `reset`, `step(dt)`. | `SimControls`:153 |
    | Hardware extras | `arm`, `disarm`, `estop`. No implementation is in `robot_body` or `aiworker_robot` (grep for `HardwareControls`). | `HardwareControls`:171 |
    | The fake | Moves every part toward its target at the declared speed. | `FakeDriver`:43 (`unified/fake.py`) |
    | Isaac | A mixin over a robot's MuJoCo driver: commands and rules are inherited, physics is PhysX. | `isaac_class`:569 (`unified/isaac/driver.py`) |

    ??? note "Details: clip here, reject there"
        `backend/` clips an over-limit target. The Robot API above the drivers *rejects* it and sends nothing (`docs/contract.md`, rule 4). Both layers use the profile; neither guesses a limit.

=== "Real code"

    ```python linenums="111" title="robot_body/unified/driver.py, lines 111-150 (Driver)"
    --8<-- "robot_body/robot_body/unified/driver.py:111:150"
    ```

    ```python linenums="153" title="robot_body/unified/driver.py, lines 153-184 (SimControls, HardwareControls)"
    --8<-- "robot_body/robot_body/unified/driver.py:153:184"
    ```

    ```python linenums="370" title="robot_body/unified/api.py, lines 370-389 (_stop_latched: who calls the driver)"
    --8<-- "robot_body/robot_body/unified/api.py:370:389"
    ```

    ```python linenums="43" title="robot_body/unified/fake.py, lines 43-59 (FakeDriver)"
    --8<-- "robot_body/robot_body/unified/fake.py:43:59"
    ```

    ```python linenums="569" title="robot_body/unified/isaac/driver.py, lines 569-595 (isaac_class, start_isaac)"
    --8<-- "robot_body/robot_body/unified/isaac/driver.py:569:595"
    ```

## 9. Where to extend

- **A new backend of the older layer:** subclass `SimBackend`, export `CASES` in `tests/conformance/factories_<name>.py`, and the shared suite runs on it (`docs/backend.md`, "Conformance suite").
- **A new driver:** write `build(declaration)` in the robot repo, name it `module:factory` in a `backends:` section, run `check_driver` (`unified/driver.py:197`).
- **A new rule for every backend:** put it in `validate_targets` or `clip_to_limits`, add a case to `tests/conformance/`.

## Check yourself

1. You type `make run SIM=foo`. Where does it stop, and what does it print?
2. Why does `FakeBackend()` refuse the AI Worker profile, but `FakeBackend(with_camera=True)` accepts it?
3. The real joint is at 0.2, the target is 9.0 and no time has passed since arming. What does `HardwareBackend` send?
4. Which keys may a `backends:` section hold, and why not robot facts?
5. A profile limit is `assumed`. Which backend refuses it by default?

## Sources and status

| Claim | File |
|---|---|
| Interface and errors | `robot_body/robot_body/backend/base.py`, `errors.py` |
| Each backend | `backend/fake.py`, `symbolic.py`, `mujoco.py`, `isaac.py`, `hardware.py`, `safety.py`, `transport.py` |
| How one is chosen | `robot_body/mk/robot.mk`, `mk/sh/service_pair.sh`, `unified/declaration.py`, `unified/driver.py`, `unified/service.py` |
| Output in blocks 3 and 7 | a throw-away script run on 2026-12-23 with `python3 -I -B` (no engine, no link) |
| Isaac status | `robot_body/docs/isaac.md`, `docs/isaac_service.md` |

**Run:** the throw-away script (Fake backend and `clip_target` on a stand-in joint).
**Not run:** MuJoCo, Isaac, symbolic worlds, `HardwareBackend` with any transport, `make run`, `make test`.

## Answers

??? note "Show answers"
    1. In `robot.mk` (line 57): `unknown SIM=foo: valid: <the repo's SIM_MODES>`, before any container or port is touched.
    2. The profile lists `camera` among its capabilities; `load_world` calls `require_profile_needs`, and the plain fake does not declare `camera`.
    3. `0.2`, the real position: `max_step_for` allows `velocity * dt = 0`, so no motion is allowed.
    4. Only `driver`, `transport`, `address`, `scene`, `physics`, `gpu`, `secrets`, `override` (`BACKEND_KEYS`). Robot facts live once, in the declaration, so every backend sees the same robot.
    5. `HardwareBackend`, unless `allow_assumed_limits` is a real `True` (`safety.py::_limit_value`).

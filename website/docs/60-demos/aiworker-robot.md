# Demo: one robot (`aiworker_robot`)

**Level: Use + Understand.** New here? Read [Home](../index.md). To try a simulator step by step: [One robot in a simulator](../10-quick-start/one-robot-sim.md). Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repository).

**In one sentence:** `aiworker_robot` runs **one** ROBOTIS AI Worker (default FFW-SG2), and the same `make run` starts the **real** robot, a **MuJoCo** sim or an **Isaac** sim.

!!! warning "No `SIM=` means the REAL robot"
    - `make run` without `SIM=` starts the **real** robot, not a simulator (`aiworker_robot/Makefile:81`, `mk/real.mk:1`). Want a sim? Write `SIM=mujoco` or `make sim`.
    - It starts **DISARMED**: no move until a person presses **Arm** (`aiworker_robot/aiworker_robot/real/api.py:67`). Arming can move hardware.
    - The robot's remote E-STOP was reported broken when its doc was written. Do not arm without a working way to cut power (`docs/real_robot.md`, "Safety first").
    - One controller at a time. No code arbitrates it; it is a rule for people.
    - A Python script (section 3) can send the same commands as the dashboard. There is no login.
    - **Not run:** this page was written from code and old logs; no demo was started.

## 1. Pick your mode

=== "Idea"

    **In one line:** one `make run`; the word `SIM=` picks real, MuJoCo or Isaac, and each mode has its own API port.

    ![Three modes of one make run](img/demo-aiworker-modes.svg)

    *Orange: the real robot. Teal: the quickest simulator. Left to right: what you type, what starts, what moves.*

    | | Real robot | MuJoCo sim | Isaac sim |
    |---|---|---|---|
    | Command | `make run` | `make run SIM=mujoco` or `make sim` | `make run SIM=issac` |
    | API port | **8210** | **8211** | **8212** |
    | Second server | motion service 9010 | scene server 9011 humble / 9012 jazzy | same as MuJoCo |
    | Container | `aiworker_jazzy` | `aiworker_<humble or jazzy>` | `aiworker_jazzy` |
    | Default robot | `ffw_sg2` | `ffw_sg2` | `ffw_bg2` |
    | Touches a real robot | **Yes** | No | No |

    Sources: `docs/commands.md:78-84`, `Makefile:80-81`, `mk/container.mk:15`, `mk/common.mk:36`. The rule "no `SIM` = real" is one line: `Makefile:14`.

    ??? note "Details: what `make run` starts in each mode"
        - **Real** (`mk/real.mk`): installs and builds nothing, sends no command. The container must already run (`make container-up`, `mk/real.mk:108`). `sim/scripts/run_real.sh` then starts the API on 8210 and the motion service on 9010, disarmed (`mk/real.mk:130`).
        - **MuJoCo / Isaac:** stops its own earlier run, installs what is missing (first run: an image of about 3 GB, needs the network, `mk/container.mk:39`), then starts the scene server and the API in the container.

    ??? note "Details: a real log (old, read only)"
        `run/last-run-real.log`, written on a robot PC, trimmed:

        ```text
        real motion service on :9010 (pid 39436)
        API on :8210 (pid 39497)
        RUNNING aiworker real: API http://127.0.0.1:8210, ... the service starts DISARMED on loopback, motion http, ...
        control: LAN, no login; trusted dashboards: http://localhost:3007, http://127.0.0.1:3007
        ```

        The API listens on `0.0.0.0`: anyone on the LAN can reach it, with no login. `make api-set HOST=127.0.0.1` closes it to this machine (printed in the same log). Whether an arm was ever armed in that session: not found in the repository.

        `README.md:25` says the real mode is "not verified against a robot". The log shows only that the servers came up.

=== "Real code"

    ```make linenums="12" title="aiworker_robot/Makefile, lines 12-21 (the mode word and the includes)"
    --8<-- "aiworker_robot/Makefile:12:21"
    ```

    ```make linenums="32" title="aiworker_robot/mk/common.mk, lines 32-36 (the default robot)"
    --8<-- "aiworker_robot/mk/common.mk:32:36"
    ```

    ```make linenums="46" title="aiworker_robot/mk/common.mk, lines 46-58 (where the API port comes from)"
    --8<-- "aiworker_robot/mk/common.mk:46:58"
    ```

    ```make linenums="12" title="aiworker_robot/mk/container.mk, lines 12-17 (the container name)"
    --8<-- "aiworker_robot/mk/container.mk:12:17"
    ```

    ```make linenums="38" title="aiworker_robot/mk/container.mk, lines 38-40 (the size said before an install)"
    --8<-- "aiworker_robot/mk/container.mk:38:40"
    ```

    ```make linenums="1" title="aiworker_robot/mk/real.mk, lines 1-9 (the real mode, what it runs)"
    --8<-- "aiworker_robot/mk/real.mk:1:9"
    ```

    ```make linenums="105" title="aiworker_robot/mk/real.mk, lines 105-112 (REAL_RUN: the real start)"
    --8<-- "aiworker_robot/mk/real.mk:105:112"
    ```

    ```make linenums="126" title="aiworker_robot/mk/real.mk, lines 126-133 (what the RUNNING line checks)"
    --8<-- "aiworker_robot/mk/real.mk:126:133"
    ```

    ```make linenums="74" title="aiworker_robot/Makefile, lines 74-81 (the help text of the modes)"
    --8<-- "aiworker_robot/Makefile:74:81"
    ```

## 2. Start here (dry runs only)

=== "Idea"

    **In one line:** `make -n` prints what a start would do and starts nothing; read the port list to see which two ports a mode takes.

    ![A dry run and the port check](img/dm2-aw-dryrun.svg)

    *Real example: `make -n run SIM=issac DOCKER=echo`. `DOCKER=echo` turns every docker call into a print. Orange: a busy port ends the run.*

    | I want to | Command (prints, starts nothing) | Check |
    |---|---|---|
    | See all commands | `make help` | a list of `make run ...` lines |
    | See what a MuJoCo run does | `make -n run SIM=mujoco DOCKER=echo` | a `for p in 9011 8211` line: the two ports it takes |
    | Same for Isaac | `make -n run SIM=issac DOCKER=echo` | `for p in 9012 8212` |

    I ran the last two on 2026-12-23 and the output shows the ports above. MuJoCo says `9011` because the default release is humble; with `ROS_DISTRO=jazzy` it is `9012` (`docs/commands.md`). An older version of this page said `9012 8211` for MuJoCo: the code and the run say `9011 8211`. A real start is never a dry run here.

    After a real sim start, one line tells the result: `RUNNING aiworker <mode>: ...` or `FAILED aiworker <mode>: ...`. The full output is in `run/last-run-<mode>.log` (`docs/commands.md:59-67`).

    ??? note "Details: a failed start, and a code and docs disagreement"
        - A busy port stops the run. `run/last-run-mujoco.log`: `FAILED aiworker mujoco: port 37063 is held by another process: aiworker mujoco not started (that process is left alone)`. The words come from `SIM_PORT_GUARD` (`robot_body/mk/sim_flow.mk:19`).
        - `run/last-run-issac.log` ends with: `RUNNING aiworker issac: API http://127.0.0.1:8212, scene http://127.0.0.1:9012, motion on (loopback only)`.
        - **Disagreement (code wins):** `docs/real_robot.md` says the motion service runs inside the API (`inproc`). The script defaults to `http`, two servers: `MOTION=${AIWORKER_MOTION:-http}` (`sim/scripts/run_real.sh:52`). The real log says `motion http`.

    ??? note "Details: names, shared ports, stopping"
        - **Spelling:** Isaac is written `issac` here ("the user's choice", `mk/issac.mk:3`). Valid `SIM` words: `mujoco issac` (`docs/commands.md:18`). The fleet repo also accepts `isaac`.
        - **Shared ports:** SG2 and BG2 share robot_body's port slot 1, so never run both (`docs/commands.md:78`).
        - **Stopping:** `make terminate <port>` stops **any** process on that port and ignores `SIM` (`Makefile:75`). Use `make terminate-mujoco` or `make terminate-issac` to stop only what the run started.

=== "Real code"

    ```make linenums="17" title="robot_body/mk/sim_flow.mk, lines 17-19 (the port guard)"
    --8<-- "robot_body/mk/sim_flow.mk:17:19"
    ```

    ```make linenums="71" title="aiworker_robot/mk/mujoco.mk, lines 71-76 (MuJoCo: the ports it guards)"
    --8<-- "aiworker_robot/mk/mujoco.mk:71:76"
    ```

    ```make linenums="54" title="aiworker_robot/mk/issac.mk, lines 54-57 (Isaac: the ports it guards)"
    --8<-- "aiworker_robot/mk/issac.mk:54:57"
    ```

    ```make linenums="1" title="aiworker_robot/mk/issac.mk, lines 1-4 (the spelling issac)"
    --8<-- "aiworker_robot/mk/issac.mk:1:4"
    ```

    ```bash linenums="49" title="aiworker_robot/sim/scripts/run_real.sh, lines 49-53 (motion: http by default)"
    --8<-- "aiworker_robot/sim/scripts/run_real.sh:49:53"
    ```

    ```make linenums="75" title="aiworker_robot/Makefile, lines 75-76 (terminate and the two servers)"
    --8<-- "aiworker_robot/Makefile:75:76"
    ```

## 3. Control with Python

=== "Idea"

    **In one line:** the script `robot_agent/examples/robot_control.py` talks to this robot over HTTP; only the address changes between simulator and real robot.

    ![Aim the script at the sim or at the real robot](img/dm2-aw-control.svg)

    *Orange: the real robot, and the two ways that move something. Teal: the simulator.*

    | Goal | Add to `python3 robot_agent/examples/robot_control.py` | Moves? |
    |---|---|---|
    | List skills, simulator | `--robot 127.0.0.1:8211` | No |
    | Check a plan, simulator | `--robot 127.0.0.1:8211 --check '<plan>'` | No |
    | Run a skill or a plan, simulator | `--robot 127.0.0.1:8211 --skill <name> ...` or `--plan '<plan>'` | The sim |
    | List skills, real robot (do this first) | `--robot 127.0.0.1:8210` on the robot PC, or `<robot-ip>:8210` from the LAN | No |
    | Run a skill or a plan, real robot | the same two flags | **Yes, if a person armed it** |

    Port 8211 is the MuJoCo port of section 1 (8212 for Isaac). The script's own default is `--robot 127.0.0.1:8210`, which is the **real** port (`robot_control.py:84`). With no flag, it talks to the real API if one runs on this PC. That call only lists skills.

    Full recipe, with the failure table: [How to control a robot from Python](../70-how-to/control-from-python.md).

    ??? note "Details: what keeps the real robot still"
        - The motion service starts disarmed and refuses a command while disarmed or e-stopped (`real/api.py:5-6`). The script has no Arm call: arming is done by a person, from the dashboard.
        - There is no login. The log shows `control: LAN, no login` and the API on `0.0.0.0`.
        - `--plan` keeps a WebSocket open; closing it (Ctrl-C) cancels the run. A network cancel is not the physical E-STOP.
        - **Not run:** this page ran no script, and no robot or simulator.

=== "Real code"

    ```python linenums="20" title="robot_agent/examples/robot_control.py, lines 20-25 (call)"
    --8<-- "robot_agent/examples/robot_control.py:20:25"
    ```

    ```python linenums="48" title="robot_agent/examples/robot_control.py, lines 48-65 (run_plan)"
    --8<-- "robot_agent/examples/robot_control.py:48:65"
    ```

    ```python linenums="82" title="robot_agent/examples/robot_control.py, lines 82-90 (the --robot default and the modes)"
    --8<-- "robot_agent/examples/robot_control.py:82:90"
    ```

    ```make linenums="56" title="aiworker_robot/mk/common.mk, lines 56-58 (the port the Makefile picks)"
    --8<-- "aiworker_robot/mk/common.mk:56:58"
    ```

    ```python linenums="3" title="aiworker_robot/aiworker_robot/real/api.py, lines 3-8 (what the real service refuses)"
    --8<-- "aiworker_robot/aiworker_robot/real/api.py:3:8"
    ```

## 4. Where in the repo

=== "Idea"

    **In one line:** a thin `Makefile` reads the settings, then the mode files, then robot_body's shared run rule.

    ![From make run to two servers](img/dm2-aw-where.svg)

    *Real example: `make run SIM=mujoco`. Teal: the shared rule that lives in robot_body, not in this repo.*

    | Path | What is there |
    |---|---|
    | `Makefile` | `make help`, the rule "no `SIM` = real" (`Makefile:14`) |
    | `mk/real.mk` | real mode: ports, domain 30, Zenoh router |
    | `mk/mujoco.mk`, `mk/issac.mk` | the two sims |
    | `sim/scripts/run_real.sh` | starts the API and the motion service |
    | `aiworker_robot/real/api.py` | the motion service; starts disarmed |
    | `docs/real_robot.md`, `docs/commands.md` | safety text, ports |
    | `run/last-run-*.log` | old runs (real, MuJoCo, Isaac) |

    ??? note "Details: variables"
        | Variable | Default | Where |
        |---|---|---|
        | `SIM` | empty = real | `mujoco` or `issac` |
        | `ROS_DISTRO` | `humble` (real: `jazzy`) | `mk/common.mk:15,21` |
        | `ROBOT` | `ffw_sg2` (Isaac: `ffw_bg2`) | `mk/common.mk:36` |
        | `SCENE` | `workbench_pick_place` | `mk/common.mk:53` |
        | `REAL_SERVICE_PORT` | `9010` | `mk/real.mk:20` |
        | `REAL_PROFILE`, `REAL_DOMAIN_ID` | `ffw_sg2`, `30` | `mk/real.mk:24,26` |
        | `AIWORKER_MOTION` | `http` | `sim/scripts/run_real.sh:52` |
        | `VIEW=1`, `SHADOW=mujoco` | off | `Makefile:85-89` |
        | `SG2_PORT` | `9013` | `mk/mujoco.mk:55` (`make sim-sg2`, no docker) |

=== "Real code"

    ```make linenums="39" title="aiworker_robot/Makefile, lines 39-49 (the mode files are included)"
    --8<-- "aiworker_robot/Makefile:39:49"
    ```

    ```make linenums="71" title="aiworker_robot/Makefile, lines 71-73 (robot_body's rule goes last)"
    --8<-- "aiworker_robot/Makefile:71:73"
    ```

    ```make linenums="83" title="aiworker_robot/Makefile, lines 83-90 (shared variables in the help)"
    --8<-- "aiworker_robot/Makefile:83:90"
    ```

    ```make linenums="12" title="aiworker_robot/mk/common.mk, lines 12-22 (ROS_DISTRO)"
    --8<-- "aiworker_robot/mk/common.mk:12:22"
    ```

    ```make linenums="52" title="aiworker_robot/mk/common.mk, lines 52-53 (SCENE)"
    --8<-- "aiworker_robot/mk/common.mk:52:53"
    ```

    ```make linenums="18" title="aiworker_robot/mk/real.mk, lines 18-27 (real values)"
    --8<-- "aiworker_robot/mk/real.mk:18:27"
    ```

    ```make linenums="53" title="aiworker_robot/mk/mujoco.mk, lines 53-56 (SG2_PORT)"
    --8<-- "aiworker_robot/mk/mujoco.mk:53:56"
    ```

## Sources and status

Written from `aiworker_robot/CLAUDE.md`, `README.md`, `Makefile`, `mk/*.mk`, `docs/commands.md`, `docs/real_robot.md`, `run/last-run-*.log`, and for section 3 `robot_agent/examples/robot_control.py`. **Run:** `make help` and two `make -n run ... DOCKER=echo` dry runs (again on 2026-12-23). **Not run:** any real, MuJoCo or Isaac start, any test, the control script.

## Check yourself

1. You type `make run` and nothing else. Which robot starts, and in what state?
2. `make terminate 8211` runs on a shared PC. What does it stop?
3. You run `robot_control.py` with no `--robot`. Which robot does it aim at?

??? success "Answers"
    1. The real FFW-SG2, with the motion service DISARMED.
    2. Any process that listens on port 8211, including another user's.
    3. `127.0.0.1:8210`, the real robot's port (the simulators use 8211 and 8212). Use `--robot 127.0.0.1:8211` for the MuJoCo sim.

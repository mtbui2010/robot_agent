# How to debug a run

**Level: Use.** Read [one robot in the simulator](../10-quick-start/one-robot-sim.md) first, so you know what a normal `make run` looks like.

**Goal:** find out why a start failed, why a robot does not move, or why a skill ended in failure, using only what the repositories already print and keep.

!!! warning "Read before you act"
    Do not stop a process you did not start: a port can be held by another program (row 2). Everything below is read-only unless a row says "do this". A real robot **starts DISARMED** on purpose (row 10).

Every section has two tabs. **Idea** says what the thing is. **Real code** shows the Makefile target, shell script or Python function that prints the line or decides the state. Rows in the Symptoms tables are numbered 1 to 17.

## Where to look first

=== "Idea"

    **In one line:** read the last line, ask `make status`, open the log that the line names, look the message up, fix it.

    ![Where to look first](img/ht-debug.svg)

    *The example is a real `FAILED` line of `aiworker_robot/run/last-run-mujoco.log`. Teal: the message you look up in the tables below. Orange: the case where you must not act.*

    | # | Do this | Check it worked | Where it comes from |
    |---|---|---|---|
    | 1 | Read the last line `make run` printed (`RUNNING`, `FAILED` or `FINISHED`) | you know which of the three it is | `run_verdict.mk`:31-34 |
    | 2 | `make status` in the same repo | the process shows, and the `http` check answers | `core.mk`:124-132 |
    | 3 | Open the log the line names (table "Logs" below) | you find the first error, from the top | `run_verdict.mk`:33 (`--log`) |
    | 4 | Look the message up (tables A, B, C) | you can name the cause | section 4 |
    | 5 | Fix it, run again | `make run` ends with `RUNNING ...` | section 1 |

    ??? note "Details: only `robot_body` includes the makekit `status` target"
        `make status` is not one shared target. `robot_body` includes `makekit/mk/core.mk` (`robot_body/Makefile:35`) and fills its hooks. `fleet_pangyo7f` and `robotapp` write their own `status:` (section 2). So the line "status and logs are standard goals" is true only where `core.mk` is included.

=== "Real code"

    Step 1 and 3: the line in `robot_body/mk/run_verdict.mk` that runs `make run` under the verdict tool and names the log file.

    ```make linenums="31" title="robot_body/mk/run_verdict.mk, lines 31-34 (the wrapped goal)"
    --8<-- "robot_body/mk/run_verdict.mk:31:34"
    ```

    Step 2: the standard `status` and `logs` goals of makekit.

    ```make linenums="124" title="makekit/mk/core.mk, lines 124-132 (status and logs)"
    --8<-- "makekit/mk/core.mk:124:132"
    ```

    Where `robot_body` includes `core.mk`, or the fallback when makekit is missing.

    ```make linenums="34" title="robot_body/Makefile, lines 34-39 (include core.mk or the fallback)"
    --8<-- "robot_body/Makefile:34:39"
    ```

## 1. The last line of `make run`

=== "Idea"

    **In one line:** a robot repo's `make run` ends with exactly one verdict line, and a small Python tool decides which word it is.

    ![How the verdict line is made](img/ht3-verdict.svg)

    *Read left to right with the real run of `aiworker_robot` in `SIM=mujoco` that failed on a busy port. Teal: the happy line. Orange: the refusal and the line it ends in.*

    | Form | Meaning | Printed by |
    |---|---|---|
    | `RUNNING <robot> <mode>: API http://<host>:<port>, ... log <path>, stop: make terminate <ports>` | started and the check answered | `finish`:302 and `verdict_line`:166-179 |
    | `FAILED <robot> <mode>: <reason>, log <run log>[, server log <path>]` | refused, or the check never passed | `failed`:230-236 |
    | `FINISHED <robot> <mode>: ...` | ran and ended | `finish`:302 |

    A real `FAILED` log, from `aiworker_robot/run/last-run-mujoco.log` lines 6-11 (the folder is shortened to `<workdir>`; long lines are cut):

    ```text
    port 37063: pid 3158010 user <user> process python3
      command: .../python3 -m http.server 37063 --bind 127.0.0.1
    to stop it: make terminate 37063  (or YES=1 to stop without asking)
    port 37063 is held by another process: aiworker mujoco not started (that process is left alone)
    make[1]: *** [<workdir>/robot_body/mk/sim_flow.mk:97: run-mujoco] Error 1
    FAILED aiworker mujoco: port 37063 is held by another process: aiworker mujoco not started (that process is left alone), log <workdir>/aiworker_robot/run/last-run-mujoco.log
    ```

    The `FAILED` line is the last line of the log. The inner `make[1]: ***` line comes before it. The outer make prints its own `make: *** [...] Error 1` after it on the screen; that line is not in the log (`robot_body/docs/makefile.md`, last bullet of "The run verdict").

    ??? note "Details: a real RUNNING line (real AI Worker)"
        From `aiworker_robot/run/last-run-real.log`, trimmed:

        ```text
        RUNNING aiworker real: API http://127.0.0.1:8210, scene http://127.0.0.1:9010, real robot (ffw_sg2, ...): API on 0.0.0.0, the service starts DISARMED on loopback, motion http, log /home/robotis/workdir/aiworker_robot/sim/out/robot_pc/real_api_8210.log, stop: docker stop aiworker_jazzy
        ```

        The word is chosen after make ends: a non-zero exit gives `FAILED` with the reason read from the output (`finish`:288-290); a zero exit gives `RUNNING` when every `check` of the run card is ready, and `FINISHED` when a one-shot check says it is finished (`finish`:302). If no check is declared the verdict is `FAILED` ("this mode declares nothing to check", `wait_ready` in the same file).

=== "Real code"

    The line itself: parts joined by commas, then the word in front.

    ```python linenums="166" title="robot_body/robot_body/ports/verdict.py, lines 166-179 (verdict_line)"
    --8<-- "robot_body/robot_body/ports/verdict.py:166:179"
    ```

    The `FAILED` line: the run log is always named, the server log only when a server was launched.

    ```python linenums="230" title="robot_body/robot_body/ports/verdict.py, lines 230-236 (failed)"
    --8<-- "robot_body/robot_body/ports/verdict.py:230:236"
    ```

    The decision after make has ended.

    ```python linenums="277" title="robot_body/robot_body/ports/verdict.py, lines 277-303 (finish)"
    --8<-- "robot_body/robot_body/ports/verdict.py:277:303"
    ```

## 2. What `make status` does in each repo

=== "Idea"

    **In one line:** `make status` is read-only, but each repo answers it in its own way; one repo has no answer at all.

    ![What make status does in each repo](img/ht3-status.svg)

    *Each row is one repo. Orange: the repo with no status (a library). The right column is the first thing that repo's target does.*

    | Repo | `make -n status` printed | Meaning | Where |
    |---|---|---|---|
    | `fleet_pangyo7f` | `python -m robot_fleet.fleet_cli status --fleet-dir . --port 8100 --run-root run` | pid file plus `GET /fleet/robots` on 8100 | `fleet.mk`:135-136, `cmd_status`:233-245 |
    | `robotapp` | `scripts/dev_server.sh status 3007` | our pid, plus the HTTP code of the page | `Makefile`:90-91, `dev_server.sh`:42-54 |
    | `aiworker_robot` | `docker exec ... run_real.sh status`, or `echo "container aiworker_jazzy is not running"` | state inside the container | `real.mk`:113-116 |
    | `robot_body` | `echo "REPO_STATUS is not set in this repo: ..."; exit 1` | a library: nothing to show | `core.mk`:15 and 125-126 |

    The fleet tool answers `running, port 8100: [...]`, `not running (port N)` or `pid file found but the manager does not answer: ...`. The dev server script says `not running`, `port N is held by PID ..., which is not our dev server ... Left alone.` or `running (pid P) ..., HTTP <code>`.

    ??? note "Details: `aiworker_robot` has three status recipes"
        `real.mk` defines `REAL_STATUS` three times, one per runner: `host` (this PC), `robot` (the robot PC's own container) or `container` (the lab PC's container). Only one is in force. The `make -n` output above is the container one. With `SIM=mujoco` the goal is `status-mujoco` instead (`robot.mk`:126-129). The "not running" branch first asks docker itself (`DOCKER_ANSWERS`), so a docker permission error is not shown as "not running" (symptom 6).

=== "Real code"

    **`robot_body`: the standard goal and the "not set" refusal.**

    ```make linenums="14" title="makekit/mk/core.mk, lines 14-15 (hook)"
    --8<-- "makekit/mk/core.mk:14:15"
    ```

    ```make linenums="124" title="makekit/mk/core.mk, lines 124-132 (status and logs)"
    --8<-- "makekit/mk/core.mk:124:132"
    ```

    **`fleet_pangyo7f`: its own target, and the tool it calls.**

    ```make linenums="135" title="robot_fleet/mk/fleet.mk, lines 135-139 (status and logs)"
    --8<-- "robot_fleet/mk/fleet.mk:135:139"
    ```

    ```python linenums="233" title="robot_fleet/robot_fleet/fleet_cli.py, lines 233-245 (cmd_status)"
    --8<-- "robot_fleet/robot_fleet/fleet_cli.py:233:245"
    ```

    **`robotapp`: the target and the script.**

    ```make linenums="89" title="robotapp/Makefile, lines 89-95 (status and logs)"
    --8<-- "robotapp/Makefile:89:95"
    ```

    ```bash linenums="42" title="robotapp/scripts/dev_server.sh, lines 42-54 (status)"
    --8<-- "robotapp/scripts/dev_server.sh:42:54"
    ```

    **`aiworker_robot`: the real robot and the simulator.**

    ```make linenums="113" title="aiworker_robot/mk/real.mk, lines 113-116 (REAL_STATUS)"
    --8<-- "aiworker_robot/mk/real.mk:113:116"
    ```

    ```make linenums="126" title="robot_body/mk/robot.mk, lines 126-129 (status-$(SIM))"
    --8<-- "robot_body/mk/robot.mk:126:129"
    ```

## 3. Logs

=== "Idea"

    **In one line:** five logs, each written by a different piece of code; the `RUNNING` and `FAILED` lines name the one to open.

    ![Which code writes which log](img/ht3-logs.svg)

    *Left: the code that writes. Right: the file you open. Teal: the log the verdict line always names.*

    | Log | Where | Made by |
    |---|---|---|
    | The whole `make run` output | `run/last-run-<mode>.log` in the robot repo | `run_verdict.mk`:33 |
    | The server log named in `RUNNING` | real AI Worker: `sim/out/robot_pc/real_api_8210.log` | `verdict_line`:176 |
    | The robot_agent log (rotating, 5 files of 10 MB) | `<data>/logs/<host>/<robot_pkg>.log` unless `log_dir` is given | `runtime.py`:83, `logging_config.py`:8-9 |
    | The fleet manager | `run/fleet-<PORT>.log`; `make logs` runs `tail -n 40 -f` on it | `fleet.mk`:76 and 138 |
    | The dashboard dev server | `run/dev-<PORT>.log`; `make logs` follows it | `dev_server.sh`:9 and 13 |

    `ROBOT_AGENT_LOG_LEVEL=DEBUG` makes the agent log more. `ROBOT_AGENT_DEBUG_RESPONSE=1` puts the full traceback into every failed skill answer (`logging_config.py`:3-6, `skill_registry.py`:278-285).

    ??? note "Details: the rotating file is named by the caller"
        `setup_logging(log_dir, log_name)` gets the folder from the caller. In the single-folder layout `runtime.py` builds it as `<data_dir>/logs/<host id>` (line 83). A different `log_dir` replaces that. The `5 x 10 MB` figure is in the module's own docstring.

=== "Real code"

    **The run log and the server log name.**

    ```make linenums="31" title="robot_body/mk/run_verdict.mk, lines 31-34 (--log last-<goal>-<mode>.log)"
    --8<-- "robot_body/mk/run_verdict.mk:31:34"
    ```

    ```python linenums="174" title="robot_body/robot_body/ports/verdict.py, lines 174-177 (log and stop words)"
    --8<-- "robot_body/robot_body/ports/verdict.py:174:177"
    ```

    **The robot_agent log and the two switches.**

    ```python linenums="81" title="robot_agent/robot_agent/runtime.py, lines 81-84 (log folder)"
    --8<-- "robot_agent/robot_agent/runtime.py:81:84"
    ```

    ```python linenums="1" title="robot_agent/robot_agent/logging_config.py, lines 1-10 (the two variables)"
    --8<-- "robot_agent/robot_agent/logging_config.py:1:10"
    ```

    ```python linenums="271" title="robot_agent/robot_agent/core/skill_registry.py, lines 271-285 (the debug response)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:271:285"
    ```

    **The fleet manager and the dev server.**

    ```make linenums="72" title="robot_fleet/mk/fleet.mk, lines 72-79 (SERVE writes fleet-PORT.log)"
    --8<-- "robot_fleet/mk/fleet.mk:72:79"
    ```

    ```make linenums="135" title="robot_fleet/mk/fleet.mk, lines 135-139 (make logs)"
    --8<-- "robot_fleet/mk/fleet.mk:135:139"
    ```

    ```bash linenums="8" title="robotapp/scripts/dev_server.sh, lines 8-13 (the log file)"
    --8<-- "robotapp/scripts/dev_server.sh:8:13"
    ```

## 4. Symptoms

=== "Idea"

    **In one line:** a message belongs to one of three groups (start fails, no motion, skill failed); each row names the code that prints it.

    ![Three groups of symptoms](img/ht3-symptoms.svg)

    *Orange: group B, where the safe answer is to wait for a person. Teal: the code field that decides what the brain does next.*

    "Read from code" means the text was found in code or docs, not triggered.

    **A. The start fails**

    | # | You see | Cause | Do this | Source |
    |---|---|---|---|---|
    | 1 | `FAILED <robot> <mode>: <reason>, log <path>` | something in the start chain refused, or the check never passed | open the `log` named in the line, from the top | `verdict.py`:230 |
    | 2 | `port 37063 is held by another process: ... (that process is left alone)`, above it `to stop it: make terminate 37063  (or YES=1 to stop without asking)` | another program listens on a port this robot needs | the log above names pid, user and command. If it is yours and safe: `make terminate <port>`. It stops **whatever** listens there. | `sim_flow.mk`:19; `owner.py`:290 |
    | 3 | `[container] refused: aiworker_jazzy was made with another configuration (image): make install ROS_DISTRO=jazzy RECREATE=1` | the container was built with other mounts or image | run the `make install ... RECREATE=1` line it prints | `container.sh`:208 |
    | 4 | `unknown SIM=x: valid: mujoco issac` | a wrong `SIM`, `ROS_DISTRO` or `ROBOT` | use a listed value | `robot.mk`:57 |
    | 5 | `port 8100 is in use: choose another PORT=...` | the fleet manager port is taken | `make status`, or `make run PORT=<other>` | `fleet.mk`:75 |
    | 6 | `Docker does not answer, so whether aiworker_jazzy runs is not known: ...` | docker daemon or permission; not the same as "not running" | fix docker first | `sim_guard.mk`:9-10 |
    | 7 | `status: makekit not found at ...` or `... is too old (need >= 0.1.0)` | `status`, `logs`, `check` need makekit; `help`, `test`, `ci` still work | set `MAKEKIT_DIR` in `env.local.mk`, or clone `makekit` beside the repo | `makekit_find.mk`:12; `makekit_fallback.mk`:11-12 |
    | 8 | `ERROR: ROS2 not found. Source /opt/ros/*/setup.bash ...` | no ROS 2 on this machine | source ROS, or `ROBOT_AGENT_ROS=off` for a simulated robot | `runtime.py`:183 |
    | 9 | `refused: ...` from `make run CONFIRM_REAL=1` (fleet) | a real robot with `approval: auto` | set approval to a person in `fleet.yaml` | `fleet_cli.py`:178-183 |

    **B. The robot does not move**

    | # | You see | Cause | Do this | Source |
    |---|---|---|---|---|
    | 10 | `disarmed: call arm() first` (a move comes back `rejected`) | the backend **starts DISARMED**: no command is sent until a person arms it. `make run` never arms. | arm it on purpose: the Arm button or `POST /arm` | `hardware.py`:112 |
    | 11 | `watchdog: no command or state within <s> s, disarmed` | silence longer than the allowed time disarms the robot; nothing re-arms it | find why state stopped (link, driver), then arm again | `hardware.py`:164 |
    | 12 | `estop is latched`, `arm: estop is latched, call clear_estop() first`, `<skill>: the emergency stop is latched; clear it first` | the e-stop latch is on and saved in a file, so a restart stays stopped | `POST /estop/clear` (it does not arm); then arm | `hardware.py`:70 and 110; `estop.py`:89-92 |

    **C. A skill ended in failure**

    | # | You see | Cause | Do this | Source |
    |---|---|---|---|---|
    | 13 | `Skill "x" not registered` | the name is not in the registry | [add a skill](add-a-skill.md), then `POST /skills/reload` | `skill_registry.py`:227 |
    | 14 | `bad parameters for x: ...` | the call passed a parameter the function does not take (code `software`) | fix the plan or the signature | `wrapper.py`:38 |
    | 15 | `x: software error: ...` | a bug in the skill; retrying cannot help | traceback in the agent log; `ROBOT_AGENT_DEBUG_RESPONSE=1` | `wrapper.py`:46; without `@skill`: `skill_registry.py`:271-285 (message is only the exception text) |
    | 16 | `x: returned the code 'c', which its manifest does not list (...)` | the manifest `errors:` list lacks that code | add the code, or change the skill. Only a warning unless `ROBOT_AGENT_SKILL_ERRORS=strict` | `skill_errors.py`:56 and 58 |
    | 17 | a failed step with `code: ...` | the code decides what the brain does next | see the box below | `types.py`:15-33; `recovery.py`:67-93 |

    ??? note "Details: what each FailureCode means and what the brain does first"
        From the comments of `types.py:15-33` and the first action of `RecoveryPolicy` (`recovery.py:67-93`). Full list: [error codes](../80-reference/error-codes.md).

        | Code | Meaning | Brain does first |
        |---|---|---|
        | `absent` | looked, the object is not there | look at the next place (3 times), then ask for help |
        | `perception_unavailable` | could not look (camera or detector down) | wait and check health (2), then stop |
        | `unreachable` | seen, but out of reach | move closer (1), then replan |
        | `blocked` | path or spot occupied | retry (1), then ask for help |
        | `grasp_failed` / `dropped` | wrong grasp / held object lost | retry then replan / look again then replan |
        | `hw_fault` | a device or server fault | check health (1), then stop |
        | `estop` / `cancelled` / `software` | e-stop / user stop / bug | stop, never retried |
        | `timeout` | no answer in time | check health (1), then replan |
        | `budget_exceeded` | the run used its LLM-call budget | stop |
        | `busy` / `unsupported` | refused, nothing ran | wait (2) then stop / stop |
        | `unknown` | an old result with no usable reason | verify (1), then replan |

    ??? note "Details: a correction to an older version of this table"
        Row 7 used to cite `makekit_fallback.mk:8-12`. In the file today, lines 8-10 are `test` and `ci`; the refusal for `status logs check` is lines 11-12.

=== "Real code"

    **A. The start fails (rows 1 to 9).** Row 1: the `FAILED` line.

    ```python linenums="230" title="robot_body/robot_body/ports/verdict.py, lines 230-236 (failed)"
    --8<-- "robot_body/robot_body/ports/verdict.py:230:236"
    ```

    Row 2: the port guard in make, and the two lines the Python owner tool prints when nobody can be asked.

    ```make linenums="17" title="robot_body/mk/sim_flow.mk, lines 17-19 (SIM_PORT_GUARD)"
    --8<-- "robot_body/mk/sim_flow.mk:17:19"
    ```

    ```python linenums="280" title="robot_body/robot_body/ports/owner.py, lines 280-291 (kill --ask)"
    --8<-- "robot_body/robot_body/ports/owner.py:280:291"
    ```

    Row 3: the container refusal.

    ```bash linenums="201" title="robot_body/mk/sh/container.sh, lines 201-211 (guard_config)"
    --8<-- "robot_body/mk/sh/container.sh:201:211"
    ```

    Row 4: a wrong `SIM`.

    ```make linenums="52" title="robot_body/mk/robot.mk, lines 52-59 (unknown SIM)"
    --8<-- "robot_body/mk/robot.mk:52:59"
    ```

    Row 5: the fleet port check.

    ```make linenums="72" title="robot_fleet/mk/fleet.mk, lines 72-79 (SERVE)"
    --8<-- "robot_fleet/mk/fleet.mk:72:79"
    ```

    Row 6: docker does not answer.

    ```make linenums="7" title="robot_body/mk/sim_guard.mk, lines 7-12 (DOCKER_ANSWERS)"
    --8<-- "robot_body/mk/sim_guard.mk:7:12"
    ```

    Row 7: makekit missing or too old, and the fallback goal.

    ```make linenums="11" title="robot_body/mk/makekit_find.mk, lines 11-13 (MAKEKIT_PROBLEM)"
    --8<-- "robot_body/mk/makekit_find.mk:11:13"
    ```

    ```make linenums="1" title="robot_body/mk/makekit_fallback.mk, lines 1-12 (the fallback goals)"
    --8<-- "robot_body/mk/makekit_fallback.mk:1:12"
    ```

    Row 8: no ROS 2.

    ```python linenums="176" title="robot_agent/robot_agent/runtime.py, lines 176-185 (ROS off or missing)"
    --8<-- "robot_agent/robot_agent/runtime.py:176:185"
    ```

    Row 9: a real fleet robot with `approval: auto`.

    ```python linenums="178" title="robot_fleet/robot_fleet/fleet_cli.py, lines 178-184 (cmd_guard)"
    --8<-- "robot_fleet/robot_fleet/fleet_cli.py:178:184"
    ```

    **B. The robot does not move (rows 10 to 12).** The order of the checks in `set_joint_targets`: watchdog, e-stop latch, armed, then send.

    ```python linenums="105" title="robot_body/robot_body/backend/hardware.py, lines 105-116 (set_joint_targets)"
    --8<-- "robot_body/robot_body/backend/hardware.py:105:116"
    ```

    ```python linenums="66" title="robot_body/robot_body/backend/hardware.py, lines 66-73 (arm)"
    --8<-- "robot_body/robot_body/backend/hardware.py:66:73"
    ```

    ```python linenums="157" title="robot_body/robot_body/backend/hardware.py, lines 157-164 (watchdog)"
    --8<-- "robot_body/robot_body/backend/hardware.py:157:164"
    ```

    ```python linenums="89" title="robot_agent/robot_agent/core/estop.py, lines 89-92 (skill refusal)"
    --8<-- "robot_agent/robot_agent/core/estop.py:89:92"
    ```

    **C. A skill ended in failure (rows 13 to 17).**

    ```python linenums="223" title="robot_agent/robot_agent/core/skill_registry.py, lines 223-227 (not registered)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:223:227"
    ```

    ```python linenums="29" title="robot_body/robot_body/skill/wrapper.py, lines 29-50 (@skill)"
    --8<-- "robot_body/robot_body/skill/wrapper.py:29:50"
    ```

    ```python linenums="259" title="robot_agent/robot_agent/core/skill_registry.py, lines 259-285 (skill without @skill)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:259:285"
    ```

    ```python linenums="47" title="robot_agent/robot_agent/core/skill_errors.py, lines 47-58 (checked)"
    --8<-- "robot_agent/robot_agent/core/skill_errors.py:47:58"
    ```

    ```python linenums="15" title="robot_agent/robot_agent/contract/types.py, lines 15-33 (FailureCode)"
    --8<-- "robot_agent/robot_agent/contract/types.py:15:33"
    ```

    ```python linenums="66" title="robot_agent/robot_agent/contract/recovery.py, lines 66-95 (DEFAULT_RECOVERY)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:66:95"
    ```

## 5. Checks that start nothing

=== "Idea"

    **In one line:** five commands read files and print; none starts a server, a robot or a container.

    <!-- no-diagram: lookup table of five independent commands, no order of steps -->

    | Command | What it tells you | Real output seen |
    |---|---|---|
    | `python -m robot_agent.diagnose <robot_pkg>` | Python version, rclpy, `SKILL_CONFIGS` imports, every skill importable (`[OK]`, `[FAIL]`, `[WARN]`) | **Not run** (it imports the robot package) |
    | `python -m robot_agent.contract.check_manifest <repo>` | manifest equals the skill table | `... (aiworker_robot, 20 skills): 0 error(s), 0 warning(s)` |
    | `python -m robot_body.profile check <file>` | profile loads and obeys its rules | `ok aiworker: 19 joints` |
    | `python -m robot_body.ports show --slot 1 --distro humble` | the ports a slot owns | `real=8210 api=8211 proof=8111 scene=9011 ros_domain=51 proof_domain=61` |
    | `python -m robot_body.ports check --robot-file <profile>` | two robots on one slot, or a reused port, exit 1 | no output, exit 0, on `ffw_sg2.yaml` |

    `PYTHONPATH` must hold the repo that owns the module.

    ??? note "Details: what each command prints, from the code"
        - `diagnose` prints `[OK]`, `[INFO]`, `[WARN]` or `[FAIL]` per check and exits 1 if any `[FAIL]` was counted (`diagnose.py`:30-44).
        - `check_manifest` prints the head `manifest <source> (<robot>, N skills): E error(s), W warning(s)`, then one line per error and warning (`check_manifest.py`:56-63). Exit 1 on an error; `--strict` makes a warning fail too (`check_manifest.py`:373).
        - `profile check` prints `ok <name>: N joints`, or one `FAIL <file>: <reason>` per broken rule on stderr, exit 1 (`__main__.py`:25-31).
        - `ports check` prints `CLASH ...` per problem and exits 1 (`__main__.py`:69-71).

=== "Real code"

    **`diagnose`.**

    ```python linenums="1" title="robot_agent/robot_agent/diagnose.py, lines 1-21 (what it checks)"
    --8<-- "robot_agent/robot_agent/diagnose.py:1:21"
    ```

    ```python linenums="30" title="robot_agent/robot_agent/diagnose.py, lines 30-44 (the four prefixes)"
    --8<-- "robot_agent/robot_agent/diagnose.py:30:44"
    ```

    **`check_manifest`.**

    ```python linenums="56" title="robot_agent/robot_agent/contract/check_manifest.py, lines 56-63 (format)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:56:63"
    ```

    ```python linenums="360" title="robot_agent/robot_agent/contract/check_manifest.py, lines 360-373 (main)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:360:373"
    ```

    **`profile check`.**

    ```python linenums="12" title="robot_body/robot_body/profile/__main__.py, lines 12-32 (main)"
    --8<-- "robot_body/robot_body/profile/__main__.py:12:32"
    ```

    **`ports show` and `ports check`.**

    ```python linenums="29" title="robot_body/robot_body/ports/__main__.py, lines 29-51 (cmd_show)"
    --8<-- "robot_body/robot_body/ports/__main__.py:29:51"
    ```

    ```python linenums="54" title="robot_body/robot_body/ports/__main__.py, lines 54-71 (cmd_check)"
    --8<-- "robot_body/robot_body/ports/__main__.py:54:71"
    ```

## If it did not work

=== "Idea"

    **In one line:** when the tables above do not help, the problem is usually that the verdict tool never ran, or a number in a doc is old.

    ![When no verdict line is printed](img/ht3-noverdict.svg)

    *Orange: plain make, with no verdict line and no log file. The tests are the four conditions of the wrapper.*

    | You see | Cause | Do this | Where it comes from |
    |---|---|---|---|
    | your message is not in the tables | a message from code or docs not listed here | `grep -rn "<first 5 words>"` in the repo's `docs/` and code finds the file | n/a |
    | the `FAILED` line names no log, or the log is empty; or there is no verdict line at all | `make run` was not wrapped: a dry run, `RUN_VERDICT=0`, several goals at once, or no `python3`. Or make died before the verdict tool could start. | `make -n run` shows the recipe; `make help` shows whether make parses at all | `run_verdict.mk`:16-22 |
    | ports differ from this page | they come from the slot formula (`robot_body/docs/ports.md`) | trust `python -m robot_body.ports show`, not a number in a doc | `ports_for`:36-39 |

    ??? note "Details: the slot formula, worked for slot 1, humble"
        `ports_for` gives `real = 8200 + 10 s`, sim API `8201 + 10 s + m`, proof `8101 + 10 s + d`, scene `9001 + 10 s + d`, ROS domain `31 + 20 s + d`, proof domain `41 + 20 s + d` (docstring `ports_for`:27-28). For `s=1`, `d=0` (humble) and the default mode that is `8210`, `8211`, `8111`, `9011`, `51`, `61`: the line printed in section 5.

=== "Real code"

    **When a run is wrapped (and when it is not).**

    ```make linenums="15" title="robot_body/mk/run_verdict.mk, lines 15-22 (RUN_VERDICT_WRAP)"
    --8<-- "robot_body/mk/run_verdict.mk:15:22"
    ```

    **Where the port numbers come from.**

    ```python linenums="24" title="robot_body/robot_body/ports/slots.py, lines 24-39 (ports_for)"
    --8<-- "robot_body/robot_body/ports/slots.py:24:39"
    ```

## Sources and status

- Read: `robot_body/docs/{makefile,run_contract,ports,hardware}.md`, `mk/{run_verdict,sim_flow,sim_guard,robot,makekit_find,makekit_fallback}.mk`, `mk/sh/container.sh`, `robot_body/ports/{verdict,owner,slots,__main__}.py`, `backend/hardware.py`, `skill/wrapper.py`, `profile/__main__.py`; `robot_agent/{runtime,logging_config,diagnose}.py`, `core/{skill_registry,skill_errors,estop}.py`, `contract/{types,recovery,check_manifest}.py`; `robot_fleet/mk/fleet.mk`, `fleet_cli.py`; `robotapp/Makefile`, `scripts/dev_server.sh`; `makekit/mk/core.mk`; `aiworker_robot/mk/real.mk`, `docs/{commands,real_robot}.md` and its `run/*.log`; `fleet_pangyo7f/README.md`.
- Documents that back some rows (not code, so not embedded): `aiworker_robot/docs/real_robot.md` lines 10, 189, 195, 198 (rows 10 to 12); `robot_body/docs/run_contract.md`, "Stale mount refusal" (row 3); `aiworker_robot/docs/commands.md` (row 4).
- Run: `make -n status` (four repos), `make -n logs` (`fleet_pangyo7f`, `robotapp`, `robot_body`), the commands of section 5 except `diagnose`.
- **Not run:** any `make run`, `make terminate`, `make status` itself, `diagnose`, anything with docker or a robot. Rows 4 to 12 and 14 to 16 are read from code or docs, not triggered. The captured lines in section 1 are from existing log files.
- Correction found while embedding: `makekit_fallback.mk:8-12` was cited for row 7; the refusal is lines 11-12. The other line numbers of the older page were re-checked and are unchanged.
- Numbers in docs (for example `1.0 s` in the watchdog example of `robot_body/docs/explain/31_code_safety.md`) are examples: the code prints the configured value (`hardware.py`:164).

## Check yourself

1. A move is refused with `disarmed: call arm() first` right after `make run` said `RUNNING`. Is something broken?
2. What does `port N is held by another process ... (that process is left alone)` ask you to decide, and what does `make terminate N` do?
3. A skill fails with code `software`. Will the brain retry it?

??? success "Answers"
    1. No. The service starts DISARMED on purpose. A person arms it (the Arm button or `POST /arm`).
    2. Whether the other process is yours to stop. `make terminate N` stops whatever listens on N (SIGTERM, then SIGKILL after a grace time), so check first.
    3. No: `software` is a bug, so stop and report (`recovery.py`, `retry_allowed=False`).

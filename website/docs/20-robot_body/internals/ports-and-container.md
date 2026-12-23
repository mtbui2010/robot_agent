# Internals: the port plan and the container format

**Level: Internals.** Read the [overview](../overview.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository); a third tab, **Config**, shows the real `.yaml` or `.json` file when the block has one.

**In one sentence:** every robot gets one *slot* number from which all its ports and ROS domains follow by formula, and every robot with a container sim declares a few `BOX_*` words that the shared make files and one Dockerfile turn into the container.

Both parts exist so that many robots can run on one machine without two of them wanting the same port, and so that a robot repo never carries its own Dockerfile. For the table of all ports, see [Ports reference](../../80-reference/ports.md); for the make words, [Make commands](../../80-reference/make-commands.md).

## 1. The port plan: `ports_for` (`ports/slots.py:24`)

=== "Idea"

    **In one line:** a robot writes one fact, `ports: {slot: n}`, and every port is a base number plus `10 * slot` plus a small offset for the ROS release or the sim mode.

    ![From a slot to every port](../img/body-ports.svg)

    *Read left to right with a real call: `python -m robot_body.ports show --slot 1 --distro jazzy --mode issac` printed `real=8210 api=8212 proof=8112 scene=9012 ros_domain=52 proof_domain=62`. Teal border: where the offsets are added. Orange border: a slot that does not exist is refused.*

    | Rule | What to remember | Where |
    |---|---|---|
    | Slots are 0 to 9 | Slot 10 would push the ROS domains past 232 and the real port to 8300. | `MAX_SLOT`:16, `valid_slot`:19 |
    | Offset per ROS release | `humble` 0, `jazzy` 1. It moves proof, scene and the ROS domains. | `DISTRO_OFFSET`:6 |
    | Offset per sim mode | `mujoco` 0, `issac` 1, `symbolic` 2 (`isaac` is the same as `issac`). It moves only the sim API port. | `MODE_OFFSET`:9 |
    | The formulas | real `8200+10s`; sim API `8201+10s+m`; proof `8101+10s+d`; scene `9001+10s+d`; ROS domain `31+20s+d`; proof domain `41+20s+d`. | `ports_for`:24 |
    | Unknown means refuse | A bad distro, mode or slot raises `ValueError`; nothing is guessed. | `ports_for`:30 |
    | Shadow sim | Its scene port has a range of its own: `9101+10s+d`. | `shadow_scene_port`:42 |
    | Find a slot from a port | A sim API port tells you its slot and mode. | `slot_of_api_port`:48 |

    ??? note "Details: real outputs (run on 2026-12-23, read-only)"
        ```
        $ python -m robot_body.ports show --slot 0 --distro humble
        real=8200 api=8201 proof=8101 scene=9001 ros_domain=31 proof_domain=41
        $ python -m robot_body.ports show --slot 10 --distro humble
        error: slot must be an int in 0..9, got 10
        $ python -m robot_body.ports show --api-port 8212 --distro humble --field api
        8211
        ```
        The last line is a trap: `--api-port 8212` finds slot 1, but `--mode` defaults to `mujoco`, and the `api` field follows the mode, so it prints the MuJoCo port 8211. Add `--mode issac` to get 8212.

    ??? note "Details: where the slot is written"
        The slot is a profile fact. In `tests/fixtures/profiles/aiworker.yaml` it is `ports: {slot: {value: 1, source: sourced, ref: "robot_body BRIEF.md ports formula (owner, 2026-12-02): this robot is slot 1"}}`. `aiworker_robot/Makefile` says "SG2 and BG2 share ports 8210/9010/8211/9012" on purpose: they never run together.

=== "Real code"

    ```python linenums="5" title="robot_body/ports/slots.py, lines 5-16 (the offsets)"
    --8<-- "robot_body/robot_body/ports/slots.py:5:16"
    ```

    ```python linenums="19" title="robot_body/ports/slots.py, lines 19-54 (valid_slot, ports_for, shadow, reverse)"
    --8<-- "robot_body/robot_body/ports/slots.py:19:54"
    ```

## 2. Checking the plan: `check_clash` and `registry_problems` (`ports/slots.py:57`)

=== "Idea"

    **In one line:** two robots on one slot are a clash, and the formula itself is checked so that no two values ever collide.

    ![From name=slot pairs to a CLASH line](../img/bp-ports-check.svg)

    *Read left to right with the real command `python -m robot_body.ports check --assign a=1 --assign b=1`, which printed `CLASH slot 1 is used by a, b` and exited with 1. With `b=2` it printed nothing and exited with 0. Teal border: the formula test. Orange border: what stops `make`. In the code, the formula test runs first and its problems are joined with the slot problems; the figure shows the reading order. Function names are in the table below.*

    | Rule | What to remember | Where |
    |---|---|---|
    | One slot, one robot | Two robots claiming a slot are reported by name. | `check_clash`:57 |
    | Families may share | Variants of one repo (`ports.family`) may share a slot; one family on two slots is a clash. | `cmd_check`:54 (`ports/__main__.py`) |
    | The formula is tested | Every real, sim, proof, scene and shadow port, and every ROS domain, must be unique and at most 232. | `registry_problems`:73 |
    | Exit code | Any problem prints `CLASH ...` and the exit code is 1, so `make` stops. | `cmd_check`:54 |

    ??? note "Details: real output (run on 2026-12-23)"
        ```
        $ python -m robot_body.ports check --assign a=1 --assign b=1
        CLASH slot 1 is used by a, b          (exit code 1)
        $ python -m robot_body.ports check --assign a=1 --assign b=2
                                              (nothing printed, exit code 0)
        ```

=== "Real code"

    ```python linenums="57" title="robot_body/ports/slots.py, lines 57-100 (check_clash, registry_problems)"
    --8<-- "robot_body/robot_body/ports/slots.py:57:100"
    ```

    ```python linenums="54" title="robot_body/ports/__main__.py, lines 54-71 (cmd_check)"
    --8<-- "robot_body/robot_body/ports/__main__.py:54:71"
    ```

## 3. Stopping only your own sim: `may_terminate` (`ports/owner.py:19`)

=== "Idea"

    **In one line:** the `run` of `mk/sim_ctl.mk` restarts a sim by port, but it stops a process only if the process carries our marker and our one-time token; `make terminate <port>` is the separate, blunt tool.

    ![From a busy port to a restarted sim](../img/bp-ports-stop.svg)

    *Read left to right with port 8212 (the AI Worker sim API port of slot 1, `jazzy`, `issac`). Teal border: the question that decides. Orange border: the two cases where nothing is stopped. The marker has the form `ROBOT_BODY_SIM=<robot>-<distro>`; the names of the code are in the table below.*

    | Rule | What to remember | Where |
    |---|---|---|
    | Marker is an exact word | `ROBOT_BODY_SIM=<robot>-<distro>` must be one whole element of the command line or its environment, never a substring. | `may_terminate`:19 |
    | Token is a secret per launch | `start` writes a random token file and gives it to the sim as `ROBOT_BODY_LAUNCH`. A process that only inherited the marker does not know it. | `sim_ctl.mk`:44 |
    | Foreign or unreadable is left alone | A foreign holder is `refused`; a holder this user cannot read is `unknown owner`, never "free". | `terminate_by_port`:158 |
    | The blunt tool | `make terminate <port>` stops WHATEVER listens there: SIGTERM, wait, then SIGKILL. A port number is required. | `kill_by_port`:300, `robot.mk`:`terminate` |
    | The order of `run` | `terminate` (ours only), then `ensure` the container, then `start`. | `sim_ctl.mk`:31 |

    ??? note "Details: the AI Worker uses the other guard"
        `aiworker_robot` does not run this marker flow. `make -n run SIM=issac ROS_DISTRO=jazzy` there (printed only, 2026-12-23) shows, trimmed:
        ```
        for p in 9012 8212; do ... python3 -m robot_body.ports.owner kill --ask --port $p || { echo "port $p is held by another process: aiworker issac not started (that process is left alone)" >&2; exit 1; }; done
        ```
        This is the *run guard*, `guard_by_port`:276. It describes whoever holds the port and stops it only after a yes (or `YES=1`); with no terminal it kills nothing and exits 1. The marker and token flow above is the generic one of `sim_ctl.mk`; which robot repo uses which flow is not covered here (read from code and from `make -n`).

    ??? note "Details: what this page did not run"
        `terminate` and `kill` signal real processes, so none was run. `make -n` would only print the commands. The rules above are read from code and from `docs/ports.md`; the tests are in `tests/ports/` (**Not run**).

=== "Real code"

    ```python linenums="19" title="robot_body/ports/owner.py, lines 19-34 (may_terminate)"
    --8<-- "robot_body/robot_body/ports/owner.py:19:34"
    ```

    ```python linenums="158" title="robot_body/ports/owner.py, lines 158-176 (terminate_by_port)"
    --8<-- "robot_body/robot_body/ports/owner.py:158:176"
    ```

    ```python linenums="276" title="robot_body/ports/owner.py, lines 276-297 (guard_by_port, the run guard)"
    --8<-- "robot_body/robot_body/ports/owner.py:276:297"
    ```

    ```python linenums="300" title="robot_body/ports/owner.py, lines 300-330 (kill_by_port)"
    --8<-- "robot_body/robot_body/ports/owner.py:300:330"
    ```

    ```make linenums="31" title="robot_body/mk/sim_ctl.mk, lines 31-45 (run = terminate, ensure, start)"
    --8<-- "robot_body/mk/sim_ctl.mk:31:45"
    ```

## 4. The container format: what a robot declares (`mk/container.mk:67`)

=== "Idea"

    **In one line:** a robot repo has no Dockerfile and no compose file; it sets a few `BOX_*` make variables, and `robot_body` builds one image and one container from them.

    ![From a declaration to a running sim](../img/body-container.svg)

    *Read left to right with the AI Worker robot (`aiworker_robot/mk/container.mk`). Teal border: the container, made from one compose file. Orange border: what is refused. Names of the code are in the tables.*

    | Step | What to remember | Where |
    |---|---|---|
    | 1. Declare | `BOX_APT` (apt lists), `BOX_PIP` (pip lists), `BOX_VENV`, `BOX_DATA`, `BOX_ENV`, `BOX_GPU` (default `auto`), `BOX_VOLUME_PREFIX` (default `rb_`). | `container.mk`:68-79 |
    | 2. One image | Built from the single `docker/Dockerfile`. Its label is a hash of the Dockerfile, the apt lists, the base, the UID and the GID. It is built only when absent or different, or with `REBUILD=1`. | `declare_image`:103, `step_image`:244 |
    | 3. One container | Service `sim` of `docker/compose.yml`, host network, plus a GPU overlay when `BOX_GPU` says so. | `compose.yml`:4 |
    | 4. Refuse a changed configuration | The container carries a hash of its configuration. A different hash is refused with `make install RECREATE=1`; nothing recreates it by itself. | `guard_config`:201 |
    | 5. Same venv, any checkout | Code is chosen per `docker exec`, never at creation, so a worktree needs no new container (block 5). | `docs/container_contract.md` |
    | 6. Install only on change | Venvs are filled by `deps.sh` only when the requirement list changed. | `docs/container_contract.md` |

    ??? note "Details: a real declaration (read, not run)"
        This is `aiworker_robot/mk/container.mk`, which says "The image, the compose file and the container script are robot_body's; this file only declares":
        ```make
        SIM_CONTAINER          ?= $(or $(AIWORKER_SIM_CONTAINER),aiworker_$(ROS_DISTRO))
        IMAGE                  ?= aiworker:$(ROS_DISTRO)
        BOX_APT         = sim/docker/ros/common.apt sim/docker/ros/$(ROS_DISTRO).apt
        BOX_VENV        = aiworker_venv
        BOX_VENV_mujoco = mujoco_venv
        BOX_PIP         = sim/requirements/robot.txt
        BOX_PIP_mujoco  = sim/requirements/mujoco.txt
        ```
        `make -n check-deps SIM=mujoco` (run on 2026-12-23) prints these values back as `SIM_CONTAINER="aiworker_humble" IMAGE="aiworker:humble" ... BOX_VENV="aiworker_venv" BOX_PIP="sim/requirements/robot.txt" ... BOX_VENV_mujoco="mujoco_venv"` and ends with `bash .../container.sh deps-mujoco`.

    ??? note "Details: the rules that protect you"
        A robot with its own Dockerfile or compose file fails the card item `run.containers` (`make check-robot`, `docs/container_contract.md`, "Checks"). The user inside the container is `admin` with the host's UID and GID; host UID 0 is refused (`container.sh`:113). Only `$SIM_CONTAINER` is touched. Real docker was not used here (**Not run**).

=== "Real code"

    ```make linenums="67" title="robot_body/mk/container.mk, lines 67-81 (the declaration and its defaults)"
    --8<-- "robot_body/mk/container.mk:67:81"
    ```

    ```make linenums="15" title="aiworker_robot/mk/container.mk, lines 15-27 (one robot's declaration)"
    --8<-- "aiworker_robot/mk/container.mk:15:27"
    ```

    ```bash linenums="103" title="robot_body/mk/sh/container.sh, lines 103-117 (declare_image)"
    --8<-- "robot_body/mk/sh/container.sh:103:117"
    ```

    ```bash linenums="201" title="robot_body/mk/sh/container.sh, lines 201-211 (guard_config)"
    --8<-- "robot_body/mk/sh/container.sh:201:211"
    ```

    ```bash linenums="244" title="robot_body/mk/sh/container.sh, lines 244-262 (step_image)"
    --8<-- "robot_body/mk/sh/container.sh:244:262"
    ```

=== "Config"

    ```yaml linenums="1" title="robot_body/docker/compose.yml, lines 1-39 (the one compose)"
    --8<-- "robot_body/docker/compose.yml:1:39"
    ```

## 5. Mounts and code: one container for every checkout (`mk/container.mk:31`)

=== "Idea"

    **In one line:** the container always mounts the same two folders, and the code of the current checkout is chosen by `docker exec` flags, so a git worktree runs without a new container.

    ![From a checkout to one docker exec](../img/bp-container-mounts.svg)

    *Read left to right with a checkout of `aiworker_robot`. In the `make -n run SIM=issac ROS_DISTRO=jazzy` output the mounts were `/workdir:/media/cwroh-b/ws/workdir /workdir/aiworker_robot:/media/cwroh-b/ws/workdir/aiworker_robot` and the exec words began `docker exec -w /workdir/aiworker_robot -e PYTHONPATH=/workdir/aiworker_robot:/workdir/robot_body:/workdir/robot_agent:/workdir/embodiplan -e SIM_OUT=/workdir/aiworker_robot/sim/out`. Teal border: the mounts, fixed when the container is made. Orange border: what is refused.*

    | Rule | What to remember | Where |
    |---|---|---|
    | Two mounts | `/workdir` (the parent folder, read only by default) and `/workdir/<repo>` (the repo's main checkout, writable). | `SIM_MOUNTS`:36 |
    | Main checkout | Found from `git --git-common-dir`, so a worktree maps to its main checkout. | `BOX_ROBOT_DIR`:34 |
    | Code per exec | `PYTHONPATH` is built for each exec from the checkout and `BOX_CODE` (default `robot_body robot_agent embodiplan`). | `BOX_PYTHONPATH`:54 |
    | Where output goes | Pid files and logs go to the main checkout's `sim/out`, so `status` and `terminate` see the same sim. | `BOX_SIM_OUT`:58 |
    | Words of one exec | `-w`, `PYTHONPATH`, `SIM_OUT` (and the window words for `VIEW=1`). | `BOX_EXEC`:60 |

    ??? note "Details: the one case that surprises people"
        A folder outside the parent folder is refused in one line that names both folders (`container.sh`, "refused: ... is not under BOX_WORKDIR"). The worktree is read only inside the container; everything it writes goes to the main checkout's `sim/out`.

=== "Real code"

    ```make linenums="31" title="robot_body/mk/container.mk, lines 31-60 (mounts, code, exec words)"
    --8<-- "robot_body/mk/container.mk:31:60"
    ```

    ```bash linenums="367" title="robot_body/mk/sh/container.sh, lines 367-383 (step_up)"
    --8<-- "robot_body/mk/sh/container.sh:367:383"
    ```

## 6. Where to extend

- **A new robot's ports:** write `ports: {slot: n}` in its profile, then `python -m robot_body.ports check --robot-file <profile>`.
- **A new sim mode:** add it to `MODE_OFFSET` and to `registry_problems`' check; keep every value unique.
- **A new container need:** a new `BOX_*` word in `container.mk` and the label hash in `config_label`, so a change is noticed (`container.sh`:148).

## Check yourself

1. Robot A is in slot 2 and runs in `jazzy` with the `issac` mode. What is its real-robot port and its sim API port?
2. Why can the real robot's port stay the same for `humble` and `jazzy`, while the scene port changes?
3. `make run` finds a process on its API port that does not carry the marker. What happens?
4. A teammate adds a Dockerfile to a robot repo. Which check fails?
5. You change `BOX_APT` of a robot with a running container. What does `make install` do?

## Sources and status

| Claim | File |
|---|---|
| Slot formulas, offsets, clash check | `robot_body/robot_body/ports/slots.py`, `ports/__main__.py` |
| Stop by port, marker, token | `robot_body/robot_body/ports/owner.py`, `robot_body/mk/sim_ctl.mk`, `robot_body/docs/ports.md` |
| Container declaration and refusals | `robot_body/mk/container.mk`, `robot_body/mk/sh/container.sh`, `robot_body/docker/`, `robot_body/docs/container_contract.md` |
| One robot's declaration | `aiworker_robot/mk/container.mk` |
| Outputs shown | the `ports show` and `ports check` commands, `make -n check-deps SIM=mujoco` and `make -n run SIM=issac ROS_DISTRO=jazzy` (in `aiworker_robot`), run on 2026-12-23 |

**Run:** `ports show`, `ports check`, `make -n check-deps SIM=mujoco`, `make -n run SIM=issac ROS_DISTRO=jazzy` (both `make -n` only print).
**Not run:** `make terminate`, `owner kill`, `make install`, any docker command, any sim. `docs/container_contract.md` says "Seen 2026-12-04" on real docker for most of the format; this page did not check that.

## Answers

??? note "Show answers"
    1. Real `8200 + 10*2 = 8220`; sim API `8201 + 20 + 1 = 8222` (mode offset 1 for `issac`; the distro does not move it).
    2. The real robot is one machine with one API, whatever the ROS release. Scene, proof and ROS domain carry the distro offset so humble and jazzy can run side by side (`ports_for`, `slots.py:38`).
    3. It is a foreign process: `terminate` reports `refused` and leaves it alone; only the `--ask` guard of the run flow offers to stop it, and only on a yes (`docs/ports.md`, "The run guard").
    4. The card item `run.containers` (`make check-robot`) fails a robot with its own Dockerfile or compose file.
    5. The apt list is part of the image hash, and the image hash is part of the container configuration hash. The existing container no longer matches, so `guard_config` refuses with `make install RECREATE=1`; nothing recreates it by itself.

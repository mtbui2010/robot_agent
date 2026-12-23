# Make commands, repo by repo

**Level: Use.** Read [one robot in the simulator](../10-quick-start/one-robot-sim.md) first; this page is a lookup table, not a tutorial.

**In one sentence:** every `make` target of the seven repositories, with its one-line meaning, the variables that change it, the default of each variable, and a mark for the targets that can move a real robot.

## Find it fast

| I look for | Section |
|---|---|
| What a bare `make` prints or runs | [1](#1-what-a-bare-make-does) |
| The nine goals every makekit repo has (`run`, `test`, `ci` ...) | [2](#2-makekit-the-shared-makefile-part) |
| Tests, `quick`, simulated worlds (`run-world`) | [3.1](#31-targets-of-robot_bodymakefile-itself) |
| Run a robot or its simulator, stop a port, mount, trust a dashboard | [3.2](#32-shared-make-fragments-for-robot-repos) |
| Install, `ci`, fork a robot, training images | [4](#4-robot_agent) |
| Start the fleet manager | [5](#5-robot_fleet), [5.1](#51-the-rules-mkfleetmk-gives-to-a-fleet-repo) |
| The dashboard dev server, `deploy` | [6](#6-robotapp) |
| The real AI Worker, its simulators, its ports | [7](#7-aiworker_robot-demo-robot-real-ai-worker-simulators) |
| The five-robot demo fleet | [8](#8-fleet_pangyo7f-demo-fleet-five-simulated-robots) |
| Targets that can move hardware | rows marked **REAL** in 3.2, 5.1, 7, 8 |

Words used in the tables:

| Word | Meaning |
|---|---|
| **REAL** | the target can start, command or stop a real robot (or the real fleet) |
| **ANY PORT** | the target stops whatever process listens on a port, not only our own |
| `file:line` | where the target or default is written; lines are of the repository checkout read for this page |
| "from `make help`" | the description is the `##` text that `make help` prints |

## 1. What a bare `make` does

A real run of `make help` in `aiworker_robot` (trimmed to the target list, from `aiworker_robot/Makefile:73`):

```text
$ make help
  help	show this list
  test	unit tests (no docker, no ROS)
  ...
  container-up	make or start the container aiworker_<distro> (image first)
  check	one-shot test of a sim mode: SIM=<mode>, default mujoco
  mount	show a folder of this machine on the robot PC (reverse sshfs) (asks; NFS_MOUNT_DRY=1 only prints)
```

| Repo | `make` with no goal runs | Source of the help text |
|---|---|---|
| `makekit` | `help` (`makekit/Makefile:2`) | `##` comments |
| `robot_body` | `help` (`robot_body/Makefile:12`) | `##` comments (makekit's `help`, `core.mk:82`) |
| `robot_agent` | `help` (first target, `Makefile:62`) | hand-written `echo` lines |
| `robot_fleet` | `help` (first target, `Makefile:88`) | the first comment block of the Makefile (`awk`) |
| `robotapp` | **not help**: `ensure-env` (first target, `Makefile:59`), which runs `scripts/ensure_env.sh ensure` (read from `make -n`, nothing run) | `make help` prints the header comment (`Makefile:98`) |
| `aiworker_robot` | `help` (`Makefile:2`) | echo lines, then `##` comments |
| `fleet_pangyo7f` | `help` (`robot_fleet/mk/fleet.mk:50`) | the first comment block of `help.mk` |

## 2. makekit (the shared Makefile part)

`makekit` is included by the other repos (`core.mk`); its own `Makefile` has four targets.

| Target | Meaning (from `make help`) | Where | Real robot? |
|---|---|---|---|
| `help` | show this list | `Makefile:7` | no |
| `test` | tests of makekit (they run make on a toy repo and on a generated repo) | `Makefile:10` | no |
| `ci` | what runs before a commit (`ci: test`) | `Makefile:13` | no |
| `new-repo` | create a repo that uses makekit: `make new-repo NAME=x [VARIANTS="a b"] [MODES="m1 m2"] [DEST=path]` | `Makefile:16` | no |

The nine standard goals that `makekit/mk/core.mk` gives to every repo that includes it (`MAKEKIT_ALL_GOALS`, `core.mk:69`). A repo can take only some of them (`MAKEKIT_GOALS`, `core.mk:70`).

![Nine goals from makekit, and a goal whose hook is missing](img/rf-make-goals.svg)

*Teal: the shared part. Orange: a refusal. Read from code: `robot_body/Makefile:35` and `mk/robot.mk:186` include `core.mk`; `robot_agent`, `robot_fleet`, `robotapp` and `fleet_pangyo7f` have no `core.mk` line (checked with `grep`). The refusal text is the real output of `make -n status` in `robot_body`.*

| Goal | Meaning (from `make help`) | Hook the repo sets | Where |
|---|---|---|---|
| `help` | list the targets and the valid MODE / VARIANT / FAMILY values | `HELP_NOTES` | `core.mk:82` |
| `install` | install what the repo needs | `INSTALL_CMD` | `core.mk:105` |
| `run` | start the repo (after the preflight; `AUTO_INSTALL=0` only checks, installs nothing) | `REPO_RUN`, `PREFLIGHT` | `core.mk:110` |
| `terminate` | stop the repo (makekit does not guess) | `REPO_TERMINATE` | `core.mk:120` |
| `status` | show what is running | `REPO_STATUS` | `core.mk:125` |
| `logs` | show the logs | `REPO_LOGS` | `core.mk:130` |
| `check` | one-shot check of the running repo | `REPO_CHECK` | `core.mk:135` |
| `test` | the repo's tests | `TEST_CMD` | `core.mk:140` |
| `ci` | the tests, then `CI_EXTRA` when the repo sets it | `CI_EXTRA` | `core.mk:146` |
| `info` (part `info`) | print the chosen MODE, VARIANT, FAMILY and the makekit in use | `MAKEKIT_PARTS = info` | `mk/parts/info.mk:3` |

A goal whose hook is not set prints `<HOOK> is not set in this repo` and exits 1 (`core.mk:15`). Real output in `robot_body`, which sets no `REPO_STATUS`: `make -n status` prints `echo "REPO_STATUS is not set in this repo: ..."; exit 1`.

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `MODE` | `MODE_DEFAULT`, else the first word of `MODES` | which `mk/<mode>.mk` is included; a wrong value stops make | `core.mk:18-29` |
| `FAMILY` | empty | must be one of `FAMILIES` when given | `core.mk:31-38` |
| `VARIANT` | `VARIANT_DEFAULT` | picks `variants/<name>.yaml`; each key becomes `VARIANT_<key>` | `core.mk:40-61` |
| `AUTO_INSTALL` | `1` | `0`: `make run` only checks, installs nothing | `core.mk:10` |
| `PYTHON` | `python3` | python for makekit's helper scripts | `core.mk:8` |
| `IN` (part `container`) | `auto` | `auto`, `box` or `host`: where `install run terminate status logs check test` run | `mk/parts/container.mk:6` |
| `MAKEKIT_PARTS` | empty | extra fragments; shipped: `info`, `container` | `core.mk:63-65` |
| `MAKEKIT_DIR`, `MAKEKIT_MIN` | found next to the repo; set by the repo | where makekit is, and the oldest version accepted | `robot_body/mk/makekit_find.mk:8` |

## 3. robot_body

### 3.1 Targets of `robot_body/Makefile` itself

`robot_body` is a library, so its own `run` has nothing to start unless `RUN_CMD` is set (`Makefile:58`).

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `help` | list the targets and the valid MODE / VARIANT / FAMILY values | makekit `core.mk:82` | no |
| `install` | `_app_install`: `python -m venv .venv`, then `pip install -e .` when a `pyproject.toml` exists | `Makefile:51` | no |
| `run` | `_app_run`: stops its old process, then starts `RUN_CMD` in the background (log `run/app.log`); with `RUN_CMD` empty it prints `nothing to run yet` | `Makefile:57` | no |
| `terminate` | `_app_terminate`: stops only the pid this Makefile started (checks the start stamp) | `Makefile:64` | no |
| `status`, `logs`, `check` | declared by makekit, but `REPO_STATUS`, `REPO_LOGS`, `REPO_CHECK` are not set: they fail with a message | `core.mk:15` | no |
| `test` | `pytest -q` over `tests` (`CI_JOBS=8` runs it on 8 workers when pytest-xdist exists) | `Makefile:23`, `mk/ci_fast.mk:6` | no |
| `ci` | `ci: test` (then `CI_EXTRA`) | `core.mk:146` | no |
| `quick` | NOT a replacement for `make ci`: lint tests + tests of the changed folders only (`BASE=main`) | `Makefile:43` | no |
| `new-robot` | a new thin robot repo: `make new-robot NAME=<name> [DIR=<parent>] [SLOT=<0..9>] [KIND=mobile]` | `Makefile:76` | no |
| `worlds` | list world files (`WORLD_DIR`, default `worlds`): engine and API port per robot | `mk/multiworld.mk:52` | no |
| `install-world` | box: check the world libraries, pip install missing ones into the member venv: `make install-world IN=box WORLD=<file>` | `mk/multiworld.mk:56` | no |
| `run-world` | stop a running world, `install-world` (box), start the world: `make run-world WORLD=<file> [ENGINE=mujoco\|isaac] [VIEW=1] [RESTART=0]` | `mk/multiworld.mk:65` | no (simulated world; Isaac needs a free GPU) |
| `stop-world` | stop the world that `run-world` started (by pid, checked with its start stamp) | `mk/multiworld.mk:124` | no |
| `status-world` | is the world running, and does each robot port answer: `make status-world [WORLD=<file>]` | `mk/multiworld.mk:135` | no |

Real output of `make -n test` in `robot_body` (shows which python is picked; see the note below the variable table):

```text
IN=auto: host (BOX_CHECK is red)
<conda>/envs/kcare_mujoco/bin/python -c "import pytest" || { ... }; ... -m pytest -q -p no:cacheprovider tests
```

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `PY` | `~/miniforge3/envs/sym/bin/python` if it exists, else `python3` | python for tests and tools | `Makefile:3` |
| `RUN_CMD` | empty | what `make run` starts | `Makefile:4` |
| `RUN_ROOT` | `run` | folder for the pid file and the log | `Makefile:5` |
| `MAKEKIT_MIN` | `0.1.0` | oldest makekit accepted | `Makefile:16` |
| `BOX_SHARED` | `1` when `IN=box`, else `0` | the gate of this repo stays on the host unless set | `Makefile:32` |
| `CI_JOBS` | empty (sequential) | number of pytest-xdist workers | `mk/ci_fast.mk:6` |
| `BASE` | `main` | the git base `make quick` compares with | `Makefile:44` |
| `WORLD_DIR` | `worlds` when it exists, else `.` | folder that `make worlds` scans | `mk/multiworld.mk:5` |
| `WORLD` | `./world.yaml` when it exists | world file of `run-world`, `status-world` | `mk/multiworld.mk:7` |
| `ENGINE` | the file's `world.engine` (mujoco when absent) | `mujoco` or `isaac`; with `IN=box` it must equal the file | `mk/multiworld.mk:74, 88-89`, `multiworld/plan.py:33` |
| `IN` | `auto` | `auto`, `box` or `host`: where the world runs | `mk/multiworld.mk:19` |
| `VIEW` | `0` | `1` opens a viewer window (needs `DISPLAY`) | `mk/multiworld.mk:31` |
| `RESTART` | `1` | `0` refuses when a world already runs | `mk/multiworld.mk:33` |
| `MW_GL` | `egl` | MuJoCo GL backend | `mk/multiworld.mk:22` |
| `DOCKER` | `docker` | container tool | `mk/multiworld.mk:20` |

??? note "Details: which python is `PY`? (two sources disagree)"
    `Makefile:3` prefers the `sym` env, but `mk/multiworld.mk:12-16` replaces `PY` with the `kcare_mujoco` env python when that env exists and `PY` was not given on the command line or in the environment. The `make -n test` output above shows the second one winning. Both read from the code; the sources agree only when you set `PY` yourself.

### 3.2 Shared make fragments for robot repos

A robot repo (for example `aiworker_robot`) includes `robot_body/mk/robot.mk` and so gets the goals below. `make -n` of these needs a robot repo; they are not targets of `robot_body/Makefile`.

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `run`, `status`, `logs` (no `SIM`) | run the repo's `REAL_RUN`, `REAL_STATUS`, `REAL_LOGS`; without that hook make stops with `real robot: no launcher wired yet` | `mk/robot.mk:43, 65-67, 122-124` | **REAL** |
| `run`, `status`, `logs` with `SIM=<mode>` | the simulator of that mode (one of `SIM_MODES`) | `mk/robot.mk:125-145` | no |
| `sim`, `sim-status`, `sim-logs` | the same three with `SIM=$(SIM_DEFAULT)` when `SIM` is not given | `mk/robot.mk:101-103` | no |
| `terminate <port>...`, `sim-terminate` | stop **whatever** listens on those TCP ports; no default port; `PORT=<n>` also works; checks 1..65535; ignores `SIM` | `mk/robot.mk:86-100` | **ANY PORT** (can stop the real robot's process) |
| `run-<mode>`, `terminate-<mode>`, `status-<mode>`, `logs-<mode>` | the shared run flow of a container sim (`SIM_FLOW_MODES`); `terminate-<mode>` only stops what we started | `mk/sim_flow.mk:56-86` | no |
| `check` | one-shot test of a sim mode: `SIM=<mode>`, default mujoco | `mk/sim_flow.mk:94` | no |
| `install` | the sim container and its venvs (`SIM=<mode>`: that sim's too); `USE_CURRENT=1`: into your python | `mk/container.mk:151` | no (downloads) |
| `check-deps` | list what the venvs have and miss; changes nothing | `mk/container.mk:122` | no |
| `simctl-run`, `-terminate`, `-ensure`, `-start`, `-status`, `-logs` | the older container flow: stop ours by port, ensure the container, start the sim | `mk/sim_ctl.mk:28-52` | no |
| `check-robot` | robot card: is anything missing or unexplained? (`REFERENCE=<repo>` adds a comparison) | `mk/card.mk:13` | no |
| `compare-robot` | what the robot `REFERENCE=<repo>` has and this one lacks | `mk/card.mk:18` | no |
| `mount` | show a folder of this machine on the robot PC (reverse sshfs); asks questions; `NFS_MOUNT_DRY=1` only prints | `mk/mount.mk:12` | **REAL** (changes the robot PC) |
| `mount-status` | read-only: is the sshfs mount up? | `mk/mount.mk:15` | reads the robot PC |
| `unmount` | undo `make mount` | `mk/mount.mk:18` | **REAL** (changes the robot PC) |
| `wheels` | fetch the wheels the robot's container lacks (run on a PC with internet) | `mk/wheels.mk:12` | no |
| `api-list` | the API host and the trusted dashboards | `mk/dashboards.mk:60` | no |
| `api-add`, `api-delete` | trust / stop trusting a dashboard: `URL=http://<host>:3007` | `mk/dashboards.mk:63, 66` | changes who may command a robot |
| `api-set` | replace the list (`URL="u1 u2"`) and / or remember the host (`HOST=0.0.0.0\|127.0.0.1`) | `mk/dashboards.mk:69` | changes who may command a robot |
| `admin` | the one other computer that may edit every setting: `make admin <IP> \| none \| (nothing: show)` | `mk/dashboards.mk:57` | changes who may command a robot |
| `check-mujoco` (thin robot) | `make check`: one short motion on this host, no docker | `mk/thin_robot.mk:61` | no |
| `shadow-check` (`SHADOW=mujoco`, `SIM=mujoco`) | refuses before anything starts when the sim's recipe cannot take its own ports | `mk/shadow.mk:111` | no |

??? note "Details: the comment and the code disagree on `api-*`"
    The comment at `mk/robot.mk:155` says `make dashboard-list|add|remove`; the targets in `mk/dashboards.mk` are `api-list`, `api-add`, `api-delete`, `api-set`, `admin`. The code wins: use the `api-*` names.

Variables of the shared fragments:

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `SIM` | empty (= the real robot) | which simulator; must be in `SIM_MODES` or make stops | `mk/robot.mk:46-59` |
| `SIM_MODES` | empty (the robot repo sets it) | valid sims | `mk/robot.mk:16` |
| `SIM_DEFAULT` | `mujoco` | the mode of `make sim` | `mk/robot.mk:17` |
| `ROS_DISTRO` | `humble` (`jazzy` when `SIM=issac`) | ROS 2 release | `mk/robot.mk:24`, `mk/distro.mk:5-8` |
| `ROS_DISTROS` | `humble jazzy` | valid releases | `mk/robot.mk:25` |
| `AUTO_INSTALL` | `1` | `0`: `make run` only checks; nothing is built, created, started, downloaded or installed | `mk/sim_flow.mk:11` |
| `YES` | unset | passed on to the port guard: stop a stranger on the port without asking | `mk/sim_flow.mk:20` |
| `VIEW` | unset | `1` opens the sim window; a real robot never gets it | `mk/sim_flow.mk:49-51`, `mk/robot.mk:112-115` |
| `SHADOW` | empty | `mujoco`: the real robot also runs a MuJoCo shadow; `isaac` is refused | `mk/shadow.mk:9, 16` |
| `SHADOW_GUARD` | `1` | `0`: the shadow only warns about a self-collision | `mk/shadow.mk:10` |
| `RECON` | `0` | `1`: the shadow also checks the surroundings (needs `SHADOW`) | `mk/shadow.mk:20` |
| `RECON_MODE` | `warn` | `warn` or `block` | `mk/shadow.mk:21` |
| `SHADOW_RUN_DIR` | `run/shadow` | pid file and log of the shadow loop | `mk/shadow.mk:61` |
| `DOCKER` | `docker` | container tool; `DOCKER=echo` is a dry test | `mk/container.mk:15` |
| `REBUILD`, `RECREATE` | `0` | rebuild the image / recreate the container | `mk/container.mk:17-18` |
| `USE_CURRENT`, `PYTHON`, `FORCE` | `0`, empty, `0` | install into your own python; conda base and system python refused unless `FORCE=1` | `mk/container.mk:27-29` |
| `BOX_GPU` | `auto` | GPU for the robot's container | `mk/container.mk:78` |
| `BOX_CODE` | `robot_body robot_agent embodiplan` | sibling repos put on `PYTHONPATH` in the container | `mk/container.mk:39` |
| `LOG_LINES` | `100` | lines of `simctl-logs` | `mk/sim_ctl.mk:9` |
| `OMNI_KIT_ACCEPT_EULA` | `YES` | the NVIDIA EULA word for Isaac; `NO` switches it off | `mk/isaac.mk:8` |
| `RUN_VERDICT` | `1` | `0`: no RUNNING / FINISHED / FAILED line after `run` | `mk/run_verdict.mk:63` |
| `RUN_VERDICT_GOALS` | `run sim` | goals that get the verdict line | `mk/run_verdict.mk:64` |
| `REAL_API_HOST_DEFAULT` | `0.0.0.0` | listen address of a REAL robot's API (no login; see the safety note in `mk/dashboards.mk:25-27`) | `mk/dashboards.mk:28` |
| `REAL_ARCH` | `aarch64` | architecture for `make wheels` | `mk/wheels.mk:8` |
| `ROS` | `1` (thin robots) | `0` turns off the sim's ROS side | `mk/thin_robot.mk:10` |

## 4. robot_agent

`robot_agent` is a library installed into a robot's environment. Its `make help` is hand-written (`Makefile:62`). Real output (trimmed):

```text
$ make help
robot_agent -- generic robot runtime (FastAPI + skills + connect layer)
Setup:
  make install                          Editable-install into the ACTIVE python
  ...
  make ci                               lint-core, then test (run before every commit; ~100 s)
```

| Target | Meaning (from `make help`) | Where | Real robot? |
|---|---|---|---|
| `help` | print the list | `Makefile:62` | no |
| `install` | editable install into the active python (`CONDA_ENV=<name>`, `PYTHON=<path>`, `EXTRAS=net,llm`) | `Makefile:193` | no |
| `install-dev` | also install embodiplan + cookiecutter | `Makefile:202` | no |
| `robot` | fork an existing robot package (`NAME=<pkg> FROM=<src_pkg>`) or generate a fresh one from `robot_template` (`NAME=<pkg>`) | `Makefile:217` | no |
| `test` | unit + golden tests (pytest, no ROS / LLM / network) | `Makefile:262` | no |
| `test-smoke` | import smoke check of the installed package | `Makefile:296` | no |
| `lint-core` | fail on robot-specific names in `core`, `interact`, `contract` | `Makefile:277` | no |
| `ci` | `lint-core`, then `test` (~100 s) | `Makefile:293` | no |
| `clean` | remove `__pycache__` and `*.egg-info` | `Makefile:313` | no |
| `build-openpi-train` | docker image `vla-train:openpi` (about 10 GB, 15-20 min) | `Makefile:103` | no (docker, long) |
| `build-lerobot-train` | docker image `vla-train:lerobot` | `Makefile:107` | no (docker, long) |
| `up-openpi-train`, `up-lerobot-train` | start a long-lived training container (`DATA=.. RUNS=..` required; uses all GPUs) | `Makefile:135, 138` | no (GPU) |
| `down-openpi-train`, `down-lerobot-train` | remove that container (`docker rm -f`) | `Makefile:141, 144` | no |

??? note "Details: a typo in `.PHONY`"
    `Makefile:60` has a typo in `.PHONY`: `help` and `build-openpi-train` are glued into one word, `helpbuild-openpi-train`, so `help` is not declared phony. Harmless unless a file named `help` exists.

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `CONDA_ENV` | empty | conda env by name (created if missing) | `Makefile:15` |
| `PYTHON` | empty (the `python3` on `PATH`) | exact interpreter | `Makefile:16` |
| `FORCE` | `0` | allow the conda base env or the system python | `Makefile:17` |
| `ROS_DISTRO` | `humble` | picks the python version of a newly created env | `Makefile:23` |
| `EXTRAS` | `all` | pip extras: `net`, `llm`, `voice` | `Makefile:56` |
| `EMBODIPLAN_DIR` | `../embodiplan` | planner checkout for `install-dev` | `Makefile:58` |
| `TEMPLATE_DIR`, `ROBOTS_DIR` | `../robot_template`, `..` | where `make robot` finds the template and writes the new robot | `Makefile:38-39` |
| `RESET_SITES`, `BLANK_CONFIGS` | `0`, `0` | fork options of `make robot` | `Makefile:46-47` |
| `PORT` | empty | default agent port written into a new robot | `Makefile:48` |
| `LINT_STRICT` | `1` | `0` only reports | `Makefile:276` |
| `TRAIN_IMAGE`, `TRAIN_MEM`, `TRAIN_SHM`, `TRAIN_CACHE` | `vla-train`, `44g`, `8g`, `vla-cache` | training image name, RAM cap, shared memory, weight cache | `Makefile:97, 115-117` |
| `OPENPI_REV`, `LEROBOT_VERSION`, `TORCH_CUDA` | a commit id, `0.6.1`, `cu128` | pinned build arguments | `Makefile:98-100` |

## 5. robot_fleet

Real `make help` (trimmed, from the first comment block of `robot_fleet/Makefile`):

```text
$ make help
  make run [FLEET=symbolic] [CONFIG=fleet.yaml] [PORT=8100] [HOST=127.0.0.1] [RESTART=1]
  make terminate [PORT=8100]    stop the instance `make run` started on $(PORT) (by its pid file only: never by name)
  make install                  make the python env ready (ensure-env): create it when absent, pip install only what is missing
```

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `help` | print the first comment block of the Makefile | `Makefile:88` | no |
| `install` | make the python env ready (`install/ensure_env.sh install`) | `Makefile:91` | no |
| `ensure-env` | same script, `ensure`: reuse or create the env; `run`, `test`, `lint`, `ci` call it unless `AUTO_INSTALL=0` | `Makefile:94` | no |
| `run` | stop the instance this Makefile started, warn about robots that do not answer (never blocks), start the manager in the background, wait until it answers (40 tries of 0.5 s) | `Makefile:111` | **can reach real robots** (the manager approves their motions; a robot without `real: false` counts as real) |
| `terminate` | stop the manager started on `PORT`, by its pid file only | `Makefile:135` | no |
| `status` | running or not, and `GET /fleet/robots` | `Makefile:146` | no |
| `logs` | `tail -n 40 -f run/fleet-<PORT>.log` | `Makefile:151` | no |
| `fleets` | list the presets `demos/fleet.<name>.yaml` and the `# needs:` line of each | `Makefile:102` | no |
| `fleet` | a new fleet repo from questions: `make fleet NAME=<n> [DIR=<parent>] [ANSWERS=<file.yaml>] [REPOS=<folder>]` | `Makefile:98` | no |
| `test` | `pytest -q` over `tests` | `Makefile:154` | no |
| `lint` | architecture lint, `tools/lint_arch.py` | `Makefile:158` | no |
| `ci` | `lint test` | `Makefile:161` | no |
| `api-list` | who may command (file `api.local`) | `Makefile:174` | no |
| `api-add`, `api-delete` | `URL=...` | `Makefile:177, 180` | changes who may command |
| `api-set` | `URL="u1 u2"` and / or `HOST=0.0.0.0\|127.0.0.1` | `Makefile:183` | changes who may command |

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `FLEET` | `symbolic` | preset name when no `fleet.yaml` exists | `Makefile:26` |
| `CONFIG` | `fleet.yaml` when it exists; else `demos/fleet.$(FLEET).yaml` when `FLEET` is on the command line; else an empty `fleet.yaml` is created | the config the manager loads | `Makefile:59-73` |
| `PORT` | `8100` | manager port; pid file `run/.fleet-<PORT>.pid`, log `run/fleet-<PORT>.log` | `Makefile:27, 76-77` |
| `HOST` | the host saved by `make api-set`, else `127.0.0.1` | listen address; `0.0.0.0` is opt-in (the manager has no login) | `Makefile:32` |
| `RESTART` | `1` | `0` leaves a running manager alone | `Makefile:25` |
| `AUTO_INSTALL` | `1` | `0` skips `ensure-env` | `Makefile:24` |
| `RUN_ROOT` | `run` | run folder | `Makefile:34` |
| `VENV` | `.venv` | venv used when conda is absent | `Makefile:35` |
| `ROBOT_AGENT_DIR` | `../robot_agent` when it exists | put on `PYTHONPATH` | `Makefile:36-44` |
| `CONDA_ENV` | `sym` (python 3.12) | shared env; other words: `ENV_PREFIX`, `USE_CURRENT`, `USE_EXISTING`, `FORCE`, `PY` | `install/ensure_env.sh:22-23` |

### 5.1 The rules `mk/fleet.mk` gives to a fleet repo

A fleet repo (`fleet_pangyo7f`) sets variables and includes `robot_fleet/mk/fleet.mk`. Its goals:

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `help` | the first comment block of the last file read (the repo's `help.mk`) | `fleet.mk:82` | no |
| `run SIM=procs` | one simulator process per sim robot (each robot repo's own `make run SIM=mujoco`), then the manager | `fleet.mk:129-130` | no |
| `run SIM=mujoco` | one shared world through robot_body's `run-world`, one brain per sim robot in the box, then the manager | `fleet.mk:126-128` | no |
| `run CONFIRM_REAL=1` | the REAL fleet: only the manager starts (the robots already run); without `CONFIRM_REAL=1` it is refused | `fleet.mk:111-112` | **REAL** |
| `install` | the manager's python and, for `SIM=mujoco`, the brains' libraries in the box | `fleet.mk:90` | no |
| `status`, `logs`, `terminate` | manager state, `tail -f` of its log, stop it by pid file | `fleet.mk:135-141` | no |
| `stop` | `terminate`, then the simulators this file started (`stop SIM=<mode of run>`) | `fleet.mk:144` | no |
| `list`, `add`, `edit ID=x`, `delete ID=x` | change the robots (`ANSWERS=file.yaml`, `YES=1`, `REPOS=dir`) | `fleet.mk:151-161` | no |
| `container-spec` | print the container variables the shared box tool would be given | `mk/container.mk:15` | no |

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `PORT` | `8100` | manager port | `fleet.mk:18` |
| `HOST` | `127.0.0.1` | listen address | `fleet.mk:19` |
| `RUN_ROOT` | `run` | run folder | `fleet.mk:20` |
| `AUTO_INSTALL` | `1` | `0` skips the env check | `fleet.mk:21` |
| `RESTART` | `1` | `0` leaves a running manager alone | `fleet.mk:22` |
| `SIM` | empty = the real fleet | must be `mujoco` or `procs`; the old word `world` is mapped to `mujoco` | `fleet.mk:52-53`, `:38-40` |
| `CONFIRM_REAL` | unset | `1` is needed to start the real fleet | `fleet.mk:111-112` |

## 6. robotapp

Real `make help` (trimmed; it prints the header comment of the Makefile):

```text
$ make help
  make run                 start the dev server on http://localhost:$(PORT) (foreground; Ctrl+C stops it).
  make terminate           stop our dev server on $(PORT)
```

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `ensure-env` | create the node env (conda env `rapp`, `nodejs=20`) and `npm install` when missing; a no-op when `AUTO_INSTALL=0` | `Makefile:57-61` | no |
| `run`, `run-frontend` | stop our previous run on `PORT`, then `next dev -p $(PORT)` in the foreground | `Makefile:69, 78` | the page can command robots you connect it to |
| `install`, `install-frontend` | `ensure_env.sh ensure`; `npm install` only | `Makefile:83, 80` | no |
| `terminate` | stop our dev server on `PORT` | `Makefile:86` | no |
| `status` | pid and HTTP code of the page; a foreign process on the port is reported, never killed | `Makefile:90` | no |
| `logs` | `tail -n 40 -f run/dev-<PORT>.log` | `Makefile:94` | no |
| `help` | print the header | `Makefile:98` | no |
| `build-frontend` | `npm run build` | `Makefile:101` | no |
| `check-deps` | stop when `frontend/node_modules` is missing | `Makefile:109` | no |
| `test-make` | bash-only test of `make run` with a fake conda, node and npm | `Makefile:113` | no |
| `lint`, `typecheck`, `unit`, `smoke` | repo rules, `tsc --noEmit`, node tests, static export build | `Makefile:118, 121, 126, 130` | no |
| `ci` | `test-make lint typecheck unit smoke` | `Makefile:134` | no |
| `gen-types` | refresh `frontend/lib/generated/openapi.json` from a robot_agent checkout | `Makefile:139` | no |
| `deploy` | build, then upload to Cloudflare Pages; needs `CLOUDFLARE_API_TOKEN` in the environment | `Makefile:147` | **public internet** (publishes the site) |
| `deploy-status` | custom domain and SSL status; needs the same token | `Makefile:160` | network call |

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `PORT` | `3007` | dev server port; pid file `.run.<PORT>.pid` marks our process | `Makefile:36` |
| `RESTART` | `1` | `0` does not stop the previous run first | `Makefile:37` |
| `AUTO_INSTALL` | `1` | `0` does not create the env or run `npm install` | `Makefile:38` |
| `FLEET` | `0` | `1`: `make run` gives `next dev` `NEXT_PUBLIC_FLEET_URL` and `NEXT_PUBLIC_FLEET_NAME` | `Makefile:39, 64-67` |
| `FLEET_PORT` | `8100` | fleet manager port on `127.0.0.1` (with `FLEET=1`) | `Makefile:40` |
| `FLEET_NAME` | `fleet` | name shown in the drop-down | `Makefile:41` |
| `ROBOT_AGENT_DIR`, `PYTHON` | `../robot_agent`, `python3` | used by `gen-types` | `Makefile:34-35` |
| `CONDA_ENV` | `rapp` | node env by name; also `ENV_PREFIX`, `USE_EXISTING`, `USE_CURRENT`, `NODE`, `FORCE` | `scripts/ensure_env.sh:20`, header `Makefile:20-25` |

## 7. aiworker_robot (demo robot: real AI Worker + simulators)

Real `make help` prints the lines below (trimmed). The first two echo lines say that `make run` with no `SIM` starts the **real** robot.

```text
make run|status|logs = the REAL robot FFW-SG2 (container aiworker_jazzy, rmw_zenoh_cpp, API 8210, motion service 9010, starts DISARMED; docs/real_robot.md); the simulator: SIM=mujoco|issac or make sim|sim-status|sim-logs
make terminate <port> = stop whatever listens on TCP port <n> (real 8210, mujoco 8211, issac 8212, scene 9011 humble / 9012 jazzy); ...
```

Goals that come from `robot_body/mk/robot.mk` (`run`, `status`, `logs`, `sim*`, `terminate`, `check`, `install`, `check-deps`, `api-*`, `admin`, `check-robot`, `compare-robot`, `mount*`, `wheels`) are in section 3.2 and are not repeated. The repo's own goals:

| Target | Meaning (from `make help`) | Where | Real robot? |
|---|---|---|---|
| `run`, `status`, `logs` (no `SIM`) | the real FFW-SG2: runner picked by facts (container, or this host on the robot PC); starts the API and the motion service DISARMED; installs nothing | `mk/real.mk:73-121` | **REAL** |
| `run`, `status`, `logs` with `SIM=mujoco` or `SIM=issac` | the simulators (`make sim` = MuJoCo) | `Makefile:40, 59`, `mk/mujoco.mk`, `mk/issac.mk` | no |
| `terminate <port>` | e.g. `make terminate 8210 9010` also stops the real robot's two servers | robot_body `mk/robot.mk:86` | **ANY PORT** |
| `test` | unit tests (no docker, no ROS) | `Makefile:104` | no |
| `ci` | what runs before a commit (a missing robot_body is a failure, not a skip) | `Makefile:114` | no |
| `joints-mirror` | the 7 joints of one arm (`J="..."` in deg; `FROM=left\|right`; `UNIT=rad`) mirrored to the other arm | `Makefile:110` | no |
| `container-image` | build the image `aiworker:<distro>` when it is missing or its declaration changed | `mk/container.mk:54` | no |
| `container-up` | make or start the container `aiworker_<distro>` (image first) | `mk/container.mk:56` | no (needed before the real `run`) |
| `venv-aiworker` | container first, then `aiworker_venv` inside it (what plain `make install` does) | `mk/container.mk:58` | no |
| `venv-mujoco`, `venv-issac` | the same as `make install SIM=<mode>` | `mk/container.mk:60` | no |
| `build-mujoco` | the same as `make install SIM=mujoco`: container first, then `mujoco_venv` | `mk/mujoco.mk:61` | no |
| `build-issac` | the same as `make install SIM=issac`: container first, then `issac_venv` (needs `ISSAC_SPEC`) | `mk/issac.mk:62` | no (several GB, GPU later) |
| `fetch-models` | download the ROBOTIS MuJoCo robot models once (needs git and the network) | `mk/mujoco.mk:68` | no |
| `sim-sg2` | the SG2 in MuJoCo on this host, the real motion service on the sim link, DISARMED, loopback only (`PY=<python with mujoco>`, `SG2_PORT=9013`) | `mk/mujoco.mk:58` | no (simulated link) |
| `check-mujoco`, `check-issac` | the one-shots behind `make check SIM=...` | `mk/mujoco.mk:49`, `mk/issac.mk:112` | no |
| `container-check` | check the container | `mk/container.mk:65` | no |
| `declared-robot` | `robot.yaml` with the variant `ROBOT` must load for the backend, or nothing is touched | `mk/mujoco.mk:43` | no |
| `issac-spec`, `ensure-issac`, `stop-issac-view`, `status-issac-view`, `logs-issac-view`, `issac-view-gate` | helpers of the Isaac flow | `mk/issac.mk:67-104` | no |

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `SIM` | empty = the real robot (`make sim*` = `mujoco`) | `mujoco` or `issac` | `mk/common.mk:6`, `Makefile:40` |
| `ROS_DISTRO` | `humble`; `jazzy` for the real robot and for `SIM=issac` | ROS 2 release (the real robot stops on any other) | `mk/common.mk:13-21`, `mk/real.mk:13` |
| `ROBOT` | `ffw_sg2`; `ffw_bg2` when `SIM=issac` | variant of the family (`variants/<ROBOT>.yaml`) | `mk/common.mk:36` |
| `SCENE` | `workbench_pick_place` | MuJoCo scene (Isaac default `shelf_to_cart_box`) | `mk/common.mk:53`, `mk/issac.mk:23` |
| `PORT` | from robot_body's port table: real 8210, mujoco 8211, issac 8212 | API port | `mk/common.mk:57` |
| `ROS_ID` | `RUN_DOMAIN_ID` of the release file (51 humble, 52 jazzy) | ROS domain of the sim container | `mk/common.mk:59`, `sim/docker/ros/*.env` |
| `MOTION` | `1` for `make run SIM=mujoco` | `0` turns joint-state and move serving off | `mk/mujoco.mk:81` |
| `API_HOST` | loopback (only when given on the make line or `env.local.mk`) | `0.0.0.0` opens the API to the network | `mk/mujoco.mk:13` |
| `AUTO_INSTALL` | `1` | `0`: only check | `mk/issac.mk:19` |
| `FETCH_MODELS` | `1` | `0`: `make run` does not download the robot models | `mk/mujoco.mk:65` |
| `CHECK_PORT` | `0` (any free port) | port of the `make check` one-shot | `mk/mujoco.mk:48` |
| `SG2_PORT`, `SG2_SCENE` | `9013`, `sg2/workbench_pick_place` | `make sim-sg2` | `mk/mujoco.mk:55-56` |
| `REAL_SERVICE_PORT` | `9010` | real motion service port | `mk/real.mk:20` |
| `REAL_PROFILE` | `ffw_sg2` | profile of the real robot | `mk/real.mk:24` |
| `REAL_RMW` | `rmw_zenoh_cpp` (from `jazzy.env`) | ROS middleware of the real robot | `mk/real.mk:25` |
| `REAL_DOMAIN_ID` | `30` (from `jazzy.env`) | ROS domain of the real robot | `mk/real.mk:26` |
| `REAL_ZENOH_ENDPOINT` | `tcp/<lab-router-ip>:7447` (this lab's router; `tcp/127.0.0.1:7447` on the robot PC) | Zenoh router | `mk/real.mk:29, 43-47` |
| `DOCKER`, `PY`, `VENV` | `docker`, `python3`, `.venv` | tools | `mk/common.mk:61-63` |
| `ISSAC_SPEC`, `ISSAC_PYTHON`, ... | from robot_body `mk/isaac/pins.env` (jazzy only) | pinned Isaac Lab versions | robot_body `mk/isaac.mk:14-32` |

## 8. fleet_pangyo7f (demo fleet: five simulated robots)

`fleet_pangyo7f/Makefile` only sets variables and includes the rules of section 5.1. Real `make help` prints `help.mk`:

```text
$ make help
Fleet pangyo7f: how to run it (one world at a time: every mode uses the same ports)
  make run SIM=mujoco   one MuJoCo world on the host + the five agents in the box sim_humble;
  make run SIM=isaac OMNI_KIT_ACCEPT_EULA=YES
```

| Target | Meaning | Where | Real robot? |
|---|---|---|---|
| `run SIM=mujoco` | one MuJoCo world on the host + the five agents (brains) in the box `sim_humble`; first stops the Isaac world (`isaac-world-clear`) | `help.mk:2-3`, `Makefile:43-44` | no |
| `run SIM=isaac OMNI_KIT_ACCEPT_EULA=YES` | the Isaac world in the box `sim_jazzy`; needs a free GPU; stops the host MuJoCo world first; `issac` also works | `Makefile:6-11, 29-31` | no (GPU) |
| `run SIM=procs` | one simulator process per robot | `help.mk:6` | no |
| `run CONFIRM_REAL=1` | the REAL fleet: only the manager starts | `help.mk:7` | **REAL** |
| `status`, `logs`, `stop SIM=<mode of run>`, `terminate PORT=8100` | from `fleet.mk` (section 5.1) | `help.mk:8` | no |
| `list`, `add`, `edit ID=x`, `delete ID=x` | change the robots; rewrites `fleet.yaml` and `site/` | `help.mk:9` | no |
| `isaac-world` | stop the host MuJoCo world, start the Isaac world, wait for the robots (Isaac mode only) | `Makefile:34-37` | no (GPU) |
| `isaac-world-stop` | stop the Isaac world | `Makefile:38` | no |
| `isaac-world-clear` | stop the Isaac world in the box (`-`: a machine without the box is fine) | `Makefile:48` | no |
| `mujoco-world-stop` | stop the MuJoCo world on the host | `Makefile:50` | no |

| Variable | Default | Meaning | Where |
|---|---|---|---|
| `FLEET_NAME` | `pangyo7f` | name of the fleet | `Makefile:3` |
| `ROBOT_FLEET_DIR` | `<workdir>/robot_fleet` | path of this machine; change it on another | `Makefile:4` |
| `FLEET_WORLD` | `worlds/five_robots_7f/world.yaml` | the world file | `Makefile:17` |
| `PORT`, `HOST`, `RUN_ROOT`, `RESTART`, `AUTO_INSTALL`, `SIM`, `CONFIRM_REAL` | as in section 5.1 | from `fleet.mk` | `fleet.mk:18-22` |

## Sources and status

- Read from code: every `Makefile` and `mk/*.mk` named in the tables, in the main checkouts (not the `*_wt_*` worktrees).
- Run (read only): `make help` in `makekit`, `robot_body`, `robot_agent`, `robot_fleet`, `robotapp`, `aiworker_robot`, `fleet_pangyo7f`; `make -n status`, `make -n run`, `make -n test` in `robot_body`; `make -n` with no goal in `robotapp`, `robot_agent`, `robot_fleet`, `fleet_pangyo7f`, `makekit` to find the default goal (for `robot_body` and `aiworker_robot` the default goal is read from `.DEFAULT_GOAL := help` in the Makefile).
- **Not run:** `run`, `install`, `terminate`, `deploy`, every target that starts or stops a program, a container, a simulator or a robot.
- Sources that disagree: `Makefile:3` of `robot_body` versus `mk/multiworld.mk:12-16` (which python `PY` is); `mk/robot.mk:155` (`dashboard-*`) versus `mk/dashboards.mk` (`api-*`); `robotapp/Makefile:10` header (`make help` first) versus the real default goal `ensure-env`.

## Check yourself

1. What can `make terminate 8210` stop that `make terminate-mujoco` never would?
2. In `aiworker_robot`, what does `make run` with no `SIM` do, and in which container?
3. Why does a bare `make` in `robotapp` not print help?
4. Which variable stops `make run` from installing anything first?

??? note "Answers"
    1. It stops whatever listens on that port, including the real robot's API and anything foreign (`mk/robot.mk:86-100`); `terminate-<mode>` only stops what the repo started.
    2. It runs the REAL robot FFW-SG2 in the container `aiworker_jazzy`, DISARMED (`make help` text; `mk/real.mk:73-121`).
    3. Its first target is `ensure-env`, which becomes the default goal (`robotapp/Makefile:59`).
    4. `AUTO_INSTALL=0` (`core.mk:10`; it only checks).

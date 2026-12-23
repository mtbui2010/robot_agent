# Glossary

**Level: Use.** Read [Home](../index.md) first. Come back here when a word is new.

**In one sentence:** every term a newcomer meets in the six repositories, one line each, with the page that explains it.

Every term below is used in the code or docs of the repositories. The list grows with the guide: a page that is not written yet is linked by its planned name.

## 1. The repositories

| Term | Meaning | Read more |
|---|---|---|
| `robot_body` | The **body**: robot profile, simulator and real backends, ports, container format, safety limits. Knows nothing about the brain. | [robot_body](../20-robot_body/overview.md) |
| `robot_agent` | The **brain** of one robot: plans, runs skills, checks results, recovers. Has an HTTP API. Holds no robot names. | [robot_agent](../30-robot_agent/overview.md) |
| `robot_fleet` | The **fleet manager** above several `robot_agent` robots. Decides WHO does which goal and WHEN. | [robot_fleet](../40-robot_fleet/overview.md) |
| `robotapp` | The **dashboard**: a Next.js web page for any `robot_agent` or `robot_fleet`. Optional. | [robotapp](../50-robotapp/overview.md) |
| `aiworker_robot` | Demo repo: one robot (ROBOTIS AI Worker), its skills, simulation and VLA training. | [aiworker_robot](../60-demos/aiworker-robot.md) |
| `fleet_pangyo7f` | Demo repo: a fleet of five simulated robots on the Pangyo 7F map. | [fleet_pangyo7f](../60-demos/fleet-pangyo7f.md) |
| `makekit` | A neutral shared Makefile part plus `make new-repo`: every repo gets the same commands (`help install run terminate status logs check test ci`). Knows nothing about robots. | [Repository map](repo-map.md) |
| `embodiplan` | A separate LLM task-planning library. `robot_agent` imports it only in two places (`core/planning/backends/`, `core/planning/action_model.py`). | [robot_agent concepts](../30-robot_agent/concepts.md) |
| robot repo / robot pack | A repo that holds the skills, config and profile of one robot (`aiworker_robot`, `gocart_robot`, `omni_robot`, ...). | [Repository map](repo-map.md) |

## 2. Roles and layers

| Term | Meaning | Read more |
|---|---|---|
| brain | The role of `robot_agent`: it commands the body. | [Home](../index.md) |
| body | The role of `robot_body`: it is the last line of defence and refuses what is outside the profile. | [robot_body](../20-robot_body/overview.md) |
| fleet | Several robots, each with its own brain, under one manager. | [robot_fleet](../40-robot_fleet/overview.md) |
| layer | One level of imports. In `robot_agent`: `contract` <- `engine` <- `options`, with `interact` and `api` above the engine. An upper layer may import a lower one, never the reverse; a lint enforces it. | [robot_agent](../30-robot_agent/overview.md) |
| contract | The small shared types (`SkillSpec`, `SkillResult`, `FailureCode`) at the border between the core and a robot. Pure standard library. | [Contract](../30-robot_agent/internals/contract.md) |
| engine | `robot_agent/core`: planning, safety, run control. It never imports an option. | [Options and engine](../30-robot_agent/internals/options-and-engine.md) |
| option | An optional behaviour of the engine, registered as a module (`OptionSpec`: keys, hooks, order). Not an `if` branch in the loop. | [Options and engine](../30-robot_agent/internals/options-and-engine.md) |
| manifest | The declaration of one robot for the brain: its skills and capabilities. | [robot_agent concepts](../30-robot_agent/concepts.md) |
| `RobotAdapter` | The interface a robot package implements for the brain: `manifest`, `bind`, `observe`, `reconcile`, `health`. | [Contract](../30-robot_agent/internals/contract.md) |

## 3. The body: profile, backends, simulators

| Term | Meaning | Read more |
|---|---|---|
| `RobotProfile` | One checked, read-only description of a robot: joints, limits, named poses, cameras, ports. Built from YAML. | [Profile](../20-robot_body/internals/profile.md) |
| `Fact` | One value in a profile with its origin: `value`, `source` (`sourced` or `assumed`), `ref`. A bare number is refused. | [Profile](../20-robot_body/internals/profile.md) |
| `sourced` / `assumed` | A value read from a document (with a reference), or our own guess (with a note). The rule "never fabricate numbers". | [Profile](../20-robot_body/internals/profile.md) |
| backend | The one class that turns joint commands into motion and returns the joint state. Kinds in `robot_body/backend/`: `SimBackend`, `HardwareBackend`, `FakeBackend`, `SymbolicBackend`. | [Backends](../20-robot_body/internals/backends.md) |
| MuJoCo | A physics simulator. The quickest simulation here; `SIM=mujoco`. | [One robot in simulation](../10-quick-start/one-robot-sim.md) |
| Isaac | NVIDIA Isaac Sim, a second simulator. Needs a GPU. Robot repos spell the switch `SIM=issac` (a historical spelling); `robot_body/ports/slots.py` accepts both `isaac` and `issac`. | [Backends](../20-robot_body/internals/backends.md) |
| symbolic | A backend with no joints and no physics: one abstract arm and gripper (`symbolic_robot`). | [Backends](../20-robot_body/internals/backends.md) |
| real robot | The real hardware (`HardwareBackend`). Reached when no `SIM=` is given in `aiworker_robot`. | [One robot in simulation](../10-quick-start/one-robot-sim.md) |
| unified layer | `robot_body/unified/`: one service and one `robot.yaml` declaration for all robots; it rejects a target over a limit. | [Backends](../20-robot_body/internals/backends.md) |
| slot | A number per robot from which its ports and ROS domain are computed (`robot_body/ports/slots.py`). | [Ports and container](../20-robot_body/internals/ports-and-container.md) |
| world | One MuJoCo (or Isaac) scene holding several robots, described by a `world.yaml`. | [fleet_pangyo7f](../60-demos/fleet-pangyo7f.md) |
| box | The shared simulator container of one ROS release: `sim_humble` or `sim_jazzy`. | [Ports and container](../20-robot_body/internals/ports-and-container.md) |
| humble / jazzy | Two ROS 2 releases; each has its own container and port offset. | [Ports and container](../20-robot_body/internals/ports-and-container.md) |
| DISARMED | The state of the real robot service at start: every move is refused (`rejected`, "disarmed") until an operator arms it. | [One robot in simulation](../10-quick-start/one-robot-sim.md) |
| e-stop | Emergency stop. A latched e-stop refuses the next goal (`FailureCode.ESTOP`). | [Error codes](../80-reference/error-codes.md) |

## 4. The brain: skills, goals, runs

| Term | Meaning | Read more |
|---|---|---|
| skill | One named action a robot can do (`goto`, pick, ...). Described by a `SkillSpec`, called over `POST /skill/<name>`. | [robot_agent concepts](../30-robot_agent/concepts.md) |
| `SkillResult` | What every skill returns: `ok`, `code`, `msg`, `device`, `data`. | [Contract](../30-robot_agent/internals/contract.md) |
| `FailureCode` | The fifteen reasons a skill can fail (`absent`, `blocked`, `estop`, `busy`, ...), the same for every robot. Recovery is keyed on them. | [Contract](../30-robot_agent/internals/contract.md), [Error codes](../80-reference/error-codes.md) |
| goal | In the brain: what you ask for. In the fleet: a typed goal `{type, object, from, to, ...}` that the manager sends to one robot. A text goal looks like `goto::door_front_02`. | [robot_fleet concepts](../40-robot_fleet/concepts.md) |
| plan | An ordered list of steps (brain) or of goals with dependencies (fleet). | [The loop](../30-robot_agent/internals/loop.md) |
| run, `run_id`, `RunRecord` | Every run gets an id and a record; cancel and pause act on the run. | [The loop](../30-robot_agent/internals/loop.md) |
| recovery | What the brain does after a failed step, chosen by the `FailureCode`. | [Recovery](../30-robot_agent/internals/recovery.md) |
| assist loop | The main planning and execution loop of the brain (`core/planning/assist_loop.py`). | [The loop](../30-robot_agent/internals/loop.md) |
| interact | `robot_agent/interact/`: the run manager (one active run per robot), the intent router (what an utterance during a run means) and the dialog (the robot's questions). | [Interact API](../30-robot_agent/internals/interact-api.md) |
| VLA | Vision-language-action policy: a model that turns camera images and a task into chunks of robot actions. Served by `vlaserve`. | [vlaserve](../55-ai-serve/vlaserve.md) |
| STT | Speech to text. The framework calls a Whisper server (`speaches`, port 8000). | [AI serve](../55-ai-serve/overview.md) |
| ONNX | A model file format; `visionserve` runs every model through ONNX Runtime. | [visionserve](../55-ai-serve/visionserve.md) |
| URDF | An XML file that describes a robot as links and joints, with joint limits. The profile copies its limits. | [Robot model](../25-sim-models/robot-model.md) |
| MJCF | The XML model file MuJoCo loads: bodies, joints, meshes, and a scene around the robot. | [MuJoCo](../25-sim-models/mujoco.md) |
| USD | The scene format of Isaac Sim. Here it is built from the MJCF at start, not written by hand. | [Isaac](../25-sim-models/isaac.md) |
| mesh | A 3D surface file (STL here) that gives a robot link its shape in the simulator. | [Robot model](../25-sim-models/robot-model.md) |
| planner | Code that turns a task and the visible objects into a list of steps, by asking an LLM. `embodiplan` has 11. | [The 11 planners](../35-task-planning/algorithms.md) |
| SAGE | The planner `robot_agent` uses by default: sub-goals, a symbolic check of each step, repair of the rest of the plan. | [Inside robot_agent](../35-task-planning/in-robot-agent.md) |
| plan step | One `action` and one `object` (for example `Pick Apple`), from a fixed list of 14 actions. | [Plan format](../35-task-planning/plan-format.md) |
| replan | Making a new plan for the rest of the task after a step failed. | [Inside robot_agent](../35-task-planning/in-robot-agent.md) |
| scene | The MJCF file that puts the robot in a room with a table and objects. | [Add a model and a scene](../25-sim-models/add-model-and-scene.md) |

## 5. The fleet

| Term | Meaning | Read more |
|---|---|---|
| fleet manager | The process `python -m robot_fleet serve`, port 8100 by default. Never moves a robot itself. | [Manager](../40-robot_fleet/internals/manager.md) |
| `fleet.yaml` | The declared data of a fleet: robots, logical places, `exclusive` places, `policy`. | [fleet.yaml](../40-robot_fleet/internals/fleet-yaml.md) |
| spoke | The manager's HTTP/WebSocket client of one robot (`HttpSpoke`; `FakeSpoke` in tests). | [Manager](../40-robot_fleet/internals/manager.md) |
| logical place | A place name (`door_front_02`) that each robot maps to its own map position. The manager never uses coordinates. | [robot_fleet concepts](../40-robot_fleet/concepts.md) |
| exclusive place | A place only one robot may use at a time (a lock). | [fleet.yaml](../40-robot_fleet/internals/fleet-yaml.md) |
| `real` | A robot flag in `fleet.yaml`. A robot that does not say `real: false` is REAL. | [fleet.yaml](../40-robot_fleet/internals/fleet-yaml.md) |
| approval | `policy.approval`: `required` (an operator approves a plan) or `auto`. `auto` is refused when any robot is real. | [fleet.yaml](../40-robot_fleet/internals/fleet-yaml.md) |
| preset / Quick tasks | A saved, hand-written sequence of plans the fleet checks and runs (`presets.json`). | [robot_fleet concepts](../40-robot_fleet/concepts.md) |
| brain (fleet sense) | In `fleet_pangyo7f`, "the five brains" are the five `robot_agent` processes, one per robot, in the box. | [Run the simulated fleet](../10-quick-start/fleet-sim.md) |

## 6. The dashboard

| Term | Meaning | Read more |
|---|---|---|
| dashboard | The `robotapp` page, `http://localhost:3007` in development. | [Open the dashboard](../10-quick-start/dashboard.md) |
| Device panel | The part of the page where you add a robot (name and URL) and choose a robot or a fleet. | [Open the dashboard](../10-quick-start/dashboard.md) |
| Fleet view | What the page shows when a fleet is chosen: robots, state, Stop all. | [robotapp](../50-robotapp/overview.md) |
| OpenAPI | The machine-readable description of an HTTP API. `robotapp` may call only the OpenAPIs of `robot_agent` and `robot_fleet`. | [API clients](../50-robotapp/internals/api-clients.md) |

## 7. Commands and conventions

| Term | Meaning | Read more |
|---|---|---|
| `SIM=` | Which simulator a `make run` uses: `mujoco`, `isaac` / `issac`, `procs` (fleet). In a robot repo an empty `SIM` means the real robot. | [Make commands](../80-reference/make-commands.md) |
| `CONFIRM_REAL=1` | The extra word the fleet needs to start the real fleet. | [Run the simulated fleet](../10-quick-start/fleet-sim.md) |
| `make -n` | A dry run: prints the commands, runs none. | [Make commands](../80-reference/make-commands.md) |
| run verdict | The last line of `make run`: `RUNNING`, `FINISHED` or `FAILED`, decided by asking the service, not hoped for. | [Make commands](../80-reference/make-commands.md) |
| `mk/` | The shared make fragments of a repo (`robot_body/mk/`, `robot_fleet/mk/fleet.mk`) that other repos include. | [Make commands](../80-reference/make-commands.md) |
| `make fleet` | In `robot_fleet`: generates a fleet repo such as `fleet_pangyo7f`. | [robot_fleet](../40-robot_fleet/overview.md) |
| ports | Fixed numbers per service: robot API 8210 (real), 8211 (MuJoCo), manager 8100, dashboard 3007. | [Ports](../80-reference/ports.md) |
| ROS 2 / ROS domain | The robot middleware; a domain id separates robots that share a network. Allowed only under `robot_agent/connect/`. | [Ports and container](../20-robot_body/internals/ports-and-container.md) |

## Words you may expect but will not find

- **FMS** (fleet management system): the word is not used in any of the seven repositories (searched with `grep -w FMS`). The role is called *fleet manager* (`robot_fleet`).

## Check yourself

1. Which repository decides HOW a robot does a step, and which decides WHO does it?
2. What is the difference between `sourced` and `assumed`?
3. A robot repo is started with no `SIM=`. Which robot is it?
4. What does a `FailureCode` replace, and why?
5. Where does the word `DISARMED` come from?

## Sources and status

| Claim | File |
|---|---|
| Roles and repositories | `robot_body/CLAUDE.md`, `robot_agent/CLAUDE.md`, `robot_fleet/CLAUDE.md`, `robotapp/CLAUDE.md`, `makekit/README.md`, `makekit/CLAUDE.md` |
| Types | `robot_agent/robot_agent/contract/types.py` (`FailureCode`:15, `SkillResult`:68, `SkillSpec`:195), `contract/adapter.py:24` (`RobotAdapter`), `core/options/spec.py:79` (`OptionSpec`) |
| Profile | `robot_body/robot_body/profile/schema.py` (`Fact`:17, `RobotProfile`:69) |
| Backends | `robot_body/robot_body/backend/base.py`, `fake.py`, `symbolic.py`, `hardware.py` |
| Slots, `isaac` / `issac` | `robot_body/robot_body/ports/slots.py` (`MODE_OFFSET`) |
| DISARMED | `aiworker_robot/aiworker_robot/real/api.py:5`, `aiworker_robot/docs/real_robot.md:189` |
| Fleet terms | `robot_fleet/docs/SPEC.md` section 2, `robot_fleet/robot_fleet/config.py:65,125` (approval), `models.py:31` (`Goal`), `spoke.py` (`HttpSpoke`), `fakes.py:12` (`FakeSpoke`) |
| Run verdict | `robot_body/mk/run_verdict.mk:1` |

**Run:** only `grep` and `sed` reads. **Not run:** no command of any repository. The VLA line is a guess about the meaning and is marked as such.

<details><summary>Answers</summary>

1. `robot_agent` decides HOW; `robot_fleet` decides WHO (and WHEN).
2. `sourced` is a value read from a document with a reference; `assumed` is a guess with a note saying why.
3. The real robot (for `aiworker_robot`: the FFW-SG2, API port 8210). It starts DISARMED.
4. It replaces a loose `{'isdone', 'msg'}` dict or sentence, so recovery can decide from a code instead of English text.
5. The real robot service in `aiworker_robot` starts with `_armed = False`; `arm()` is the one way to allow motion.

</details>

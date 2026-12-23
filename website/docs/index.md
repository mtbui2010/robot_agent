# Robot Framework Guide

**In one sentence:** a set of repositories that runs the same robot software on a simulator and on a real robot, for one robot or a fleet, and adds a new robot by writing data instead of new code.

![The four layers](00-start-here/img/four-layers.svg)

*Teal border: where the thinking happens. Orange border: the last line of defence.*

| Layer | Job |
|---|---|
| `robotapp` | the dashboard: shows state, asks you to confirm motion (optional) |
| `robot_fleet` | the fleet manager: decides WHO does which goal, and WHEN |
| `robot_agent` | the brain, one per robot: decides HOW (plan, run skills, verify, recover) |
| `robot_body` | the body: robot profile, simulator or real backend, safety limits |
| Robot | a MuJoCo or Isaac simulation, or the real hardware |
| AI serve (beside the layers) | shared AI services the brain calls: `ollama` (language), `visionserve` (vision), `vlaserve` (actions), `speaches` (speech) |

One robot needs only `robot_agent` and `robot_body`. Add `robot_fleet` for several robots and `robotapp` for a dashboard. The AI serve services are needed only for the features that use them (planner, vision, policy, speech): see [AI serve](55-ai-serve/overview.md).

![Who calls the AI services](55-ai-serve/img/ai-serve-where.svg)

## I want to...

| I want to | Go to |
|---|---|
| See it run (simulation only) | [Run one robot in simulation](10-quick-start/one-robot-sim.md) |
| Know which repository is which | [Repository map](00-start-here/repo-map.md) |
| Look up a word | [Glossary](00-start-here/glossary.md) |
| Add a robot or a skill | [Add a robot](70-how-to/add-a-robot.md), [Add a skill](70-how-to/add-a-skill.md) |
| Understand the simulator, the URDF and the 3D models | [Sim and models](25-sim-models/overview.md), [Robot model (URDF)](25-sim-models/robot-model.md) |
| Add a robot model or a simulation scene | [Add a model and a scene](25-sim-models/add-model-and-scene.md) |
| Understand how a task becomes a plan (LLM planners) | [Task planning](35-task-planning/overview.md), [The 11 planners](35-task-planning/algorithms.md) |
| Evaluate a planner or add a new one | [Evaluate and add a planner](35-task-planning/evaluate-add.md) |
| Command a robot from Python | [Control from Python](70-how-to/control-from-python.md) |
| Fix something that broke | [Debug a run](70-how-to/debug.md), [Failure codes](80-reference/error-codes.md) |
| Know the AI services (language, vision, policy, speech) | [AI serve](55-ai-serve/overview.md) |
| Run a vision model or a VLA policy as a service | [visionserve](55-ai-serve/visionserve.md), [vlaserve](55-ai-serve/vlaserve.md) |
| Look up a command or port | [Make commands](80-reference/make-commands.md), [Ports](80-reference/ports.md) |
| Know why it is built this way | [Decisions](90-decisions/index.md) |

## Three ways to control it

| Way | You give | Go to |
|---|---|---|
| Prompt | a sentence ("put the cup on the table") | [One command, end to end](60-demos/data-flow.md) (Prompt lane) |
| Typed command | a skill name and its values | [One command, end to end](60-demos/data-flow.md) (Typed lane), [Control from Python](70-how-to/control-from-python.md) |
| Dashboard (UI) | clicks and a chat box | [Open the dashboard](10-quick-start/dashboard.md) |

![The dashboard on the simulated AI Worker](10-quick-start/img/ui-dashboard-connected.png)

*Real screenshot of the dashboard, 2026-12-23 (simulation).*

Both lanes meet at one point, the **skill call**; after it, the path to the motors is the same.

## Three rules to remember

| Rule | In short |
|---|---|
| Robot facts are data, not code | Names, limits, ports and places live in files. A missing fact means the feature does nothing; it is never guessed. |
| No simulator selected means the real robot | In `aiworker_robot`, `make run` without `SIM=` talks to the real robot, which starts **disarmed**. |
| The body is the last line of defence | No limit means refuse. Backends clip to the profile; the unified layer rejects a target over a limit. |

??? note "Details: a real goal and where each rule comes from"
    A fleet goal is plain text. This one is from the demo fleet (`fleet_pangyo7f/presets.json`): `goto::door_front_02`.

    - `goto` is a motion skill. `door_front_02` is a **logical place**, not a coordinate.
    - The fleet manager sends the goal to a robot. Each robot maps the place to its own map position (`places:` in `fleet.yaml`).
    - The robot's brain turns the goal into steps; the body refuses any command outside the robot's limits.

    Sources: roles in `robot_body/CLAUDE.md`, `robot_fleet/CLAUDE.md`, `robotapp/CLAUDE.md`; "no `SIM` = real, starts disarmed" in `aiworker_robot/Makefile` (`help`) and `aiworker_robot/docs/commands.md`; "missing data does nothing" in `robot_agent/CLAUDE.md` rule 14 and `robot_fleet/CLAUDE.md` rule 2. **Not run:** nothing here was executed.

## How the site is arranged

| Level | For | Where |
|---|---|---|
| **Use** | I want to run it | `overview.md`, Quick start, How-to |
| **Understand** | I want to know how it fits | `concepts.md` and the diagrams |
| **Internals** | I want to know how the code works | `internals/` (each block has an **Idea** tab and a **Real code** tab) |

Every page ends with **Sources and status**: the files it was read from, and what is marked **Not run**. All pages were written by reading the code, `Makefile`s and docs on 2026-12-23; no robot, simulator or server was started. Where a repository's docs and its code disagree, the page says so and follows the code.

??? note "Details: the folders, and how to rebuild this site"
    ```
    framework_site/docs/
    ├── 00-start-here/     Repository map, glossary
    ├── 10-quick-start/    Run something in 10 minutes
    ├── 20-robot_body/     The body: robot profile, simulators, safety limits
    ├── 30-robot_agent/    The brain: planning, skills, running a task
    ├── 40-robot_fleet/    The manager of several robots
    ├── 50-robotapp/       The dashboard
    ├── 60-demos/          aiworker_robot (one robot), fleet_pangyo7f (a fleet)
    ├── 70-how-to/         Add a robot, add a skill, control from Python, debug
    ├── 80-reference/      make commands, ports, config, error codes
    └── 90-decisions/      Why the design is the way it is
    ```

    | Command (in `framework_site`) | What it does |
    |---|---|
    | `make run` | build and serve at `http://127.0.0.1:8780/` (installs MkDocs into `.venv` first if missing) |
    | `make status`, `make logs`, `make terminate` | is it running, its log, stop it |
    | `make ci` | strict build, and check that every embedded code range still matches its source |
    | `make diagrams` | rebuild the SVG diagrams from `tools/diagrams/*.json` (rules from the `make-doc-diagram` skill) |

    `PORT=<n>` changes the port. `make help` lists everything.

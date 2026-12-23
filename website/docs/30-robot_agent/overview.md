# robot_agent: the brain

**Level: Use.** New here? Read [Home](../index.md) first.

**In one sentence:** `robot_agent` takes a goal, makes a checked plan, and runs it on one robot, one skill at a time. It knows no robot by name: a robot package gives it the data.

![Who calls robot_agent](img/agent-where.svg)

*Teal border: this page. A caller sends a goal; robot_agent sends commands to the body.*

## What it does, and what it does not

| It does | It does not |
|---|---|
| Turn a goal into a plan and check the plan | Hold any robot name, language or benchmark |
| Run each step as a skill and check the result | Drive motors itself (that is [robot_body](../20-robot_body/overview.md)) |
| Repair a failed step instead of starting over | Decide which robot does a task (that is [robot_fleet](../40-robot_fleet/overview.md)) |
| Offer an HTTP API, a command line and a Python interface | Show a screen (that is [robotapp](../50-robotapp/overview.md)) |

## Start here

| I want to | Go to |
|---|---|
| Run it once in simulation | [Run one robot in simulation](../10-quick-start/one-robot-sim.md) |
| Understand the layers and options | [Concepts](concepts.md) |
| See how a run works step by step | [The closed loop](internals/loop.md) |
| Add a skill | [Add a skill](../70-how-to/add-a-skill.md) |
| Command a running robot from Python | [Control from Python](../70-how-to/control-from-python.md) |
| Know what a failure code means | [Failure codes](../80-reference/error-codes.md) |

Three ways to use it, one start-up code (`runtime.py`): the HTTP API (`app_factory.py`), the command line (`cli.py`, `<robot_package> <skill>::<inputs>`), or Python (import the skills and call them, or send HTTP calls from a script: see [Control from Python](../70-how-to/control-from-python.md)).

**Which loop runs.** The closed loop runs only when a planner is chosen, `plan_only` is set, or `ROBOT_AGENT_CLOSED_LOOP=1` is set (`core/unified_agent.py:405-411`). Otherwise the older open-loop path in `unified_agent.py` runs.

## Where in the code

| Folder | What is there | Page |
|---|---|---|
| `robot_agent/contract/` | shared types: `SkillSpec`, `SkillResult`, `FailureCode` | [SkillResult and FailureCode](internals/contract.md) |
| `robot_agent/core/` | planning, safety, run control, skill registry | [The closed loop](internals/loop.md) |
| `robot_agent/options/` | switchable behaviours, one file each | [Options and engine](internals/options-and-engine.md) |
| `robot_agent/interact/`, `api/` | dialog, run manager, HTTP and WebSocket | [Interact and API](internals/interact-api.md) |
| `core/config_layers.py`, `config_manager.py` | skill settings: common file plus site file | [Common and site config](internals/config-layers.md) |
| `robot_agent/connect/` | transport to ROS and other devices | not covered yet |
| `tools/lint_arch.py` | the layer and size check | [Concepts](concepts.md) |

## Sources and status

Written from `robot_agent/README.md`, `docs/architecture.md`, `CLAUDE.md` rules 1, 2, 11, 13, 14, and `core/unified_agent.py:405-411`. **Not run:** `make ci` and `make lint-core`. The README layout may be older than the code (it mentions about 4.2 K lines in 26 files; the repository now holds hundreds of Python files).

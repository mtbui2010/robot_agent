# ADR-0002: `contract` imports nothing, and layers point one way

**Decision:** in `robot_agent`, the `contract` layer imports nothing from the layers above it. Everything about one robot crosses that one boundary.

**Status:** accepted; two known exceptions sit in a baseline. **Date:** `contract` docs 2026-10-30; layer lint and rules 13-15 2026-11-09 (commit dates). **Repos:** `robot_agent` (also read by `robot_fleet`, `robot_body`).

![Contract imports nothing; two lazy imports are known breaks](img/adr2-contract.svg)

*Arrows mean "imports". Real example: the robot package fills `SkillResult`; the engine calls `load_adapter(robot_pkg)`. Orange: the two imports the rule still allows.*

| Part | In short |
|---|---|
| **Context** | `robot_agent` serves several robots, so everything about one robot must cross one boundary (`robot_agent/docs/contract.md:3-5`).<br>A robot name in the core "breaks every other robot" (`docs/rules.md:16-18`). |
| **Decision** | Layers: `contract` <- engine (`core`) <- options <- (`interact`, `api`) (`robot_agent/CLAUDE.md:20`).<br>`"contract": []` in `robot_agent/tools/arch_rules.json:11`.<br>The package is stdlib plus pyyaml; "importing it starts nothing" (`docs/contract.md:15-16`; `contract/__init__.py:3`).<br>The core never imports a robot by name; it calls `load_adapter(robot_pkg)` (`docs/contract.md:18-20`). |
| **Consequences** | `python tools/lint_arch.py` (also run by `make test`) fails on a new violation. Old ones sit in a baseline that "may only shrink" (`docs/architecture.md:35`, `:42`).<br>`robot_fleet` may import only `robot_agent.contract` (see [ADR-0004](adr-0004-fleet-manager-above-robot-agent.md)).<br>ROS types live only under `connect/`; the neutral port is `contract.bus` (`CLAUDE.md:23`). |
| **Alternatives** | Not stated as a list of options. The only contrast is the state before: the loop had 66 option keys read in 67 branches (`docs/rules.md:144`). |

!!! note "The code does not fully meet the rule"
    The baseline lists two `contract -> core` imports (`robot_agent/tools/arch_baseline.json:3-4`). Read from code: `contract/legacy_adapter.py:140` and `contract/manifest.py:551` import the engine inside a function. The plan to remove them is at `docs/architecture.md:56`.

??? note "Details: the stated reasons, and two other notes"
    Short "Why" lines in `robot_agent/docs/rules.md`:

    - One-way imports: "a lower layer must be testable and replaceable without the layers above it" (line 26).
    - Contract types at the boundary: "one typed contract is what lets a new robot plug in without core edits" (line 103).
    - Options: "a hook table in the engine is reviewable, a web of imports between options is not" (lines 121-122).

    Rule 2 (`CLAUDE.md:9`) still uses older layer names (`model`, `plan` / `execute`). Rule 13 (`CLAUDE.md:20`) and `arch_rules.json:9-17` use `engine` and `options`; trust those. The baseline also holds two `core.run_control -> interact` imports (`arch_baseline.json:5-6`).

## Evidence

| What | Where |
|---|---|
| Rule text and reasons | `robot_agent/docs/rules.md:20-26`, `:96-103`, `:113-122`, `:150-155` |
| Allowed imports per layer | `robot_agent/tools/arch_rules.json:9-17` |
| Layer table and baseline | `robot_agent/docs/architecture.md:14-20`, `:50-58` |
| Contract page | `robot_agent/docs/contract.md:1-20` |
| History (`robot_agent`) | `32c16a8` (2026-10-30, `docs/contract.md`); `297a28e` and `fc9daca` (2026-11-09, lint and rules 13-15) |

Next: [ADR-0003](adr-0003-facts-sourced-or-assumed.md). Back to the [index](index.md).

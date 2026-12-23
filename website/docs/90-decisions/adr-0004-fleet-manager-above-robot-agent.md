# ADR-0004: A fleet manager sits above `robot_agent` and talks to it over HTTP

**Decision:** a fleet manager decides WHO does which goal and WHEN, with rules and no LLM. Each robot (one `robot_agent` process) decides HOW. The manager never imports the engine.

**Status:** accepted as a DEMO design (`SPEC.md` says "Status: DEMO"). **Date:** 2026-11-21 ("Decided by the owner", `robot_fleet/docs/SPEC.md:3`; first commit `f75f02a` the same day). **Repos:** `robot_fleet`, `robot_agent`, `robotapp`, `fleet_pangyo7f`.

![The manager picks who and when; the robot plans how](img/adr4-fleet-above.svg)

*Real example: a goal arrives from the Fleet tab. The manager picks a robot; that robot's `robot_agent` plans the steps. Orange: the import the lint refuses.*

| Part | In short |
|---|---|
| **Context** | Several robots share one real space but have different maps (`robot_fleet/docs/SPEC.md:15`).<br>Someone must assign goals without re-planning what each robot plans itself. First commit: "The fleet manager decides who does which goal and when; each robot_agent robot decides how" (`f75f02a`). |
| **Decision** | "Two-tier design A" (`SPEC.md:3`; `robot_fleet/CLAUDE.md:3`).<br>One robot per `robot_agent` process: "the process is the robot", no fleet-level `robot_id` (`robot_agent/docs/fleet_seams.md:3`, `:159-160`).<br>Unit of dispatch is a typed goal. A started goal is never reassigned. Stop means stop in place, all robots in parallel (`SPEC.md:3`, `:60`; `CLAUDE.md:9`).<br>Imports only `robot_agent.contract`; talks over HTTP and WebSocket (`CLAUDE.md:6`; `tools/lint_arch.py:15-16`).<br>Logical place names, never coordinates (`SPEC.md:15`, `:33`). |
| **Consequences** | A robot that does not declare `real` is REAL: `RobotCfg.real` defaults to true (`robot_fleet/robot_fleet/config.py:41`). Its motion needs the operator's approval first (`CLAUDE.md:8`). `approval: auto` is refused while any robot is real (`config.py:125-126`).<br>The robot side must offer extra routes ("seams") and keep old clients working (`fleet_seams.md:3-7`).<br>`robotapp` reaches the fleet through its own client file (see [ADR-0005](adr-0005-dashboard-uses-only-openapi.md)). |
| **Alternatives** | `SPEC.md:3` says "design A", so other designs existed. They and the reasons for choosing A are **not found in the repository**. Marked gap. |

??? note "Details: why the reasoning for design A is missing"
    `SPEC.md:3` points to research and red-team notes in `docs/proposals/multi_robot_orchestration.md` of `robot_agent`, "uncommitted there". That file is not in the main folder (`ls robot_agent/docs/proposals` shows other files only). The fleet's own site says it did not read them (`robot_fleet/website/docs/reference/known-limits.md:54`).

??? note "Details: how strong are the safety claims?"
    The fleet's safety claims are only as strong as what the robot guarantees. `robot_fleet/docs/safety_assumptions.md` lists 12 claims and counts 7 rows as NOT CHECKED in its own text. Nothing was run on a real robot.

## Evidence

| What | Where |
|---|---|
| Decision record | `robot_fleet/docs/SPEC.md:3`; commit `f75f02a` in `robot_fleet` (2026-11-21) |
| Rules 1-4 | `robot_fleet/CLAUDE.md:6-9` |
| One robot per process | `robot_agent/docs/fleet_seams.md:3`, `:159-160` |
| Import limit enforced | `robot_fleet/tools/lint_arch.py:15-16` |
| Real by default | `robot_fleet/robot_fleet/config.py:41`, `:125-126` |

Next: [ADR-0005](adr-0005-dashboard-uses-only-openapi.md). Back to the [index](index.md).

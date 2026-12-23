# Decisions (ADR index)

**Level: Understand.** Read [Home](../index.md) first.

**In one sentence:** the design choices that shape the framework, one short page each, with the file, line or commit they come from.

![Where each decision sits on the framework](img/adr-map.svg)

*Teal: the body, which carries two decisions. Each block names the ADR that shapes it.*

## 1. The eight decisions

ADR means "architecture decision record". Each page has the same parts: Decision, a small diagram, Context, Consequences, Alternatives, Evidence.

| No. | Decision | Status | Date (source) | Repos touched |
|---|---|---|---|---|
| [0001](adr-0001-body-never-imports-brain.md) | The body is its own repo and never imports the brain | accepted, lint-tested | 2026-12-02 (commits), note 2026-12-03 | `robot_body`, `robot_agent` |
| [0002](adr-0002-contract-imports-nothing.md) | `contract` imports nothing; layers point one way | accepted, 2 known exceptions | 2026-10-30 / 2026-11-09 (commits) | `robot_agent`, `robot_fleet` |
| [0003](adr-0003-facts-sourced-or-assumed.md) | Every robot fact is `sourced` or `assumed` | accepted, checked in `robot_body` and `robot_fleet` | 2026-12-02 (commit) | `robot_body`, `robot_agent`, `robot_fleet` |
| [0004](adr-0004-fleet-manager-above-robot-agent.md) | A fleet manager sits above `robot_agent` | accepted as DEMO design | 2026-11-21 (stated) | `robot_fleet`, `robot_agent` |
| [0005](adr-0005-dashboard-uses-only-openapi.md) | The dashboard uses only the two OpenAPIs | accepted, break list open | 2026-10-30 / 2026-11-21 (commits) | `robotapp` |
| [0006](adr-0006-makekit-same-commands.md) | `makekit` gives repos the same commands | accepted, partly adopted | 2026-12-08 (commits) | `makekit`, `robot_body` |
| [0007](adr-0007-real-robot-starts-disarmed.md) | A real robot starts DISARMED; no `SIM` means real | accepted, not run on a robot | 2026-12-02 (commits) | `robot_body`, `aiworker_robot` |
| [0008](adr-0008-over-limit-is-rejected-body-is-last-defence.md) | Over a limit is rejected; the body is the last defence | accepted, 2 rule texts out of date | 2026-12-03 (stated) | `robot_body`, `aiworker_robot` |

## 2. How the pages were written

| Rule | Meaning |
|---|---|
| Evidence | Every decision cites a `file:line` or a commit hash. Lines were read on the day of writing and may move later. |
| No invented reason | Where a repository states a rule but not why, the page says "the repository states the rule but not the reason". |
| Dates | Copied from the source. "(commits)" is the day of the first commit, not a recorded decision day. "(stated)" is a date written in the source: "Decided by the owner (2026-11-21)" (`robot_fleet/docs/SPEC.md:3`); "Owner's rules (2026-12-03)" (`robot_body/docs/design_rules.md:3`). |

## 3. Where the code and the written rule disagree

Found while writing. The code is trusted.

| Written rule | What the code or a later change says | ADR |
|---|---|---|
| `robot_agent` rule 2: layers point one way, `contract` imports nothing above it | Two lazy imports `contract -> core` sit in a baseline (`legacy_adapter.py:140`, `manifest.py:551`) | 0002 |
| Every repo has the same commands (`robot_fleet/CLAUDE.md:15`) | Only `robot_body` and the robot repos include `makekit`; `robot_agent` has no `run` target | 0006 |
| R3 "never clipped" (`design_rules.md:10`) | The hardware backend still clips each step; `unified/` rejects | 0008 |
| "Services listen on 127.0.0.1" (`robot_body/CLAUDE.md:25`) | A real robot's API listens on 0.0.0.0 by default since 2026-12-22 | 0008 |

## 4. Where the reason is missing (marked gaps)

| Gap | ADR |
|---|---|
| Why the body is a separate repository from `robot_agent` | 0001 |
| The other designs weighed against "design A", and the notes that hold them: the file named in `SPEC.md:3` is not in any main folder | 0004 |
| Why no `SIM` means the real robot | 0007 |
| Why rejection is preferred to clipping, beyond "not silent" | 0008 |

## 5. Check yourself

1. Which repo may import `robot_agent.contract`, and what may it never import?
2. A robot has no `real:` line in `fleet.yaml`. Is it simulated or real?
3. `make run` on a real SG2, no `SIM`. Can the arm move right after start?

??? success "Answers"
    1. `robot_fleet` (and the robot repos). It may not import the engine or `embodiplan` (ADR-0004; `robot_fleet/tools/lint_arch.py:15`).
    2. Real. `RobotCfg.real` defaults to true (`robot_fleet/robot_fleet/config.py:41`). ADR-0004.
    3. No. The motion service starts DISARMED and refuses moves until a person presses Arm (`aiworker_robot/docs/real_robot.md:10-11`). ADR-0007.

## Sources and status

Written by reading `CLAUDE.md`, `docs/rules.md`, `docs/design_rules.md`, `docs/SPEC.md`, changelogs, Makefiles, lint code and `git log` / `git show` (read only) of `robot_body`, `robot_agent`, `robot_fleet`, `robotapp`, `makekit`, `aiworker_robot`. **Not run:** no test, lint, make target or server was started.
Not covered: no ADR for `fleet_pangyo7f` (it has no `CLAUDE.md`), and none for `robot_body` shadow mode or `SIM_RATE`.

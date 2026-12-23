# ADR-0003: Every robot fact says where it came from (`sourced` or `assumed`)

**Decision:** a robot fact is data, never code, and it carries a label: `sourced` (with a file:line or URL) or `assumed` (with a note). A value with no label is refused. A value that is unknown stays off.

**Status:** accepted; checked in `robot_body` and `robot_fleet`, by lint and review elsewhere. **Date:** 2026-12-02 (profile schema commit `5a286bf`); vendor-first rule 2026-12-09. **Repos:** `robot_body`, `robot_agent`, `robot_fleet`, `aiworker_robot`.

![A fact is checked for its label before it is used](img/adr3-facts.svg)

*Real example: the SG2 finger angles are `assumed`, so a gripper command is refused on the real link. Orange blocks: refusals.*

| Part | In short |
|---|---|
| **Context** | One code base serves many robots; a value written in code is "silently wrong for all but one of them" (`robot_agent/docs/rules.md:133`).<br>On the SG2 a wrong guess cost real time: a `/cmd_vel` message type "was guessed" (`robot_body/docs/vendor_first.md:3-8`). |
| **Decision** | Each value is a `Fact` with `value`, `source`, `ref` (`robot_body/robot_body/profile/schema.py:17-22`).<br>`source` is `sourced` (ref = `file:line` or URL) or `assumed` (ref = note). No other origin (`schema.py:7`; `robot_body/docs/profile.md:9-10`).<br>`value: null` means unknown: "the feature stays off, never guessed" (`schema.py:18`).<br>The checker refuses a fact with no source, an unknown source or no ref (`profile/check.py:59-69`). |
| **Consequences** | The real-robot backend refuses an `assumed` limit unless `allow_assumed_limits: true`, and refuses a missing limit (`backend/safety.py:18-25`; `profile.md:23`).<br>On the SG2, assumed finger angles reject gripper commands on the real link (`aiworker_robot/docs/real_robot.md:192`).<br>An invented speed or step stays `assumed` until `sourced` or measured (`vendor_first.md:12-13`; R15, `design_rules.md:21`).<br>Cost: every new robot needs a ref or note per value. |
| **Alternatives** | The repositories list no rejected options. The state to avoid: "Never fabricate numbers" (`robot_body/CLAUDE.md:33`) and, for `robotapp`, bundled data that "is right for one robot only and goes stale" (`robotapp/docs/rules.md:30`). |

??? note "Details: the same rule in the brain and the fleet"
    The rule is also written for `robot_agent` and `robot_fleet`: facts are data labelled `sourced` / `assumed`, and "missing data = the feature does nothing" (`robot_agent/CLAUDE.md:21`; `robot_fleet/CLAUDE.md:7`). `fleet.yaml` without `source:` or `assumed: true` is refused (`robot_fleet/robot_fleet/config.py:33-34`, `:169-170`).

    In `robot_agent` the label is a convention, not a typed class like `Fact`. Its check is lint plus review (`robot_agent/docs/rules.md:124-133`). Read from the text: no checker was found by name.

??? note "Details: the comments in the checker"
    In `check.py:59-69` a bare value "could be invented", and "the origin must be traceable". That is the stated reason for the label.

## Evidence

| What | Where |
|---|---|
| Rule | `robot_body/CLAUDE.md:33`; `robot_agent/CLAUDE.md:21`; `robot_fleet/CLAUDE.md:7` |
| Type and checker | `robot_body/robot_body/profile/schema.py:7`, `:17-22`; `profile/check.py:59-69` |
| Use in safety | `robot_body/robot_body/backend/safety.py:18-25` |
| Reason lines | `robot_agent/docs/rules.md:133`; `robot_body/docs/vendor_first.md:3-8` |
| History | commit `5a286bf` in `robot_body` (profile schema, 2026-12-02) |

Next: [ADR-0004](adr-0004-fleet-manager-above-robot-agent.md). Back to the [index](index.md).

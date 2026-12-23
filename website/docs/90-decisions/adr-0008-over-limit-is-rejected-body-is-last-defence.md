# ADR-0008: The body is the last line of defence: no limit means refuse, over a limit is rejected

**Decision:** the body refuses a command that has no limit, and the unified API rejects a target over a limit instead of clipping it silently.

**Status:** accepted; two parts of the written rules disagree with later changes (see the notes below). **Date:** 2026-12-03 ("Owner's rules (2026-12-03)", `robot_body/docs/design_rules.md:3`). **Repos:** `robot_body`, `aiworker_robot`.

![A target is checked against its limit: reject, refuse or clip](img/adr8-last-defence.svg)

*Real example: a joint target past a profile limit gets `rejected` / `unreachable` and nothing is sent (`unified/checks.py:40-42`). Orange: refusals.*

| Part | In short |
|---|---|
| **Context** | The same over-limit command was clipped in one place and refused in another, even inside one robot: arm refused, lift and head clipped (`robot_body/docs/uniform_behaviour_proposal.md:23-24`).<br>The safety layer existed only for the hardware backend, not the sim (`:25`).<br>The note proposes "refuse, not silently clip" for every arm, lift, head and base (`:82`, in Vietnamese) and the safety layer in the sim too (`:88`, in Vietnamese). |
| **Decision** | "Body is the last line of defence: no limit => refuse; the backends clip to the profile, `unified/` REJECTS an over-limit target" (`robot_body/CLAUDE.md:22`).<br>R3: "over limit is rejected, never clipped" (`design_rules.md:10`). Status `rejected`, code `unreachable`, nothing sent, slack 0.002 rad (`robot_body/docs/contract.md:51`; `unified/checks.py:14`, `:40-42`).<br>A missing, non-finite or (unless allowed) assumed limit is refused (`backend/safety.py:18-25`; see [ADR-0003](adr-0003-facts-sourced-or-assumed.md)).<br>"Loosening needs the OWNER"; tightening is free (`CLAUDE.md:23`).<br>Commanding services listen on 127.0.0.1 by default (`CLAUDE.md:25`; R12, `design_rules.md:19`). |
| **Consequences** | Two layers, two behaviours (first note).<br>Loopback is no longer the default for a real robot (second note).<br>Tests of this layer never connect to a real robot (`CLAUDE.md:34`). |
| **Alternatives** | Silent clipping everywhere: the state before, listed as a defect in the note (`uniform_behaviour_proposal.md:23`).<br>Why rejection beats clipping beyond "not silent": **the repository states the rule but not a longer reason.** |

!!! note "Written rule and code disagree (1): R3 says never clipped"
    `unified/` rejects. The hardware backend still clips each step toward the target, from the measured position (`robot_body/docs/hardware.md:18`, `:28-29`). On the SG2 the clipped step is sent and the result is `aborted` / `software` "step limited", never a false success. A target past a profile limit is `rejected` / `unreachable` (`aiworker_robot/docs/real_robot.md:191`, `:194`). R3 as written in one line hides this split; `CLAUDE.md:22` states it.

!!! note "Written rule and code disagree (2): loopback"
    `CLAUDE.md:25` and R12 still say 127.0.0.1. Since 2026-12-22 a real robot's API listens on 0.0.0.0 unless set to 127.0.0.1; "No login: trusted networks only" (`robot_body/CHANGELOG.md:14-17`). The code agrees (`robot_body/mk/dashboards.mk:28-30`). Trust the code and the changelog. `robot_fleet` keeps 127.0.0.1 "on purpose" because it can approve real motion (`robot_fleet/CLAUDE.md:15`).

## Evidence

| What | Where |
|---|---|
| Rule | `robot_body/CLAUDE.md:22-25`; `docs/design_rules.md:10`, `:19` |
| Reject path | `robot_body/docs/contract.md:44-51`; `robot_body/robot_body/unified/checks.py:14`, `:40-42` |
| Clip path | `robot_body/docs/hardware.md:18`, `:28-29`; `aiworker_robot/docs/real_robot.md:191` |
| Missing limit | `robot_body/robot_body/backend/safety.py:20-21` |
| Open API default | `robot_body/CHANGELOG.md:14-17`; `mk/dashboards.mk:28-30`; commit `65f852f` in `robot_body` (2026-12-22) |

Back to the [index](index.md).

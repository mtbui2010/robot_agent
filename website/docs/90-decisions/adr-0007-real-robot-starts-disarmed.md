# ADR-0007: A real robot starts DISARMED, and "no `SIM`" means the real robot

**Decision:** the real motion service starts DISARMED and refuses every move until a person presses Arm. In `aiworker_robot`, `make run` without `SIM` means the real robot.

!!! warning "Not run on a real robot"
    The code is tested on fakes only. "Nothing here has been run against the robot" (`aiworker_robot/docs/real_robot.md:6-7`).

**Status:** accepted. **Date:** 2026-12-02 (commits `d5f0247`, `6e84daa` in `robot_body`; `96f3a24` in `aiworker_robot`). **Repos:** `robot_body`, `aiworker_robot`, `robot_fleet`, `robotapp`.

![Start disarmed, wait for a person, then move one clipped step](img/adr7-disarmed.svg)

*Real example: the SG2 robot, motion service on port 9010 (`aiworker_robot/Makefile:74`). Orange: the move that is refused before Arm.*

| Part | In short |
|---|---|
| **Context** | The real motion service and the simulator share one HTTP protocol, so one command can reach either (`aiworker_robot/CHANGELOG.md:563-564`).<br>A real arm that moves on start is a physical risk. ROBOTIS says "Starting robot bringup will cause the robot to move". The remote E-STOP "was reported broken" when the page was written (`real_robot.md:10-14`). |
| **Decision** | The hardware backend "starts disarmed; clips every target; a silent link disarms; estop is latched" (`robot_body/robot_body/backend/hardware.py:14`). Every command is refused ("disarmed") until `arm()` (`robot_body/docs/hardware.md:17`).<br>`make run` on a real robot never moves it (`real_robot.md:10-11`; `aiworker_robot/Makefile:74`).<br>`make run`, `status`, `logs` without `SIM` is the real robot; the simulator needs `SIM=mujoco` or `SIM=issac`, or `make sim`. `ROS_DISTRO` "no longer implies a sim" (`aiworker_robot/CLAUDE.md:10`; `docs/commands.md:17`). |
| **Consequences** | Arm is refused while e-stopped, link down or state stale. Nothing re-arms by itself after the watchdog trips. The e-stop latch is saved in a file; only `POST /estop/clear` releases it, and it does not arm (`real_robot.md:190`, `:195`, `:198`).<br>Same posture upstream: `robot_fleet` treats a robot as REAL unless it says `real: false` (`robot_fleet/CLAUDE.md:8`); `robotapp` asks before motion on real robots (`robotapp/CLAUDE.md:15`).<br>Cost: someone must press Arm. |
| **Alternatives** | Not listed. For "no `SIM` = real": **the repository states the rule but not the reason.** Commit `96f3a24` only repeats the title. The old behaviour: `ROS_DISTRO` implied a sim for run, status, logs (`commands.md:17`). |

??? note "Details: the test came first, and the limits of the software e-stop"
    The rule was a test first: `test_starts_disarmed_and_refuses_commands` (`robot_body/tests/hardware/test_safety.py:11`; commit `d5f0247` "safety tests first (red)").

    The software e-stop says it is never a replacement for the hard button (`real_robot.md:198`).
    One controller at a time is a rule for people: "There is no code that arbitrates it" (`real_robot.md:15-16`).
    The sim has the same Arm, Disarm and Stop buttons but "is not the real robot" (`aiworker_robot/CHANGELOG.md:435`).

## Evidence

| What | Where |
|---|---|
| Backend rule and docstring | `robot_body/robot_body/backend/hardware.py:14`; `robot_body/docs/hardware.md:17-26` |
| Test | `robot_body/tests/hardware/test_safety.py:11-15`, `:49`, `:58` |
| Real robot page | `aiworker_robot/docs/real_robot.md:6-16`, `:189-198` |
| Make help text | `aiworker_robot/Makefile:74`, `:81` ("No SIM = the REAL robot (starts DISARMED)") |
| History | `6e84daa` (`robot_body`), `96f3a24` (`aiworker_robot`), both 2026-12-02; `b190d5b` in `aiworker_robot` (2026-12-08, "starts DISARMED", `CHANGELOG.md:563`) |

Next: [ADR-0008](adr-0008-over-limit-is-rejected-body-is-last-defence.md). Back to the [index](index.md).

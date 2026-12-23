# ADR-0006: `makekit` gives every repo the same commands; repos declare, makekit wires

**Decision:** every repo answers the same nine commands: `help install run terminate status logs check test ci`. A repo declares what each one does; `makekit` supplies the wiring.

**Status:** accepted; adopted by `robot_body` and, conditionally, by `aiworker_robot` (other robot repos not checked). Not by `robot_agent`, `robot_fleet`, `robotapp` or `fleet_pangyo7f`. **Date:** 2026-12-08 (first commits of `makekit`). **Repos:** `makekit`, `robot_body`, `aiworker_robot`.

![The repo declares hooks; makekit wires the nine goals](img/adr6-makekit.svg)

*Real example: `robot_body/Makefile` sets `MAKEKIT_MIN = 0.1.0` and its hooks. If makekit is missing or too old, `mk/makekit_fallback.mk` keeps `help`, `test` and `ci` working.*

| Part | In short |
|---|---|
| **Context** | Commit `ae17121`: "Why: one shared, robot-neutral Makefile part so each repo only declares its commands".<br>Commit `4f92831`: "a later repo gets the thin Makefile, modes, variants and a test by one command". |
| **Decision** | Nine commands (`makekit/README.md:6`). A repo sets variables (`REPO_RUN`, `PREFLIGHT`, `INSTALL_CMD`) and small `mk/<mode>.mk` files.<br>makekit gives: preflight before `make run`, checks of `MODE`, `VARIANT`, `FAMILY` against declared lists, a find order and a version check (`README.md:7-11`; `docs/design.md:3-12`).<br>Rules (`makekit/CLAUDE.md:7-13`): no robot, ROS, simulator or container words; hooks are variables, "never copies of a repo's commands"; a breaking change bumps `VERSION` and repos pin `MAKEKIT_MIN`; tests run make for real.<br>What stays out: terminate by port, container tools and images, simulators, anything about a robot (`docs/design.md:69-71`). |
| **Consequences** | Without makekit a repo still answers `help`, `test`, `ci`, and its declared hooks still run (`design.md:11-15`; `robot_body/Makefile:34-39`).<br>`robot_body/Makefile:14-16`: standard commands "come from makekit", `MAKEKIT_MIN = 0.1.0`. `aiworker_robot/Makefile:66`: `MAKEKIT_MIN = 0.2.0`.<br>`makekit/VERSION` reads 0.3.0; it added the `container` part (`CHANGELOG.md:3-6`). |
| **Alternatives** | The repository names no rejected option. The implied one is each repo keeping its own Makefile, as three repos still do. |

!!! note "Written rule and code disagree"
    `robot_fleet/CLAUDE.md:15` states the aim: "Every repo of the owner has `make install`, `make run` ... and `make terminate`". Read from the Makefiles (grep): `robot_agent`, `robot_fleet`, `robotapp` and `fleet_pangyo7f` do not include makekit. `robot_fleet` and `robotapp` write their own `install`, `run`, `terminate` targets. `robot_agent/Makefile` has `install`, `test`, `ci` but no `run`, `terminate`, `status` or `logs` target. Marked gap: no page says whether the other repos will move.

??? note "Details: how `aiworker_robot` uses it"
    `aiworker_robot/Makefile:63-67` turns the makekit wiring on only when `robot_body`'s `box_part.mk` is found; it then sets `MAKEKIT_MIN = 0.2.0` and `MAKEKIT_GOALS = test`.

## Evidence

| What | Where |
|---|---|
| Reason | `makekit` commits `ae17121`, `4f92831` (2026-12-08), body line "Why: ..." |
| Rules | `makekit/CLAUDE.md:7-13` |
| Commands and wiring | `makekit/README.md:3-11`; `makekit/docs/design.md:3-37`, `:69-72` |
| Adoption | `robot_body/Makefile:14-39`; `aiworker_robot/Makefile:63-67`; commit `af875d9` in `robot_body` (2026-12-08) |
| Owner convention | `robot_fleet/CLAUDE.md:15` |

Next: [ADR-0007](adr-0007-real-robot-starts-disarmed.md). Back to the [index](index.md).

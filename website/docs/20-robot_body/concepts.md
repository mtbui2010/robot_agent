# robot_body: concepts

**Level: Understand.** Read the [overview](overview.md) first. The code is on [Profile](internals/profile.md) and [Backends](internals/backends.md).

**In one sentence:** the body knows what the robot *is* and what it may *do*, so the brain can be clever without being trusted with safety.

## 1. The body is apart from the brain

The brain (`robot_agent`) decides *what to do*. The body (`robot_body`) decides *what may happen*.

| Question | Brain | Body |
|---|---|---|
| "Pick up the cup" | plans the steps | does not know what a cup is |
| "Move `lift_joint` to -9.0" | may ask for it | clips or refuses it |
| "Is this a simulator?" | should not care | knows, and says so |
| Imports the other side? | no, it talks over HTTP | never imports `robot_agent` (`robot_body/CLAUDE.md`) |

Result: one brain runs on MuJoCo, Isaac and the real robot, and safety lives in one place.

??? note "Details: the pilot analogy, and where it stops"
    A pilot asks and the flight computer keeps the aircraft inside its safe envelope. The analogy stops here: the body flies nothing by itself and has no judgement. It only says yes, clipped, or no. A lint test enforces the rule (`tests/test_lint.py:77`, `test_no_robot_agent_import_anywhere`).

## 2. A backend moves one kind of world

A **backend** is code that moves a robot's joints in one kind of world. Every backend answers the same few questions: joint positions, go to these targets, advance time.

| Kind | World | Used for |
|---|---|---|
| MuJoCo | physics simulator | the default sim (`SIM_DEFAULT ?= mujoco`, `mk/robot.mk:17`) |
| Isaac | physics simulator on a GPU | a second sim (written `issac` in `SIM=`) |
| symbolic | no physics, named objects | planning tests |
| Fake | nothing: ideal joints | fast tests |
| Hardware | the real robot | real runs, starts disarmed |

??? note "Details: two layers both say backend"
    The older `backend/` classes (`SimBackend`) and the newer `unified/` drivers behind one Robot API. [Backends](internals/backends.md) shows how they relate.

## 3. Sourced versus assumed

Every profile number is a **fact** with three parts. A wrong limit can break a robot, so there is no bare number.

![A number needs a label](img/bo-source.svg)

*Real values from `tests/fixtures/profiles/aiworker.yaml`: `lower: -0.5` is sourced (`ffw_bg2.xml:41`); `home: 0.0` is an assumed guess.*

| Part | Plain meaning | Real example |
|---|---|---|
| `value` | the number; `None` = unknown, feature stays off | `-0.5` |
| `source` | `sourced` = read or measured; `assumed` = our guess | `sourced` |
| `ref` | sourced: where (`file:line`); assumed: why | `...ffw_bg2.xml:41` |

The fixture has 59 lines `source: sourced` and 24 lines `source: assumed` (`grep -c`). The rule is "never fabricate numbers" (`CLAUDE.md`, Code rules).

- A guess is allowed, a hidden guess is not: a bare number fails with `joint a: lower: missing source (sourced or assumed)`.
- Unknown stays unknown: a camera with no size raises `Unsupported` (`backend/fake.py:103`).
- The real robot trusts only sourced limits: an assumed one is refused unless `allow_assumed_limits: true` (`backend/safety.py:24`).

??? note "Details: the assumed home"
    ```yaml linenums="17" title="robot_body/tests/fixtures/profiles/aiworker.yaml, lines 17-20"
    --8<-- "robot_body/tests/fixtures/profiles/aiworker.yaml:17:20"
    ```
    The flag must be a real YAML boolean (test `tests/hardware/test_safety.py::test_assumed_limit_refused_unless_allowed`). Raising a limit needs the owner's confirmation (`CLAUDE.md`, Permissions). Fact fields: `profile/schema.py:7,17`.

## 4. Clip or reject

Two layers say "no" in two ways.

![Clip versus reject](img/bo-clip.svg)

*Same target `-9.0`, limits `-0.5` to `0.0`. Orange border: the refusal.*

| Layer | Over-limit target | Where |
|---|---|---|
| Backends (`backend/`) | **clipped** to the limit, then used | `clip_to_limits`, `backend/base.py:46` |
| Robot API (`unified/`) | **rejected** (`rejected` / `unreachable`), nothing sent | `docs/contract.md:51`, `unified/checks.py:60` |

A bad name or a number given as text is *refused* by the backend: the whole command is dropped.

??? note "Details: a real run of the Fake backend (2026-12-23)"
    A small script run with `python3 -I`: it loaded `aiworker.yaml` and called `FakeBackend(with_camera=True)`.

    ```
    limits -0.5 0.0 home 0.0
    before step: 0.0
    after step: -0.5
    Refused unknown joint 'no_such_joint'
    Refused joint 'lift_joint': target must be a real number, got '0.1'
    ```

    The Robot API has one exception: a target at most `SLACK = 0.002` outside a limit is set on the limit, not rejected (`unified/checks.py:14,65`).

## 5. No SIM means the real robot

A simulator is chosen **only** by `SIM=<mode>` or a `sim-*` goal (`mk/robot.mk`, header).

| You type | You talk to | State |
|---|---|---|
| `make run SIM=mujoco` | the MuJoCo sim | running |
| `make sim` | the sim of `SIM_DEFAULT` (`mujoco`) | running |
| `make run` (no `SIM=`) | the **real** robot | starts disarmed (`backend/hardware.py:14,29`) |

If the repo has no real launcher, the make stops with `NO_LAUNCHER` instead of guessing (`mk/robot.mk:43`).

## Check yourself

1. Why does `robot_body` never import `robot_agent`?
2. Is a joint `upper` with `source: assumed` usable by `HardwareBackend`?
3. What is the difference between *clipping* and *rejecting*?

??? success "Answers"
    1. The brain commands the body, not the other way. The body stays testable alone, and safety does not depend on brain code.
    2. Only when the profile sets `allow_assumed_limits: true`. Otherwise it refuses: "limit is assumed, not sourced".
    3. Clipping moves the target onto the limit and goes on. Rejecting refuses the command and sends nothing.

## Sources and status

Written from `robot_body/CLAUDE.md`, `profile/schema.py`, `backend/safety.py`, `backend/base.py`, `backend/hardware.py`, `unified/checks.py`, `docs/contract.md`, `mk/robot.mk`. **Run:** the Fake backend script, `grep -c` on the fixture. **Not run:** any real backend, simulator or robot.

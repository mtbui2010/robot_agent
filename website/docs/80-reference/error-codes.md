# Failure codes and recovery actions

**Level: Use.** Read [SkillResult and FailureCode](../30-robot_agent/internals/contract.md) first for the idea; this page is the full lookup table.

**In one sentence:** the 15 reasons a robot step can fail (`FailureCode`), what each one means, and the recovery action the default policy chooses for it.

How the planner walks through these actions is on the [recovery page](../30-robot_agent/internals/recovery.md).

A **FailureCode** is a short word the same for every robot. A **recovery action** is what the planner does next (retry, look again, ask a person, stop). The table that joins the two is `DEFAULT_RECOVERY` (`robot_agent/robot_agent/contract/recovery.py:66`).

## Find it fast

| I look for | Section |
|---|---|
| What one code means and what happens after it | [1](#1-the-15-codes-and-their-default-recovery) |
| What one action does (`retry`, `replan` ...) | [2](#2-the-ten-recovery-actions) |
| The fields of a rule (`retries`, `then` ...) | [3](#3-the-fields-of-one-rule) |
| The `Pick` and `MoveTo` ladders | [4](#4-step-ladders-pick-and-moveto) |
| Change the table for one robot | [5](#5-overrides-and-who-reads-the-table) |
| Codes any command may answer | [6](#6-codes-the-platform-may-answer-and-sensors) |
| Turn an old text message into a code | [7](#7-old-text-to-a-code-classify_legacy_failure) |

![From a failure message to a recovery action](img/rf-fail-recovery.svg)

*Two real rows of the table below. Top: `'object not found'` becomes `absent`, answered with `continue_search` three times, then `ask_help` (`recovery.py:82`; `classify_legacy_failure` printed `'object not found' -> absent`). Bottom: `estop` never retries (`recovery.py:67`; `RecoveryPolicy().decide` printed `['stop', 'stop', 'stop', 'stop']`). Orange: the run ends.*

## 1. The 15 codes and their default recovery

Columns: **First** is the action after the first failure of that kind on one step. **Tries** is how many failures are answered with that action (`retries`). **Then** is the action after the tries are used (empty = `stop`). **Retry?** is `retry_allowed`: when no, the failed skill is never repeated. **Say?** is `report`: tell the user or operator the reason.

| Code | Meaning (from `types.py`) | First | Tries | Then | Retry? | Say? | `types.py` | `recovery.py` |
|---|---|---|---|---|---|---|---|---|
| `absent` | looked, the object is not there | `continue_search` | 3 | `ask_help` | yes | no | 19 | 82 |
| `perception_unavailable` | could not look (camera or detector down) | `wait_health` | 2 | `stop` | yes | yes | 20 | 74 |
| `unreachable` | seen, but out of reach from here | `reapproach` | 1 | `replan` | yes | no | 21 | 78 |
| `blocked` | path or spot occupied | `retry` | 1 | `ask_help` | yes | no | 22 | 80 |
| `grasp_failed` | gripper closed (or opened) on the wrong thing | `retry` | 1 | `replan` | yes | no | 23 | 84 |
| `dropped` | held object lost | `refind` | 1 | `replan` | yes | yes | 24 | 85 |
| `hw_fault` | device or server fault | `health_check` | 1 | `stop` | yes | yes | 25 | 72 |
| `estop` | emergency stop pressed | `stop` | 1 | (none) | **no** | yes | 26 | 67 |
| `timeout` | no answer in time | `health_check` | 1 | `replan` | yes | no | 27 | 77 |
| `cancelled` | the user stopped it | `stop` | 1 | (none) | **no** | no | 28 | 69 |
| `software` | a bug in the skill: retrying cannot help | `stop` | 1 | (none) | **no** | yes | 29 | 70 |
| `unknown` | legacy result with no usable reason | `verify` | 1 | `replan` | yes | no | 30 | 93 |
| `budget_exceeded` | the run used its LLM-call budget: not retried | `stop` | 1 | (none) | **no** | yes | 31 | 87 |
| `busy` | a running command uses these parts: not run | `wait_health` | 2 | `stop` | yes | yes | 32 | 89 |
| `unsupported` | this robot-backend pair cannot do it: not run | `stop` | 1 | (none) | **no** | yes | 33 | 91 |

The table was checked by running the code (read-only import, `python3 -I`): `len(FailureCode)` is 15 and `len(DEFAULT_RECOVERY)` is 15, so every code has a rule. Real output of `RecoveryPolicy().decide(code, attempts)` for attempts 1 to 4:

```text
absent ['continue_search', 'continue_search', 'continue_search', 'ask_help'] continue_search 3 ask_help True True False
perception_unavailable ['wait_health', 'wait_health', 'stop', 'stop'] wait_health 2 stop True False True
blocked ['retry', 'ask_help', 'ask_help', 'ask_help'] retry 1 ask_help True False False
estop ['stop', 'stop', 'stop', 'stop'] stop 1 None False False True
```

(`recovery.py:57-62`, `next_after`: while `attempts <= max(retries, 1)` the first action; after that `then`, or `stop` when `then` is empty.) Extra flag: `absent` also has `mark_searched` (a failed Find counts the place as searched, `recovery.py:82`).

## 2. The ten recovery actions

Defined in `class Recovery` (`recovery.py:20-30`).

| Action | Meaning (from `recovery.py`) | Line | Used by |
|---|---|---|---|
| `stop` | end the run, say why | 21 | `estop`, `cancelled`, `software`, `budget_exceeded`, `unsupported`, then of `perception_unavailable`, `hw_fault`, `busy` |
| `wait_health` | wait, check `adapter.health()`, try again | 22 | `perception_unavailable`, `busy` |
| `health_check` | check `adapter.health()`, then go on | 23 | `hw_fault`, `timeout` |
| `reapproach` | move or turn to get closer, try again | 24 | `unreachable` |
| `continue_search` | look at the next place the belief suggests | 25 | `absent` |
| `retry` | the same skill again, in place | 26 | `blocked`, `grasp_failed` |
| `refind` | look for the object again (it moved or fell) | 27 | `dropped` |
| `verify` | observe what actually happened first | 28 | `unknown` |
| `ask_help` | ask the person (clear the way, move it closer) | 29 | then of `absent`, `blocked` |
| `replan` | planner suffix repair from here | 30 | then of `unreachable`, `grasp_failed`, `dropped`, `timeout`, `unknown` |

## 3. The fields of one rule

`RecoveryRule` is a frozen dataclass (`recovery.py:33-41`).

| Field | Default | Meaning |
|---|---|---|
| `action` | required | the action of the first `retries` failures |
| `retries` | `1` | failures answered with `action` before `then` |
| `then` | `None` | action after the retries are used (`None` = `stop`) |
| `retry_allowed` | `True` | `False`: never repeat the failed skill (e-stop) |
| `mark_searched` | `False` | a Find failure counts the place as searched |
| `report` | `False` | tell the user or operator the reason |
| `note` | empty | one line of text |

## 4. Step ladders: `Pick` and `MoveTo`

Two step actions have a ladder of their own, after the policy's first rung (`recovery.py:98-101`):

| Step action | Code whose rule gives the ladder | May the failed code's `replan` end the ladder? | Line |
|---|---|---|---|
| `Pick` | `grasp_failed` | yes | `recovery.py:101` |
| `MoveTo` | `blocked` | no (else stop) | `recovery.py:101` |

`step_rung` (`recovery.py:104-115`) picks the rung at the `tried`-th failure: the ladder's action (`retry`) while `tried` is within its retries and a retry is allowed; then `ask_help` once; then `replan` if allowed; else `stop`. The planner reads it in `core/planning/step_ladder.py:60, 78`. An action that is not listed has no ladder: its failure goes to the planner.

## 5. Overrides and who reads the table

| Item | What | Where |
|---|---|---|
| Per-robot override | an adapter sets `recovery_overrides = {code: RecoveryRule or dict}` and `policy_for(adapter)` applies it on top of the default | `recovery.py:5-8, 133-140` |
| Lookup | `RecoveryPolicy.rule_for(code)`; an unknown or empty code gets the `unknown` rule | `recovery.py:126-128` |
| The planner asks | `r.robot.policy.rule_for(code)` after a failed step | `core/planning/assist_loop.py:530` |
| "Stop now" test | `stops_now(code)` is true when `retry_allowed` is false (e-stop, cancelled, software bug) | `core/planning/robot.py:282-284` |
| Retry counts used by the loops | `search_max` = retries of `absent`; `pick_retries` = retries of the Pick ladder | `core/planning/loop_config.py:63, 66` |

## 6. Codes the platform may answer, and sensors

| Set | Members | Meaning | Where |
|---|---|---|---|
| `NOT_RUN_CODES` | `estop`, `busy`, `unsupported` | the call was refused and nothing ran, so a sensor that answered one of these read nothing | `contract/types.py:60` |
| `PLATFORM_CODES` | `NOT_RUN_CODES` plus `cancelled` | any command may answer these, so a skill does not have to list them in its manifest `errors` | `core/skill_errors.py:19` |
| `_SENSOR_BROKEN` | `hw_fault`, `timeout`, `perception_unavailable`, `software` and `NOT_RUN_CODES` | a sensor call that failed with one of these gave no reading | `core/planning/verify.py:26` |

A skill that returns a code that its manifest `errors` list does not name is warned about; with `ROBOT_AGENT_SKILL_ERRORS=strict` it becomes a `software` failure that keeps the original in `undeclared_code`; `off` skips the check (`core/skill_errors.py:1-5, 22-24, 47-58`).

## 7. Old text to a code: `classify_legacy_failure`

A skill that still returns `{'isdone': False, 'msg': '...'}` carries its reason only as text. `classify_legacy_failure(msg)` (`contract/failures.py:60`) tries the rules below in this order; the first match wins, no match gives `unknown`, empty text gives `unknown`.

| Order | Code | Matches text such as | Line |
|---|---|---|---|
| 1 | `software` | `TypeError`, `NameError`, `has no attribute`, `unexpected keyword argument` | 22, 27 |
| 2 | `software` | `skill "x" not registered`, `no skill or device agent`, `Traceback (most recent` | 29 |
| 3 | `budget_exceeded` | `LLM-call budget ... used up`, `budget exceeded` | 30 |
| 4 | `cancelled` | `cancelled`, `aborted by user`, `stopped by user` | 31 |
| 5 | `estop` | `e-stop`, `emergency stop`, `emergency button` | 32 |
| 6 | `dropped` | `no longer in the hand`, `dropped`, `slipped out`, `lost the object` | 34 |
| 7 | `grasp_failed` | `gripper is empty`, `could not grasp`, `still in the gripper` | 37 |
| 8 | `perception_unavailable` | `no fresh frame`, `no depth`, `camera not registered`, `perception unavailable`, `camera is down` | 40-43 |
| 9 | `timeout` | `timed out`, `timeout`, `no reply` | 44 |
| 10 | `unreachable` | `out of reach`, `unreachable`, `cannot reach`, `can't get to` | 46 |
| 11 | `blocked` | `blocked`, `obstacle`, `collision`, `occupied`, `stuck`, `won't open` | 50 |
| 12 | `hw_fault` | `connection refused`, `not reachable`, `servo`, `motor`, `hardware fault` | 52 |
| 13 | `absent` | `not found`, `can't find`, `no detection`, `not detected`, `not visible` | 55 |

Real output (`python3 -I`, read-only): `'camera is down' -> perception_unavailable`, `'object not found' -> absent`, `'move timed out' -> timeout`, `'the way is blocked' -> blocked`, `'nothing here' -> unknown`. The rules are English text only (see `failures.py:1-14`: this is the one place the heuristics live). `busy` and `unsupported` have no text rule: a skill or the platform returns them directly (for example `core/estop.py:183, 213` returns `unsupported`).

## Sources and status

- Read from code: `contract/types.py`, `contract/recovery.py`, `contract/failures.py`, `core/skill_errors.py`, `core/planning/verify.py`, `assist_loop.py`, `robot.py`, `loop_config.py` (all under `robot_agent/robot_agent/`).
- Run (read-only): `python3 -I` import of `FailureCode`, `DEFAULT_RECOVERY`, `RecoveryPolicy` and `classify_legacy_failure`; output quoted above.
- **Not run:** a real planner run that ends in each recovery; the table shows the default policy only, and a robot may override single entries (section 5).
- The text of [contract.md](../30-robot_agent/internals/contract.md) lists the same 15 codes in six groups and agrees with `types.py`.

## Check yourself

1. How many times does the default policy retry `absent` before it asks a person?
2. Which codes can never be retried?
3. What does `classify_legacy_failure("camera is down")` return, and why not `hw_fault`?
4. What happens on the fourth `perception_unavailable` failure of one step?

??? note "Answers"
    1. Three: `continue_search` with `retries=3`, then `ask_help` (`recovery.py:82`).
    2. `estop`, `cancelled`, `software`, `budget_exceeded`, `unsupported`: `retry_allowed=False` (`recovery.py:67-71, 87, 91`).
    3. `perception_unavailable`: the rule at `failures.py:40-43` (`camera ... down`) comes before the `hw_fault` rule at `failures.py:52`; the run printed `perception_unavailable`.
    4. `stop`: `wait_health` has `retries=2`, then `stop` (`recovery.py:74`; the run printed `['wait_health', 'wait_health', 'stop', 'stop']`).

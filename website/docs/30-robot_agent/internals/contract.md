# Internals: SkillResult and FailureCode

**Level: Internals.** Read the [robot_agent overview](../overview.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** every skill, whatever it returns, is turned into one `SkillResult` with a `FailureCode`, so the rest of the brain reasons about *why* a step failed in the same words for every robot.

![From a skill return value to a recovery decision](../img/skill-result.svg)

*Real example: a skill returns `{'isdone': False, 'msg': 'gripper is empty after closing'}` and the brain sees `ok False, grasp_failed` (output in section 4). Teal border: the one type the core reads. The bottom path is taken only when the skill gave no code of its own.*

## 1. The problem it solves

Older skills return loose values: `{'isdone': False, 'msg': 'object not found'}`, a bare `True`, or a sentence. The reason for a failure sits only in English text. The planner and the recovery policy need a **code**, not a sentence, to choose between "look again", "move closer" and "stop".

The contract package (`robot_agent/contract/`) is pure standard library: importing it starts no ROS, no web server and no model.

## 2. FailureCode (`contract/types.py:15`)

=== "Idea"

    **In one line:** fifteen fixed reasons a step can fail, the same names for every robot.

    <!-- no-diagram: lookup table of 15 names, no order of steps -->

    | Group | Codes | What it tells the reader |
    |---|---|---|
    | Looking | `absent`, `perception_unavailable` | looked and it is not there, or could not look at all |
    | Reaching | `unreachable`, `blocked` | seen but too far, or the way or spot is occupied |
    | Holding | `grasp_failed`, `dropped` | the grasp missed, or the held object was lost |
    | The machine | `hw_fault`, `estop`, `timeout` | a device broke, the e-stop was pressed, no answer in time |
    | The run | `cancelled`, `budget_exceeded` | the person stopped it, or the LLM-call budget is used |
    | A bug | `software`, `unknown` | a skill bug (retrying cannot help), or no usable reason |
    | Refused, nothing ran | `busy`, `unsupported` | another command holds the parts, or this robot cannot do it |

    ??? note "Details: two helpers and one set"
        - `FailureCode.parse` accepts `'grasp_failed'`, `'GRASP_FAILED'` or the member itself (`types.py:36`); anything else is a `ValueError`. `try_parse` (line 52) returns `None` instead.
        - `NOT_RUN_CODES` (`types.py:60`) = `estop`, `busy`, `unsupported`. The call was refused, so a sensor that answered one of these read nothing.

=== "Real code"

    ```python linenums="15" title="robot_agent/contract/types.py, lines 15-33"
    --8<-- "robot_agent/robot_agent/contract/types.py:15:33"
    ```

    ```python linenums="35" title="robot_agent/contract/types.py, lines 35-60 (parse, try_parse, NOT_RUN_CODES)"
    --8<-- "robot_agent/robot_agent/contract/types.py:35:60"
    ```

## 3. SkillResult (`contract/types.py:68`)

=== "Idea"

    **In one line:** one small record, `ok` plus an optional code, that every skill outcome is forced into.

    ![How a SkillResult is tidied when it is built](../img/ct-result-build.svg)

    *Real example: `SkillResult(False, None, 'gripper is empty after closing')` ends as `ok False, grasp_failed` (run on 2026-12-23). Teal border: the one step that adds a code. The steps are in `__post_init__` (`types.py:78-87`); they run in this order.*

    | Field | Meaning | Rule |
    |---|---|---|
    | `ok` | success or not | always a real `bool` (line 79) |
    | `code` | a `FailureCode` when `ok` is false | always `None` when `ok` is true (`__post_init__`, lines 85-86) |
    | `msg` | text for people | never `None` |
    | `device` | which device failed, if known | optional |
    | `data` | evidence: pose, confidence, an image reference | free dictionary |

    ??? note "Details: three conveniences"
        - `SkillResult.success(...)` and `SkillResult.failure(code, ...)` are the clean ways to build one (lines 90, 94).
        - A failed result with no code gets one from the message text (`__post_init__`, lines 82-84).
        - A code given with `ok=True` is thrown away, not kept: `SkillResult(True, 'absent')` has `code None` (checked by running it).
        - `bool(result)` is `result.ok`, so `if result:` works.

=== "Real code"

    ```python linenums="67" title="robot_agent/contract/types.py, lines 67-95"
    --8<-- "robot_agent/robot_agent/contract/types.py:67:95"
    ```

## 4. Converting old results: `from_legacy` (`types.py:98`)

=== "Idea"

    **In one line:** look at what the skill returned, read its success flag, and, only for a failure, find the code.

    ![From a loose skill return to a SkillResult](../img/contract-from-legacy.svg)

    *Read left to right with a real value: `{'isdone': False, 'msg': 'gripper is empty after closing'}` becomes `ok False, grasp_failed`. Teal border: the step that finds the cause. The text path (bottom) never fails.*

    | A skill returns | Becomes |
    |---|---|
    | a `SkillResult` | itself |
    | `{'isdone': b, 'msg': s}` | `ok = b`; on failure the code is the dict's own `code`, or read from `msg` |
    | `{'ok': b, 'code': c}` | `ok = b`; a code that is not a FailureCode is kept in `data['legacy_code']` |
    | `True` / `False` | `ok`; `False` gets `unknown` |
    | a string | success; the text is the reply |
    | `None` | success (the direct path), or `unknown` failure with `strict=True` |

    `to_legacy()` (line 145) goes back to the dict the older loops still read.

    ??? example "Try it yourself (read-only; in the `robot_agent` folder)"
        ```bash
        PYTHONPATH=. python3 -B -c "
        from robot_agent.contract import SkillResult
        for raw in ({'isdone': False, 'msg': 'gripper is empty after closing'},
                    {'isdone': False, 'msg': 'object not found'}, True, 'hello'):
            r = SkillResult.from_legacy(raw); print(repr(raw), '->', r.ok, r.code)
        "
        ```
        ```
        {'isdone': False, 'msg': 'gripper is empty after closing'} -> False FailureCode.GRASP_FAILED
        {'isdone': False, 'msg': 'object not found'} -> False FailureCode.ABSENT
        True -> True None
        'hello' -> True None
        ```

    ??? note "Details: a dict with no flag counts as success unless `strict`"
        A dict with neither `isdone` nor `ok` takes `ok = not strict` (line 131). So `{'foo': 1}` becomes `ok True, code None`, and with `strict=True` it becomes `ok False, unknown` (run on 2026-12-23). A skill that forgets its flag is therefore a silent success unless the caller asks for `strict`. The module docstring of `contract/verdict.py` says the planner reads with `strict=True`; the helper everyone else uses, `skill_verdict` (`verdict.py:17-19`), is strict only for a bare `None`. Which loop calls which was not traced (**Not run**).

=== "Real code"

    ```python linenums="97" title="robot_agent/contract/types.py, lines 97-143"
    --8<-- "robot_agent/robot_agent/contract/types.py:97:143"
    ```

    ```python linenums="145" title="robot_agent/contract/types.py, lines 145-158 (to_legacy)"
    --8<-- "robot_agent/robot_agent/contract/types.py:145:158"
    ```

## 5. Reading a code from text: `classify_legacy_failure` (`contract/failures.py:60`)

=== "Idea"

    **In one line:** the only place that guesses a code from English text; it tries a list of patterns in order and the first match wins.

    ![From a failure text to a code](../img/contract-classify.svg)

    *Real example: "gripper is empty after closing" matches the `grasp_failed` row. Orange border: no pattern fits, so the code is `unknown`. The list is `_RULES` (`failures.py:26`).*

    | Order | Code | Typical words | Why this place |
    |---|---|---|---|
    | 1-2 | `software` | `TypeError`, `AttributeError`, "skill not registered", a traceback | a bug, not the world |
    | 3-5 | `budget_exceeded`, `cancelled`, `estop` | "budget exceeded", "cancelled", "e-stop" | the run itself ended |
    | 6-7 | `dropped`, `grasp_failed` | "no longer in the gripper", "gripper is empty" | holding |
    | 8-9 | `perception_unavailable`, `timeout` | "no depth", "timed out" | could not look or wait |
    | 10-12 | `unreachable`, `blocked`, `hw_fault` | "out of reach", "obstacle", "connection refused" | reaching and the machine |
    | 13 | `absent` | "not found", "no detection" | the weakest claim, so last |
    | none | `unknown` | (anything else, or no text) | |

    ??? note "Details: who uses the software test"
        `is_software_error` (line 72) is the test the planning loop uses to stop at once on a skill bug instead of retrying. What each code then triggers is in [Recovery policy](recovery.md).

=== "Real code"

    ```python linenums="26" title="robot_agent/contract/failures.py, lines 26-69"
    --8<-- "robot_agent/robot_agent/contract/failures.py:26:69"
    ```

    ```python linenums="60" title="robot_agent/contract/failures.py, lines 60-74 (classify and is_software_error)"
    --8<-- "robot_agent/robot_agent/contract/failures.py:60:74"
    ```

## 6. Where to extend

- **A new robot's skills:** return `SkillResult.failure(FailureCode.X, "...")` directly. No text guessing is needed.
- **A new failure code:** add it to `FailureCode`, add a rule in `failures.py` if old skills need it, and name it in the recovery policy. The contract is versioned (SemVer and a CHANGELOG entry on a contract change, `CLAUDE.md` rule 8).
- **A skill that may return only some codes:** declare them in its `SkillSpec.errors` (`types.py:205`).

## Sources and status

| Claim | File |
|---|---|
| FailureCode, SkillResult, from_legacy, to_legacy, SkillSpec | `robot_agent/robot_agent/contract/types.py` |
| Pattern list and first-match rule | `robot_agent/robot_agent/contract/failures.py` |
| Contract types at the boundary (rule 11) | `robot_agent/CLAUDE.md` |
| Output in section 4 | the command shown, run on 2026-12-23 |

**Run:** the command in section 4 (pure Python).
**Not run:** the tests, and the planner. The recovery policy (`contract/recovery.py`) is explained on its own page, [Recovery policy](recovery.md); the diagram here shows only that it is keyed on the code.

# Plan format and checks

**Level: Internals.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repository). There is no **Config** tab: no `.yaml`, `.json` or `.toml` file is shown here. The library is `embodiplan` (public repo; own site: <https://mtbui2010.github.io/embodiplan/>).

**In one sentence:** a plan is a list of steps, each step is one action on one object, and one set of action rules (the action model) decides whether a step is allowed.

!!! warning "Read from code, nothing was run"
    No planner, LLM, THOR, test or robot was started for this page. Every fact is read from the files. Where only a doc says it, the text says "the docs say". The list of what was not found is in "Sources and status".

## 1. One plan step

=== "Idea"

    **In one line:** a step is a JSON object with exactly two fields, `action` and `object`; the action must be one of 14 names.

    <!-- no-diagram: the step is a small table; the check flow is the diagram of section 3 -->

    | Part | Rule | Where |
    |---|---|---|
    | `action` | One of `MoveTo`, `Find`, `Pick`, `Place`, `PutIn`, `Open`, `Close`, `TurnOn`, `TurnOff`, `Wash`, `Sit`, `LieOn`, `Serve`, `Wait` (14). | `base.py`:52-56 |
    | `object` | A CamelCase name, for example `Apple`, `Kitchen`, `DiningTable`. | `base.py`:73 |
    | More actions | Set `EMBODIPLAN_EXTRA_ACTIONS` (comma list) before the import; the default list stays the same. | `base.py`:58-67 |
    | Unknown action | The check answers `unknown_action`. | `action_model.py`:298-300 |

    !!! warning "Doc and code differ"
        The prompt schema in the code (`STEP_SCHEMA`) says "exactly two fields": `action` and `object`. `docs/usage.md` lists four: `action`, `object`, `target` and `reason`. A ReAct step does carry `target` and `reason` (its prompt asks `action | object | target | reason`). Believe the code. The README of embodiplan uses `Navigate` and `Grab`; the code uses `MoveTo` and `Pick`.

    ??? note "Details: the extra-action switch"
        Extra actions are appended to the same list at import time, so the verifier sees them without a change. `PYPLANNER_EXTRA_ACTIONS` is the old name and still works (comment in `base.py`).
=== "Real code"

    ```python linenums="52" title="embodiplan/base.py, lines 52-67 (ROBOT_ACTIONS, extra actions)"
    --8<-- "embodiplan/embodiplan/base.py:52:67"
    ```

    ```python linenums="71" title="embodiplan/base.py, lines 71-74 (STEP_SCHEMA, the two fields)"
    --8<-- "embodiplan/embodiplan/base.py:71:74"
    ```

    ```python linenums="298" title="embodiplan/action_model.py, lines 298-301 (unknown action)"
    --8<-- "embodiplan/embodiplan/action_model.py:298:301"
    ```

## 2. A real example plan

=== "Idea"

    **In one line:** the SAGE prompt file for version 0.2.3 contains an output-format example (`Return ONLY valid JSON`) with five steps.

    <!-- no-diagram: the plan itself is the example; the table reads it step by step -->

    | # | Step | Why the rules allow it |
    |---|---|---|
    | 1 | `MoveTo Kitchen` | A move needs only a destination. |
    | 2 | `Find Apple` | A find needs an object not in the hand. |
    | 3 | `Pick Apple` | `Pick` needs a `Find` of the same object first. |
    | 4 | `MoveTo DiningTable` | The hand may be full when the robot moves. |
    | 5 | `Place DiningTable` | `Place` needs an object in the hand. |

    The reasons in column 3 are read from the rule code in section 3 (`Pick` and `Place` branches); the other two follow from the lack of a rule for them.

=== "Real code"

    The plan as the prompt shows it (read from the file, not generated):

    ```text linenums="62" title="embodiplan/tests/data/sage_prompts_0_2_3.txt, lines 62-68 (an example plan)"
    --8<-- "embodiplan/tests/data/sage_prompts_0_2_3.txt:62:68"
    ```

## 3. How a step is checked

=== "Idea"

    **In one line:** `check(step, world)` returns a list of violations; `verify_step` keeps only the first error; `simulate` runs `check` then `apply` over a whole plan.

    ![check, verify_step and simulate](img/tp-fmt-check.svg)

    *Top row: one step. Bottom row: a whole plan. Teal border: the functions of `action_model.py`. `verify_step` is the older shape of `check`.*

    | Piece | What it does | Where |
    |---|---|---|
    | `check(step, world)` | Returns `Violation`s (errors and warnings) for one step. | `action_model.py`:266 |
    | `Violation` | `code`, `reason`, `severity` (`error` or `warning`). | `action_model.py`:92-100 |
    | `verify_step` | `(ok, code, reason)`; the first error only; warnings are ignored. | `verifier.py`:47-65 |
    | `simulate(plan, world)` | Replays the plan, reports all violations. Stops at the first error unless `stop_on_error=False`. | `action_model.py`:433-441 |

    The world is any object with five fields: `arrived`, `found`, `holding`, `opened`, `on` (comment in the head of `action_model.py`; `SymbolicState` here, `WorldState` in robot_agent).

=== "Real code"

    ```python linenums="266" title="embodiplan/action_model.py, lines 266-276 (check, signature)"
    --8<-- "embodiplan/embodiplan/action_model.py:266:276"
    ```

    ```python linenums="91" title="embodiplan/action_model.py, lines 91-100 (Violation)"
    --8<-- "embodiplan/embodiplan/action_model.py:91:100"
    ```

    ```python linenums="47" title="embodiplan/verifier.py, lines 47-65 (verify_step)"
    --8<-- "embodiplan/embodiplan/verifier.py:47:65"
    ```

    ```python linenums="433" title="embodiplan/action_model.py, lines 433-441 (simulate, signature)"
    --8<-- "embodiplan/embodiplan/action_model.py:433:441"
    ```

## 4. The SAGE gate and suffix repair

=== "Idea"

    **In one line:** SAGE runs every plan through the symbolic check; when a step fails at the robot, `replan` repairs only the rest of the plan (the suffix), checks it, and refines it once if it is invalid.

    ![plan, check, pass or repair the suffix](img/tp-fmt-gate.svg)

    *Left to right: the LLM plan goes through the check. Pass: it is used. A step that fails later (dashed) leads to a repair of the suffix only; the finished steps stay.*

    | Piece | What it does | Where |
    |---|---|---|
    | `flatten` | Joins sub-goal blocks and drops a step whose effect is already true (`MoveTo X` when already at X, `Find X` when X is found and the hand is empty), and redundant `Open`, `Close`, `TurnOn`, `TurnOff`. | `sage.py`:251, 272-294 |
    | `_flatten_owned` | The same, and records which block owns each kept step. | `sage.py`:272-294 |
    | `replan` | Repairs the sub-goal of the failed step, starting from the belief at the failure. It falls back to `_global_replan` when local repair is off, no blocks exist yet, or the task differs. | `sage.py`:807, 842-844 |
    | Suffix check | `_simulate(suffix, ...)`; on errors `_refine` runs once; the result is used only if it is not worse. | `sage.py`:888-914 |

    ??? note "Details: what `replan` does not do"
        It does not redo the finished steps. It appends the untouched future sub-goals after the repaired suffix. The memory examples for the prompt come from `memory.retrieve` (section 5).

=== "Real code"

    ```python linenums="251" title="embodiplan/sage.py, lines 251-259 (flatten, head)"
    --8<-- "embodiplan/embodiplan/sage.py:251:259"
    ```

    ```python linenums="272" title="embodiplan/sage.py, lines 272-294 (_flatten_owned)"
    --8<-- "embodiplan/embodiplan/sage.py:272:294"
    ```

    ```python linenums="807" title="embodiplan/sage.py, lines 807-816 (replan, signature)"
    --8<-- "embodiplan/embodiplan/sage.py:807:816"
    ```

    ```python linenums="842" title="embodiplan/sage.py, lines 842-844 (global replan fallback)"
    --8<-- "embodiplan/embodiplan/sage.py:842:844"
    ```

    ```python linenums="888" title="embodiplan/sage.py, lines 888-914 (check and refine the suffix)"
    --8<-- "embodiplan/embodiplan/sage.py:888:914"
    ```

## 5. The memory of past plans

=== "Idea"

    **In one line:** SAGE shows the LLM similar plans that worked before; `retrieve` finds them, `leave_one_out` hides the exact answer in an evaluation, and `memory_tools clean` filters a pool of episodes.

    <!-- no-diagram: a table of the clean reasons is the core of this section -->

    | Piece | What it does | Where |
    |---|---|---|
    | `retrieve(query, k, leave_one_out)` | Top-k examples. With leave-one-out an example whose task is the query or a near-duplicate is never returned. | `memory_retriever.py`:322-343 |
    | `same_task` | The matcher behind leave-one-out and `clean`; threshold `NEAR_THRESHOLD` 0.92. | `memory_tools.py`:39, 56 |
    | `clean(records, ...)` | Filters episodes in order and gives a `CleanReport`. | `memory_tools.py`:218 |
    | `python -m embodiplan.memory_tools clean` | The command line of `clean`. | `memory_tools.py`:321-325 |

    The categories `clean` drops (read from `_drop_reason`, `memory_tools.py`:238-253, and `_cap_per_task`):

    | Reason | Dropped when |
    |---|---|
    | `unparseable` | no task, or no plan |
    | `excluded` | the task is the same as, or near, a task in the exclude file (a test set) |
    | `unverified` | `verify_episode` fails: `verified` is false, `--require-verified` and none is recorded, or the plan breaks the action model |
    | `duplicate` | an earlier kept episode has the same task and the same plan |
    | `near_duplicate` | an earlier kept episode has a near-same task and the same plan signature |
    | `over_cap` | `--max-per-task N`: the task already has N kept episodes (shortest plans stay) |

    !!! warning "Read from code, nothing was run"
        The record format is from `docs/memory.md` of embodiplan; the docs say it. The `unverified` wording is in `verify_episode` (code below).

=== "Real code"

    ```python linenums="322" title="embodiplan/memory_retriever.py, lines 322-343 (retrieve, leave_one_out)"
    --8<-- "embodiplan/embodiplan/memory_retriever.py:322:343"
    ```

    ```python linenums="39" title="embodiplan/memory_tools.py, line 39 (NEAR_THRESHOLD)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:39:39"
    ```

    ```python linenums="56" title="embodiplan/memory_tools.py, lines 56-59 (same_task)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:56:59"
    ```

    ```python linenums="218" title="embodiplan/memory_tools.py, lines 218-236 (clean)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:218:236"
    ```

    ```python linenums="238" title="embodiplan/memory_tools.py, lines 238-253 (the drop reasons)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:238:253"
    ```

    ```python linenums="125" title="embodiplan/memory_tools.py, lines 125-139 (verify_episode)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:125:139"
    ```

    ```python linenums="321" title="embodiplan/memory_tools.py, lines 321-325 (the clean subcommand)"
    --8<-- "embodiplan/embodiplan/memory_tools.py:321:325"
    ```

## 6. Action model version

=== "Idea"

    **In one line:** the action rules have their own version, `ACTION_MODEL_VERSION` = `"1.0"`; change a precondition or effect, bump it and write it in the CHANGELOG.

    <!-- no-diagram: a short checklist table -->

    | Rule changes | What must change | Where |
    |---|---|---|
    | A precondition or an effect | Bump `ACTION_MODEL_VERSION`; list it in `CHANGELOG.md`. | `action_model.py`:16 (comment), `docs/rules.md` rule 2 |
    | Pinned behaviour | Update the edge-case tests (`tests/test_action_model.py`). | `action_model.py`:17 (comment) |
    | Recorded episodes | New episodes carry the version in the record (`action_model`); old ones keep the old one. | `sage.py`:1093-1097 |
    | robot_agent | It reads these rules through its own `action_model.py` and re-exports `ACTION_MODEL_VERSION`; it must not copy the rules. | `robot_agent/core/planning/action_model.py`:63-69 |

    The version is **not** the package version: `0.2.4` is a package release whose CHANGELOG title reads "(action model 1.0)".

    !!! warning "Read from code, nothing was run"
        The rule "bump on every rule change" is a convention written in a comment and in `docs/rules.md`. No test or check in the files read enforces it; not found.

=== "Real code"

    ```python linenums="29" title="embodiplan/action_model.py, line 29 (ACTION_MODEL_VERSION)"
    --8<-- "embodiplan/embodiplan/action_model.py:29:29"
    ```

    ```python linenums="16" title="embodiplan/action_model.py, lines 16-17 (the bump rule)"
    --8<-- "embodiplan/embodiplan/action_model.py:16:17"
    ```

    ```python linenums="1093" title="embodiplan/sage.py, lines 1093-1097 (the version goes into a record)"
    --8<-- "embodiplan/embodiplan/sage.py:1093:1097"
    ```

    ```python linenums="63" title="robot_agent/core/planning/action_model.py, lines 63-69 (re-export)"
    --8<-- "robot_agent/robot_agent/core/planning/action_model.py:63:69"
    ```

## Check yourself

1. How many fields has a plan step in the code, and which docs page lists more?
2. What is the difference between `check`, `verify_step` and `simulate`?
3. A step fails at the robot. What does SAGE repair, and what does it leave alone?

??? note "Answers"
    1. Two in the prompt schema: `action` and `object`. `docs/usage.md` lists `target` and `reason` too; a ReAct step carries both.
    2. `check` gives all violations of one step; `verify_step` returns only the first error as `(ok, code, reason)`; `simulate` runs `check` and `apply` over a whole plan.
    3. `replan` repairs the suffix from the failed step (checked, refined once if invalid). The finished steps stay.

## Sources and status

| Claim | File |
|---|---|
| Actions, step schema | `embodiplan/base.py` |
| Check, violation, simulate, version | `embodiplan/action_model.py`, `verifier.py` |
| Example plan | `embodiplan/tests/data/sage_prompts_0_2_3.txt` |
| Gate and repair | `embodiplan/sage.py` |
| Memory | `embodiplan/memory_retriever.py`, `memory_tools.py`, `docs/memory.md` |
| Rules | `embodiplan/docs/rules.md`, `CHANGELOG.md` |
| robot_agent re-export | `robot_agent/core/planning/action_model.py` |

**Read:** the files above and the explorer report for this page.
**Run:** nothing. No planner, LLM, THOR, test or robot was started.
**Not found / not verified:**

- Whether the CoT call count (1 in code, 2 in `docs/usage.md`) matters here: not part of this page.
- No test or lint that forces a version bump.

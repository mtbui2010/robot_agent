# How to add a skill

**Level: Understand.** Read the [robot_agent overview](../30-robot_agent/overview.md) first. For the result types, see [SkillResult and FailureCode](../30-robot_agent/internals/contract.md).

**Goal:** add a small read-only skill `lift_state` to a robot package, as it exists today in `aiworker_robot`. The same steps work for your own robot.

A **skill** is one thing the robot can do or read, such as `lift` or `where_am_i`. It is one Python function that takes `node` and keyword parameters and returns a small dict.

![Steps to add a skill](img/ht-add-skill.svg)

*Teal: the line you add to the skill table. Orange: the trap on restart (see "Watch out" below).*

| Piece | Where (example: `aiworker_robot`) | What it is for |
|---|---|---|
| The function | `aiworker_robot/skills/lift.py` | the code that runs |
| The skill table | `aiworker_robot/configs/skills_config.py` | name -> (module, function): how robot_agent finds it |
| The manifest entry | `aiworker_robot/configs/manifest.yaml` | what the planner knows: parameters, effects, allowed error codes |
| A test | `tests/test_skill_body.py` | the function never raises and returns the right codes |

**Before you start:** a robot package with `configs/skills_config.py` that exports `SKILL_CONFIGS` (a repo from `make new-robot` has one, see [add a robot](add-a-robot.md)). robot_agent must be able to import the package: its name is `ROBOT_SKILLS_PKG` (`robot_agent/README.md`, "Environment"). Use a new `lower_snake_case` name: in a hand-written dict a repeated key silently replaces the earlier one.

## Steps

=== "Idea"

    **In one line:** write a function, put its name in the skill table, describe it in the manifest, test it. At run time the registry follows the same path in reverse.

    ![What happens to lift_state at run time](img/ht2-skill-run.svg)

    *Teal: the table line you add (step 3). Orange: a saved `skills.json` is read first, so a new table line can stay unseen. The example is `lift_state` of `aiworker_robot`.*

    | # | Do this | Check it worked |
    |---|---|---|
    | 1 | Write the function: `node=None` first, then the named parameters. Add `@skill` from `robot_body.skill.wrapper`. | it returns a dict |
    | 2 | Return the right result (table below). | success has `isdone: True`; a failure has a real code |
    | 3 | Add one line to `SKILL_CONFIGS` in `configs/skills_config.py`. | `python -m robot_agent.contract.check_manifest <repo>` finds the function |
    | 4 | Add an entry to `configs/manifest.yaml` if the planner should use it. | `0 error(s), 0 warning(s)` |
    | 5 | Test the function directly: `skill(None, **params)` against a fake of the robot service. | `make test` is green |
    | 6 | Running agent: `POST /skills/reload`, then `GET /skills/status`. | `{"ok": true}` for the skill |

    **Step 1.** The registry calls it as `func(node=node, **params)` (`skill_registry.py:267`). `@skill` does three things (`wrapper.py:20-50`):

    | What it does | Why |
    |---|---|
    | refuses an unknown parameter with code `software` (`wrapper.py:38`) | a misspelt name must not be dropped silently |
    | turns any exception into a failed result (`wrapper.py:41-46`) | the function never crashes the run |
    | adds `ok` and `code` to a dict that has `isdone` | no skill can forget them |

    You may skip `@skill`: robot_agent only needs a callable that accepts `node=` and returns a dict (`robot_agent/README.md`, "No decorators for skill registration"). Then you build the result yourself.

    **Step 2.** What to return:

    | The skill ends with | Return | robot_agent reads it as |
    |---|---|---|
    | Success | `{'isdone': True, 'msg': 'lift at <h> m (0 = top)', 'height': <h>}` (extra keys are kept) | `SkillResult(ok=True)` |
    | A known failure | `fail('hw_fault', 'what went wrong')`, or `raise SkillError('why', 'unreachable')` | `SkillResult(ok=False, code=FailureCode.HW_FAULT)` |
    | A bad request | `raise SkillError('inputs is required')` (code defaults to `software`) | failure, code `software`: never retried |
    | An unexpected bug | just let it raise | `@skill` returns code `software` |

    A failure without a code becomes `software` (`result.py:20`), and `software` is not retried. Give a real code when you know one.

    ??? note "Details: how the core reads your dict"
        `SkillResult.from_legacy` turns the dict into a `SkillResult` (`run_skill`, line 317, calls it). A key `isdone` wins over `ok`. A `code` that is not a `FailureCode` is classified from the text of `msg` (`classify_legacy_failure`, `failures.py:60`), or kept in `data['legacy_code']`. The 15 codes are on the [contract page](../30-robot_agent/internals/contract.md) and in the [error-code reference](../80-reference/error-codes.md).

    **Step 3.** One line per skill, `name: (module_path, function_name)`. The new line is the one for `lift_state` (line 20). At start, robot_agent imports that module and registers each entry as an `internal` skill (`runtime.py:198-207`, `skill_registry.py:348-359`). The function itself is imported lazily, when the skill is first called (`_run_code`, line 258). A broken import shows up at call time, not at start.

    !!! warning "Watch out: a saved `skills.json` hides your new line"
        `_load_skills` returns early when a saved `skills.json` exists (`runtime.py:200-201`). A new line in `SKILL_CONFIGS` is then **not** read at the next start. Use `POST /skills/reload` (`api/skills.py:52`) or the refresh button of the Skills panel. It re-reads `skills_config.py`, keeps plan skills and aliases, and saves.

    ??? note "Details: the scaffold tool and its limit (`_PKG`)"
        `python -m robot_agent.new_skill <pkg> <name> [file] [--template generic|detect]` writes a stub and the table line (`robot_agent/robot_agent/new_skill.py`). The line it writes is `'<name>': (f'{_PKG}.<file>', '<name>')` (`new_skill.py:343`). That needs a `_PKG` name in `skills_config.py`, as `kcare_robot` has (line 4).

        `aiworker_robot` and a repo made by `make new-robot` define **no `_PKG`** (checked with grep) and keep skills in `skills/`. For them, edit the table by hand. The stub returns a plain dict (`{'isdone': True, 'msg': '<name> stub'}`), not a `FailureCode`. The tool does nothing when the name is already registered.

        A table need not be one literal dict: `aiworker_robot` adds whole groups with `SKILL_CONFIGS.update(...)` (`skills_config.py:33-36`).

    **Step 4.** The manifest says what the brain may assume. For a read-only skill the entry is short. `errors:` lists the codes the skill may return. The registry compares each returned code with that list (`skill_errors.py::checked`). By default (`warn`) an unlisted code only writes a log warning. With `ROBOT_AGENT_SKILL_ERRORS=strict` it becomes a `software` failure that keeps the original in `undeclared_code`. A skill only for buttons may stay out of the manifest: `aiworker_robot` does this for `robot_arm` and `vla_bin` (`skills_config.py:35-36`).

    **Step 5.** Test at least: one success, one bad request that moves nothing (a `software` failure), one service failure (its code), one garbage parameter (a failed result, never an exception). `tests/test_skill_contract.py` runs the last check for every motion skill. For a `make new-robot` repo, copy `tests/test_skills.py` (from `robot_body/robot_body/newrobot/templates/tests/test_skills.py.tmpl`): it starts the real robot service on a free loopback port and calls `base.goto(dx=0.2)`.

    **Step 6** is **Not run** here: it needs a running agent. `GET /skills/status` returns `{"ok": true}` or the import error for each internal skill (`api/skills.py:83`).

    ??? note "Details: the contract check (a real run)"
        It reads the table and the manifest without importing the robot and without ROS. It fails if a manifest skill is not in the table, if the function is missing, or if a manifest parameter does not fit the function (the header of `check_manifest.py`).

        ```text
        $ PYTHONPATH=robot_agent python3 -B -m robot_agent.contract.check_manifest aiworker_robot
        manifest .../aiworker_robot/aiworker_robot/configs/manifest.yaml (aiworker_robot, 20 skills): 0 error(s), 0 warning(s)
        ```

    The old page did not say it, so here it is: `aiworker_robot` has no test that calls `lift_state` itself (grep over `tests/`; the name only appears in the button lists of `test_sg2_buttons.py`). The Lift tests below cover `lift` and `dlift`. This is a gap in that repo, not on this page.

=== "Real code"

    **Step 1. The function.** The skill of this page, `lift_state`:

    ```python linenums="29" title="aiworker_robot/aiworker_robot/skills/lift.py, lines 29-33 (lift_state)"
    --8<-- "aiworker_robot/aiworker_robot/skills/lift.py:29:33"
    ```

    `SkillError` and the `@skill` wrapper (it binds the parameters first, then runs, then fixes the shape of the answer):

    ```python linenums="12" title="robot_body/robot_body/skill/wrapper.py, lines 12-52 (SkillError, skill)"
    --8<-- "robot_body/robot_body/skill/wrapper.py:12:52"
    ```

    How the registry calls it (`func(node=node, **params)`):

    ```python linenums="258" title="robot_agent/robot_agent/core/skill_registry.py, lines 258-270 (_run_code)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:258:270"
    ```

    **Step 2. The result.** `answer`, `fail` and `normalised`; the missing code becomes `software`:

    ```python linenums="5" title="robot_body/robot_body/skill/result.py, lines 5-22 (answer, fail, normalised)"
    --8<-- "robot_body/robot_body/skill/result.py:5:22"
    ```

    How robot_agent reads the dict:

    ```python linenums="317" title="robot_agent/robot_agent/core/planning/robot.py, lines 317-336 (run_skill)"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:317:336"
    ```

    ```python linenums="114" title="robot_agent/robot_agent/contract/types.py, lines 114-143 (from_legacy)"
    --8<-- "robot_agent/robot_agent/contract/types.py:114:143"
    ```

    ```python linenums="60" title="robot_agent/robot_agent/contract/failures.py, lines 60-69 (classify_legacy_failure)"
    --8<-- "robot_agent/robot_agent/contract/failures.py:60:69"
    ```

    **Step 3. The table line.** One line per skill. The new line is the one for `lift_state` (line 20):

    ```python linenums="18" title="aiworker_robot/aiworker_robot/configs/skills_config.py, lines 18-22 (SKILL_CONFIGS)"
    --8<-- "aiworker_robot/aiworker_robot/configs/skills_config.py:18:22"
    ```

    The table can be built from groups:

    ```python linenums="30" title="aiworker_robot/aiworker_robot/configs/skills_config.py, lines 30-36 (update)"
    --8<-- "aiworker_robot/aiworker_robot/configs/skills_config.py:30:36"
    ```

    At start the registry loads the table, unless a saved list exists:

    ```python linenums="198" title="robot_agent/robot_agent/runtime.py, lines 198-207 (_load_skills)"
    --8<-- "robot_agent/robot_agent/runtime.py:198:207"
    ```

    ```python linenums="333" title="robot_agent/robot_agent/core/skill_registry.py, lines 333-343 (load_saved)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:333:343"
    ```

    ```python linenums="348" title="robot_agent/robot_agent/core/skill_registry.py, lines 348-359 (load_from_skill_configs)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:348:359"
    ```

    The way out of the trap, `POST /skills/reload`:

    ```python linenums="52" title="robot_agent/robot_agent/api/skills.py, lines 52-79 (reload_skills)"
    --8<-- "robot_agent/robot_agent/api/skills.py:52:79"
    ```

    The scaffold tool needs a `_PKG` name. `kcare_robot` has one, `aiworker_robot` does not:

    ```python linenums="1" title="kcare_robot/kcare_robot/configs/skills_config.py, lines 1-10 (_PKG)"
    --8<-- "kcare_robot/kcare_robot/configs/skills_config.py:1:10"
    ```

    ```python linenums="331" title="robot_agent/robot_agent/new_skill.py, lines 331-349 (_register_in_skills_config)"
    --8<-- "robot_agent/robot_agent/new_skill.py:331:349"
    ```

    **Step 4. The manifest entry.** For a read-only skill, see the **Config** tab.

    The check of a returned code against `errors:`:

    ```python linenums="47" title="robot_agent/robot_agent/core/skill_errors.py, lines 47-58 (checked)"
    --8<-- "robot_agent/robot_agent/core/skill_errors.py:47:58"
    ```

    The contract check: the header, the printed line, and the parameter rules:

    ```python linenums="1" title="robot_agent/robot_agent/contract/check_manifest.py, lines 1-26 (header)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:1:26"
    ```

    ```python linenums="56" title="robot_agent/robot_agent/contract/check_manifest.py, lines 56-63 (Report.format)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:56:63"
    ```

    ```python linenums="293" title="robot_agent/robot_agent/contract/check_manifest.py, lines 293-299 (parameter rules)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:293:299"
    ```

    **Step 5. The tests.** `aiworker_robot` tests its lift like this:

    ```python linenums="85" title="aiworker_robot/tests/test_skill_body.py, lines 85-95 (Lift)"
    --8<-- "aiworker_robot/tests/test_skill_body.py:85:95"
    ```

    The rule that no skill raises (garbage parameters give a failed result):

    ```python linenums="31" title="aiworker_robot/tests/test_skill_contract.py, lines 31-36 (garbage parameters)"
    --8<-- "aiworker_robot/tests/test_skill_contract.py:31:36"
    ```

    The test a `make new-robot` repo starts with:

    ```python linenums="30" title="robot_body/robot_body/newrobot/templates/tests/test_skills.py.tmpl, lines 30-39 (new-robot test)"
    --8<-- "robot_body/robot_body/newrobot/templates/tests/test_skills.py.tmpl:30:39"
    ```

    **Step 6. Status of each skill.** Returns the import error or `{"ok": true}` per internal skill:

    ```python linenums="82" title="robot_agent/robot_agent/api/skills.py, lines 82-103 (skills_status)"
    --8<-- "robot_agent/robot_agent/api/skills.py:82:103"
    ```

=== "Config"

    The real manifest entry of the read-only skill `lift_state` (read, not run).

    ```yaml linenums="264" title="aiworker_robot/aiworker_robot/configs/manifest.yaml, lines 264-274 (lift_state)"
    --8<-- "aiworker_robot/aiworker_robot/configs/manifest.yaml:264:274"
    ```

## If it did not work

=== "Idea"

    **In one line:** each message comes from one stage of the call, so read the message first and find its stage.

    ![Where each message comes from](img/ht2-skill-errors.svg)

    *Orange: the message you see. Arrows: the order of the stages, and down to the message. One more case, a saved `skills.json`, hides a new table line and shows no message at all (last row).*

    | You see | Cause | Do this |
    |---|---|---|
    | `Skill "x" not registered` | the name is not in the registry (`skill_registry.py:227`) | add the table line, then `POST /skills/reload` |
    | `/skills/status` says `no function "x" in module` | the function name in the tuple is wrong | fix the second item of the tuple |
    | `bad parameters for x: ...` (code `software`) | the plan passed a parameter the function does not accept | add it to the signature, or fix the plan or the manifest `params` |
    | `x: software error: ...` | the function raised a bug; the message holds the exception text (`repr`) | find the bug in the code; see the box below for the traceback |
    | log: `returned the code 'c', which its manifest does not list` | `errors:` lacks the code | add it to `errors:`, or return another code |
    | `check_manifest` prints `ERROR skill 'x' (Action): param 'p' is not accepted by f() (takes ...)` | the YAML and the signature differ | make them equal |
    | `check_manifest` prints `ERROR ... f() requires 'p', which the manifest params do not declare` | a parameter without a default is missing in the manifest | declare it in `params` |
    | `check_manifest` prints `ERROR ... not in the skill registry (...)` | the manifest names a skill the table lacks | add the table line |
    | the new skill never appears after a restart | `skills.json` exists, so the table is not read | `POST /skills/reload` |

    ??? note "Details: the traceback, and a message that is not in the code"
        A skill under `@skill` that raises gives `x: software error: <repr>` and **no traceback**: the wrapper in `wrapper.py` neither logs nor stores one. `ROBOT_AGENT_DEBUG_RESPONSE=1` helps only for an exception that escapes the skill (no `@skill`): `_run_code` then logs the traceback and adds it to the response.

        The old page quoted a `check_manifest` message "cannot be taken". That text is **not found in the repository**. The real messages are in the last rows above (`check_manifest.py:296-299`).

    See also [debug](debug.md).

=== "Real code"

    **Not registered.** The registry does not know the name, and no model step matches:

    ```python linenums="213" title="robot_agent/robot_agent/core/skill_registry.py, lines 213-227 (_execute)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:213:227"
    ```

    **No function in the module.** `/skills/status` imports the module and looks for the name:

    ```python linenums="86" title="robot_agent/robot_agent/api/skills.py, lines 86-102 (skills_status)"
    --8<-- "robot_agent/robot_agent/api/skills.py:86:102"
    ```

    **Bad parameters, and a bug in the function.** Both come from the `@skill` wrapper:

    ```python linenums="32" title="robot_body/robot_body/skill/wrapper.py, lines 32-50 (bad parameters, software error)"
    --8<-- "robot_body/robot_body/skill/wrapper.py:32:50"
    ```

    **A raise that escapes the skill.** Only here the traceback is logged, and shown when the flag is on:

    ```python linenums="258" title="robot_agent/robot_agent/core/skill_registry.py, lines 258-285 (_run_code, except)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:258:285"
    ```

    ```python linenums="77" title="robot_agent/robot_agent/logging_config.py, lines 77-81 (debug_response_enabled)"
    --8<-- "robot_agent/robot_agent/logging_config.py:77:81"
    ```

    **Code not in the manifest list.** The warning, and the `strict` replacement:

    ```python linenums="47" title="robot_agent/robot_agent/core/skill_errors.py, lines 47-66 (checked, _as_software)"
    --8<-- "robot_agent/robot_agent/core/skill_errors.py:47:66"
    ```

    **`check_manifest` errors.** The registry rule and the two parameter rules:

    ```python linenums="269" title="robot_agent/robot_agent/contract/check_manifest.py, lines 269-272 (not in the registry)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:269:272"
    ```

    ```python linenums="293" title="robot_agent/robot_agent/contract/check_manifest.py, lines 293-299 (parameter rules)"
    --8<-- "robot_agent/robot_agent/contract/check_manifest.py:293:299"
    ```

    **A saved `skills.json` stops the table from being read.** `load_saved` returns True, so `_load_skills` returns before it reads the table:

    ```python linenums="198" title="robot_agent/robot_agent/runtime.py, lines 198-207 (_load_skills)"
    --8<-- "robot_agent/robot_agent/runtime.py:198:207"
    ```

## Sources and status

- Read: `robot_agent/robot_agent/core/skill_registry.py`, `runtime.py`, `api/skills.py`, `new_skill.py`, `core/skill_errors.py`, `core/planning/robot.py::run_skill`, `contract/check_manifest.py`, `logging_config.py`; `robot_body/robot_body/skill/{wrapper,result}.py`; `aiworker_robot` skills, table, manifest, tests; the `make new-robot` templates.
- Run: `python -m robot_agent.contract.check_manifest aiworker_robot` (read-only); `python -m robot_agent.new_skill --help`.
- **Not run:** the scaffold tool (it writes files), the `aiworker_robot` tests (they start a local fake server), `POST /skills/reload`, `GET /skills/status`. The "If it did not work" rows are read from the code, not triggered.

## Check yourself

1. In which files do you touch code or data to make a new skill visible to the planner?
2. A skill returns `{'isdone': False, 'msg': 'no'}` with no code. What code does the core see, and why does it matter?
3. You added a table line and restarted, but the skill is missing. Most likely cause and fix?

??? success "Answers"
    1. The skill's own module, `configs/skills_config.py` (the table) and `configs/manifest.yaml` (the planner's view).
    2. With `@skill` or `normalised`, `software` (`result.py:20`). A bare dict without `@skill` is classified from the text of `msg` (`classify_legacy_failure`, `failures.py:60`), and `unknown` if nothing matches. `software` is never retried, so a missing code can stop a run that a real code would have recovered.
    3. A saved `skills.json` stops the table from being read at start (`runtime.py:200`). Call `POST /skills/reload`.

# Internals: the closed loop

**Level: Internals.** Read the [robot_agent overview](../overview.md) and [layers and options](../concepts.md) first. Each block has two tabs: **Idea** (what and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** a run is a closed loop. The robot looks, asks a planner for steps, turns each step into a skill call, runs it, checks the result, and asks for a fix when the check fails.

![The loop: look, plan, map, act, verify, replan](../img/agent-loop-flow.svg)

*Real example thread: "take the apple to the dining table". The teal block is the one that decides. After a fix, the run goes back to "Pick the skill" (that arrow is not drawn). The names Perceive, Plan, Map, Act, Verify, Replan are this guide's labels; the code calls the same stages observe, `generate_plan`, `to_skill`/`_bind`, `run_skill`, `verify`, `replan`.*

**The whole brain on one picture.** The loop (left), the services it reads and writes (top right), and the planner with its LLM (bottom). The figure keeps its text size: on a narrow page, scroll it sideways.

<div class="big-figure"><img src="../img/brain-loop.svg" alt="The closed loop with its services, the planner backends and the LLM server"></div>

*Read from code, not run. Blocks 1 to 6 are the stages of `ClosedLoop.run_blocking`; green is a passing step, red is a failure. The Replan arrow returns to Map because a fix replaces only the steps after the finished ones (`_maybe_replan`); at most `max_replans` fixes (default 3) are allowed.*

| Block | What it is | Code |
|---|---|---|
| Observe, Plan | `_cl_plan` looks, asks the planner, `_cl_certify` checks every step can be bound | `loop.py:616`, `loop.py:676` |
| Map, Act | `ActionMapper.to_skill` turns a step into a skill; `run_skill` runs it | `mapper.py:59`, `loop.py:757` |
| Verify | `StepVerifier`: `isdone`, then symbolic, VLM, sensors | `verify.py:106` |
| Replan | `_maybe_replan` splices the new steps after the finished ones | `loop.py:902` |
| Services | `WorldState`, `RunLogger`, `RunManager` | `base.py:49`, `records.py:144`, `run_manager.py:382` |
| Planner | protocol, SAGE (default, `ROBOT_AGENT_PLANNER`), `llm_direct`, `get_planner` | `base.py:263`, `pyplanner_sage.py:273`, `llm_direct.py:85`, `registry.py:136` |
| AI cards | `STEP_CARDS`: the model used by each step kind | `ai_cards/names.py:8` |

The events of one successful run, as the repository's own page prints them (`robot_agent/docs/explain/02_one_command_end_to_end.md`, lines 119-133, a demo with a fake robot; **I did not run it**, I copied it):

```text
[core    ] step_start {"skill": "move", "action": "MoveTo", "object": "desk@study room"}
[core    ] step_verify {}
[core    ] step_done {"status": "success"}
[core    ] step_start {"skill": "find", "action": "Find", "object": "apple"}
[core    ] step_start {"skill": "pick", "action": "Pick", "object": "apple"}
[core    ] step_start {"skill": "move", "action": "MoveTo", "object": "dining table@kitchen"}
[core    ] step_start {"skill": "place", "action": "Place", "object": "dining table@kitchen"}
[core    ] status {"msg": "Checking the goals..."}
[core    ] goal_check {"ok": true}
[core    ] done {"status": "success", "msg": ""}
```

Two kinds of lines are left out: the repository page drops the repeated `step_verify` and `step_done` lines of the last four steps, and I dropped its `[robot   ]` lines. There was no failing step in this run, so **no replan example is shown here** (marked gap: no stored real run with a replan was found).

## 1. Two loops, one choice

=== "Idea"

    **In one line:** there are two loop classes. `ClosedLoop` is the plain loop. `AssistLoop` *is a* `ClosedLoop` and adds understanding, questions to the person and a guard on every step.

    ![A request names a planner; loop_choice picks AssistLoop, plain ClosedLoop or the older open path](../img/lp-choice.svg)

    *Caption: the task "take the apple to the dining table" arrives with `planner = assist`. The demo run quoted above used the `AssistLoop` (its four phases show in that page). The teal block decides. `loop_choice` is in `planner_names.py`; the branch that builds the loop is in `unified_agent.py`.*

    | Request `planner` | Loop that runs | Source |
    |---|---|---|
    | `assist` | `AssistLoop` around the SAGE planner | `loop_choice`:69 |
    | `sage_plain` | plain `ClosedLoop` around SAGE | `loop_choice`:69 |
    | `direct` | plain `ClosedLoop` around `llm_direct` | `loop_choice`:69 |
    | nothing chosen | the older open-loop path, unless `plan_only` or `ROBOT_AGENT_CLOSED_LOOP=1` | `_Loop`:416, comment at 405 |

    The rest of this page follows `ClosedLoop` first (short, one function per stage), then shows what `AssistLoop` does at the same stage. `AssistLoop.__init__` takes the same arguments as `ClosedLoop` and calls `super().__init__`.

    ??? note "Details: the environment can choose too"
        `loop_choice` (`loop_choice`:69) says "assist" in two cases: the request names `assist`, or the request gives no usable backend (no name, or a name that is not a planner) and the environment variable `ROBOT_AGENT_PLANNER` is `assist`. A request that names a known planner such as `direct` wins over the variable.

=== "Real code"

    ```python linenums="403" title="robot_agent/robot_agent/core/unified_agent.py, lines 403-423"
    --8<-- "robot_agent/robot_agent/core/unified_agent.py:403:423"
    ```

    ```python linenums="69" title="robot_agent/robot_agent/core/planning/planner_names.py, lines 69-82"
    --8<-- "robot_agent/robot_agent/core/planning/planner_names.py:69:82"
    ```

## 2. The skeleton: `run_blocking`

=== "Idea"

    **In one line:** a run is a Python *generator*. It `yield`s one event dict at a time, and the caller (WebSocket, CLI) sends each event on.

    ![Open the run, say task_start, then three stages in a row; an exception becomes a crash event](../img/lp-skeleton.svg)

    *Caption: the plain `ClosedLoop` for the apple task. "5 steps" is the plan of the demo run quoted above. The teal block is where the robot moves. Each stage function returns `True` when the run has already ended. `AssistLoop` has four stages instead of three: understand, plan, execute, final check (`_run_blocking`:386-392).*

    | Step | Plain `ClosedLoop` | `AssistLoop` | Where |
    |---|---|---|---|
    | open | `_open_run` makes a `RunContext` with a `run_id` and a JSONL log | same, plus places, memory, LLM budget | `run_blocking`:594, `_run_blocking`:358 |
    | start | reconcile belief, say `task_start` | same, then `on_start` hook | `_reconcile`:599, `on_start`:366 |
    | stages | `_cl_plan`, `_cl_execute`, `_cl_finish` | `_understand_phase`, `_plan_phase`, `_execute_phase`, `_final_check` | 606-610, 386-392 |
    | crash | `_crashed` event | cancel gives `aborted`, else `_crashed` | 611, 393 |

    Every event goes through `RunContext.ev` (`ev`:247), which also writes it to the run's log. Each stage returns `True` when the run already ended.

    ??? note "Details: a crash is an event, not a traceback"
        Any exception inside a stage is caught at `run_blocking`:611 and sent as one `_crashed` event; `_close_run` always runs after it (`run_blocking`:613). The `AssistLoop` separates a cancel from a crash: a cancel becomes `aborted` with the message "Cancelled by user" (`_run_blocking`:393-396).

=== "Real code"

    ```python linenums="594" title="robot_agent/robot_agent/core/planning/loop.py, lines 594-614"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:594:614"
    ```

    ```python linenums="358" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 358-399"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:358:399"
    ```

    ```python linenums="247" title="robot_agent/robot_agent/core/planning/loop.py, lines 247-257"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:247:257"
    ```

## 3. Perceive: look at the world

=== "Idea"

    **In one line:** ask the robot adapter what it sees, add what the robot *believes* about itself (position, what is in the hand), and give both to the planner as text.

    ![Look around, add the belief, hand the text to the planner; a failed look gives empty text](../img/lp-perceive.svg)

    *Caption: the first look for the apple task. The repository page I copied the demo from does not print what the fake robot answered, so no observation text is quoted here (marked gap). The teal block adds the line `Robot state: ...`. The orange block is the failure path. The "AssistLoop" branch builds a longer text instead.*

    | Step | Rule to remember | Where |
    |---|---|---|
    | 1 | `observe` goes through the robot adapter only. A failure gives `("", [])`, never a crash. | `RobotView.observe`:196 |
    | 2 | The belief (`r.world`) is appended as `Robot state: ...`. | `_cl_plan`:616 |
    | 3 | `AssistLoop` builds a richer text: places, goals, belief, places already searched, option notes. | `_obs`:450 |
    | 4 | `AssistLoop` also reconciles the belief with sensors at the start and after a pause. | `_reconcile`:482 |

    ??? note "Details: a failed look looks like an empty room"
        `RobotView.observe` catches every exception and returns `("", [])` (`observe`:196-201). Nothing is logged there. The planner then plans with no visible objects, so a broken camera can show up later as a plan that searches for things, not as an error at this stage. The belief line is added inside its own `try` that ignores errors (`_cl_plan`:616).

=== "Real code"

    ```python linenums="616" title="robot_agent/robot_agent/core/planning/loop.py, lines 616-626"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:616:626"
    ```

    ```python linenums="196" title="robot_agent/robot_agent/core/planning/robot.py, lines 196-207"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:196:207"
    ```

    ```python linenums="450" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 450-460"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:450:460"
    ```

    ```python linenums="482" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 482-495"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:482:495"
    ```

## 4. Plan: ask the planner, then certify

=== "Idea"

    **In one line:** the planner makes the steps. The loop never invents steps itself; it only checks them.

    ![Ask the planner for steps, check each one can run, ask for one fix if not, then the plan is ready](../img/lp-plan.svg)

    *Caption: the apple task. The demo's planner was scripted and returned five steps (MoveTo desk, Find apple, Pick apple, MoveTo dining table, Place). The teal block is the check; for the `AssistLoop` it is the gate (`gate {"problems": []}` in the quoted demo). Orange blocks end the run or need a fix. After "Plan is ready" the run goes on to Map.*

    | Step | Rule to remember | Where |
    |---|---|---|
    | 1 | The backend is chosen by name (`sage`, `llm_direct`, or a plug-in). Options may add constructor keys. | `_make_planner`:360 |
    | 2 | `generate_plan(task, obs, visible)` returns `(steps, meta)`. An error becomes a `done failed`, not a traceback. | `_cl_plan`:632 (see the next tab) |
    | 3 | Plan-only mode stops here with `done planned`. | `plan_only`:651 |
    | 4 | The plain loop only checks that every step can be bound to a skill. If not, one replan, else `done failed`. | `_cl_certify`:676 |
    | 5 | `AssistLoop` checks the plan against rules (the *gate*), repairs it symbolically, then through the planner, then once with a fresh plan. A plan still critical never runs. | `_generate_and_certify`:63 |

    ??? note "Details: one budget for two jobs"
        The one fix in the plain loop's check (step 4) counts on the same `r.replans` counter, against the same `max_replans` limit, that a failed step uses later (`_cl_certify`:685). A plan that needed its fix before the first step leaves one replan less for the run. The default limit is 3, read from `ROBOT_AGENT_MAX_REPLANS` when the loop is built.

=== "Real code"

    ```python linenums="360" title="robot_agent/robot_agent/core/planning/loop.py, lines 360-383"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:360:383"
    ```

    ```python linenums="628" title="robot_agent/robot_agent/core/planning/loop.py, lines 628-657"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:628:657"
    ```

    ```python linenums="676" title="robot_agent/robot_agent/core/planning/loop.py, lines 676-704"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:676:704"
    ```

    ```python linenums="63" title="robot_agent/robot_agent/core/planning/phases/certify.py, lines 63-92"
    --8<-- "robot_agent/robot_agent/core/planning/phases/certify.py:63:92"
    ```

## 5. Map: from a plan step to a skill call

=== "Idea"

    **In one line:** a planner step is `{action, object}` (for example `MoveTo dining table@kitchen`). Mapping turns it into `(skill, params)` (for example `move`, `{"inputs": ...}`) or says "no skill for this".

    ![One plan step goes to the robot adapter or to the tables, and comes out as a skill call, a no-op or no skill](../img/lp-map.svg)

    *Caption: step 4 of the demo plan. The quoted demo logged `step_start {"skill": "move", ... "object": "dining table@kitchen"}`, and its robot package was `RobotView(NamemapAdapter(...))`, so the "with adapter" path ran. The `AssistLoop` reaches the same adapter through `_bind` and `RobotView.bind`. The teal block is the path used in the demo; the orange block is the refusal.*

    | Step | Rule to remember | Where |
    |---|---|---|
    | 1 | A step that already names its skill is checked against the robot's skills. | `ActionMapper.to_skill`:113 |
    | 2 | With a robot adapter, the adapter binds. `Unbindable` becomes `Unmappable`. | `to_skill`:138-143 |
    | 3 | No-op actions return `None`: the step succeeds without touching the robot. | `to_skill`:146 |
    | 4 | Otherwise: supported action, skill-map entry, object name, then `{"inputs": value}`. | `to_skill`:156-185 |
    | 5 | `AssistLoop` binds with `_bind`, which goes `RobotView.bind` -> `adapter.bind`, then adds typed arguments and the instance the person chose. | `_bind`:25, `RobotView.bind`:98 |
    | 6 | Before any motion, `_unbindable` simulates the plan and lists steps that cannot bind. | `_unbindable`:659 |

    ??? note "Details: with an adapter, the tables are never read"
        In `to_skill`, the line `return self._adapter.bind(step, world)` (`to_skill`:138-143) comes before the no-op list, `SUPPORTED_ACTIONS` and `SKILL_MAP`. So those three only matter when a mapper has no adapter. The rule "a `Pick` with no object takes the last found object" (`to_skill`:167-172) lives in the same table path. `_unbindable`:659 replays each step's effect on a copy of the belief, so a `Pick` that follows a `Find` is checked as if the `Find` had run.

=== "Real code"

    ```python linenums="113" title="robot_agent/robot_agent/core/planning/mapper.py, lines 113-147"
    --8<-- "robot_agent/robot_agent/core/planning/mapper.py:113:147"
    ```

    ```python linenums="156" title="robot_agent/robot_agent/core/planning/mapper.py, lines 156-185"
    --8<-- "robot_agent/robot_agent/core/planning/mapper.py:156:185"
    ```

    ```python linenums="25" title="robot_agent/robot_agent/core/planning/phases/exec_helpers.py, lines 25-48"
    --8<-- "robot_agent/robot_agent/core/planning/phases/exec_helpers.py:25:48"
    ```

    ```python linenums="98" title="robot_agent/robot_agent/core/planning/robot.py, lines 98-110"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:98:110"
    ```

    ```python linenums="659" title="robot_agent/robot_agent/core/planning/loop.py, lines 659-674"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:659:674"
    ```

## 6. Act: run one step

=== "Idea"

    **In one line:** `run_skill` is the one place where whatever a skill returns (a dict, a bool, a sentence, an exception) becomes a `SkillResult`. See [SkillResult and FailureCode](contract.md).

    ![Guard the step, announce it, run the skill, get one SkillResult, then check whether a stop was asked](../img/lp-act.svg)

    *Caption: step 4 of the demo, `step_start` with skill `move`. The first block and the orange "Camera is stale" block exist only in the `AssistLoop` (`_run_step`:235); the plain loop starts at "Announce step". The teal block is `run_skill`. The orange "Stop asked?" block ends the run: no verify, no replan.*

    | Step | Rule to remember | Where |
    |---|---|---|
    | 1 | Say `step_start`, call `run_skill`, store the result as the old dict form. | `_cl_step`:757 |
    | 2 | An exception from the skill is a failed result, with the code read from its text. | `run_skill`:317 |
    | 3 | If a stop was requested while the skill ran, end the run: no verify, no replan (a replan would start the robot moving again). | `_cl_step`:784 |
    | 4 | `AssistLoop` adds, before the skill: an option may forbid or replace the step, then `_guard` checks preconditions. A stale camera before a Find gives `perception_unavailable` without running it. | `_run_step`:235 |

    ??? note "Details: no yes-or-no is a failure"
        `run_skill` calls `SkillResult.from_legacy(raw, strict=strict)` and `strict` is `True` by default (`run_skill`:317, `run_skill`:336). With `strict`, a skill that returns `None`, or a dict with neither `isdone` nor `ok`, is a failed step (code `unknown`), not a silent success (`contract/types.py::SkillResult.from_legacy`). A plain sentence is a success. A skill that raises is also turned into a failed result (`run_skill`:329), so `_cl_step` never sees an exception from a skill.

=== "Real code"

    ```python linenums="757" title="robot_agent/robot_agent/core/planning/loop.py, lines 757-786"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:757:786"
    ```

    ```python linenums="317" title="robot_agent/robot_agent/core/planning/robot.py, lines 317-336"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:317:336"
    ```

    ```python linenums="235" title="robot_agent/robot_agent/core/planning/phases/execute.py, lines 235-282"
    --8<-- "robot_agent/robot_agent/core/planning/phases/execute.py:235:282"
    ```

## 7. Verify: did it really work?

=== "Idea"

    **In one line:** a skill saying "done" is not enough. Layers of checks run in order and the first failing layer gives the reason.

    ![Four layers of checks in a row, then one verdict: update the belief, or go to Replan](../img/lp-verify.svg)

    *Caption: step 3 of the demo, `Pick apple`. The quoted demo printed `step_verify {}` and `step_done {"status": "success"}` for its first step; the content of the layers is not in the page I copied. If layer 1 fails, the function returns at once and layers 2 to 4 never run. The orange block stands for the replan stage: the run goes back to Map after it (that arrow is not drawn).*

    | Layer | What it asks | Where |
    |---|---|---|
    | 1 `isdone` | the skill's own answer. If it failed, stop here. | `StepVerifier.verify`:136 |
    | 2 `symbolic` | do the step's declared effects hold in the belief? | `verify`:155-160 |
    | 3 `vlm` | optional picture check (manifest specs, or a legacy hook) | `verify`:162-188 |
    | 4 sensors | the skill's own sensor specs; none declared = unknown | `verify`:186 |

    `verdict`:247 says ok only if every layer passed, and the reason is the first failing detail. No results at all means "not verified", which fails. On success the belief gets the step's effect (`_cl_succeeded`:813; `AssistLoop`: `_step_succeeded`:30). `AssistLoop._post_check`:504 adds a stale-pose check and the robot pack's own verifiers.

    ??? note "Details: a broken picture check does not fail the step"
        If the legacy VLM hook raises, the code records a *passing* `vlm` result with the text `vlm hook error (skipped)` (`verify`:177-183). The comment there says why: a broken or unavailable hook must never hard-fail an otherwise good step. The failure is visible in the log, but it does not start a replan.

=== "Real code"

    ```python linenums="136" title="robot_agent/robot_agent/core/planning/verify.py, lines 136-160"
    --8<-- "robot_agent/robot_agent/core/planning/verify.py:136:160"
    ```

    ```python linenums="162" title="robot_agent/robot_agent/core/planning/verify.py, lines 162-188"
    --8<-- "robot_agent/robot_agent/core/planning/verify.py:162:188"
    ```

    ```python linenums="247" title="robot_agent/robot_agent/core/planning/verify.py, lines 247-258"
    --8<-- "robot_agent/robot_agent/core/planning/verify.py:247:258"
    ```

    ```python linenums="813" title="robot_agent/robot_agent/core/planning/loop.py, lines 813-831"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:813:831"
    ```

    ```python linenums="30" title="robot_agent/robot_agent/core/planning/phases/recover.py, lines 30-57"
    --8<-- "robot_agent/robot_agent/core/planning/phases/recover.py:30:57"
    ```

    ```python linenums="497" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 497-511"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:497:511"
    ```

## 8. Replan: when a step fails

=== "Idea"

    **In one line:** first ask "can a retry help?" (the recovery policy by `FailureCode`). If not, stop. If yes, get a fresh look, ask the planner for a new rest of the plan, and splice it in after the steps already done.

    ![A failed Find: ask the policy, look again, ask the planner for new steps, then back to Map](../img/lp-replan.svg)

    *Caption: a real scenario from `robot_agent/tests/test_assist_loop_fake_robot.py:53-65` (`test_find_miss_goes_to_planner_replan`; I did not run it). The apple is on the counter, not on the desk, so `Find apple` fails with "apple not found"; the scripted planner answers with a new plan that starts `MoveTo counter@kitchen`, and the test expects `success`. The figure shows the plain-loop order; the `AssistLoop` tries in-place fixes before the planner. Orange blocks end the run, or mark the jump back: the run goes back to Map with the first new step (that arrow is not drawn).*

    | Step | Rule to remember | Where |
    |---|---|---|
    | 1 | A failed step makes a `FailureCode`. | `_cl_failed`:833 (`failure_code`:841) |
    | 2 | `stops_now(code)` (an e-stop, a skill bug) ends the run, no retry. | `_cl_failed`:843 |
    | 3 | Else observe again and call the bounded replan. `max_replans` caps it. | `_maybe_replan`:902 |
    | 4 | The new steps replace the rest of the plan: `completed + suffix`. | `_maybe_replan`:922 |
    | 5 | `AssistLoop` first tries to fix in place (retry, ask the person), and only then asks the planner. The new suffix must pass the gate again; an uncertified suffix is dropped. | `_step_failed`:513, `_sage_replan`:28 |

    The recovery rules themselves (which code allows which retry) are on the [recovery page](recovery.md).

    ??? note "Details: a replan that crashes still costs one"
        `_maybe_replan` adds one to `replans` before it calls the planner. If `planner.replan` raises, the suffix becomes empty and the reason gets the text `; replan failed: ...` (`_maybe_replan`:909-916). The loop then has only the finished steps and no new ones, so the plain loop ends the run as failed with "the planner has no new plan" (`_cl_replan`, in the same file).

=== "Real code"

    ```python linenums="833" title="robot_agent/robot_agent/core/planning/loop.py, lines 833-855"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:833:855"
    ```

    ```python linenums="902" title="robot_agent/robot_agent/core/planning/loop.py, lines 902-923"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:902:923"
    ```

    ```python linenums="28" title="robot_agent/robot_agent/core/planning/phases/replan.py, lines 28-63"
    --8<-- "robot_agent/robot_agent/core/planning/phases/replan.py:28:63"
    ```

    ```python linenums="513" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 513-561"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:513:561"
    ```

## 9. Done: one final event

=== "Idea"

    **In one line:** a run is a success only if every planned step ran. A plan cut short is a failure with a reason.

    ![After the last step the goals are checked; success or failed, then one done event](../img/lp-done.svg)

    *Caption: the end of the demo run. After `Place dining table@kitchen` the demo printed `status {"msg": "Checking the goals..."}`, then `goal_check {"ok": true}` and `done {"status": "success", "msg": ""}`. The figure shows the `AssistLoop`; the plain `ClosedLoop` asks "did every step run?" instead (table below). The teal block is the one that decides; the orange block carries its reason in `msg`.*

    | Loop | Rule to remember | Where |
    |---|---|---|
    | `ClosedLoop` | no steps, or stopped early: `failed`. Else `success`. Then one `done` event. | `_cl_finish`:857 |
    | `AssistLoop` | success only if every goal holds in the belief **and** was seen to hold. Options may speak first (`on_final`, `on_goals_met`). | `_final_check`:133 |

    ??? note "Details: the plain loop never looks at the goals"
        `ClosedLoop` has no goal check. Its `success` means "every planned step ran and verified", and the code says so in a comment: "this loop never looks at its goals, so a success is a belief" (`_cl_finish`:867). Only the `AssistLoop` turns "the steps ran" into "the goals were seen to hold" (`_final_check`:133).

=== "Real code"

    ```python linenums="857" title="robot_agent/robot_agent/core/planning/loop.py, lines 857-876"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:857:876"
    ```

    ```python linenums="133" title="robot_agent/robot_agent/core/planning/phases/verify_goals.py, lines 133-148"
    --8<-- "robot_agent/robot_agent/core/planning/phases/verify_goals.py:133:148"
    ```

## Check yourself

1. Which function turns whatever a skill returns into a `SkillResult`?
2. In the plain loop, what are the three stage functions `run_blocking` calls?
3. Why does a cancelled step not trigger a replan?
4. Which layer of `StepVerifier.verify` runs even when the skill reported failure?
5. How is `AssistLoop` related to `ClosedLoop`?

## Sources and status

Read from code: `core/planning/loop.py`, `assist_loop.py`, `mapper.py`, `verify.py`, `robot.py`, `planner_names.py`, `phases/{certify,execute,exec_helpers,recover,replan,verify_goals}.py`, `core/unified_agent.py`. Also `robot_agent/docs/CLOSED_LOOP_ARCHITECTURE.md` (old; it names `ClosedLoop` only and a Mermaid figure, and the newer `AssistLoop` is not in it) and `docs/explain/02_one_command_end_to_end.md` (the event excerpt). Also `robot_agent/tests/test_assist_loop_fake_robot.py` (lines 53-65: the apple scenario behind the replan figure), `contract/types.py::SkillResult.from_legacy`, and `core/planning/planner_names.py`.

**Not run:** no loop, test or demo was executed by me. The event excerpt is quoted from the repository's page. The nine stage figures (`lp-*.svg`) tell one story with the apple task; each figure's caption says which values are real (copied from that page or the test) and which are only labels. The figures were rendered and checked for cut text, not tied to a live run.

Disagreement: `docs/architecture.md` says `assist_loop.py` has about 4200 lines. The file now has 561; the phases live in `core/planning/phases/`. The code is right.

??? success "Answers"
    1. `run_skill` (`robot.py:317`), via `SkillResult.from_legacy`.
    2. `_cl_plan`, `_cl_execute`, `_cl_finish` (`loop.py:606-610`).
    3. A replan would start the robot moving again; the loop ends the run instead (`loop.py:784`).
    4. Only layer 1 (`isdone`): it always runs, and a failure there returns at once.
    5. `AssistLoop` is a subclass of `ClosedLoop` (`assist_loop.py:110`). It adds phases, questions and a per-step guard.

# Internals: the recovery policy

**Level: Internals.** Read [SkillResult and FailureCode](contract.md) first; this page starts where a step has already failed and carries a `FailureCode`. Each block has two tabs: **Idea** and **Real code** (embedded from the repository).

**In one sentence:** a table keyed by `FailureCode` tells the loop what to do after a failed step (retry, look again, move closer, ask, replan or stop), and how many times to do it before the next action.

![From a failed step to an action](../img/contract-recovery-flow.svg)

*Real example: a Pick fails with "gripper is empty", so the code is `grasp_failed`. Its rule is "retry once, then replan": the 1st failure retries, the 2nd and later replan. Orange border: codes whose rule forbids any retry. Teal border: the table lookup. The table is `contract/recovery.py`.*

A short run you can repeat (read-only; in the `robot_agent` folder; run on 2026-12-23):

```bash
PYTHONPATH=. python3 -B -c "from robot_agent.contract import RecoveryPolicy; p = RecoveryPolicy(); print([p.decide('absent', n).value for n in range(1, 6)]); print([p.decide('grasp_failed', n).value for n in range(1, 4)]); print(p.rule_for('garbage').action.value)"
```
```
['continue_search', 'continue_search', 'continue_search', 'ask_help', 'ask_help']
['retry', 'replan', 'replan']
verify
```

Read it as: "not found" keeps searching for three failures and then asks the person; a failed grasp retries once and then replans; an unknown code is treated as `unknown` (observe first).

## 1. The ten actions: `Recovery` (`recovery.py:20`)

=== "Idea"

    **In one line:** a fixed list of ten things the loop knows how to do after a failure.

    <!-- no-diagram: lookup list of ten names, no order of steps -->

    | Action | In plain words |
    |---|---|
    | `retry` | run the same skill again, in place |
    | `refind` | look for the object again (it moved or fell) |
    | `reapproach` | move or turn to get closer, then try again |
    | `continue_search` | look at the next place the belief suggests |
    | `verify` | observe what really happened before choosing |
    | `wait_health` | wait, ask the adapter `health()`, try again |
    | `health_check` | ask `health()` once, then go on |
    | `ask_help` | ask the person (clear the way, move it closer) |
    | `replan` | ask the planner to repair the plan from this step |
    | `stop` | end the run and say why |

    ??? note "Details: the policy only names the action"
        The enum says *what*; the loop decides *how*. For example `continue_search` is run by `_recover_find` and `retry` on a Pick by `_recover_pick` (section 5 and 6). The enum is a `str` enum, so a robot can write `"ask_help"` as plain text in a config.

=== "Real code"

    ```python linenums="20" title="robot_agent/contract/recovery.py, lines 20-30 (Recovery)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:20:30"
    ```

## 2. One rule: `RecoveryRule` (`recovery.py:34`)

=== "Idea"

    **In one line:** a rule is "do this action N times, then do that one"; `next_after(attempts)` picks the answer for the n-th failure.

    ![One rule answering the 4th failure](../img/ct-rule-count.svg)

    *Real example: the `absent` rule (`retries=3`, `then=ask_help`, `recovery.py:82`). The 1st to 3rd failure of a step are answered with `continue_search`; the 4th gets `ask_help` (output of the command at the top of this page). Teal border: the one comparison in `next_after` (line 60). Orange border: the end when `then` is empty.*

    | Field | Meaning | Default |
    |---|---|---|
    | `action` | the first answer | (required) |
    | `retries` | how many failures are answered with `action` | 1 |
    | `then` | the answer after those; `None` means `stop` | `None` |
    | `retry_allowed` | `False`: never repeat the failed skill (e-stop, bug) | `True` |
    | `mark_searched` | a failed Find counts the place as searched | `False` |
    | `report` | tell the person or operator the reason | `False` |
    | `note` | one line of why | empty |

    The one formula (`next_after`, line 57): if `attempts <= max(retries, 1)` return `action`, else return `then`, or `stop` when `then` is empty.

    ??? note "Details: `coerce` lets a config be a string, a dict or a rule"
        `RecoveryRule.coerce` (line 44) accepts a rule, a bare action name (`"ask_help"`), or a dict with `action` and optional `then`. Anything else raises `TypeError`. This is how a robot writes overrides in YAML or Python (section 4).

=== "Real code"

    ```python linenums="33" title="robot_agent/contract/recovery.py, lines 33-63 (RecoveryRule)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:33:63"
    ```

## 3. The default table: `DEFAULT_RECOVERY` (`recovery.py:66`)

=== "Idea"

    **In one line:** one entry per failure code, the same for every robot unless the robot overrides it. All 15 entries, read from the code and checked by running it:

    <!-- no-diagram: lookup table, one row per code, no order of steps -->

    | Code | First answer, tries | Then | Retry allowed | Reported |
    |---|---|---|---|---|
    | `absent` | `continue_search`, 3 (marks the place searched) | `ask_help` | yes | no |
    | `perception_unavailable` | `wait_health`, 2 | `stop` | yes | yes |
    | `unreachable` | `reapproach`, 1 | `replan` | yes | no |
    | `blocked` | `retry`, 1 | `ask_help` | yes | no |
    | `grasp_failed` | `retry`, 1 | `replan` | yes | no |
    | `dropped` | `refind`, 1 | `replan` | yes | yes |
    | `hw_fault` | `health_check`, 1 | `stop` | yes | yes |
    | `timeout` | `health_check`, 1 | `replan` | yes | no |
    | `unknown` | `verify`, 1 | `replan` | yes | no |
    | `busy` | `wait_health`, 2 | `stop` | yes | yes |
    | `estop` | `stop` | (none) | **no** | yes |
    | `cancelled` | `stop` | (none) | **no** | no |
    | `software` | `stop` | (none) | **no** | yes |
    | `budget_exceeded` | `stop` | (none) | **no** | yes |
    | `unsupported` | `stop` | (none) | **no** | yes |

    Three patterns to remember: a *world* problem (not there, too far, blocked) is answered by looking or moving first; a *machine* problem (`hw_fault`, `timeout`, `perception_unavailable`) first asks the robot if it is healthy; a *refusal or bug* (`estop`, `software`, `unsupported`, `budget_exceeded`, `cancelled`) never retries.

    ??? note "Details: the 3 in `absent` is not magic"
        The comment at line 81 says the `absent` retries are the default of `search_max`. The loop reads it from the rule at start-up: `self.robot.policy.rule_for(FailureCode.ABSENT).retries` (shown in section 6). So changing the rule changes how long the robot searches before it asks where the object is.

=== "Real code"

    ```python linenums="65" title="robot_agent/contract/recovery.py, lines 65-95 (DEFAULT_RECOVERY)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:65:95"
    ```

## 4. Asking the table: `RecoveryPolicy` and overrides (`recovery.py:118`)

=== "Idea"

    **In one line:** the policy is the default table plus the robot's own changes; one method answers "what now, for this code and this failure count".

    ![From a robot's override to an answer](../img/ct-policy-override.svg)

    *Real example: the camera override of the command below (`wait_health`, 5 tries, then `stop`). The 6th failure is the first `stop`. Teal border: the replaced rule. Orange border: a typo in a code name is refused at start-up (`recovery.py:124`).*

    | Method | What it does | Where |
    |---|---|---|
    | `RecoveryPolicy(overrides)` | copies the default table, then replaces each overridden code | `__init__`:121 |
    | `rule_for(code)` | the rule; a missing, `None` or unknown code gets the `unknown` rule | `rule_for`:126 |
    | `decide(code, attempts)` | `rule_for(code).next_after(attempts)` | `decide`:130 |
    | `with_overrides(...)` | a new policy with more overrides on top | `with_overrides`:133 |
    | `policy_for(adapter)` | the default plus the adapter's `recovery_overrides`, if it has any | `policy_for`:137 |

    **Real override** (read-only; run on 2026-12-23): an adapter that waits longer for its camera:

    ```bash
    PYTHONPATH=. python3 -B -c "from robot_agent.contract import policy_for; p = policy_for(type('A', (), {'recovery_overrides': {'perception_unavailable': {'action': 'wait_health', 'retries': 5, 'then': 'stop'}}})()); print([p.decide('perception_unavailable', n).value for n in range(1, 8)])"
    ```
    ```
    ['wait_health', 'wait_health', 'wait_health', 'wait_health', 'wait_health', 'stop', 'stop']
    ```

    The default was 2 tries; now it is 5. The same case is pinned by `tests/test_contract_failures.py` (`test_adapter_overrides`, with `then: replan`).

    ??? note "Details: an unknown code name in an override is an error"
        `FailureCode.parse(code)` (line 124) raises `ValueError` for a name that is not a code, so a typo in an override fails at startup instead of being ignored. A legacy namemap robot sets `RECOVERY_OVERRIDES` on its module; the adapter copies it to `recovery_overrides` (`legacy_adapter.py:53-55`). A pack maps its `recovery.codes` key to `adapter.recovery_overrides` (`packs/index.yaml`, key `recovery.codes`).

=== "Real code"

    ```python linenums="118" title="robot_agent/contract/recovery.py, lines 118-141 (RecoveryPolicy, policy_for)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:118:141"
    ```

    ```python linenums="44" title="robot_agent/contract/legacy_adapter.py, lines 44-55 (RECOVERY_OVERRIDES)"
    --8<-- "robot_agent/robot_agent/contract/legacy_adapter.py:44:55"
    ```

## 5. A step's own ladder: `STEP_LADDER` and `step_rung` (`recovery.py:101`)

=== "Idea"

    **In one line:** a failed Pick or MoveTo climbs a short ladder, retry in place, ask the person once, replan if allowed, else stop; `step_rung` says which rung is next.

    ![The ladder of a failed Pick](../img/contract-recovery-ladder.svg)

    *Real values: `Pick` uses the `grasp_failed` rule (retry once). `tried` counts failures of this one step. Teal border: asking the person. Orange border: the end of the ladder. The replan budget is checked by the loop, not by `step_rung`.*

    | Step action | Code whose rule is the ladder | May the failed code's `then=replan` end it? |
    |---|---|---|
    | `Pick` | `grasp_failed` | yes |
    | `MoveTo` | `blocked` | no, so it stops after asking |

    `STEP_LADDER` (line 101) holds that table; an action not in it has no ladder and goes straight to the planner. `step_rung` (line 104) returns, in order: the ladder action while `tried <= retries` (and `can_retry`); `ask_help` if the person was not asked yet; `replan` if `replan_after` and the failed code's rule says `then=replan`; else `stop`.

    ??? note "Details: a comment in the pack file points at the wrong line"
        `packs/household/recovery.yaml` cites `STEP_LADDER` as a few lines above where it now sits (the number it gives is 97 in `recovery.py`; the code has it at line 101). The code wins; the comment is out of date.

=== "Real code"

    ```python linenums="98" title="robot_agent/contract/recovery.py, lines 98-115 (STEP_LADDER, step_rung)"
    --8<-- "robot_agent/robot_agent/contract/recovery.py:98:115"
    ```

## 6. Who reads the table in the loop

=== "Idea"

    **In one line:** the loop asks `policy.rule_for(code)` right after a step fails and obeys the rule before it runs any action-specific recovery.

    ![The order the loop checks a failed step](../img/ct-loop-order.svg)

    *Real example: a Pick fails with "gripper is empty" (`grasp_failed`, first failure). `AssistLoop` only; the plain loop is described below the table. Teal border: the rule step (`_apply_policy`). Orange border: a code whose rule forbids retry ends the run at once.*

    | Order | What happens | Where |
    |---|---|---|
    | 1 | the code: the skill's own, else guessed from the reason text | `failure_code`:275 |
    | 2 | `retry_allowed` is false: finish the run as failed, "not retried" | `_step_failed`:530-539 |
    | 3 | `_apply_policy`: count the tries of this code on this step, ask `next_after(n)` | `_step_failed`:540, `_apply_policy`:83 |
    | 4 | `stop`: finish as failed; `wait_health` or `health_check`: ask the robot's health, stop if it is not healthy; after a good `wait_health`, run the same step again | `_apply_policy`:91-118 |
    | 5 | otherwise the per-action ladder (Find, Pick, MoveTo, Place) runs, then the planner | `_step_failed` (code after the embed; `step_ladder.py`) |

    The plain `ClosedLoop` uses less: only `stops_now(code)`, which is `not rule.retry_allowed` (`stops_now`:282, `_cl_failed`:843); otherwise it replans. The search and pick budgets come from the rules at start-up (`loop_config.py:63`, `:66`).

    ??? note "Details: the 5 minute reading path"
        Start at `_step_failed`, follow `_apply_policy`, then read `step_ladder.py` for Pick and MoveTo and `find_ladder.py` for Find. A pack names which ladder an action runs (`packs/household/recovery.yaml`, `by_action`); its `codes:` map is empty, so the contract table is the default for the household pack.

=== "Real code"

    ```python linenums="272" title="robot_agent/core/planning/robot.py, lines 272-285 (failure_code, stops_now)"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:272:285"
    ```

    ```python linenums="527" title="robot_agent/core/planning/assist_loop.py, lines 527-542 (_step_failed)"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:527:542"
    ```

    ```python linenums="83" title="robot_agent/core/planning/phases/recover.py, lines 83-118 (_apply_policy)"
    --8<-- "robot_agent/robot_agent/core/planning/phases/recover.py:83:118"
    ```

    ```python linenums="59" title="robot_agent/core/planning/loop_config.py, lines 59-68 (budgets from the rules)"
    --8<-- "robot_agent/robot_agent/core/planning/loop_config.py:59:68"
    ```

    ```python linenums="833" title="robot_agent/core/planning/loop.py, lines 833-848 (_cl_failed)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:833:848"
    ```

## 7. Where to extend

- **One robot waits longer or asks sooner:** set `recovery_overrides` on its adapter (`{code: rule}`); no core change.
- **A new failure code:** add it to `FailureCode` and to `DEFAULT_RECOVERY`; a code with no entry falls back to the `unknown` rule.
- **A new recovery action:** add a member to `Recovery`, then teach `_apply_policy` or a ladder to run it. Until then the loop does not know it.
- **A new ladder:** add a `STEP_LADDER` entry and a pack policy (`recovery.yaml`).

## Sources and status

| Claim | File |
|---|---|
| Actions, rule, default table, policy, ladder | `robot_agent/robot_agent/contract/recovery.py` |
| How the loops read the table | `core/planning/robot.py`, `assist_loop.py`, `phases/recover.py`, `loop_config.py`, `loop.py`, `step_ladder.py` |
| Pack policies and the stale line number | `robot_agent/robot_agent/packs/household/recovery.yaml`, `packs/index.yaml` |
| Override behaviour | `robot_agent/tests/test_contract_failures.py` (read) and the two commands above (run) |

**Run:** the two `python3 -B -c` commands above and a short script that printed all 15 default rules (the table in section 3).
**Not run:** the tests, `AssistLoop`, any real step failure; no run log with a `recover` event was found, so no real log line is quoted. **Gap:** a real `recover` event from a run.

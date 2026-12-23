# Task planning inside robot_agent

**Level: Internals.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repositories). A **Config** tab appears only where a real `.toml` file is shown. The library is `embodiplan` (the SAGE planner); the host is `robot_agent`.

**In one sentence:** `robot_agent` picks a planner by name (default `sage`), asks it for a plan, checks and maps each step to a robot skill, verifies the result, and asks the planner to replan when a step fails.

!!! warning "Read from code, nothing was run"
    No planner, LLM, THOR, test or robot was started for this page. Every fact is read from the repositories. Where only a doc says it, the text says "the docs say". `robot_agent` repo paths below start under `robot_agent/core/` or `robot_agent/options/`.

!!! warning "Dependency mismatch in pyproject.toml"
    `pyproject.toml`:26 lists `embodiplan>=0.2.1,<0.3` in the **core** dependencies, but the comment at :58-59 says SAGE is "kept out of the core deps" and offers it as the `sage` extra (:61, same pin). The core list is the current one: its comment (:23-25) says the core needs `embodiplan` for the action rules (`action_model.py`:20-33), so the :58-59 comment is stale. The planner import is still lazy (section 2). Both blocks are in section 2.

More: the library has its own site, [embodiplan docs](https://mtbui2010.github.io/embodiplan/). The full loop is in [the planning loop](../30-robot_agent/internals/loop.md).

## 1. How a planner is chosen

=== "Idea"

    **In one line:** a name (option `planner`, else `ROBOT_AGENT_PLANNER`, else `sage`) goes through `loop_backend`, then `get_planner` calls `resolve_planner`, which returns `(factory, builtin)`: a class or factory, and whether it is built in.

    ![From a planner name to a class](img/tp-ra-pick.svg)

    *One thread: the name. Teal border: the lookup. A built-in name is loaded from the package; a name with a colon is imported as `module:Class`; any other name is looked up in the entry-point group `robot_agent.planners`.*

    | Name you give | What loads | Where |
    |---|---|---|
    | `assist`, `sage_plain` | become `sage` first (`loop_backend`) | `planner_names.py`:21-23, :80-82 |
    | `grace` (old name) | becomes `sage`, with a deprecation warning | `planner_names.py`:25 |
    | `sage` (default) | `SageBackend` | `registry.py`:33 |
    | `llm_direct` | `LlmDirectBackend` | `registry.py`:34 |
    | `my.module:MyPlanner` | that class, imported by path | `registry.py`:82-83 |
    | any other name | the entry point of that name | `registry.py`:84-90 |
    | none of these | `ValueError` that lists the choices | `registry.py`:91-95 |

    The loop reads the name in `loop.py`:329 and the lookup runs in `get_planner` (`registry.py`:157). `direct` is a request name for `llm_direct` (`planner_names.py`:24, used by `loop_choice`, not by `loop_backend`). `AssistLoop` reads a separate word, `ROBOT_AGENT_SAGE_GENERATOR` (named in the facts; that file was not embedded here).

=== "Real code"

    ```python linenums="32" title="robot_agent/core/planning/registry.py, lines 32-38 (built-in names, entry-point group)"
    --8<-- "robot_agent/robot_agent/core/planning/registry.py:32:38"
    ```

    ```python linenums="74" title="robot_agent/core/planning/registry.py, lines 74-95 (resolve_planner)"
    --8<-- "robot_agent/robot_agent/core/planning/registry.py:74:95"
    ```

    ```python linenums="21" title="robot_agent/core/planning/planner_names.py, lines 21-25 (request and old names)"
    --8<-- "robot_agent/robot_agent/core/planning/planner_names.py:21:25"
    ```

    ```python linenums="80" title="robot_agent/core/planning/planner_names.py, lines 80-82 (loop_backend)"
    --8<-- "robot_agent/robot_agent/core/planning/planner_names.py:80:82"
    ```

    ```python linenums="329" title="robot_agent/core/planning/loop.py, line 329 (the default)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:329:329"
    ```

    ```python linenums="157" title="robot_agent/core/planning/registry.py, line 157 (get_planner calls resolve_planner)"
    --8<-- "robot_agent/robot_agent/core/planning/registry.py:157:157"
    ```

## 2. SageBackend: an optional library

=== "Idea"

    **In one line:** `SageBackend` imports `embodiplan` only when it is built; it passes on only the keyword arguments that SAGE accepts, then calls `embodiplan.get("SAGE", ...)`.

    <!-- no-diagram: the call chain is in section 1; this section is a rule table -->

    | Rule | Detail | Where |
    |---|---|---|
    | Optional import | `import embodiplan` inside `__init__`; missing library gives `RuntimeError("pip install -e embodiplan ...")`. | `pyplanner_sage.py`:218-222 |
    | Pinned range | `>=0.2.1,<0.3` in `pyproject.toml`. | `pyproject.toml`:26, :61 |
    | Keyword filter | Candidate keys are kept only if they are in `_SAGE_KWARGS` and not `None`. | `pyplanner_sage.py`:228-244 |
    | Build | `embodiplan.get("SAGE", **selected)`. | `pyplanner_sage.py`:246 |

    The repo rule (`CLAUDE.md`, rule 3) says `embodiplan` is imported only in `core/planning/backends/` and `action_model.py`.

    ??? note "Details: the mismatch"
        Line 26 is in the core `dependencies` list, so a plain install pulls `embodiplan` in. Its comment (:23-25) says the core needs `embodiplan` for the action rules (plan checker, step guard, symbolic verify), and `action_model.py`:20-33 raises an `ImportError` when it is missing. So the core pin is meant, and the comment at :58-59 ("kept out of the core deps") is stale. The `sage` extra repeats the same pin.

=== "Real code"

    ```python linenums="20" title="robot_agent/core/planning/action_model.py, lines 20-33 (the core needs embodiplan)"
    --8<-- "robot_agent/robot_agent/core/planning/action_model.py:20:33"
    ```

    ```python linenums="218" title="robot_agent/core/planning/backends/pyplanner_sage.py, lines 218-222 (lazy import)"
    --8<-- "robot_agent/robot_agent/core/planning/backends/pyplanner_sage.py:218:222"
    ```

    ```python linenums="228" title="robot_agent/core/planning/backends/pyplanner_sage.py, lines 228-246 (kwargs, get SAGE)"
    --8<-- "robot_agent/robot_agent/core/planning/backends/pyplanner_sage.py:228:246"
    ```

=== "Config"

    The two blocks that disagree (read, not run):

    ```toml linenums="23" title="robot_agent/pyproject.toml, lines 23-26 (core dependency and its comment)"
    --8<-- "robot_agent/pyproject.toml:23:26"
    ```

    ```toml linenums="58" title="robot_agent/pyproject.toml, lines 58-61 (the sage extra)"
    --8<-- "robot_agent/pyproject.toml:58:61"
    ```

## 3. From request to action

=== "Idea"

    **In one line:** one request becomes a plan, each step is mapped to a skill, run, verified, and a failed step triggers a replan.

    ![The path from request to replan](img/tp-ra-path.svg)

    *One thread: a task. Teal border: the call into the planner. The replan result is spliced back and the loop continues; the diagram only shows the arrow that leaves.*

    Order: plan, screen, map, act, verify, replan.

    | Stage | Call | File |
    |---|---|---|
    | Ask | `run_blocking` starts the run. | `loop.py` |
    | Plan | `r.planner.generate_plan(task, obs, visible)` | `loop.py`:632 |
    | Screen | `r.mapper.screen(r.steps)` returns warnings. | `loop.py`:641 |
    | Map | `r.mapper.to_skill(step, world)` | `loop.py`:762 |
    | Act | `run_skill(self.sr, skill_name, params, r.node, ...)` | `loop.py`:780 |
    | Verify | `r.verifier.verify(...)` then `verdict(...)` | `loop.py`:789-791 (verdict at :791) |
    | Replan | `_cl_replan` calls `_maybe_replan`. | `loop.py` |

    A plan step has the two fields `action` and `object` (read in `_cl_step`). The full loop, with events and failure codes, is not repeated here: see [the planning loop](../30-robot_agent/internals/loop.md).

=== "Real code"

    ```python linenums="629" title="robot_agent/core/planning/loop.py, lines 629-646 (generate_plan, screen)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:629:646"
    ```

    ```python linenums="757" title="robot_agent/core/planning/loop.py, lines 757-770 (_cl_step, to_skill)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:757:770"
    ```

    ```python linenums="780" title="robot_agent/core/planning/loop.py, lines 780-791 (run_skill, verify)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:780:791"
    ```

## 4. Replan and replan_guard

=== "Idea"

    **In one line:** a failed step calls `planner.replan(...)`; the new steps are put after the steps already done; `replan_guard` is an option that changes how the planner is built and what a replan may do.

    <!-- no-diagram: a short rule table; the replan arrow is in section 3 -->

    | Piece | What it does | Where |
    |---|---|---|
    | Budget | Stop when `replans >= max_replans`. | `loop.py`:909-910 |
    | Call | `planner.replan(task, completed, failed_step, reason, obs, visible)`; an error means an empty suffix. | `loop.py`:912-917 |
    | Splice | `steps = completed + suffix`, continue at `len(completed)`. | `loop.py`:922-923 |
    | `ReplanGuard` | `on_planner_kwargs` adds `replan_block_fix=True` when its `block_fix` part is on. | `replan_guard.py`:55-58 |

    `replan_guard.py` lists four hooks (:48): `on_planner_kwargs`, `on_goal_replan`, `on_replan_findings` and `on_plan`. `on_plan` belongs to `release_dedupe` (:18): it drops a repeated release the action model refuses. Only `on_planner_kwargs` is shown as code here. `AssistLoop` calls `on_replan_findings` from `phases/replan.py` (named in the facts; not embedded).

=== "Real code"

    ```python linenums="902" title="robot_agent/core/planning/loop.py, lines 902-923 (_maybe_replan)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:902:923"
    ```

    ```python linenums="18" title="robot_agent/options/replan_guard.py, lines 18-19 (release_dedupe, hook on_plan)"
    --8<-- "robot_agent/robot_agent/options/replan_guard.py:18:19"
    ```

    ```python linenums="48" title="robot_agent/options/replan_guard.py, line 48 (hook list)"
    --8<-- "robot_agent/robot_agent/options/replan_guard.py:48:48"
    ```

    ```python linenums="55" title="robot_agent/options/replan_guard.py, lines 55-58 (on_planner_kwargs)"
    --8<-- "robot_agent/robot_agent/options/replan_guard.py:55:58"
    ```

## 5. Where records and memory go

=== "Idea"

    **In one line:** every run writes a JSONL file; a success is taught to the planner's memory only under a policy, and a successful `belief` run is recorded only when `ROBOT_AGENT_MEMORY_RECORD=belief`.

    <!-- no-diagram: a table of two outputs -->

    | Output | Path or call | Where |
    |---|---|---|
    | Run record | `RunLogger(run, log_dir / "<run_id>.jsonl")`, one line per event, final line the `TaskRecord`. | `loop.py`:220, `records.py`:144-157 |
    | `log_dir` | `data_dir("task_runs", common, host_id())`, or option `log_dir`. | `loop.py`:350 |
    | Memory policy | option `memory_record`, else `ROBOT_AGENT_MEMORY_RECORD`, else `observed`; unknown value is `observed`. | `episode_memory.py`:33-37 |
    | Record call | `planner.record_episode(task, completed)`; an error is logged, never fails a run. | `episode_memory.py`:78-80 |
    | Blocking loop | records only when the mode is `belief`, after a success. | `loop.py`:868-870 |
    | SAGE side | `SageBackend.record_episode` writes SAGE's live memory (`live_path`). | `pyplanner_sage.py`:377 |

    The mode `off` records nothing. Which loop path uses `observed` (the default) was not traced.

=== "Real code"

    ```python linenums="220" title="robot_agent/core/planning/loop.py, line 220 (RunLogger)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:220:220"
    ```

    ```python linenums="350" title="robot_agent/core/planning/loop.py, line 350 (log_dir)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:350:350"
    ```

    ```python linenums="144" title="robot_agent/core/planning/records.py, lines 144-157 (RunLogger)"
    --8<-- "robot_agent/robot_agent/core/planning/records.py:144:157"
    ```

    ```python linenums="33" title="robot_agent/core/planning/episode_memory.py, lines 33-37 (record_mode)"
    --8<-- "robot_agent/robot_agent/core/planning/episode_memory.py:33:37"
    ```

    ```python linenums="65" title="robot_agent/core/planning/episode_memory.py, lines 65-80 (record)"
    --8<-- "robot_agent/robot_agent/core/planning/episode_memory.py:65:80"
    ```

    ```python linenums="868" title="robot_agent/core/planning/loop.py, lines 868-870 (belief only)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:868:870"
    ```

    ```python linenums="377" title="robot_agent/core/planning/backends/pyplanner_sage.py, line 377 (SAGE side)"
    --8<-- "robot_agent/robot_agent/core/planning/backends/pyplanner_sage.py:377:377"
    ```

## 6. What is not in this path

=== "Idea"

    **In one line:** `robot_fleet` and `robot_body` are not part of the planning path.

    <!-- no-diagram: a one-row table -->

    | Name | In `core/planning`? | Result |
    |---|---|---|
    | `robot_fleet` | not found | No planning code calls it. |
    | `robot_body` | not found | The path above never names it. |

    A search of `core/planning` and of `options/replan_guard.py` for both names found nothing. The words appear elsewhere in `robot_agent` (`api/trusted_dashboards.py`, `core/pack/fleet.py`, `api/origin_guard.py`); those files were not read for this page. Plan checking over HTTP goes through `api/plan_check.py` (not read in full).

=== "Real code"

    The planner reaches the robot only through the adapter the loop was given (`capabilities()` and `seed_memory()` in `_make_planner`), not through those two packages.

    ```python linenums="360" title="robot_agent/core/planning/loop.py, lines 360-373 (_make_planner)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:360:373"
    ```

## Check yourself

1. You set `ROBOT_AGENT_PLANNER=my.pkg:MyPlanner`. Which branch of `resolve_planner` runs, and is `embodiplan` needed?
2. `embodiplan` is not installed and the planner is `sage`. When does the error appear, and what does it say?
3. A run succeeds with `ROBOT_AGENT_MEMORY_RECORD` unset. Does the blocking loop teach the planner? Where is the log file?

??? note "Answers"
    1. The colon branch imports the class by path. `embodiplan` is needed only if that class uses it.
    2. When `SageBackend` is built: `RuntimeError` "pip install -e embodiplan to use the SAGE planner".
    3. No: the blocking loop records only when the mode is `belief` (the default is `observed`). The log is `<log_dir>/<run_id>.jsonl` under `task_runs`.

## Sources and status

| Claim | File |
|---|---|
| Registry, selection | `robot_agent/core/planning/registry.py`, `planner_names.py`, `loop.py` |
| SageBackend, kwargs | `core/planning/backends/pyplanner_sage.py`, `pyproject.toml` |
| Path, replan | `core/planning/loop.py`, `options/replan_guard.py` |
| Records, memory | `core/planning/records.py`, `episode_memory.py` |

**Read:** the files above, and the explorer report for this page.
**Run:** nothing. No planner, LLM, THOR, test or robot was started.
**Not found / not verified:**

- `robot_fleet` and `robot_body` in `core/planning`: not found.
- `backends/llm_direct.py` beyond its name; `base.py`; callers of `_record_episode` (`loop.py`:893).
- `mapper.py` and `verify.py` internals (only the call sites were read).
- The `observed` mode path and `AssistLoop` phases (`certify.py`, `gate.py`, `replan.py`): named, not read.

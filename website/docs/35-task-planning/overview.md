# Task planning: overview

**Level: Overview.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repositories). A **Config** tab appears only where a real `.toml` file is shown. The planner library is `embodiplan`; the user is `robot_agent`.

**In one sentence:** `embodiplan` turns a task and the objects the robot can see into a list of steps; `robot_agent` asks it for that list, checks every step and runs it as robot skills.

!!! warning "Read from code, nothing was run"
    No planner, LLM, simulator, test or robot was started for this page. Every fact is read from the repositories. Where only a doc says it, the text says "the docs say". The list of what was not found is in "Sources and status".

## 1. What embodiplan is

=== "Idea"

    **In one line:** a Python library with 11 planners that all do the same job: `generate_plan(task, visible objects)` gives back steps like `MoveTo(cup)`, `Pick(cup)`.

    <!-- no-diagram: the whole flow is the diagram of section 2; this section is a short table -->

    | Part | What it is |
    |---|---|
    | In | A task in words ("put the cup in the sink") and the list of visible objects. |
    | Out | A list of steps. In the code a step has two fields: `action` and `object`. |
    | Actions | 14 names, for example `MoveTo`, `Find`, `Pick`, `Place`, `PutIn`, `Open`, `Wash`. |
    | Planners | 11, found by name in one registry (`embodiplan.get("SAGE")`). |

    !!! warning "Read from code, nothing was run"
        The embodiplan `docs/usage.md` lists the step fields as `target` and `reason`; the code has `action` and `object`. The README uses `Navigate` and `Grab`; the code uses `MoveTo` and `Pick` (old names are mapped in `action_model.py`). The code wins on this page.

    More: [embodiplan site](https://mtbui2010.github.io/embodiplan/) (20 pages, the library in depth).

=== "Real code"

    The registry: 11 keys, one class each (read, not run).

    ```python linenums="98" title="embodiplan/embodiplan/__init__.py, lines 98-110 (REGISTRY)"
    --8<-- "embodiplan/embodiplan/__init__.py:98:110"
    ```

## 2. The flow and the three repos

=== "Idea"

    **In one line:** a request goes to the planner, the plan is checked step by step, each step becomes a robot skill; when a step fails, the planner is asked again (replan).

    ![From request to robot skills](img/tp-ov-flow.svg)

    *One thread: one task. The top row names the repo that owns each block. Teal border: the block that `embodiplan` supplies. Replan is a loop back from the check to the planner; it is not drawn because arrows here go left to right only.*

    | Repo | Job in this flow |
    |---|---|
    | `embodiplan` | Makes the plan (and a new plan on replan). Knows nothing about the robot. |
    | `robot_agent` | Calls the planner, screens and maps each step to a skill, verifies the result, decides to replan. |
    | `robot` (a robot package) | Provides the skills that move the real or simulated robot. |

    ??? note "Details: where each step lives in robot_agent"
        `generate_plan` is called in the run loop (`loop.py:632`), then `mapper.screen` (`:641`) gives warnings. Each step goes through `to_skill` and `verify` in `_cl_step`. A failed step goes to `_cl_replan` (`loop.py:878`), which calls `planner.replan`. Loop details: [the loop](../30-robot_agent/internals/loop.md).

=== "Real code"

    Ask the planner for steps, then screen them (read, not run).

    ```python linenums="629" title="robot_agent/robot_agent/core/planning/loop.py, lines 629-646 (generate_plan, screen)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:629:646"
    ```

    From one step to one skill, and its check:

    ```python linenums="757" title="robot_agent/robot_agent/core/planning/loop.py, lines 757-790 (_cl_step)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:757:790"
    ```

## 3. The 11 planners

=== "Idea"

    **In one line:** from one cheap LLM call (Direct) to a loop with memory and repair (SAGE). Details per planner: [algorithms.md](algorithms.md).

    <!-- no-diagram: the planners are one table -->

    | Planner | LLM calls per plan | Key idea |
    |---|---|---|
    | Direct | 1 | Ask once, parse the steps. |
    | CoT | 1 | Think step by step, then list the steps. |
    | Few-Shot CoT | 1 | CoT plus 22 built-in examples. |
    | Self-Refine | 1 + 2 per round, up to 5 | Critique and rewrite until "no issues". |
    | ReAct | 1 per step, max 15 | Think, act, look, repeat until Done. |
    | Hierarchical | 1 + N sub-goals | Split the task, then expand each part. |
    | LLM Router | 2 | A local plan, then one verifier call. Needs an OpenAI or Gemini key. |
    | Hierarchical Few-Shot | 1 + N sub-goals | Hierarchical, with the top 3 examples picked by word overlap. |
    | SAGE | 1 + N + repairs | Hierarchical with memory, an action model and local repair. |
    | LLM+P | 1 + retries, +1 fallback | LLM writes PDDL, a classic solver (pyperplan) solves it. |
    | SayCan | 1 per step, max 18 | The LLM scores each next step against what the robot can do. |

    !!! warning "Read from code, nothing was run"
        CoT makes 1 call in the code (`cot.py:90`), but `docs/usage.md` says 2. The embodiplan site pages pin different commits, so their line links are not from one revision. Counts here come from the code; no planner was run to confirm them.

=== "Real code"

    The names are the keys of the registry in section 1 (lines 98-110). The metrics every planner fills in (calls, tokens, steps) are in `base.py`:

    ```python linenums="144" title="embodiplan/embodiplan/base.py, lines 144-156 (PlanMetrics)"
    --8<-- "embodiplan/embodiplan/base.py:144:156"
    ```

## 4. Which planner robot_agent uses

=== "Idea"

    **In one line:** `sage`, the default. The name is read from the task options, then from `ROBOT_AGENT_PLANNER`, then falls back to `sage`; `llm_direct` is the other built-in.

    <!-- no-diagram: a short lookup table -->

    | Question | Answer | Where |
    |---|---|---|
    | Default | `sage` | `planner_names.py:23`, `loop.py:329` |
    | Built-in names | `sage`, `llm_direct` | `registry.py:32-35` |
    | Other planners | `package.module:Class` or a `robot_agent.planners` entry point | `registry.py:74-95` |
    | embodiplan import | Only in the backends and `action_model.py`, when first needed. | `backends/pyplanner_sage.py:218-222` |

    !!! warning "Read from code, nothing was run"
        `pyproject.toml:26` lists `embodiplan>=0.2.1,<0.3` as a core dependency, but the comment at `:58` says SAGE is kept out of the core deps. The two disagree; which one is meant was not confirmed. The other ten planners are not reachable by name from `robot_agent` unless you pass `module:Class`.

=== "Real code"

    ```python linenums="74" title="robot_agent/robot_agent/core/planning/registry.py, lines 74-95 (resolve_planner)"
    --8<-- "robot_agent/robot_agent/core/planning/registry.py:74:95"
    ```

    ```python linenums="329" title="robot_agent/robot_agent/core/planning/loop.py, line 329 (default planner)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:329:329"
    ```

=== "Config"

    The dependency lines that disagree (read, not run).

    ```toml linenums="56" title="robot_agent/pyproject.toml, lines 56-61 (core dep comment, sage extra)"
    --8<-- "robot_agent/pyproject.toml:56:61"
    ```

## 5. Where to go next

=== "Idea"

    **In one line:** one page per question.

    <!-- no-diagram: a link table -->

    | Page | Read it to learn |
    |---|---|
    | [algorithms.md](algorithms.md) | How each of the 11 planners works. |
    | [plan-format.md](plan-format.md) | What a plan step looks like and the action names. |
    | [in-robot-agent.md](in-robot-agent.md) | How plans become robot actions, replan and records. |
    | [evaluate-add.md](evaluate-add.md) | How to compare planners and add a new one. |
    | [embodiplan site](https://mtbui2010.github.io/embodiplan/) | The library's own 20 pages. |
    | [The loop](../30-robot_agent/internals/loop.md) | The robot_agent run loop around the planner. |

    ??? note "Details: where each reader lives"
        Want to use the robot: [in-robot-agent.md](in-robot-agent.md). Want to know the algorithms: [algorithms.md](algorithms.md) and the embodiplan site. Want to add a planner: [evaluate-add.md](evaluate-add.md).

=== "Real code"

    The registry call that makes SAGE from embodiplan (read, not run).

    ```python linenums="228" title="robot_agent/robot_agent/core/planning/backends/pyplanner_sage.py, lines 228-245 (embodiplan.get)"
    --8<-- "robot_agent/robot_agent/core/planning/backends/pyplanner_sage.py:228:245"
    ```

## Check yourself

1. What goes into a planner and what comes out?
2. Which planner does `robot_agent` use if you set nothing, and where is that default?
3. Which of the three repos decides to replan after a failed step?

??? note "Answers"
    1. In: a task and the visible objects. Out: a list of steps, each with `action` and `object` in the code.
    2. `sage`, from `planner_names.py:23`, read at `loop.py:329` when neither the options nor `ROBOT_AGENT_PLANNER` name one.
    3. `robot_agent`: its loop verifies each step and calls `planner.replan`. `embodiplan` only makes the new plan; the robot package only runs skills.

## Sources and status

| Claim | File |
|---|---|
| 11 planners, calls, metrics | `embodiplan/embodiplan/__init__.py`, the planner files, `base.py` |
| Default and selection | `robot_agent/core/planning/registry.py`, `loop.py`, `planner_names.py` |
| SAGE backend, dependency pin | `backends/pyplanner_sage.py`, `pyproject.toml` |

**Read:** the files above and the explorer reports for this page.
**Run:** nothing. No planner, LLM, THOR, test or robot was started.
**Not found / not verified:**

- Which of `pyproject.toml:26` and `:58` is meant.
- What the `robot` repo does inside the flow beyond running skills: only read via the brief, not from its code.
- LLM Router, Hierarchical and Hierarchical Few-Shot line numbers were checked by grep only.

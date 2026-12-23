# The planners of embodiplan

**Level: Internals.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repository). `embodiplan` is a Python library that turns a task text into a list of robot steps. It has 11 planners behind one registry.

**In one sentence:** `embodiplan.get("SAGE")` returns a planner object; every planner has the same `generate_plan` call and returns the same metrics, but they differ in how many LLM calls they make.

!!! warning "Read from code, nothing was run"
    No planner, LLM, test or robot was started for this page. Every fact is read from the `embodiplan` repository. Where only a doc says it, the text says "the docs say". More depth: [embodiplan site](https://mtbui2010.github.io/embodiplan/).

## 1. The registry

=== "Idea"

    **In one line:** `REGISTRY` is a dict from a name to a planner class; `get(name, host, model, **kwargs)` builds one; `list_methods()` lists name, class and description.

    <!-- no-diagram: the registry is a dict plus two functions; the planner table is in section 2 -->

    | Piece | What it does | Where |
    |---|---|---|
    | `REGISTRY` | 11 keys, from `"Direct"` to `"SayCan"`. A subclass of `dict` that resolves old names. | `embodiplan/__init__.py`:98-110 |
    | `ALIASES` | `{"GRACE": "SAGE"}`: the old name still works on lookup, but is not listed. | `embodiplan/__init__.py`:80-96 |
    | `get()` | Looks up the class, raises `ValueError` with the list of names if unknown, else `cls(host=..., model=..., **kwargs)`. | `embodiplan/__init__.py`:113-140 |
    | `list_methods()` | One dict per planner: `name`, `class`, `description`. | `embodiplan/__init__.py`:143-148 |

    `kwargs` go to the planner (for example `max_steps` for ReAct). `provider` and `api_key` also travel in `kwargs`.

    ??? note "Details: small things to know"
        The `get()` docstring names only 7 planners (see the code below); the registry has 11. The module also has plain functions such as `direct`, `cot`, `react`, `sage`, but none for `LLM+P` or `SayCan` (read from the facts; not re-checked line by line).

=== "Real code"

    The alias and the registry (read, **not run**):

    ```python linenums="80" title="embodiplan/embodiplan/__init__.py, lines 80-110 (ALIASES, _Registry, REGISTRY)"
    --8<-- "embodiplan/embodiplan/__init__.py:80:110"
    ```

    Build and list (read, **not run**):

    ```python linenums="113" title="embodiplan/embodiplan/__init__.py, lines 113-148 (get, list_methods)"
    --8<-- "embodiplan/embodiplan/__init__.py:113:148"
    ```

## 2. Four ways to plan, plus two external

=== "Idea"

    **In one line:** the planners differ in when and how often they call the LLM; the number of calls is the main cost.

    ![Planner families and LLM calls per plan](img/tp-alg-families.svg)

    *Top row: the family and its planners. Bottom row: LLM calls for one plan, from the code. Teal border: SAGE, the one robot_agent uses (see `in-robot-agent.md`). The external family has no bottom block: its two planners are in the table.*

    | Planner | Family | LLM calls per plan (from code) | Needs |
    |---|---|---|---|
    | Direct | one call | 1 | the LLM only |
    | CoT | one call | 1 (temperature 0.3) | the LLM only |
    | Few-Shot CoT | one call | 1; 3 built-in examples | the examples file |
    | Self-Refine | critique loop | 1, plus 2 per round; 2 rounds max, so up to 5; stops when the critique says `NO_ISSUES` | the LLM only |
    | ReAct | step by step | 1 per step; the call that answers `Done` counts; `max_steps` 15 | the LLM only |
    | SayCan | step by step | 1 scoring call per step; `max_steps` 18; the done flag is in the same answer | action model as affordance |
    | Hierarchical | decompose | 1, plus 1 per sub-goal | the LLM only |
    | Hierarchical Few-Shot | decompose | 1, plus 1 per sub-goal; `top_k` 3 examples by word overlap | the examples file |
    | SAGE | decompose | 1 decompose, plus 1 per sub-goal, plus up to `max_refines` (default 1) per block; no decompose when the caller gives sub-goals | memory retriever, symbolic action model |
    | LLM Router | external | 2: a local Direct plan, then one verifier call | `OPENAI_API_KEY` or `GEMINI_API_KEY` |
    | LLM+P | external | 1 translate call plus `repair_retries` (default 1); plus 1 direct fallback if the solver fails | `pyperplan` (optional), a PDDL domain file |

    !!! warning "Read from code, nothing was run"
        The counts are read from the source, not measured. LLM Router counts `llm_calls` as local plus one even when no key is set. LLM+P solves with a 20 s timeout. Line numbers for Hierarchical, LLM Router and Hierarchical Few-Shot were found by search, not by reading each full body.

=== "Real code"

    CoT sets `llm_calls = 1` (this is the line behind "CoT makes one call"):

    ```python linenums="88" title="embodiplan/embodiplan/cot.py, lines 88-91 (llm_calls)"
    --8<-- "embodiplan/embodiplan/cot.py:88:91"
    ```

    The ReAct loop is in section 5. The registry keys are in section 1.

## 3. Which one when

=== "Idea"

    **In one line:** fewer calls are cheaper and faster; more structure (loop, decompose, memory, solver) costs more calls and, the docs say, helps on harder tasks. No accuracy number is given here: none was measured for this page.

    <!-- no-diagram: a decision table -->

    | Need | Pick | Why (from the code) |
    |---|---|---|
    | Cheapest, simplest | Direct or CoT | 1 call. |
    | Cheap with a style guide | Few-Shot CoT | 1 call plus 3 built-in examples in the prompt. |
    | Fix its own mistakes | Self-Refine | Critique and fix rounds; up to 5 calls. |
    | Grounded in what is seen | ReAct | One action per call, scene text in each call; slowest (N calls for N steps). |
    | Score each action against what the robot can do | SayCan | Uses the action model as affordance. |
    | Long tasks as short blocks | Hierarchical, Hierarchical Few-Shot | Sub-goals first, then steps per sub-goal. |
    | Checked, repairable plans with memory | SAGE | Decompose, symbolic precondition check, memory, repair of one block. |
    | A second opinion | LLM Router | An outside model (OpenAI or Gemini) checks the local plan. |
    | A formal solver | LLM+P | LLM writes PDDL, `pyperplan` solves it. |

    !!! warning "Read from code, nothing was run"
        The "helps on harder tasks" idea comes from the embodiplan docs, not from a run here. This page makes no accuracy claim.

=== "Real code"

    The class header of SAGE: the options that make it costlier than the others, and the default `max_refines = 1`. Read, **not run**.

    ```python linenums="354" title="embodiplan/embodiplan/sage.py, lines 354-380 (SAGEPlanner header)"
    --8<-- "embodiplan/embodiplan/sage.py:354:380"
    ```

## 4. PlanMetrics

=== "Idea"

    **In one line:** every `generate_plan` and `replan` call fills one `PlanMetrics`, so planners can be compared on calls, tokens and time.

    <!-- no-diagram: a field table -->

    | Field | Type | Meaning |
    |---|---|---|
    | `method`, `model`, `backend` | text | Planner name, LLM model, provider. |
    | `latency_s` | float | Seconds for the whole call. |
    | `llm_calls` | int | LLM calls made. |
    | `input_tokens`, `output_tokens` | int | Tokens sent and received. |
    | `num_steps` | int | Steps in the plan. |
    | `parse_ok` | bool | The answer could be parsed. |
    | `notes` | text | Free text. |
    | `extra` | dict | Planner-specific data; **left out** of `to_dict()`. |

    Two properties: `total_tokens` (input plus output) and `tokens_per_step` (0 when there are no steps). `to_dict()` rounds `latency_s` to 3 places.

=== "Real code"

    ```python linenums="144" title="embodiplan/embodiplan/base.py, lines 144-180 (PlanMetrics)"
    --8<-- "embodiplan/embodiplan/base.py:144:180"
    ```

## 5. Two planners in code

=== "Idea"

    **In one line:** ReAct asks the LLM for one action at a time until it says `Done`; SAGE is a class with many switches (memory, verifier, repair) around a decompose-and-expand plan.

    <!-- no-diagram: the ReAct loop is short enough to read in the code tab -->

    | Planner | What to see in the code | Where |
    |---|---|---|
    | ReAct | `for` loop up to `max_steps` minus seed steps; build the prompt from the steps so far; one `_chat` call; `llm_calls += 1`; stop on `Done`; else parse one action. | `embodiplan/react.py`:93-135 |
    | ReAct | An exception stops the loop; an unparsable answer is noted and the loop goes on. | `embodiplan/react.py`:93-135 |
    | SAGE | `fixed_subgoals = True`: the caller's own sub-goals are kept. | `embodiplan/sage.py`:354-380 |
    | SAGE | Switches: `enable_verifier`, `enable_memory`, `enable_local_repair`, `safe_refine`, `use_chroma`. | `embodiplan/sage.py`:354-380 |

    The ReAct step has `action` and `object`, and an optional `target` (see `plan-format.md`).

=== "Real code"

    The ReAct loop (read, **not run**):

    ```python linenums="93" title="embodiplan/embodiplan/react.py, lines 93-135 (the loop)"
    --8<-- "embodiplan/embodiplan/react.py:93:135"
    ```

    The SAGE class header (read, **not run**):

    ```python linenums="354" title="embodiplan/embodiplan/sage.py, lines 354-380 (SAGEPlanner header)"
    --8<-- "embodiplan/embodiplan/sage.py:354:380"
    ```

## 6. Where the docs and the code differ

=== "Idea"

    **In one line:** four small mismatches; the code is the source on this page.

    <!-- no-diagram: a mismatch table -->

    | Topic | Docs say | Code says | Where |
    |---|---|---|---|
    | CoT calls | `docs/usage.md`: 2 calls | `llm_calls = 1` | `embodiplan/cot.py`:88-91 |
    | The `Done` call | The site index says ReAct makes "plus the Done call" and SayCan "plus the final done call". | No separate call: `Done` (or the done flag) comes in the same answer as the last step. | `embodiplan/react.py`:93-135 |
    | Action names | `README.md` uses Navigate and Grab. | The code uses `MoveTo` and `Pick`; old names map to them. | see `plan-format.md` |
    | Step fields | `docs/usage.md` lists `target` and `reason`. | `action` and `object` (and optional `target`). | see `plan-format.md` |

    Also: the registry key is `"Hierarchical Few-Shot"` but the class attribute is `"HierarchicalFewShot"`. The site pages pin different commits, so their source links are not from one revision.

    !!! warning "Read from code, nothing was run"
        The two doc claims in the first rows are quoted from the facts of the explorer reading; the doc files themselves were not re-read for this page. Not found: the default memory pool, the default memory paths, the `enable_verifier` default as stated in the SAGE docs (the code shows `True` in the header above).

=== "Real code"

    CoT reports one call:

    ```python linenums="88" title="embodiplan/embodiplan/cot.py, lines 88-91 (see section 2)"
    --8<-- "embodiplan/embodiplan/cot.py:88:91"
    ```

    ReAct has no extra `Done` call; the check is on the answer already received:

    ```python linenums="93" title="embodiplan/embodiplan/react.py, lines 93-135 (see section 5)"
    --8<-- "embodiplan/embodiplan/react.py:93:135"
    ```

## Check yourself

1. How do you get a planner by name, and what happens when the name is `"GRACE"`?
2. A plan needs 6 steps. About how many LLM calls does ReAct make, and how many does Direct make?
3. Which `PlanMetrics` field is missing from `to_dict()`?

??? note "Answers"
    1. `embodiplan.get(name, host, model, **kwargs)`. `"GRACE"` is an alias and resolves to `"SAGE"`; it is not listed when you iterate the registry.
    2. ReAct: about 1 per step (6), plus the call that answers `Done` (about 7), up to `max_steps` 15. Direct: 1.
    3. `extra`.

## Sources and status

| Claim | File |
|---|---|
| Registry, `get`, `list_methods` | `embodiplan/embodiplan/__init__.py` |
| Planner classes and call counts | `embodiplan/embodiplan/direct.py`, `cot.py`, `few_shot.py`, `self_refine.py`, `react.py`, `hierarchical.py`, `my_planner.py`, `llm_router.py`, `sage.py`, `llmp.py`, `saycan.py` |
| Metrics | `embodiplan/embodiplan/base.py` |

**Read:** the files above (the embedded ranges in full; the rest by search) and the explorer report for this page.
**Run:** nothing. No planner, LLM, test or robot was started.
**Not found / not verified:**

- Call counts for Hierarchical, LLM Router, Hierarchical Few-Shot, LLM+P and SayCan come from the explorer report and a search, not from reading each body.
- The doc claims in section 6 were not re-read in the doc files.
- No accuracy or speed number: none was measured.

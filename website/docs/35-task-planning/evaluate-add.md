# Evaluate a planner and add a new one

**Level: Internals.** Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repository). A **Config** tab appears only where a real `.json` file is shown. The library is `embodiplan` (repo `embodiplan`, public).

**In one sentence:** `embodiplan` ships five evaluation datasets and two scripts that run planners over them and write a CSV; a new planner is a subclass of `BasePlanner` plus five small edits.

!!! warning "Read from code, nothing was run"
    No planner, LLM, THOR, evaluate script or test was started for this page. Every fact is read from the repository. Where only a doc says it, the text says "the docs say". More on the library: [embodiplan site](https://mtbui2010.github.io/embodiplan/). Sibling pages: [algorithms](algorithms.md), [plan format](plan-format.md), [in robot_agent](in-robot-agent.md).

## 1. The evaluation datasets

=== "Idea"

    **In one line:** five JSON files, each with a `samples` list; one sample is one task with a reference plan.

    <!-- no-diagram: a file table; the run path is the diagram of section 2 -->

    | File (repo `embodiplan`) | Samples | Note |
    |---|---|---|
    | `eval_dataset.json` | 38 | The default of both scripts. |
    | `eval_dataset_expanded.json` | 75 | Adds a `_meta` field per sample. |
    | `eval_dataset_procthor.json` | 70 | Adds `house_index`, `split`, `source`, `sim_type` (ProcTHOR houses) and `_meta`. |
    | `eval_dataset_verified.json` | 38 | Adds `goal_verdict` and `_meta`. |
    | `embodiplan/data/eval_dataset_gt.json` | 38 | Simulator-grounded; adds `_meta` per sample; the root `eval_dataset_gt.json` is a symlink to it. Top level also has `grounded`, `gt_source`, `candidate_source`, `generated`. |

    Fields of every sample (read from the keys of the first sample of each file): `task_id`, `task_desc`, `room`, `scene`, `obs`, `visible_objects`, `reference_steps`, `expected_objects`, `difficulty`, `fail_injection`.

    **Not a bug:** a reference step in `eval_dataset.json` has four fields (`action`, `object`, `target`, `reason`) and uses the legacy names `Navigate` / `Grab`. The library's plan step has two fields (`action`, `object`) and uses `MoveTo` / `Pick` (see [plan format](plan-format.md)). The library maps the legacy names itself: `normalize_action` (`action_model.py`:213-218) and the memory retriever (`memory_retriever.py`:99-101) normalize them.

    ??? note "Details: other things in the repo root"
        `test` is a plain text file, not a folder. `thor_app` is tracked (a symlink to `apps/`). Their content was not read in full.

=== "Real code"

    The first sample of `eval_dataset.json`: the task, the scene, what is visible. The legacy `Navigate` / `Grab` names are in its steps (Config tab). The library normalizes them:

    ```json linenums="4" title="embodiplan/eval_dataset.json, lines 4-16 (one sample, head)"
    --8<-- "embodiplan/eval_dataset.json:4:16"
    ```

    ```python linenums="213" title="embodiplan/embodiplan/action_model.py, lines 213-218 (normalize_action)"
    --8<-- "embodiplan/embodiplan/action_model.py:213:218"
    ```

    ```python linenums="99" title="embodiplan/embodiplan/memory_retriever.py, lines 99-101 (GT names normalized)"
    --8<-- "embodiplan/embodiplan/memory_retriever.py:99:101"
    ```

=== "Config"

    The first two reference steps of the same sample (real data file, read, not run).

    ```json linenums="17" title="embodiplan/eval_dataset.json, lines 17-30 (reference_steps)"
    --8<-- "embodiplan/eval_dataset.json:17:30"
    ```

## 2. How evaluation is run

=== "Idea"

    **In one line:** `evaluate.py` runs each chosen method on each sample and writes one CSV; `evaluate_sim.py` also executes the plan in AI2-THOR.

    ![From dataset to CSV](img/tp-ev-run.svg)

    *One thread: one method on one sample. Teal border: the script. The planner returns steps and a `PlanMetrics`; the script scores them against `reference_steps`.*

    | Command (from the README, **NOT run**) | What it does |
    |---|---|
    | `python evaluate.py --methods Direct CoT "Self-Refine" Hierarchical --model llama3.2` | Offline: plan quality only, no simulator. |
    | `python evaluate_sim.py --model llama3.2 --max-samples 10` | Online: runs plans in AI2-THOR, checks the goal. |
    | `python evaluate_sim.py --provider openai --model gpt-4o-mini --api-key sk-...` | Same with OpenAI. |
    | `python evaluate.py --dry-run` | No LLM; tests the pipeline. |

    Flags of `apps/evaluate/evaluate.py`: `--dataset` (default `eval_dataset.json`), `--methods` (default all registry keys, or `all`), `--host`, `--model`, `--provider` (`ollama`, `openai`, `gemini`), `--api-key`, `--out` (default `eval_results.csv`), `--dry-run`, `--verbose`, `--react-max-steps` (15), `--refine-iterations` (2).

    `evaluate_sim.py` adds `--sim-host` (`localhost`), `--sim-port` (5555), `--sim-type` (`thor` or `procthor`), `--no-sim`, `--dry-run-llm`, `--max-samples`, `--max-replan` (3); its default output is `sim_results.csv`.

    !!! warning "Read from code, nothing was run"
        The README paths use `evaluate.py` without the `apps/evaluate/` folder; the scripts are tracked under `apps/evaluate/`. Whether the README commands work from the repo root was not checked.

=== "Real code"

    The commands, as written in the README (**not run**):

    ```bash linenums="253" title="embodiplan/README.md, lines 253-264 (Stage 3, benchmark)"
    --8<-- "embodiplan/README.md:253:264"
    ```

    The flags of the offline script (read, **not run**):

    ```python linenums="611" title="embodiplan/apps/evaluate/evaluate.py, lines 611-637 (argparse)"
    --8<-- "embodiplan/apps/evaluate/evaluate.py:611:637"
    ```

    The flags of the simulator script (head of the list):

    ```python linenums="982" title="embodiplan/apps/evaluate/evaluate_sim.py, lines 982-1004 (argparse)"
    --8<-- "embodiplan/apps/evaluate/evaluate_sim.py:982:1004"
    ```

## 3. The CSV columns

=== "Idea"

    **In one line:** one row per method and sample; columns are grouped as identity, quality, efficiency, robustness, one overall score and an error text.

    <!-- no-diagram: a column table; the path to the CSV is in section 2 -->

    | Group | Columns |
    |---|---|
    | Identity | `method`, `model`, `backend`, `task_id`, `task_desc`, `room`, `difficulty` |
    | Quality | `parse_ok`, `num_steps`, `ref_steps`, `step_ratio`, `executability`, `precondition`, `redundancy`, `completeness`, `hallucination`, `quality_score` |
    | Efficiency | `latency_s`, `llm_calls`, `input_tokens`, `output_tokens`, `total_tokens`, `tokens_per_step`, `efficiency_score` |
    | Robustness | `has_fail_injection`, `replan_ok`, `replan_latency_s`, `replan_steps`, `replan_llm_calls`, `step_overlap`, `robustness_score` |
    | Rest | `overall_score`, `error` |

    The raw numbers (`latency_s`, `llm_calls`, tokens, `num_steps`, `parse_ok`) come from the `PlanMetrics` the planner returns. How each score is computed was not read.

=== "Real code"

    ```python linenums="240" title="embodiplan/apps/evaluate/evaluate.py, lines 240-256 (CSV_COLUMNS)"
    --8<-- "embodiplan/apps/evaluate/evaluate.py:240:256"
    ```

    ```python linenums="144" title="embodiplan/embodiplan/base.py, lines 144-156 (PlanMetrics)"
    --8<-- "embodiplan/embodiplan/base.py:144:156"
    ```

## 4. The only reported number in the repo

=== "Idea"

    **In one line:** `record_report.json` says 37 of 38 tasks succeeded in 477.4 s. It is the report of recording reference plans, not a planner score; nobody reran it for this page.

    <!-- no-diagram: one small table of one reported result -->

    | Item | Value |
    |---|---|
    | Source | `record_report.json` (repo root) |
    | `total_tasks` | 38 |
    | `task_success` | 37 |
    | `total_time_s` | 477.4 |

    The README mentions the 38-task benchmark but has no result table; the sample output near its top is an illustration. No other measured number was found.

    !!! warning "Read from code, nothing was run"
        Self-reported. `record_reference.py` writes it (`--report`, default `record_report.json`) while it records ground-truth reference plans: candidate steps run in AI2-THOR, and `task_success` means some step succeeded and the reward is above 0. No planner made it, so do not quote it as a ranking of planners.

=== "Real code"

    <!-- no .py code here: the number is data, shown in the Config tab -->

    `apps/evaluate/record_reference.py` writes the file. Its docstring and the `--report` flag:

    ```python linenums="1" title="embodiplan/apps/evaluate/record_reference.py, lines 1-8 (purpose)"
    --8<-- "embodiplan/apps/evaluate/record_reference.py:1:8"
    ```

    ```python linenums="22" title="embodiplan/apps/evaluate/record_reference.py, lines 22-34 (task_success, outputs)"
    --8<-- "embodiplan/apps/evaluate/record_reference.py:22:34"
    ```

    ```python linenums="448" title="embodiplan/apps/evaluate/record_reference.py, lines 448-451 (--report default)"
    --8<-- "embodiplan/apps/evaluate/record_reference.py:448:451"
    ```

=== "Config"

    ```json linenums="2" title="embodiplan/record_report.json, lines 2-4 (the three numbers)"
    --8<-- "embodiplan/record_report.json:2:4"
    ```

## 5. Add a planner in 5 steps

=== "Idea"

    **In one line:** write one class, add it to the registry and `__all__`, add a factory, note it in the CHANGELOG, test it offline with a fake `_chat`.

    ![Five steps to a new planner](img/tp-ev-add.svg)

    *One row, left to right. Teal border: the only new file; the rest are small edits in existing files.*

    | Step | What you do | Example in the repo |
    |---|---|---|
    | 1 | New module: `class X(BasePlanner)` with `name`, `description`, `generate_plan`, `replan`. | `embodiplan/direct.py`:27-87 (`generate_plan` 27-60, `replan` 62-87) |
    | 2 | Import it in `embodiplan/__init__.py` (the `from embodiplan.direct import ...` lines), add to `REGISTRY` and `__all__`. | `__init__.py`:43-55, 65-76, 98-110 |
    | 3 | Add a factory function (and a row in the registry table of `docs/usage.md`). | `__init__.py`:152-156 |
    | 4 | Add an entry to `CHANGELOG.md`. | `CHANGELOG.md`:1-10 |
    | 5 | Write a test that replaces `_chat`, no LLM server. | `tests/test_action_model.py`:228-236 |

    `docs/usage.md` has a registry table (and the docs say how to use a planner) but **no add-planner section**; this page is read from the code only.

    ??? note "Details: what the base class gives you"
        `BasePlanner` is abstract; `generate_plan` and `replan` are `@abstractmethod`. `_make_metrics(**kwargs)` fills `method`, `model` and `backend` of a `PlanMetrics`. `DirectPlanner` fills `PlanMetrics` by hand instead. All subclasses call `self._chat(messages)`, which returns `(text, input_tokens, output_tokens)`; the backend can be `ollama`, `openai` or another (the class doc names `anthropic`, the evaluate flag says `gemini`).

=== "Real code"

    **Step 1.** The base class and the two abstract methods:

    ```python linenums="525" title="embodiplan/embodiplan/base.py, lines 525-531 (BasePlanner)"
    --8<-- "embodiplan/embodiplan/base.py:525:531"
    ```

    ```python linenums="572" title="embodiplan/embodiplan/base.py, lines 572-600 (_make_metrics, abstract methods)"
    --8<-- "embodiplan/embodiplan/base.py:572:600"
    ```

    The smallest real planner, `DirectPlanner` (one call, parse, metrics). `generate_plan` is lines 27-60; `replan` is in the same class, lines 62-87:

    ```python linenums="27" title="embodiplan/embodiplan/direct.py, lines 27-87 (DirectPlanner.generate_plan, replan)"
    --8<-- "embodiplan/embodiplan/direct.py:27:87"
    ```

    **Step 2.** The import lines, the public names and the registry:

    ```python linenums="43" title="embodiplan/embodiplan/__init__.py, lines 43-55 (imports)"
    --8<-- "embodiplan/embodiplan/__init__.py:43:55"
    ```

    ```python linenums="65" title="embodiplan/embodiplan/__init__.py, lines 65-76 (__all__)"
    --8<-- "embodiplan/embodiplan/__init__.py:65:76"
    ```

    ```python linenums="98" title="embodiplan/embodiplan/__init__.py, lines 98-110 (REGISTRY)"
    --8<-- "embodiplan/embodiplan/__init__.py:98:110"
    ```

    **Step 3.** A shorthand factory:

    ```python linenums="152" title="embodiplan/embodiplan/__init__.py, lines 152-156 (direct factory)"
    --8<-- "embodiplan/embodiplan/__init__.py:152:156"
    ```

    **Step 4.** The CHANGELOG head (the format to copy):

    ```markdown linenums="1" title="embodiplan/CHANGELOG.md, lines 1-10"
    --8<-- "embodiplan/CHANGELOG.md:1:10"
    ```

    **Step 5.** An offline test: swap `_chat` for a function that returns a fixed reply (read, **not run**):

    ```python linenums="228" title="embodiplan/tests/test_action_model.py, lines 228-236 (fake _chat)"
    --8<-- "embodiplan/tests/test_action_model.py:228:236"
    ```

    ```python linenums="13" title="embodiplan/tests/test_robot_prompt.py, lines 13-15 (planner with a dummy host)"
    --8<-- "embodiplan/tests/test_robot_prompt.py:13:15"
    ```

    **Gotcha:** `REGISTRY` lists `LLM+P` and `SayCan`, but `__all__` lists no `LLMPPlanner` or `SayCanPlanner`. A planner can be in the registry and still be missing from the public names; step 2 means both lists.

## 6. The repo rules

=== "Idea"

    **In one line:** four rules decide how you may change the library; the test command is one line.

    <!-- no-diagram: a rule table -->

    | Rule | Meaning | Where |
    |---|---|---|
    | Public API | Keep `__all__` backward compatible within 0.x; robot_agent pins `>=0.2.1,<0.3`. | `CLAUDE.md`:8 |
    | SemVer | Bump the version and write `CHANGELOG.md` on an interface change; bump `ACTION_MODEL_VERSION` when an action rule changes. | `CLAUDE.md`:9 |
    | Offline tests | No LLM server, no network. | `CLAUDE.md`:10 |
    | Short CLAUDE.md | One-line rules and links; details in `docs/*.md`. | `CLAUDE.md`:11 |

    Test command: `PYTHONPATH=$PWD python -m pytest -q tests` (**not run**). `docs/rules.md` has the reasons: a removed public name needs a minor bump (0.3) and a deprecated alias in the meantime (as `GRACE` became `SAGE`).

    ??? note "Details: the version of the action rules"
        Adding a planner does not change `ACTION_MODEL_VERSION`. It changes only when a precondition or effect of an action changes, because robot_agent reads these rules ([in robot_agent](in-robot-agent.md)).

=== "Real code"

    ```markdown linenums="6" title="embodiplan/CLAUDE.md, lines 6-15 (rules and test command)"
    --8<-- "embodiplan/CLAUDE.md:6:15"
    ```

    ```python linenums="29" title="embodiplan/embodiplan/action_model.py, line 29 (ACTION_MODEL_VERSION)"
    --8<-- "embodiplan/embodiplan/action_model.py:29:29"
    ```

## Check yourself

1. Which two lists must you edit besides the new module, and what goes wrong if you only edit one?
2. `record_report.json` says `task_success` is 37. Why can you not use it to say "planner X is best"?
3. Your new planner is tested with a real Ollama server. Which repo rule does that break, and what do the existing tests do instead?

??? note "Answers"
    1. `REGISTRY` (so scripts and `get(...)` find it) and `__all__` (so it is public). `LLM+P` and `SayCan` show the gap: in the registry, not in `__all__`.
    2. It is the output of `record_reference.py`, which records reference plans in THOR; no planner produced it. It is self-reported and was not rerun.
    3. "Keep tests offline: no LLM server, no network." The tests replace `p._chat` with a function that returns a fixed reply, or build a planner with a dummy host.

## Sources and status

| Claim | File |
|---|---|
| Datasets, fields | `eval_dataset*.json`, `embodiplan/data/eval_dataset_gt.json` |
| Commands, flags, CSV | `README.md`, `apps/evaluate/evaluate.py`, `apps/evaluate/evaluate_sim.py`, `embodiplan/base.py` |
| Reported number | `record_report.json`, `apps/evaluate/record_reference.py` |
| Add a planner | `embodiplan/base.py`, `direct.py`, `__init__.py`, `CHANGELOG.md`, `tests/` |
| Rules | `CLAUDE.md`, `docs/rules.md`, `docs/usage.md`, `embodiplan/action_model.py` |

**Read:** the files above.
**Run:** nothing. No planner, LLM, THOR, evaluate script, test or robot was started.
**Not found / not verified:**

- No add-planner section in `docs/usage.md`.
- How each CSV score is computed; `make_dataset.py` and `goal_checker.py` were not read.
- The test suite was not run; the README commands were not tried.

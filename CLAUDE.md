# robot_agent

The robot-agnostic core (planning, execution, interaction, API) that robot packages plug into.
Full rule text and reasons: [docs/rules.md](docs/rules.md). Docs index: [docs/README.md](docs/README.md).

## Rules

1. No robot names, robot data or hazard rules in the core; get them from the RobotAdapter / manifest ([contract](docs/contract.md), [safety profile](docs/safety.md)).
2. Keep dependencies one-way (`contract` <- `model` <- `plan` / `execute` <- `interact` <- `api`); no `_private` access across modules.
3. Import `embodiplan` only in `core/planning/backends/` and `core/planning/action_model.py`, public API, `>=0.2.1,<0.3`.
4. Keep one source of action rules (the action model); never copy them into a checker, verifier or mapper.
5. Give every run a `run_id` and a RunRecord; cancel / pause act on the run ([run_manager](docs/run_manager.md)).
6. Keep pure logic testable without ROS, FastAPI, LLM server or network; update golden tests on purpose.
7. Never `eval` / `exec` LLM output or user input; use `robot_agent.safe_parse` and named codecs.
8. Never commit `__pycache__` / `*.pyc` / `*.egg-info`; commit messages say what and why; SemVer + CHANGELOG on contract changes.
9. Put core documentation in `docs/` of this repo, not in a robot package.
10. Keep every function in `core/planning` at most 80 lines.
11. Use the contract types (`SkillSpec`, `SkillResult`, `FailureCode`) at the core / robot boundary.
12. Keep this file short: one-line rules and links; details go in `docs/*.md`.
13. Layers: `contract` <- engine (`core`) <- options (`robot_agent/options`); the engine never imports an option, options never import each other ([architecture](docs/architecture.md)).
14. No domain or benchmark facts (names, words of a language, hazard rules, tuned thresholds) in the engine or in options: they are robot-profile or language-pack data labelled `sourced` / `assumed`; missing data = the feature does nothing. Safety and permission rules are per-robot configuration.
15. An option is a registered module (`OptionSpec`: keys, hooks, order), not `if self.cfg` branches in the loop; old code may not grow ([options](docs/options.md), `tools/lint_arch.py`).
16. ROS types only under `connect/`; skills and the core use `robot_agent.contract.bus` ([bus](docs/bus.md), lint-enforced).

## Test

`make ci` = `make lint-core` (robot names, layers, size, option wiring) then `make test` (pytest, ~100 s); before a commit. Details: [docs/testing.md](docs/testing.md).
Before saying done or merging, also run the skill `kit-dev:dev-principles` scripts (config `.dev-principles.json`, baselines must not grow): `layers.py .`,
`size_baseline.py . --check`, `literal_scan.py robot_agent/core --check --baseline .dev-principles.literals.json`.
A refactor must prove identical behaviour (byte-for-byte replay).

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
14. No domain facts in the engine or in options (names, words of a language, hazard rules, tuned thresholds): they are robot-profile or language-pack data; missing data = the feature does nothing.
15. An option is a registered module (`OptionSpec`: keys, hooks, order), not `if self.cfg` branches in the loop; old code may not grow ([options](docs/options.md), `tools/lint_arch.py`).

16. ROS types only under `connect/`; skills and the core use `robot_agent.contract.bus` ([bus](docs/bus.md), lint-enforced).

## Test

`make ci` = `make lint-core` (robot names, layers, size, option wiring) then `make test` (pytest, ~100 s); before a commit. Details: [docs/testing.md](docs/testing.md).

## Docs

- [docs/rules.md](docs/rules.md): full rules with reasons
- [docs/testing.md](docs/testing.md): test commands, fakes, golden tests
- [docs/contract.md](docs/contract.md): adapter, manifest, contract types
- [docs/architecture.md](docs/architecture.md): layers, size limits, what is enforced; [docs/options.md](docs/options.md): the option interface
- [docs/bus.md](docs/bus.md): the robot bus port, adapters, ROS release profiles
- [docs/run_manager.md](docs/run_manager.md): runs, cancel / pause, intent router
- [docs/dialog.md](docs/dialog.md): dialog, yes/no answers, typed refusals, understand sampling
- [docs/planners.md](docs/planners.md): planner interface, plug-ins by module:Class / entry point
- [docs/memory.md](docs/memory.md): planner memory (seed pool, recording, cleaning)
- [docs/verify.md](docs/verify.md): verification layers, VLM verify, sensor health, LLM-call budget
- [docs/observe.md](docs/observe.md): RunRecord, metrics, replay, event schema
- [docs/training_images.md](docs/training_images.md): docker images for training openpi / LeRobot policies (`make build-openpi-train`, `make build-lerobot-train`)
- Planning-layer specs: [closed loop](docs/CLOSED_LOOP_ARCHITECTURE.md), [action mapper](docs/ACTION_MAPPER_SPEC.md), [records / verify / voice](docs/TRACKING_VERIFY_VOICE.md)

## Quy tắc phát triển chung (skill `dev-principles`)
Chi tiết và lint: `~/.claude/skills/dev-principles/SKILL.md`; cấu hình repo: `.dev-principles.json`.
1. **Tổng quát hóa:** không đặt dữ kiện riêng của một robot, ngôn ngữ, miền hay benchmark trong lõi; chúng là dữ liệu khai báo (manifest, gói ngôn ngữ, hồ sơ robot) có nhãn nguồn `sourced`/`assumed`; thiếu dữ liệu thì tính năng không làm gì. Luật an toàn và quyền hạn là cấu hình theo từng robot.
2. **Mô-đun:** mỗi tính năng/tùy chọn là một mô-đun đăng ký vào lõi; phân tầng, giới hạn kích thước hàm/file (baseline trong `.dev-principles.baseline.json`: không được tăng); khi tái cấu trúc phải chứng minh hành vi giống hệt (phát lại từng byte).
3. **Trước khi báo xong hoặc merge:** `python3 ~/.claude/skills/dev-principles/scripts/layers.py .`, `size_baseline.py . --check`, `literal_scan.py <thư mục lõi> --check --baseline .dev-principles.literals.json`.

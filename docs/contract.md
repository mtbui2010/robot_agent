# The robot contract (`robot_agent.contract`)

`robot_agent` is the robot-agnostic core. Everything it needs to know about one
robot crosses a single boundary, the contract in `robot_agent/contract/`:

| Name | What it is |
|---|---|
| `FailureCode` | Why a skill failed, shared by every robot: `absent`, `perception_unavailable`, `unreachable`, `blocked`, `grasp_failed`, `dropped`, `hw_fault`, `estop`, `timeout`, `cancelled`, `software`, `unknown`, `budget_exceeded`, `busy`, `unsupported` |
| `SkillResult` | What a skill returns: `ok`, `code`, `msg`, `device`, `data` (evidence) |
| `SkillSpec` / `VerifySpec` | One skill as the manifest declares it |
| `Manifest` | The robot's `configs/manifest.yaml`: skills, capabilities, geometry, language |
| `RobotAdapter` | Protocol: `manifest`, `geometry`, `i18n`, `bind(step)`, `observe()`, `reconcile(world)`, `health()`; optional `pose()`, `container_states()` ([guard.md](guard.md)), `live_pose()` ([live_pose.md](live_pose.md)) |
| `RecoveryPolicy` | What to do after a failure, keyed by `FailureCode` |

The package is plain stdlib (plus pyyaml to read the manifest). Importing it
starts nothing: no FastAPI, no ROS, no planner.

The dependency only goes one way. The robot package imports
`robot_agent.contract`. The core never imports a robot by name; it calls
`load_adapter(robot_pkg)`.

## manifest.yaml

```yaml
robot: kaair
version: "1.0"
language: ko                   # the default language
languages: [ko, en]            # optional: every language the robot talks in (default: just `language`)
capabilities: {base: true, arms: 1, hands: [right], lift: true, head: true, drawer: true}
geometry: {arrive_tol_m: 0.3, reach_m: 0.78, reach_far_m: 1.0}
skills:
  - name: pick                 # the skill name in skills_config.py / skills.json
    action: Pick               # the abstract planner action: MoveTo Find Pick Place Open Close Say Ask ...
    params: {type: object, properties: {inputs: {type: string}}, required: [inputs]}
    pre: ["found(?inputs)", "hand_empty"]   # world-model predicates; ?x = param x; "not P" negates
    hold: []
    effects: ["holding(?inputs)", "not hand_empty"]
    verify: [{kind: symbolic}, {kind: sensor, skill: grasp_succeed}]   # symbolic | sensor (expect) | vlm (prompt)
    interruptible: false       # holding / pulling; accepted, but a stop still cuts it at once
    errors: [grasp_failed, unreachable]     # FailureCode values this skill may return
    version: "1.0"
    alias_actions: [PutIn]     # optional: more actions this skill realises
```

`Manifest.from_yaml(path)` validates the whole file. It raises one
`ManifestError` whose `errors` list names each bad field by path, for example
`skills[2] (pick).errors[1]: 'oops' is not a FailureCode (valid: ...)`. Keys the
contract does not know are kept in `extra`, so a robot can carry its own notes.

Lookups: `skill_for("Pick")`, `skill("pick")`, `actions`, `has("base")`,
`hands`, `arms`, `geometry_obj()`.

Optional planner data: `planner: {seed_memory: ../planner/seed_memory.jsonl}` (paths
relative to the manifest; `Manifest.seed_memory`; see `memory.md`) and `planner.notes`: a list of
short strings the direct planner's prompt shows as the robot's notes
([direct_prompt.md](direct_prompt.md); each a non-empty string, at most 300 characters).

Detecting the user's language: the dashboard may start a run with `lang: 'auto'`; `/robot/languages` then tells it (`declared`) whether
the manifest names any language (none: only "detect" is offered). See `core/languages.py` and `utils.speech_to_text(auto=...)`.

Languages: `language` is the robot's default (two- or three-letter code, `ko`); `languages` lists every
language it talks in and must include `language` (absent = `[language]`; a bad code, a duplicate or a list
without the default is a `ManifestError`). `Manifest.supported_languages` gives them default first. The core
names no language: `GET /robot/languages` returns `{robot, language, languages, supported, declared}` for clients (`supported`: the manifest's list; `languages`: what the site switched on, set with `PUT /robot/languages {languages}` and kept in `<configs>/languages.json`) (the dashboard
builds its picker from it), and a run that names none (`/ws/agent` without `lang`) uses `language`. A
robot whose manifest cannot be read talks English only. The skills decide what they can say: a language in
`languages` that a skill has no phrases for is that skill's refusal, not the manifest's.

Optional prompt text: a top-level `description:` (one or two sentences about the robot's body;
`Manifest.description`) and a skill-level `description:` (what the skill does). The planner
prompts use them instead of the text made from `capabilities` and the action
([direct_prompt.md](direct_prompt.md)); absent = generated. `check_manifest` does not warn on them.

`verify` entries, run by the core after a skill **reported success** (never the
preconditions again; those are the pre-step guard's and the plan gate's):

- `symbolic`: the action model's effects are applied and the skill's `effects`
  predicates must hold.
- `sensor` (`skill`, optional `expect`, default true): the core runs that skill.
  A result carrying `pose` checks the base against the target's ENV `loc`
  within `geometry.arrive_tol_m`; otherwise its `isdone` must equal `expect`
  (a release such as Place declares `expect: false`: the gripper must be
  empty). A sensor that raises gives an UNKNOWN layer.
- `vlm` (`prompt`): the robot's `vlm_hook`, when VLM verify is on.

A skill that declares no sensor gets an UNKNOWN layer (`VerifyResult.unknown`),
visible in `step_verify`, not counted as verified, and not a failure.

The core also finds its helper skills here: the sensor that verifies `Pick` is
its "is something in the hand" check (a drop on the way, a failed pick that
holds something), the sensor that verifies `MoveTo` (else the `Observe` skill)
its base-pose reader, the `Ask` skill its question channel.

Unset geometry falls back to the values the core used to hard-code:
`arrive_tol_m` 0.3, `reach_m` 0.78, `reach_far_m` 1.0.

## The adapter

`load_adapter(robot_pkg)` resolves the adapter in this order:

1. `<pkg>/configs/adapter.py`, if it exists. It must define `ADAPTER` (an
   instance), `make_adapter()` / `get_adapter()` (a factory) or a class
   `Adapter`. New robots made from `robot_template` get this file.
2. Otherwise X, a shim
   over the existing duck-typed namemap. `bind()` reproduces what
   `ActionMapper.to_skill` and `ClosedLoop._build_params` do today:
   - `SKILL_MAP` / `NOOP_ACTIONS` / `SUPPORTED_ACTIONS`
   - `to_loc` / `to_obj`
   - `build_params`
   - `Pick` takes its object from `world.found`

   When there is a manifest, its skill for an action wins over `SKILL_MAP`, and
   geometry and language come from it. `observe`, `reconcile_world`, `health`,
   `vlm_hook`, `apply_skill_effect`, `to_loc` / `to_obj`, `PHRASES` and
   `RECOVERY_OVERRIDES` are taken from the namemap when it defines them.

An adapter may also define (read by `core/planning/robot.py` `RobotView`):

| Member | Used for | Default |
|---|---|---|
| `is_openable(key, entry)` | what an ENV place opens (plan checker, step guard) | the ENV entry's `openable` flag |
| `quiet_skills` | skills whose steps are not narrated (they speak themselves) | `reply`, `ask`, `announce`, `wait` |
| `i18n.phrases` | `{kind: {lang: text}}` narration (announcer kinds, `verb.<Action>`), `robot_description` (task-understanding prompt), `verify_failed.<Action>` | English in the core |
| `recovery_overrides` | per-code recovery rules | the table below |

The robot's capabilities (`hands`, `find_reaches`, default one hand and
`find_reaches: false`) go to the action model and to SAGE
(`SAGEPlanner(capabilities=...)` through `SageBackend`).

`bind()` returns `(skill, params)`, returns `None` for a no-op step, and raises
`Unbindable` when the robot cannot do the step.

## Failures and recovery

Skills that still return `{'isdone': False, 'msg': ...}` go through
`SkillResult.from_legacy`:

- If the dict has a `code` that is a `FailureCode`, that code is used.
- Otherwise `classify_legacy_failure(msg)` reads the code from the text. This
  is the only place in the codebase that holds these string heuristics.
- `from_legacy` also accepts switchbot-style `{'ok', 'code'}` results, `bool`,
  `str` and `None`.
- With both flags, `isdone` counts.
- `strict=True` turns `None`, or a dict with neither flag, into a failure.
  That is the planner's verdict, also for a sensor skill it reads.

`to_legacy()` gives back the `{'isdone', 'msg', ...}` dict the loops read.

Everyone else who runs a skill (structured and open-loop runs, `&&` groups, plan
skills, `POST /skill/<name>`, the CLI, run records) reads a **dict** answer with
`skill_verdict(raw)` / `step_answer(raw)` (`contract/verdict.py`): `isdone`, else
`ok`, else success. A failure then says `isdone: False` and the plan stops. `!` /
`~` are applied after it. A sensor read says yes only with a truthy `isdone`, or
without that key `ok` exactly `True` (`confirmed(raw)`).

A read has three values (`contract.sensor_reading(raw)`): yes, no, or **unknown**. "No" (an empty hand) is only a
bare `isdone: false` (no `code`, no `msg`), a "no" with no code of its own that says `holding: false`, or the code
`grasp_failed` / `dropped` (also read off the message). A `NoAnswer` (cut by a stop) is unknown whatever it kept. A
failure that explains itself any other way, an exception, no answer or no yes / no is unknown, never "empty". A hand
sensor skill that says "empty" therefore sends no free-text `msg`, or sends `code: grasp_failed`. With an unknown read
the belief stays, a decision takes the "still holding" side, and a failed Pick stops the run
([verify](verify.md#an-unread-hand-sensor)).

An answer that is **not a dict** is not made a success where it was not one:

| path | `True`, a text, a successful `SkillResult` | `None`, `False`, `''`, `0`, `[]` |
|---|---|---|
| structured step, also with `!` | the run ends with an error | `None`: a failed step (`!` ignores it); the others: an error |
| `&&` group of a run | structured: the group fails; open loop: success | the group fails (also open loop: `''`, `0`, `[]`) |
| plan skill step | success (its truth value) | failure (`!` ignores it) |
| CLI | exit 1 | exit 1 |
| `POST /skill/<name>` | returned as it is | `None` / `False`: `{isdone: false}` |

Device commands: a device agent that returns nothing (a publisher) has sent, and
inside `run_parallel_check` a call returning `None` does not fail the group (one
that raises, returns `False` or says `ok: False` does). A ROS client / server
answer without `isdone` gets it from `ok`.

The believed hand errs toward holding (`core/hook_effect.py`). A pack's
`apply_skill_effect` hook is told the first skill's own answer of a `&&` group,
and `result=None` for an answer that never came (`contract.NoAnswer`: None, a
raised call), and the hook then works on a copy of the world: only an empty hand
that it filled is taken over, and a write from outside meanwhile stays. What the first step of a failed group of a run
releases stays held (inside a plan skill each step tells the hook itself).
The ask skill's reply counts only with `isdone`.

`RecoveryPolicy().decide(code, attempts)` gives a `Recovery`
(`stop`, `wait_health`, `health_check`, `reapproach`, `continue_search`,
`retry`, `refind`, `verify`, `ask_help`, `replan`). The defaults:

| Code | First | After the retries | Notes |
|---|---|---|---|
| estop, cancelled, software | stop | stop | never retried; software is reported |
| hw_fault | health_check (1) | stop | reported |
| perception_unavailable | wait_health (2) | stop | the place is **not** marked searched |
| timeout | health_check (1) | replan | |
| unreachable | reapproach (1) | replan | |
| blocked | retry (1) | ask_help | |
| absent | continue_search (3) | ask_help | the place is marked searched |
| grasp_failed | retry (1) | replan | |
| dropped | refind (1) | replan | reported |
| unknown | verify (1) | replan | |
| budget_exceeded | stop | stop | never retried; reported |
| busy | wait_health (2) | stop | another command uses these parts; reported |
| unsupported | stop | stop | never retried; this robot-backend pair cannot do it; reported |

`busy` and `unsupported` are the two codes of the uniform robot API (`robot_body.unified`, whose `result.CODES` is the same
list; `tests/test_uniform_codes.py` compares them when robot_body is importable). `NOT_RUN_CODES` (`estop`, `busy`,
`unsupported`) mean the call was refused: a sensor that answers one of them read nothing, so it neither confirms nor
contradicts a step and never empties a believed hand.

### The runtime check of `errors`

A code a skill **returns** (`code` of its result; never one guessed from the message) is compared with the `errors` its
manifest entry lists (`core/skill_errors.py`, for every call through the skill registry). `$ROBOT_AGENT_SKILL_ERRORS`:

| Value | An unlisted code |
|---|---|
| `warn` (default) | a warning in the log; the result is unchanged |
| `strict` | the result becomes a `software` failure; the original is kept in `undeclared_code` |
| `off` | nothing |

Not checked: a skill that declares no `errors` or is not in the manifest, plan skills, a success, and `estop`, `cancelled`,
`busy`, `unsupported` (the platform may answer any command with them).

### Optional hooks of the adapter

A robot pack adds these methods to its adapter (`configs/adapter.py`) when it can answer them:

| Method | Returns | Used by |
|---|---|---|
| `estop(node=None)` | a bool or a result dict (`{ok, code, msg}`); `None` is "no confirmation" | `POST /robot/estop` ([safety.md](safety.md)) |
| `estop_clear(node=None)` | the same; without a yes the latch stays | `POST /robot/estop/clear` |
| `body_capabilities(node=None)` | `{backend, provides[], unsupported[]}` (any subset) | `GET /robot/manifest` ([fleet_seams.md](fleet_seams.md)) |
| `safety_status(node=None)` | `{armed: bool, stops: int}` (either key may be missing); `{}` = not known | the teleop bridge: a disarm or a rising `stops` switches every teleop function off, `armed: false` refuses a start of a function marked `needs_armed` ([safety.md](safety.md#disarm-and-stop-at-the-robots-service-teleop)) |

They must answer quickly: use a short timeout towards the robot service. A failure of a stop hook is raised or answered
with `ok: false`, never hidden.

An adapter overrides entries with
`recovery_overrides = {code: RecoveryRule | {"action": ..., "retries": ..., "then": ...} | "action"}`.

## Checking a robot

```bash
python -m robot_agent.contract.check_manifest <pkg_dir | repo_root | package> [--strict]
```

The check imports nothing from the robot and needs no ROS. It reads the skill
registry the way `SkillRegistry` builds it: `configs/skills_config.py`
`SKILL_CONFIGS`, then `configs/common/skills.json` or `data/skills.json`. It
reads skill signatures from source.

Errors:

- the manifest does not load;
- a skill is not registered, or its module or function is missing;
- the manifest declares a param the function cannot take;
- the function requires a param the manifest does not declare;
- a sensor verify names a skill that is not registered.

Warnings:

- a key the contract does not know;
- the namemap's `SKILL_MAP` binds an action to a different skill than the
  manifest;
- a skill that cannot be inspected (external, or not a plain top-level def).

A robot's own test can call `assert_manifest_matches(pkg_dir)`.

## How the core uses it (roadmap steps 4 and 5)

- `ClosedLoop` / `AssistLoop` get the robot from `load_adapter(robot_pkg)`
  (`self.robot`, a `RobotView`); skills come from `bind(step)` and
  `manifest.skill_for(action)`. No skill, object, threshold or language is
  named in `core/`, `interact/` or `contract/` (`make lint-core`, blocking).
- Every skill call goes through `core/planning/robot.run_skill`, the one place
  a return value becomes a `SkillResult` (`from_legacy(strict=True)`).
- A failed step's code is the skill's (`SkillResult.code`), else
  `classify_legacy_failure` of the failing verify layer. The policy
  (`policy_for(adapter)`) decides: a code with `retry_allowed=False` (estop,
  cancelled, software) stops the run; `mark_searched` decides whether a failed
  Find counts the place as searched (absent: yes; could not look / out of
  reach: no). The per-action recoveries (look + grasp again, move again, ask
  the person) and the replan wording are unchanged.

## Goals, capabilities and the certified gate

`AssistLoop` turns a task into typed goals (`core/planning/goals.py`). Each goal
kind needs abstract actions from the manifest; a robot is offered (understand
prompt, JSON enum) the manipulation kinds plus the kinds it has the actions for:

| kind | needs | planned by |
|---|---|---|
| `on` / `in` | Pick + Place / PutIn (or Place) | SAGE |
| `open` / `close` | Open / Close | SAGE |
| `go` | MoveTo | compiled (no LLM) |
| `say` | Say (+ MoveTo when it is said at a place) | compiled |
| `deliver` | MoveTo + WaitForUnload (a person takes the item) | compiled |

- A goal whose actions the manifest lacks is **refused before planning or
  motion**, with the robot's `cannot_do` phrase (core default: "I can't do
  that: I have no {missing} skill."). Two destinations for one object is a
  question to the person (goal validator); open + close of one container keep
  the last.
- Plan steps may use the robot's own actions (Say, Dock, WaitForUnload ...):
  `RobotView.plan_actions` is every bound skill's action except the sensor /
  dialog / query ones (`NOT_PLAN_STEPS`: Observe, Verify, Ask, Query).
- **Certified gate**: a plan runs only when it has no critical finding (action
  model + goals) and every step binds (simulated as written). After SAGE's
  edits a failing plan gets one fresh plan and is certified again; a replan
  suffix is certified too (unknown action / place, unbindable step). An
  uncertified plan never runs: the run fails before any motion with the
  findings. `ClosedLoop` binds its plan the same way before the first motion
  (one replan, else failed) and succeeds only when every planned step ran.

# Plan check: `POST /plan/check`

Would this structured plan (Structured mode: `skill::args`) work on this robot? Used by the fleet before it saves and
runs a preset. **Read only**: no motion, no LLM, no run, no world change.

Code: `api/plan_check.py` (route), `core/planning/plan_read.py` (reading), `core/planning/plan_check.py` (judging).

## Who may call

It is a POST (the plan is the body), so the origin guard treats it as every command ([safety.md](safety.md) "Who may
command"): a listed dashboard, or a program without `Origin` on this computer or its local network. Not local-only and
not open to every page: the answer tells which skills and places the robot has.

## Request and answer

Body `{"plan": "<text>"}`, at most 20000 characters (longer, or not text: 422 without the typed value).

```json
{"ok": false, "checked": true,
 "problems": [{"line": 4, "step": "place::sink", "code": "precondition",
               "message": "Place requires MoveTo 'sink' first (currently at 'dining table')"}],
 "unchecked": [], "skills": ["move", "find", "pick", "place"], "missing_skills": [],
 "places": ["dining table", "sink"], "holding_at_end": []}
```

- `ok`: no problem, nothing held at the end, no missing skill. `checked`: `unchecked` is empty. **`ok` with
  `checked: false` is not a pass**: part of the plan was not judged.
- `line` counts from 1 in the given text. `step` is `""` for a `syntax` problem of a line that is no step, and for
  "the plan has no steps" (line 1). `unchecked` entries have no `code`.
- `code`: `syntax`, `unknown_skill`, `precondition`, `holding_at_end` (line and step of the pick that holds it).
- `skills`: the names written (spoken name and `! ~ %` removed), aliases not replaced; includes the missing ones.
- `places`: every argument that is a place key of the active site, and the destination of a move / place / open / close
  (real side of `said->real`). A robot with no MoveTo lists only site places.

## Reading: as a run reads it

The same line reader as `run_direct` (`plan_read.direct_group`), arguments by `plan_skill.parse_step_args`
(`safe_parse`, nothing evaluated). A direct run has **no comments**; only a line without `::` is skipped. So these are
`syntax` problems, because a run would do something else than what is written:

| Line | What a run does |
|---|---|
| `move::shelf  # note` (a `#` after a space, outside quotes) | passes `shelf  # note` to the skill |
| `# move::shelf` | tries a skill called `# move` |
| `move shelf`, `---`, a `&&` part without exactly one `::` | skips it without a word |

A comment line without `::`, and blank lines, are fine.

## Judging

A plan starts with an empty belief (empty hands, nowhere, nothing open) and is simulated with the one action model
(`core/planning/action_model.py`: the robot's capabilities, openable places, declared pack rules). No rule is written
in the check. Steps joined by `&&` must hold both before their line and after their siblings.

A step is **unchecked**, never guessed, when:

| Case | May it change what is believed? |
|---|---|
| manifest skill with an action the model has no rules for, declaring no `effects` | no |
| the same, declaring `effects`; a skill not in the manifest; a plan skill; a device command | yes |
| core skill (`warmup_servers`) | no |
| `{value}` of an earlier step; `k=v` arguments that cannot be read; no manifest | yes |
| the argument is not one plain name (`cup,can`, `cup@table`, `x,y,z`) and is no site place | yes |
| no `inputs` where the rule needs an object | yes |
| `!step` whose precondition does not hold (its failure is ignored) | yes |
| `~step` (counted as failed: the run stops there), and every step after it | no |
| a finding only a MoveTo could remove, on a robot without a MoveTo skill | no (the step's effects apply) |

After a step that may change the belief, later findings go to `unchecked`, and `holding_at_end` stays empty (with the
unchecked message saying what was held before) until a judged pick / place / release settles the hand. A manifest skill
that declares no effects keeps the belief: `pick::cup` then `movej::home` still ends holding the cup.

## Not covered

- Manifest `pre` strings of skills the model has no rules for are not evaluated (the model is the only rule source).
- Plan skills are not expanded. Parameters, reach and whether the object exists are not checked.
- The emergency stop and the robot's present state (what it holds now) are not read.
- A typed secret in a positional argument (`llm::sk-…`) cannot be told from text; named ones (`api_key=…`) and url
  passwords are masked; arguments that were not read (unreadable, or named ones beside a `{value}`) show as `skill::…`.

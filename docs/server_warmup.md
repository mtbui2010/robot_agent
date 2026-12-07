# AI server warm-up

The core skill `warmup_servers` loads the models of the [AI role cards](ai_cards.md), so the first answer is not slow.
It moves nothing and says nothing. `SERVER_CONFIGS` and `core/server_configs.py` are gone: a role is a card now, and a
skill calls it with `ai(name)` ([ai_cards.md](ai_cards.md#calling-a-card)); a saved `SERVER_CONFIGS` is turned into
cards at the next start.

## Registration

A fallback the registry keeps in memory only (`CORE_SKILLS` in `core/skill_registry.py`); it is never written to the
shared `skills.json`. It is listed and runs by name when nothing registered answers to `warmup_servers`:

- Any saved or robot-registered skill, alias or differently written form of the name (`Warmup_Servers`) is used instead.
- It does not reserve the name: an operator may add or rename a skill to it.
- A robot's `SKILL_CONFIGS` is read as for any skill (first start, `POST /skills/reload`). A robot that adds its own
  `warmup_servers` later, or whose saved one the operator deleted, gets the core one until a reload.
- A copy of the core entry found in a `skills.json` is ignored (the next save drops it).
- It cannot be edited or deleted as it is (`PUT` answers 404); add a skill of that name to replace it.

It is not in any manifest and is never offered to a planner.

## What a call warms

A robot that declares no `AI_CARDS` ([ai_cards.md "Opt-in"](ai_cards.md#opt-in)): every enabled server of the `vlms` and
`voices` connections; `visions` and `vlas` are `skipped`; `cards` and `all_lines` are not read. With cards:

| argument | meaning |
|---|---|
| `kinds` | a list or `'a, b'` text of `vlms`, `visions`, `voices`, `vlas`; not given: the first three (with `cards`: the kinds of those cards) |
| `cards` | card names (list or text; an older connection id counts); not given: every card |
| `all_lines` | every enabled line; not given: line 1 (the first enabled) only |

| kind | what is called on a line |
|---|---|
| `vlms` | the line's model is loaded (a cloud line: key and model are checked) |
| `voices` | half a second of silence is transcribed |
| `visions` | one prediction with the line's model; a line without a model is not called |
| `vlas` | `POST <url>/v1/models/load` with `{"model": ...}`, one line after the other; no model: not called |

With cards, only the cards are warmed: an older `llm` / `visionserve` / `stt` connection left beside them is not (without cards, as before). A robot package may pass `vision_models=[...]` to `warmup_servers`: the models its skills ask by name, loaded on a `visions` line that names none.

## Result

The shape is in [ai_cards.md "Warm-up"](ai_cards.md#warm-up).

- Kind level: `error` nothing worked; `warn` a line 1 failed and something else works; `ok` otherwise.
- A chosen kind with nothing to load is in `skipped` (`no model declared`) and in `msg`. The overall level is then at
  least `warn`, and `isdone` stays true. The dashboard shows `—` for that kind.
- `isdone` is false when some kind is at `error`, or the call cannot be read (unknown kind or card).

A robot's own `warmup_servers` replaces all of this, including what `cards` and `all_lines` mean (a skill that ignores
them warms what it always did).

Tests (fake servers): `tests/test_core_warmup.py`, `tests/test_core_warmup_registration.py`.

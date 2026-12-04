# AI role cards

Every use of an AI server goes through a **role card**: a named, ordered list of endpoints. Skills and the core name
the card, never a model or an address. This is the shared contract of `robot_agent`, `robotapp` and the robots.

## A card is a connection

A card is an AI connection of the location whose id is the card's name (`connections.json`, no new format):

```json
{"type": "visions", "name": "detector",
 "config": {"servers": [{"url": "http://127.0.0.1:11435", "model": "grounded-sam", "enabled": true}],
            "aliases": ["visionserve"]}}
```

* Kinds (`type`): `vlms` (text and images), `visions`, `voices` (speech to text), `vlas` (new).
* A line (`servers[i]`): `url`, `model`, `enabled`; `vlms` also `provider`, `api_key_env` (the NAME of the variable,
  never the key). Advanced, optional: `num_ctx`, `keep_alive`, `timeout`, `think`, `slow_sec`.
* Order of the lines is the priority. A line that cannot be reached, times out or fails with a server error is skipped
  for `cooldown_sec` (60). "Nothing found" is an answer, not a failure. The card is `warn` while a later line serves.
* Every card has at least one line; to switch a card off, disable its lines.
* `aliases`: older connection ids that still resolve to this card. A real connection of that name wins over an alias.

## Names

| Card | Kind | |
|---|---|---|
| `llm` | vlms | **locked**: cannot be deleted or renamed; its lines can be added, edited, removed (one stays) |
| `understand`, `translate`, `plan`, `verify`, `dialog`, `repair` | vlms | optional; without the card the step uses `llm` |
| `stt` | voices | optional |
| anything else (`detector`, `policy`, ...) | any | a skill's or the user's card: add, edit, rename, delete freely |

An env variable or manifest `planner.*` key that names a model still wins over the card; the API reports it in
`overridden_by`. Per-language model options stay as they are.

## What a robot declares

`<pkg>.configs.tasks`:

```python
AI_CARDS = {
    "llm": {"kind": "vlms", "servers": [{"provider": "ollama", "url": "http://127.0.0.1:11434", "model": "..."}]},
    "detector": {"kind": "visions", "skills": ["find", "pick"],
                 "servers": [{"url": "http://127.0.0.1:11435", "model": "grounded-sam"}]},
}
```

At start a declared card that does not exist is created with these lines. A card the user deleted or renamed is not
created again (it is listed as missing, with a "create" action). The location keeps that in `ai_cards.json`
(`{"dismissed": ["detector"]}`), copied between locations like `connections.json`. A declared card may also give
`aliases` (older ids it answers to). A robot that declares nothing gets
nothing; the core holds no model name or address (the locked `llm` card then shows as not configured).

## Calling a card

`from robot_agent.core.ai_cards import ai, CardError`

```python
card = ai("detector", kind="visions")   # CardError: not configured / wrong kind / no enabled line
out = card.predict(image=img, prompt="cup.", box_threshold=0.25)   # visions: the model is the LINE's
card.used                               # {"line": 0, "label": "...", "model": "...", "fallback": False}
```

`vlms`: `.chat(...)` (as the pool client today); `voices`: `.transcribe(...)`; `vlas`: `.post(path, json)`.
`.post()` sends the line's model unless the body names one, and returns the decoded JSON. A line is also left on any
other error of a call (a superset of the rule above). A step card that does not exist (`ai("understand")`) gives `llm`. The planner takes the first healthy line at the
start of each run and keeps it for that run.

## Migration (content driven, safe to run at every start)

* No `llm` card: the active LLM connection (else the first) becomes `llm`; the other LLM connections' servers are
  appended as **disabled** lines; their old ids go to `aliases`. No cloud line becomes enabled by itself.
* No `stt` card and a `voices` / `stt` connection exists: the same.
* A saved `SERVER_CONFIGS` override: each role becomes a card with that role's name (lines copied from the named
  connection, with the role's model). Then the group is gone: `SERVER_CONFIGS` and `core/server_configs.py` are removed.
* A vision connection that a declared card replaces (same server) keeps working: other connections are not renamed or
  removed. Legacy types (`llm`, `visionserve`, `stt`) that are not merged stay as they are.
* An old id must keep answering for code that has not changed (`vlm`, `llm`, `visionserve`, `vlaserve`, `stt`).
  An `http` connection such as `vlaserve` is not converted, so what reads its `config.url` is unchanged.
* An older `llm` connection that holds its key (`api_key`) is left as it is: a line only names the variable.
* A saved role that cannot be written as a card (unknown connection, wrong kind, no model) is dropped and logged.

## HTTP API

| Route | Answer / effect |
|---|---|
| `GET /ai/cards` | `{cards: [Card], missing: [{name, kind, skills, servers}]}` |
| `PUT /ai/cards/{name}` | body `{kind, servers, new_name?}`; creates or replaces; `{ok, name, error, warning}` |
| `DELETE /ai/cards/{name}` | `{ok, error}`; refused for a locked card; a declared card is then dismissed |
| `POST /ai/cards/{name}/restore` | creates a missing declared card from the robot's lines; `{ok, name, error, warning}` |
| `GET /ai/models?kind=&url=&provider=` | `{listable, models: [{name, state?}], error}` |

`Card` = `{name, kind, locked, skills: [], aliases: [], level: ok|warn|error|unknown, using: int|null,
overridden_by: str|null, servers: [{url, model, provider, api_key_env, enabled, num_ctx, keep_alive, timeout, think,
status, error, last_sec}]}`. A line also carries every other stored setting (`slow_sec`, ...; never a key); `PUT` keeps
what it gets except `status`, `error`, `last_sec`, so reading a card and saving it changes nothing. A locked card that does not exist yet is in `cards` with `servers: []`, level `error`.
The card is `warn` while another line than the first in the list serves (also when the first is disabled).
`url` is a full url; the dashboard edits it as host and port. Names: `[a-z0-9_-]`, 1 to 40 characters, and not the id
of a connection that is not a card. Refusals answer `ok: false` with a sentence a user can act on.

Access: writing, and `GET /ai/models` (the request chooses the address the robot calls), are for the robot computer
and an allowed page only, like every change of a connection (safety.md "Who may command"). Reading the cards is open.

Model lists: Ollama `/api/tags`; visionserve `/api/models` (state, e.g. `not_downloaded`); vlaserve `/v1/models`
(loaded only); speech and cloud: `listable: false`, the name is typed. Saving a model that is not downloaded is allowed
and warns; nothing is downloaded.

## Warm-up

The core `warmup_servers` warms line 1 (the first enabled) of every card; `all_lines: true` warms every enabled line;
`cards: [...]` picks cards. `kinds: [...]` keeps working. A robot or operator skill of that name still wins.

A caller that sends `cards` also sends `kinds` (the kinds of those cards): a robot's own skill that knows only `kinds`
(and takes the rest as `**kwargs`) then still warms the chosen kinds, its `vlas` included. With both, the core warms the
named cards of the named kinds. A `vlas` card is warmed only when named or when `kinds` holds `vlas`.

Reply: `{isdone, level: ok|warn|error, kinds: {<kind>: {level, servers: [{connection, idx, label, primary, ok, sec,
error}]}}, skipped: {<kind>: why}, msg}`. `connection` is the card name, `idx` the line (from 0), `primary` its first
enabled line. A chosen kind with nothing to load is in `skipped`, not in `kinds`. A call that cannot be read (unknown kind
or card) answers `isdone: false`, empty `kinds`, and says why in `msg`.

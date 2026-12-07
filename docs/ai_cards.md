# AI role cards

Every use of an AI server goes through a **role card**: a named, ordered list of endpoints. Skills and the core name
the card, never a model or an address. This is the shared contract of `robot_agent`, `robotapp` and the robots.

## Opt-in

Cards are active **only for a robot that declares `AI_CARDS`** (a dict; `{}` too). For any other robot nothing is
migrated or written, no card is declared, locked or aliased, `/ai/*` answers 404 (the dashboard shows its older panel),
and the planner, `get_client` and `warmup_servers` behave as before the cards. `SERVER_CONFIGS` is removed for every
robot.

## A card is a connection

A card is an AI connection of the location whose id is the card's name (`connections.json`, no new format):

```json
{"type": "visions", "name": "detector",
 "config": {"servers": [{"url": "http://127.0.0.1:11435", "model": "grounded-sam", "enabled": true}],
            "aliases": ["visionserve"]}}
```

* Kinds (`type`): `vlms` (text and images), `visions`, `voices` (speech to text), `vlas` (new).
* A line (`servers[i]`): `url`, `model`, `enabled`; `vlms` also `provider`, `api_key_env` (the NAME of the variable,
  never the key; see "Cloud keys"). Advanced, optional: `num_ctx`, `keep_alive`, `timeout`, `think`, `slow_sec`.
* Optional, absent = nothing changes: `text_model` / `vision_model` (`vlms`, Ollama: the model for messages without /
  with an image, before `model`); `full_llm_config: true` (the LLM config built from this line also holds `think` and
  `timeout`, so a client made for another model sends them); `warm_keep_alive` (the `keep_alive` of a warm-up only).
* Order of the lines is the priority. A line that cannot be reached, times out or fails with a server error is skipped
  for `cooldown_sec` (60). "Nothing found" is an answer, not a failure. The card is `warn` while a later line serves.
* Every card has at least one line; to switch a card off, disable its lines.
* `aliases`: older connection ids that still resolve to this card. A real connection of that name wins over an alias.

## Names

| Card | Kind | |
|---|---|---|
| `vlm` | vlms | **mandatory, locked**: cannot be deleted or renamed; its lines can be added, edited, removed (one stays). `llm` is its old name and answers as an alias (a robot not converted yet keeps `llm`, see "Mandatory card") |
| `understand`, `translate`, `plan`, `verify`, `dialog`, `repair` | vlms | optional; without the card the step uses `vlm` |
| `stt` | voices | optional |
| anything else (`detector`, `policy`, ...) | any | a skill's or the user's card: add, edit, rename, delete freely |

An env variable or manifest `planner.*` key that names a model still wins over the card; the API reports it in
`overridden_by`. Per-language model options stay as they are.

## Mandatory card

Every robot with cards has the card `vlm` (`dm.main_card`). `llm` is its old name and answers as an alias (the core adds it
to the declared card; the aliases of the card are listed once, never as a second card in `GET /ai/cards`). **No AI server
comes from anywhere else**:

* a missing, fully disabled or modelless `vlm` card is a warning at start (`[ai_cards] WARNING: ...`) and in
  `GET /ai/cards` (`problems: [str]`); `ai('vlm')` then raises `CardNotConfigured` ("AI card 'vlm' is not configured:
  add card vlm in the AI panel"), as `ai(name)` does for any card;
* no fallback: the planner does not take an older active LLM connection, `get_client('llm')` is the `vlm` card or `None`, and
  `stt_client()` is the connection asked for or the `stt` card, never "the first speech connection".

No TCP `vlms` microphone server stands in for the card any more: with cards, `utils.speech_to_text` (the robot's own
microphone and the dashboard's recording) without an `stt` card is `CardNotConfigured` ("add card stt in the AI panel").
Only a robot that declares no cards keeps the legacy `vlms` TCP path. `utils.voice2text` (unused) is removed.

* A robot whose `AI_CARDS` still declares `llm` (and not `vlm`) is accepted: the declaration is taken as `vlm` (with the alias
  `llm`) and `problems` holds one line "rename it 'vlm'".
* A location that has a `vlms` card called `llm` and none called `vlm`: at the start that card is renamed `vlm` and keeps
  `llm` as an alias (its lines are untouched). A location that has BOTH cards keeps both: a real connection wins over an
  alias, so `ai('llm')` is that card, while the planner and every default ask `vlm`. An older `llm`-type connection becomes
  the card `vlm` (id and `llm` as aliases), as in "Migration".

## What a robot declares

`<pkg>.configs.tasks`:

```python
AI_CARDS = {
    "vlm": {"kind": "vlms", "servers": [{"provider": "ollama", "url": "http://127.0.0.1:11434", "model": "..."}]},
    "detector": {"kind": "visions", "skills": ["find", "pick"],
                 "servers": [{"url": "http://127.0.0.1:11435", "model": "grounded-sam"}]},
}
```

At start a declared card that does not exist is created with these lines. A card the user deleted or renamed is not
created again (it is listed as missing, with a "create" action). The location keeps that in `ai_cards.json`
(`{"dismissed": ["detector"]}`), copied between locations like `connections.json`. A declared card may also give
`aliases` (older ids it answers to). A robot that declares nothing gets
nothing; the core holds no model name or address (the mandatory `vlm` card then shows as not configured).

## Calling a card

`from robot_agent.core.ai_cards import ai, CardError, CardNotConfigured`

`CardNotConfigured` (a `CardError`) means there is no card of that name (also on a robot without `AI_CARDS`): a skill
that can do without the model catches this one, not the message text. Every other `CardError` is a card that exists and
cannot be used: wrong kind, no enabled line, or an enabled line that names no model (said before any server is asked, so
the line is not marked down).

```python
card = ai("detector", kind="visions")   # CardNotConfigured, or CardError: wrong kind / no enabled line
out = card.predict(image=img, prompt="cup.", box_threshold=0.25)   # visions: the model is the LINE's
card.used                               # {"line": 0, "label": "...", "model": "...", "fallback": False}
```

A skill that asks one detector server for several models passes `predict(keep_model=True, model=...)`: its model then
wins over the line's.

`vlms`: `.chat(...)` (as the pool client today); `voices`: `.transcribe(...)`; `vlas`: `.post(path, json)`.
`.post()` sends the line's model unless the body names one, and returns the decoded JSON. A line is also left on any
other error of a call (a superset of the rule above). A step card that does not exist (`ai("understand")`) gives `vlm`. The planner takes the first healthy line at the
start of each run and keeps it for that run.

## Migration (once per location)

At the first start of an opted-in robot on a location; `ai_cards.json` then holds `"migrated": true` and no later start
merges again, so a card the user deleted or renamed stays so.

* No main card (`vlm`, or `llm` for a robot not converted): the active LLM connection (else the first) becomes it, its old id and `llm` aliases. The servers of the
  other LLM connections are appended as **disabled** lines; those connections stay as they are, under their own ids.
  No cloud line becomes enabled by itself.
* No `stt` card and a `voices` / `stt` connection exists: the same (not when `stt` is dismissed).
* A connection that already is a card of its own is never taken: a step card, a declared or role card, a `vlms` /
  `voices` connection with `aliases`.
* An older `llm` connection that holds its key (`api_key`) cannot move: everything stays as it is, the reason is logged,
  and a declared `llm` is **not** created while the location has an LLM connection of its own (the same for `stt`).
* A saved `SERVER_CONFIGS` override: each role becomes a card with that role's name (lines copied from the named
  connection, with the role's model), unless the name is dismissed. Then the group is gone. A role that cannot be written
  as a card (unknown connection, wrong kind, no model) is dropped and logged.
* An old id keeps answering for code that has not changed (`vlm`, `llm`, `visionserve`, `vlaserve`, `stt`). Other
  connections (`visionserve`, an `http` `vlaserve`) are not converted.
* `connections.json` that cannot be read, or is missing although its backup or `SERVER_CONFIGS` says there was one: the
  start makes no card, keeps `SERVER_CONFIGS` and writes nothing.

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
status, error, last_sec, key_set}]}`. `overridden_by` also names a per-language model option (`understand_model_lang`, `dialog_model_lang`). A line also carries every other stored setting (`slow_sec`, ...; never a key); `PUT` keeps
what it gets except `status`, `error`, `last_sec`, `key_set`, so reading a card and saving it changes nothing. A locked card that does not exist yet is in `cards` with `servers: []`, level `error`.
`last_sec` is the time of a real call or load only: `status: ok` with `last_sec: null` means the server answered a
probe and the line has not been called or loaded. A line the SAGE planner talks to itself is recorded like any call.
The card is `warn` while another line than the first in the list serves (also when the first is disabled).
`url` is a full url; the dashboard edits it as host and port. Names: `[a-z0-9_-]`, 1 to 40 characters, and not the id
of a connection that is not a card. Refusals answer `ok: false` with a sentence a user can act on.

### Cloud keys

A line in `PUT /ai/cards/{name}` may carry `api_key`, **write-only**: a non-empty value sets the key, absent or `""`
keeps what is there. The dashboard shows a set key as `****` (from `key_set`) and never sends `****` back.

* Lines that take a key: `vlms` with provider `openai`, `gemini` or `anthropic`, and `voices`. Any other line with an
  `api_key` is refused.
* It is stored in the location's `.env` under the line's `api_key_env`; without one the line gets the default name:
  `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`, `WHISPER_API_KEY` (voices). It works at once (no restart)
  and is read again at the next start. Lines (of any card) with the same name share the key.
* Only an allowed key variable is read or stored ([secrets.md](secrets.md)): the vendors' names, `WHISPER_API_KEY`,
  `AI_*_KEY` / `AI_*_TOKEN`, or one listed in `AI_KEY_NAMES`. The value is one line of visible ASCII without spaces; two lines of one save
  cannot give one name two values; a value of only `*` (the mask) is refused.
* The key is never in `connections.json` or `ai_cards.json`, never in an answer, a log or an error text. A server line
  field `api_key`, `token`, `key` or `authorization` is dropped before anything is stored.
* Where a key may go: the `url` of a line that is sent a key, when given, is `https`, or plain `http` to this machine
  only (a save refuses). A vendor's key goes only to that vendor. A line with another variable or address is saved with
  a warning and its key is not sent; a new key for such a line is refused.
* A request that carries a key follows no redirect: it fails and asks for the server's final url.
* A new `.env` is readable by its user only (0600); an existing one keeps its mode. A location switch takes back the
  variables of the site left.
* `GET` lines carry `key_set: bool`: the variable the line reads has a value (`false` for a line that takes no key).

### Access and model lists

Access: writing, and `GET /ai/models` (the request chooses the address the robot calls), are for the robot computer
and an allowed page only, like every change of a connection (safety.md "Who may command"). Reading the cards is open.

Model lists: Ollama `/api/tags`; visionserve `/api/models` (state, e.g. `not_downloaded`); vlaserve `/v1/models`
(loaded only); speech and cloud: `listable: false`, the name is typed. Saving a model that is not downloaded is allowed
and warns; nothing is downloaded.

## Warm-up

Opted-in robots (without: every enabled server of the `vlms` and `voices` connections, `cards` / `all_lines` ignored).

The core `warmup_servers` warms line 1 (the first enabled) of every card; `all_lines: true` warms every enabled line;
`cards: [...]` picks cards. `kinds: [...]` keeps working. A robot or operator skill of that name still wins.

A caller that sends `cards` also sends `kinds` (the kinds of those cards): a robot's own skill that knows only `kinds`
(and takes the rest as `**kwargs`) then still warms the chosen kinds, its `vlas` included. With both, the core warms the
named cards of the named kinds. A `vlas` card is warmed only when named or when `kinds` holds `vlas`.

Reply: `{isdone, level: ok|warn|error, kinds: {<kind>: {level, servers: [{connection, idx, label, primary, ok, sec,
error}]}}, skipped: {<kind>: why}, msg}`. `connection` is the card name, `idx` the line (from 0), `primary` its first
enabled line. A chosen kind with nothing to load is in `skipped`, not in `kinds`. A call that cannot be read (unknown kind
or card) answers `isdone: false`, empty `kinds`, and says why in `msg`.

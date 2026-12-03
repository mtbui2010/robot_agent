# AI server warm-up and `SERVER_CONFIGS`

The core owns the mechanism, the robot owns the model choice, the connections keep the addresses.

## `SERVER_CONFIGS`

A config group like the others: the robot gives it in `<pkg>.configs.tasks`, a site's edit (Global Configs) replaces the
whole group, and the default is `{}`. One entry per role; a skill names the role, so a model name is written once.

```python
SERVER_CONFIGS = {'<role>': {'kind': 'visions' | 'vlas' | 'vlms', 'connection': '<id>', 'model': '<name>'}}
```

`connection` is a connection id of the location: a `visions` / `vlms` connection (or the older `visionserve` / `llm`
form), and for `vlas` any connection with a `config.url` (an `http` one). Nothing checks an entry when it is saved; the
warm-up and the look-up report a bad one. To declare nothing, leave the entry out: an empty `model` is an error.
VLM chat and voice need no entry: they come from the `vlms` / `voices` connections.

## Looking a role up (skills)

```python
from robot_agent.core.server_configs import server_role, ServerRoleError

server_role(role: str, kind: str | None = None) -> ServerRole | None
```

`ServerRole(role, kind, connection, model, pool, url)`.

- Not declared: `None`. The skill behaves as on a robot without that model.
- Declared but unusable (badly formed, unknown connection, wrong kind, no enabled server): `ServerRoleError`, naming
  the role. Report it; do not fall back silently.
- `visions`: `PoolProxy(found.pool).predict(model=found.model, ...)` (`robot_agent.connect.pool`), with the pool's
  fallback order.
- `vlas`: `found.url` (no pool).
- `vlms`: `found.pool` is the connection's pool. Its `chat` asks each server for the model written in the connection,
  not for `found.model`.

## `warmup_servers`

A fallback the registry keeps in memory only (`CORE_SKILLS` in `core/skill_registry.py`); it is never written to the
shared `skills.json`. It is listed and runs by name when nothing registered answers to `warmup_servers`:

- Any saved or robot-registered skill, alias or differently written form of the name (`Warmup_Servers`) is used instead.
- It does not reserve the name: an operator may add or rename a skill to it.
- A robot's `SKILL_CONFIGS` is read as for any skill (first start, `POST /skills/reload`). A robot that adds its own
  `warmup_servers` later, or whose saved one the operator deleted, gets the core one until a reload.
- A copy of the core entry found in a `skills.json` is ignored (the next save drops it).
- It cannot be edited or deleted as it is (`PUT` answers 404); add a skill of that name to replace it.

It is not in any manifest and is never offered to a planner. It moves nothing and says nothing.

`kinds` (a list or `'a, b'` text of `vlms`, `visions`, `voices`, `vlas`; not given: the first three):

| kind | what is called |
|---|---|
| `vlms` | every enabled server of every `vlms` connection, plus each declared `vlms` model on the enabled servers of its connection that have the main server's provider |
| `voices` | every enabled server of every `voices` connection |
| `visions` | each declared model on every enabled server of its connection; a connection without an entry is not called |
| `vlas` | `POST <url>/v1/models/load` with `{"model": ...}`, once per (url, model) |

Result: `{isdone, level, kinds: {kind: {level, servers}}, skipped, msg}`; a server row is
`{connection, idx, label, primary, ok, sec, error}`, one per server.

- Kind level: `error` nothing worked; `warn` a main server or an entry failed and something else works; `ok` otherwise.
- A chosen kind with nothing to load is not in `kinds`; it is in `skipped` (`no model declared`) and in `msg`. The
  overall level is then at least `warn`, and `isdone` stays true. The dashboard shows `—` for that kind.
- A bad entry is a failed row naming the role (negative `idx`). An entry with no usable `kind` is shown under the first
  chosen kind a role may have; when none is chosen (only `voices`), `SERVER_CONFIGS` is not read.
- `kinds` that cannot be read (unknown name, not a list or text): `isdone` false, `level` `error`, `kinds` `{}`.
- `isdone` is false only when some kind is at `error`.

Tests (fake servers): `tests/test_core_warmup.py`, `tests/test_core_warmup_registration.py`.

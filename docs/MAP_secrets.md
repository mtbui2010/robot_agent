# MAP: secret guard (keys and passwords)

## Goal and check
Four holes closed, proven by tests that fail without the fix, one `reviewer` pass, one `verifier` pass, dashboard
screenshots on a temporary port with a fake API. Nothing real is called.

## Coverage
| # | Item | Answer |
|---|---|---|
| 1 | Scope | `robot_agent`, `robotapp`; robot repos only run tests. All robots, kcare included; kcare repo not edited |
| 2 | Variants | sim and hardware behave alike (core API only) |
| 3 | User input | connection form, AI card editor, skill form |
| 4 | Behaviour | below |
| 5 | Data and config | secrets stay where they are stored today; only what is returned or sent changes |
| 6 | Reference | `docs/ai_cards.md` (write-only key, `key_set`), `connect/keyed.py` (no redirect) |
| 7 | Done means | `make ci` in both repos (one known failure: `test_option_replan_guard`) |
| 8 | Resources | none shared; fake servers on random loopback ports |
| 9 | Rights | edit old tests when behaviour changes on purpose (list in CHANGELOG); merge locally when green and the reviewer has no serious finding; **no push** |

## Decisions (2026-12-04, owner accepted every default)

### 1. Which variables a card or pool may use as a key
- Allowed: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `WHISPER_API_KEY`, any `AI_*`
  name ending in `_KEY` / `_TOKEN`, and the names listed in the machine's `AI_KEY_NAMES` environment variable
  (not settable from the dashboard or the API, including through a pasted key or the env-key endpoints).
- A line naming another variable is kept, its key is **not sent**, and the error says how to allow it.
- Applies to AI cards and to the older (non-card) AI connections.
- An official vendor key name is only sent to that vendor's official address; a self-hosted server needs an `AI_*`
  (or listed) name.

### 2. Never repeat what the user typed
No error message or log line from `/ai/*` or `/connects*` repeats a typed value (url, provider, kind, card name,
other fields): name the field and the expected form.

### 3. Redirects on HTTP connections and HTTP skills
- "Carries a secret" = a `token` or any custom header. Then a redirect is followed only to the same scheme, host
  and port; anything else stops with an error that does not contain the secret.
- Plain `http` on a local network stays allowed; log a warning.

### 4. Never return a secret
- Hidden from every caller, this machine included: `token`, `api_key`, `password`, `authorization` (any depth,
  case-insensitive), connection and skill `headers` values, `user:pass@` in a url.
- Wire contract (core and dashboard follow this):
  - `GET /connects` entry: secret values are absent from `config` (header values become `""`); the entry has
    `secrets_set: ["token", "headers.X-Api-Key", "url.userinfo", ...]`.
  - `PUT /connects/{id}`: a secret that is absent or `""` keeps the stored one; body field
    `clear_secrets: [names as in secrets_set]` removes it. A changed server address (url, host or port) drops the
    stored secrets unless new ones are sent.
  - Skill listing: header values are `""`, plus `headers_set: [names]`. Saving a skill with `""` keeps the stored
    value; a removed header name removes it; a changed url drops stored values.
  - Every other endpoint that returns stored connection or skill data follows the same rule.
- No outside tool of the owner reads secrets through the API.

### While working
A new question: take the safer choice and record it here. Stop only for something that cannot be undone. If `main`
moves, merge it into the branch and test again.

## Choices made while working (core)
No change to the wire contract. Added where the decisions were silent (the safer choice):
- `apikey` is hidden like `api_key`; `/agent/llm-config` and records still drop `key`.
- `/skill-configs` (all four routes) hides and keeps by the same rule; no `secrets_set`, no `clear_secrets` there.
- A changed `provider` (cards, lines) or `llm` backend `name` counts as a changed server.
- `api_key_env` / `token_env` stay when a save leaves them out (same server); `""` removes them.
- `AI_KEY_NAMES` in a site's `.env` is ignored: only the machine's environment counts.
- A pasted key that could not be sent is refused (not stored).
- `token_env` of an HTTP connection: only the vendor rule applies; other names are not restricted.
- A url password counts as a secret for redirects; the plain-http warning covers any non-loopback host.
- `POST /connects` of an existing id keeps secrets like `PUT`.
- Contract note: skill listing has no flag for a url's `user:pass@`; saving the shown url keeps it.

After the security review (all additive or stricter than the wire contract):
- Contract addition: `PUT` and `PATCH /skill-configs/{name}` may answer `warning` (string, names of secrets that were
  not kept). A client that ignores it works as before.
- Contract change: more names are hidden and listed in `secrets_set` ([secrets.md](secrets.md)).
- Contract change: "changed server address" covers every `*url` / `*uri` / `*endpoint` / `*host` field, nested ones too
  (which secrets it costs, on the safe side: [secrets.md](secrets.md)), and any changed url with a backslash. Blanks at the ends of a url
  and its user part do not count as a change.
- A url with a backslash that has a secret is refused and not saved (connection: the save's `error`; skill: HTTP 400).
- Left for the owner: which variables a site's `.env` may set (`OPENAI_BASE_URL`, proxy variables) is unchanged.

## Not in scope
`.env` line endings; moving secrets to another store; a login for the API.

## Tasks
| id | what | status | result / not checked |
|---|---|---|---|
| core | decisions 1-4 in `robot_agent` | running | |
| app | decision 4 (and error display) in `robotapp` | running | |
| review | `reviewer` on both diffs | blocked by core, app | |
| verify | `verifier` | blocked by review | |

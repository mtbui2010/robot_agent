# ADR-0005: The dashboard talks only through the OpenAPI of `robot_agent` and `robot_fleet`

**Decision:** `robotapp` calls the backends only through two client files, bundles no robot data, and never patches a backend bug in the UI.

**Status:** accepted; the inventory of known breaks is still open. **Date:** rules file 2026-10-30 (commit `d659b79`); extended to `robot_fleet` 2026-11-21 (commit `e039254`). **Repos:** `robotapp`, `robot_agent`, `robot_fleet`.

![One client file per API; hand calls and bundled data are refused](img/adr5-openapi.svg)

*Real example: `lib/api.ts` for `robot_agent`, `lib/fleet.ts` for `robot_fleet`. Orange: what `scripts/lint.mjs` or the rules refuse.*

| Part | In short |
|---|---|
| **Context** | `robotapp` is a Next.js dashboard "for any `robot_agent`-based backend; not required to operate the robot" (`robotapp/CLAUDE.md:3`).<br>CLI and Python users of the backend do not see what the dashboard does. A dashboard that knows robot data or patches backend bugs works for one robot only. |
| **Decision** | Three rules (`robotapp/CLAUDE.md:8-10`), plus a safety rule (below).<br>1. Call only the two OpenAPIs, through `frontend/lib/api.ts` and `frontend/lib/fleet.ts`; generate types with `make gen-types`.<br>2. Bundle no robot data; ask the backend.<br>3. Never work around a backend bug in the UI; fix the backend. |
| **Consequences** | `scripts/lint.mjs` enforces it: `HTTP_ALLOWED` holds only the two files (`:27`), a `fetch()` elsewhere fails (`:75-80`), bundled JSON is allowlisted file by file (`:26`). A workaround needs a `BACKEND-WORKAROUND(<id>)` tag and an entry in `docs/backend_coupling.md` (`:17-18`).<br>A new `robot_agent` endpoint must be reflected in `frontend/lib/` and the generated file (`rules.md:16-18`). |
| **Alternatives** | Not stated as a list. What the rules exclude: bundled per-robot data, UI-side fixes, handwritten calls scattered in components. |

| Rule | Stated reason |
|---|---|
| 1. Two client files, generated types | "one client module per API and generated types keep it in step with that API" (`robotapp/docs/rules.md:20-21`) |
| 2. No bundled data | "bundled data is right for one robot only and goes stale" (`rules.md:30`) |
| 3. No UI workaround | "the CLI and Python API users do not get the UI's fix" (`rules.md:39`) |
| Safety: never start a run by reading | "a poll that runs a skill silently undoes the operator's Stop" (`rules.md:53-61`; `CLAUDE.md:13`) |

!!! note "The code does not fully meet the rule"
    `docs/backend_coupling.md` lists robot data bundled in the UI (section 1, line 34), hand-written types (line 44) and workarounds (line 67). Its text says "nothing listed here has been removed yet" (`:3-4`). It was read on 2026-10-30 (`:6`); the file was last changed 2026-12-07.

??? note "Details: generated types are partial"
    Backend routes declare no `response_model`, so generated types cover only request bodies (`backend_coupling.md:19-21`). The fleet's types are hand-written in `frontend/lib/fleet_types.ts` until the fleet OpenAPI can be read (`rules.md:11-13`). Only `frontend/lib/generated/openapi.json` exists today (checked with `ls`).

## Evidence

| What | Where |
|---|---|
| Rules 1-3, 6 | `robotapp/CLAUDE.md:8-10`, `:13`; `docs/rules.md:5-39`, `:53-61` |
| Enforcement | `robotapp/scripts/lint.mjs:10-18`, `:26-27`, `:75-80` |
| Known breaks | `robotapp/docs/backend_coupling.md:10-21`, `:34`, `:44`, `:67` |
| Fleet extension | commit `e039254` in `robotapp`: "rule 1 extended to robot_fleet's OpenAPI through lib/fleet.ts" |

Next: [ADR-0006](adr-0006-makekit-same-commands.md). Back to the [index](index.md).

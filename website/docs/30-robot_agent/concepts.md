# robot_agent: layers, options and a small core

**Level: Understand.** Read the [overview](overview.md) first. The code behind each idea is on [the loop](internals/loop.md) and [options and engine](internals/options-and-engine.md).

**In one sentence:** the code is built in layers that only look downward, and every extra behaviour is a small file called an *option*, so the middle stays small and knows no robot.

## 1. Layers: arrows only point down

![Layers of robot_agent](img/agent-layers.svg)

*An arrow means "may import". The dashed arrow is data the engine reads, not code it imports.*

| Layer | Folder | May import | Job |
|---|---|---|---|
| contract | `contract` | nothing | shared types (`SkillResult`, `FailureCode`) |
| engine | `core` | contract | planning, safety, run control |
| options | `options` | contract, engine | switchable behaviours |
| packs | `packs` | contract, engine | data packs (`core`, `household`) |
| interact | `interact` | contract, engine | dialog, run manager |
| api | `api` | contract, engine, interact | HTTP and WebSocket |

Options may not import each other (`tools/arch_rules.json:18`).

??? note "Details: two folders are called `options`"
    `robot_agent/core/options` is the machinery (spec, registry, dispatcher) and is part of the engine. `robot_agent/options` holds the options themselves, one file each. The rules file lists the sixth layer `packs`; an older table listed five.

## 2. The engine finds options by name

![How the engine finds options](img/agent-registry.svg)

*The engine never writes `import` for an option. It asks the registry, which loads the folder by its name as a string (`core/options/registry.py:16, 46`). A direct import would be caught by the lint.*

## 3. What is an option?

| Word | Plain meaning | Real example |
|---|---|---|
| **option** | one switchable behaviour, one file that declares itself | `reopen_on_miss` (60 lines) |
| **SPEC** | its name, its settings, its hooks, its order | the first 8 lines of that file |
| **hook** | a named place in the loop where the engine asks "does anyone act here?" | `on_step_failed` |
| **off by default** | the loop never writes `if cfg[...]`; it only calls the hook | `reopen_on_miss` is off until switched on |

What `reopen_on_miss` does: a Find sees nothing inside a container that was just opened, so it closes and opens it once more.

Today the code has **46 options and 31 hook names** (counted with `REGISTRY.specs()` and `len(HOOKS)`). The old `docs/options.md` names about 36.

## 4. The lint keeps it that way

| Check | What it stops | Where |
|---|---|---|
| layer check | an import that points the wrong way | `tools/lint_arch.py:107` |
| size check | engine and contract functions over 80 lines, option functions over 60 | `tools/lint_arch.py:228` |
| word check | five robot-specific words in `core`, `interact`, `contract` | `Makefile:274-288` |

`make ci` runs `make lint-core` first, then the tests (`Makefile:293`).

??? note "Details: the baseline is a ratchet"
    Old code that already breaks a rule is listed in `tools/arch_baseline.json`: 39 layer entries, 7 size entries, and 74 `cfg_keys` plus 58 `cfg_branches` in the wiring group (read from the file). A listed offender may shrink, never grow, and a fixed one must be removed. Four of the layer entries are real wrong-direction imports, for example `contract/manifest.py -> core.safety.profile`.

## 5. Why keep the core small

| Rule (`CLAUDE.md`) | What it buys |
|---|---|
| 1, 14: no robot or language words in the engine | the same engine runs any robot; a robot is data labelled `sourced` or `assumed` |
| 14: missing data means the feature does nothing | a new robot with no data is safe, not broken |
| 15: an option is a registered module, not an `if` in the loop | each behaviour can be read, tested and switched alone |
| 13: the engine never imports options | you can delete an option file and the engine still starts |

??? note "Details: where the docs and the code disagree (the code wins)"
    - `docs/architecture.md` says `assist_loop.py` has 4211 lines. Today it has **561** (`wc -l`); the loop was split into `core/planning/phases/`.
    - `CLAUDE.md` rule 2 writes the chain as `contract <- model <- plan / execute`. Rule 13 and `arch_rules.json` use `contract <- engine <- options`. This page follows the JSON.

## Check yourself

1. Which layers may `options` import?
2. How can the engine call an option without importing it?
3. A new robot pack has no data for an option. What does the option do?

??? success "Answers"
    1. `contract` and the engine (`core`). Never another option, never `interact` or `api`.
    2. Through the registry, which loads the option folder by its name.
    3. Nothing: missing data means the feature does nothing (rule 14).

## Sources and status

Read from `tools/arch_rules.json`, `tools/lint_arch.py`, `tools/arch_baseline.json` (counts by a small script that only reads JSON), `Makefile:274-293`, `core/options/registry.py`, `options/reopen_on_miss.py`, `CLAUDE.md`, `docs/architecture.md`, `docs/options.md`. **Run:** `make -n lint-core` (prints only); `REGISTRY.specs()` and `len(HOOKS)` through `python3 -B -c` (46 and 31). **Not run:** `make lint-core` and `make ci`; the baseline counts come from the file, not from a fresh lint run.

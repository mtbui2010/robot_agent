# Internals: fleet.yaml

**Level: Internals.** Read the [overview](../overview.md) and [Concepts](../concepts.md) first. Blocks 3 to 5 have two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository); a third tab, **Config**, shows the real `.yaml` or `.json` file when the block has one.

**In one sentence:** `fleet.yaml` is the only place where robots, places and rules are declared; `config.load` turns it into a checked `FleetConfig`, refuses a file with no label, and every other module reads that object, never a robot name in code.

![From fleet.yaml to a checked FleetConfig](../img/fleet-yaml-load.svg)

*Example: `fleet_pangyo7f/fleet.yaml` (5 robots, `approval: auto`). Orange borders: three real refusals shown in section 6. Teal border: the object the manager uses.*

## 1. Two real files

The file of the five-robot demo `fleet_pangyo7f`, written by `make fleet` (trimmed in the middle; `places` lists five places, every robot maps each to the same key):

```yaml title="fleet_pangyo7f/fleet.yaml, lines 1-24"
--8<-- "fleet_pangyo7f/fleet.yaml:1:24"
```
```yaml title="fleet_pangyo7f/fleet.yaml, lines 43-55"
--8<-- "fleet_pangyo7f/fleet.yaml:43:55"
```

Read it so: `places.door_front_02.omni300: door_front_02` means "the logical place `door_front_02` is the key `door_front_02` in the map of robot `omni300`". Here all keys are equal; in the symbolic demo they differ per robot (`demos/fleet.symbolic.yaml`: `kitchen_counter: {a: "counter@kitchen", b: "counter@kitchen"}`). `exclusive` lists the doors: only one goal may use one at a time.

The second file, `robot_fleet/fleet.yaml`, is shown in the [overview](../overview.md). It has every `policy` key spelled out with its default, `start_hint: null` and `travel: null`. That is the shape `config.save` writes back (section 5). The first file was written by `make fleet` and keeps only what the operator chose.

## 2. Every key

`robot_fleet/config.py` is the schema (pydantic). A key not in these tables is not in the schema. Line numbers are in `config.py`.

**Top level** (`FleetConfig`)

| Key | Default | Meaning | Line | Read by |
|---|---|---|---|---|
| `source` | none | where the facts come from; with `assumed` it is the label | 96 | `load`:169 |
| `assumed` | `false` | `true` = nothing was declared, all values are guesses | 97 | `load`:169 |
| `robots` | `[]` | the members; may be empty, robots are added in the dashboard | 98 | `registry.py` |
| `places` | `{}` | logical place to `{robot id: that robot's own key}` | 99 | `graph.py::footprint`, `scheduler.py::feasible_robots` |
| `exclusive` | `[]` | logical places one goal may hold at a time; each must be in `places` | 100 | `scheduler.py::next_releases` |
| `per_robot_objects` | `[]` | object names that exist once per robot (fnmatch, case-insensitive) | 105 | `graph.py:30` |
| `policy` | all defaults | the rules below | 106 | everywhere |
| `world_camera_url` | none | http(s) base of a camera service; none = feature off | 108 | `api_world_camera.py:99` |

**Per robot** (`RobotCfg`)

| Key | Default | Meaning | Line | Read by |
|---|---|---|---|---|
| `id` | required | `[a-z0-9_]+`, unique, not `all` | 39 | everywhere |
| `url` | required | the `robot_agent` HTTP base | 40 | `registry.py` (`HttpSpoke`) |
| `real` | `true` | `false` = simulator; absent = REAL | 41 | `orchestrator.py:483`, `registry.py:47` |
| `start_hint` | none | how to start this robot; printed when it does not answer | 42 | `preflight.py:32` |
| `travel` | none | driving data for the preset choice; none = travel time is not used | 43 | `travel.py` |

**`travel`** (`TravelCfg`; needs `source` or `assumed: true`)

| Key | Default | Meaning | Line |
|---|---|---|---|
| `speed_mps` | required, `> 0` | speed of the base (not its limit) | 22 |
| `drive_steps` | required, 1 or more | step names that drive to their first value | 23 |
| `source`, `assumed` | none, `false` | the label | 24, 25 |
| `max_pose_age_s` | `5.0` | how old a live pose may be (an assumption) | 27 |
| `trust_faster_speed` | `false` | may a reported speed exceed `speed_mps` | 29 |

**`policy`** (`PolicyCfg`; values below are the defaults)

| Key | Default | Meaning | Line | Read by |
|---|---|---|---|---|
| `on_fail` | `continue_independent` | or `stop_all`: a failed goal cancels every pending goal | 64 | `scheduler.py:214` |
| `approval` | `required` | or `auto` (refused with any real robot) | 65 | `orchestrator.py:483` |
| `understand_with` | `first_idle` | or one robot id | 66 | `orchestrator.py::_understanders` |
| `liveness_s` | `10.0` | seconds without an answer before a robot is lost (ASSUMED) | 67 | `orchestrator.py:732` |
| `order_words` | `[]` | words in the request that add order ("then") | 68 | `graph.py:51` |
| `sticky_chains` | `true` | goals sharing an object stay on one robot | 71 | `scheduler.py:171` |
| `fleet_voice` | `true` | the fleet speaks `say` events | 73 | `narrator.py:67` |
| `robot_voice` | `off` | `failures` or `all`: forward a robot's own lines | 74 | `narrator.py` |
| `assign` | `first_idle` | or `earliest_finish` | 78 | `assign.py:54` |
| `est_window` | `5` | last N successful durations behind an estimate | 79 | `assign_feed.py:48` |
| `wait_margin_s` | `0.0` | wait for a busy better robot only if the gain is larger | 82 | `assign.py:149` |
| `max_wait_s` | `120.0` | longest a goal waits for a better robot (ASSUMED) | 83 | `assign.py:149` |
| `avoid_failing` | `false` | a robot that failed the last K of a goal kind is chosen last | 85 | `assign_feed.py:47` |
| `health_k` | `2` | the K above | 86 | `assign_feed.py:47` |
| `history_path` | none | JSON file for measured outcomes; none = memory only | 87 | `assign_feed.py:24` |
| `relay_run_questions` | `false` | pass a robot's question during a goal to the person | 90 | `orchestrator.py:647` |
| `event_log` | none | `{dir, max_mb: 50, keep: 5}`; none = nothing written | 92 | `eventlog.py:126` |

## 3. Loading: `load` (`config.py:159`)

=== "Idea"

    **In one line:** read the YAML, refuse it if it has no label, then let pydantic check every field and turn all errors into one `ConfigError` that names the fields.

    ![The path of load, with its two exits](../img/fy-load.svg)

    *Caption: the same steps as the figure at the top, seen from inside `load`. The refused example is the real input `robots: []` of section 6. Orange borders: the two ways to get a `ConfigError`. Teal border: the only way to get a config.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Read | an unreadable file or bad YAML is a `ConfigError` | `load`:159 |
    | 2. Empty file | an empty file (or only comments) is a fleet with no robots, labelled `assumed` | `load`:159 |
    | 3. Label | a mapping with no `source` and no `assumed: true` is refused | `load`:159 |
    | 4. Build | pydantic validates the types and the rules of section 4 | `build`:151 |
    | 5. Report | every error is `field.path: message`, joined with `; ` | `_loc`:147 |

    ??? note "Details: why a label is mandatory"
        Rule 2 of `CLAUDE.md`: no robot, site or object facts in code. So a fact must come from a file, and the file must say whether it was sourced (`source: ...`) or guessed (`assumed: true`). `save` refuses a config without a label for the same reason (section 5).

=== "Real code"

    ```python linenums="147" title="robot_fleet/robot_fleet/config.py, lines 147-171 (_loc, build, load)"
    --8<-- "robot_fleet/robot_fleet/config.py:147:171"
    ```

=== "Config"

    The file that `load` reads (read, not run): the first line is the `source` label that step 3 asks for.

    ```yaml linenums="1" title="fleet_pangyo7f/fleet.yaml, lines 1-5 (label and robots)"
    --8<-- "fleet_pangyo7f/fleet.yaml:1:5"
    ```

## 4. Rules that refuse a file

=== "Idea"

    **In one line:** three small validators hold every rule that is not a plain type: a label for `travel`, a safe `id`, and the cross-checks between keys.

    <!-- no-diagram: lookup table, independent rules with no order of steps -->

    | Rule | Message you get | Where |
    |---|---|---|
    | `travel` needs `source` or `assumed: true` | ``needs a `source` label or `assumed: true` `` | `_labelled`:32 |
    | `id` matches `[a-z0-9_]+` and is not `all` (`robot: all` in a preset means every robot) | `must match [a-z0-9_]+` | `_id_ok`:47 |
    | `world_camera_url` is http(s) or empty (empty becomes none) | `must be an http(s) url` | `_camera_url_ok`:112 |
    | robot ids are unique | `robots: ids must be unique` | `_check`:121 |
    | `approval: auto` with any real robot | `policy.approval: 'auto' is refused while any robot is real` | `_check`:121 |
    | `understand_with` is `first_idle` or a known id | `policy.understand_with: unknown robot 'zz'` | `_check`:121 |
    | every `exclusive` name is a key of `places` | `exclusive: 'kitchen' is not in places` | `_check`:121 |

    ??? note "Details: the safety rule is in the loader, not only in the manager"
        `approval: auto` plus a real robot is refused when the file is loaded, and again when a robot is added at runtime (`PUT /fleet/robots/{id}` builds a new validated config: `with_robot` ends in `build(raw)`, `fleet_edit.py:37`), so no path reaches a running manager. `real` defaults to `true` (`RobotCfg`), so forgetting it also makes `auto` fail.

=== "Real code"

    ```python linenums="19" title="robot_fleet/robot_fleet/config.py, lines 19-35 (TravelCfg and its label rule)"
    --8<-- "robot_fleet/robot_fleet/config.py:19:35"
    ```

    ```python linenums="38" title="robot_fleet/robot_fleet/config.py, lines 38-52 (RobotCfg and the id rule)"
    --8<-- "robot_fleet/robot_fleet/config.py:38:52"
    ```

    ```python linenums="108" title="robot_fleet/robot_fleet/config.py, lines 108-133 (camera url and the cross-checks)"
    --8<-- "robot_fleet/robot_fleet/config.py:108:133"
    ```

=== "Config"

    The real keys these rules check (read, not run): `exclusive` names are keys of `places`, and `approval: auto` is allowed because every robot has `real: false`.

    ```yaml linenums="49" title="fleet_pangyo7f/fleet.yaml, lines 49-55"
    --8<-- "fleet_pangyo7f/fleet.yaml:49:55"
    ```

## 5. Writing it back: `save` (`config.py:174`)

=== "Idea"

    **In one line:** when a robot, a place or the exclusive list changes at runtime, the manager writes the whole config to a temporary file and renames it over `fleet.yaml`.

    ![Save: label check, temp file, rename](../img/fy-save.svg)

    *Caption: what `save` does after an edit such as adding a robot to `fleet_pangyo7f/fleet.yaml` (read from code; **not run**). Orange borders: the two cases where nothing changes on disk.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Label | no `source` and not `assumed`: nothing is written | `save`:174 |
    | 2. Dump | `model_dump(mode="json")`; `world_camera_url` is dropped when off | `save`:174 |
    | 3. Order | `source` / `assumed` first, then the rest, keys in schema order | `save`:174 |
    | 4. Atomic | temporary file in the same folder, then rename (`atomic.py::write_text_atomic`) | `save`:174 |

    ??? note "Details: what a crash leaves behind"
        `write_text_atomic` (`atomic.py`) makes the temporary file in the **same folder** as `fleet.yaml`, so the final rename (`os.replace`) stays on one disk and is one step. It calls `fsync` before the rename and copies the old file's permissions to the new one. If anything fails, even a `KeyboardInterrupt`, the temporary file is deleted and the old `fleet.yaml` is untouched. Also in `save`:174: a label that is `None` or `False` is not written, so `assumed: false` never appears in a saved file (line 185).

    Comments in the old file are lost (a YAML dump). That is why `robot_fleet/fleet.yaml` has no comments and spells out every default. The routes that trigger a save are `PUT` and `DELETE /fleet/robots/{id}` and `PUT /fleet/config/places`, `/exclusive`, `/world-camera` (`api_edit.py`, pure part `fleet_edit.py`).

=== "Real code"

    ```python linenums="174" title="robot_fleet/robot_fleet/config.py, lines 174-187 (save)"
    --8<-- "robot_fleet/robot_fleet/config.py:174:187"
    ```

=== "Config"

    The shape `save` writes back (read, not run): the label first, then every key in schema order, defaults spelled out.

    ```yaml linenums="1" title="robot_fleet/fleet.yaml, lines 1-32"
    --8<-- "robot_fleet/fleet.yaml:1:32"
    ```

## 6. Real refusals

I loaded the real `fleet_pangyo7f/fleet.yaml` and eight small files with `robot_fleet.config.load` (a throw-away read-only script; it imports and prints, no server). Output of 2026-12-23:

| File content | Result of `load` |
|---|---|
| `fleet_pangyo7f/fleet.yaml` | ok: 5 robots, `approval` auto, exclusive `door_front_01`, `door_front_02`, `door_front_06`, camera `http://127.0.0.1:8199` |
| `robots: []` | ``source: the file has no `source` label and `assumed` is not true`` |
| `assumed: true`, robot `{id: a, url: http://x}`, `policy: {approval: auto}` | `policy.approval: 'auto' is refused while any robot is real` |
| `assumed: true`, robot id `A-1` | `robots.0.id: Value error, must match [a-z0-9_]+` |
| `assumed: true`, `exclusive: [kitchen]` | `exclusive: 'kitchen' is not in places` |
| `assumed: true`, `policy: {understand_with: zz}` | `policy.understand_with: unknown robot 'zz'` |
| a file with only a comment | ok: 0 robots, `assumed = True` |
| two robots with id `a` | `robots: ids must be unique` |
| `travel: {speed_mps: 0.4, drive_steps: [goto]}` with no label | ``robots.0.travel: Value error, needs a `source` label or `assumed: true` `` |

In the real output the message text begins with `(file): Value error, ` for the cross-checks (they belong to no single field); I removed that prefix in the table to save space. The two lookups also worked: `robot_key("hall_01", "omni300")` gave `hall_01` and `logical_of("omni300", "hall_02")` gave `hall_02`.

## 7. Where to extend

- **A new policy key:** a field with a default in `PolicyCfg`, a reader in the module that needs it, and (if it can be wrong) a rule in `_check`. A default keeps every old file valid.
- **A new fact about a robot:** a field on `RobotCfg` with `None` as default, so "no data = the feature does nothing" (rule 2 of `CLAUDE.md`).
- **A new fleet:** `make fleet NAME=<n>` writes a `fleet_<n>` repository with its own `fleet.yaml` (`docs/make_fleet.md`); see [fleet_pangyo7f](../../60-demos/fleet-pangyo7f.md).

## Sources and status

| Claim | File |
|---|---|
| Schema, defaults, validators, `load`, `save` | `robot_fleet/robot_fleet/config.py` (read, every line number checked) |
| Who reads each key | `grep` over `robot_fleet/robot_fleet/*.py` (lines in the tables) |
| Real files | `fleet_pangyo7f/fleet.yaml`, `robot_fleet/fleet.yaml`, `robot_fleet/demos/fleet.symbolic.yaml` |
| Intended schema | `robot_fleet/docs/SPEC.md` section 2 (older: it does not list `start_hint`, `world_camera_url`, `sticky_chains`; the code wins) |

**Run:** the loader on the nine inputs of section 6 (script in the session scratchpad, not in any repository). **Not run:** `save`, the runtime edit routes, `make fleet`, `make test`.

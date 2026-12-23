# Config files, by kind

**Level: Use.** Read the [repository map](../00-start-here/repo-map.md) first; this page is a lookup table.

**In one sentence:** every kind of configuration file the framework reads, where it lives, who reads it, its main fields, and the line of the code that loads it.

A **loader** is the function that reads a file and turns it into objects, refusing bad input with a message. Paths are inside one repository unless a repository name starts the path.

## Find it fast

| I look for | Section |
|---|---|
| The list of every file kind and its loader | [1](#1-all-kinds-at-a-glance) |
| One robot: facts, declaration, variants | [2](#2-robot-profile-profilerobotyaml), [3](#3-robot-declaration-robotyaml-and-variants) |
| A simulated world, a shared box, a ROS release | [4](#4-world-file), [5](#5-shared-box-member-box_memberyaml), [6](#6-ros-release-file-simdockerrosdistroenv) |
| Settings of one computer (`env.local.mk`) | [7](#7-machine-settings-envlocalmk) |
| Skills and packs of the brain | [8](#8-skill-manifest-configsmanifestyaml), [9](#9-pack-declarations-and-skill-config-overrides) |
| Who may command the robot (`api.local`) | [10](#10-who-may-command-apilocal) |
| The fleet: `fleet.yaml`, site layer, presets | [11](#11-fleet-config-fleetyaml), [12](#12-fleet-site-layer-a-fleet-repo), [13](#13-plan-presets-and-demo-fleets) |
| makekit variants, dashboard build words | [14](#14-makekit-variant-and-the-variants-name), [15](#15-dashboard-build-settings) |

## 1. All kinds at a glance

| Kind | File name | Lives in | Read by (loader) |
|---|---|---|---|
| Robot profile | `profile/<robot>.yaml` | a robot repo (`aiworker_robot/profile/ffw_sg2.yaml`) | `robot_body/robot_body/profile/loader.py:18` `load_profile` |
| Robot declaration | `robot.yaml`, `variants/<name>.yaml` | a robot repo (`aiworker_robot/robot.yaml`) | `robot_body/robot_body/unified/declaration.py:126` `load_declaration` |
| World file | `worlds/<name>/world.yaml` | a fleet repo or `robot_body/worlds` | `robot_body/robot_body/multiworld/plan.py:329` `read_config` |
| Shared-box member | `box_member.yaml` | a robot repo | `robot_body/robot_body/box/members.py:176` `read_member` |
| ROS release file | `sim/docker/ros/<distro>.env` | a robot repo | `robot_body/mk/repo.mk:6` `READ_ROS_ENV`, `aiworker_robot/mk/common.mk:28` |
| Machine settings | `env.local.mk` | the repo root, not committed | `-include` in four Makefiles (section 7) |
| Skill manifest | `<pkg>/configs/manifest.yaml` | a robot package | `robot_agent/robot_agent/contract/manifest.py:366` `load_manifest` |
| Pack declarations | `index.yaml` and section files | the pack layer of `robot_agent` | `robot_agent/robot_agent/core/pack/loader.py:74` `index` |
| Skill config override | `skill_configs_override.json` | a robot's data folder | `robot_agent/robot_agent/core/config_manager.py:32` |
| Who may command | `api.local` | repo root, not committed | `robot_agent/robot_agent/api/trusted_dashboards.py:161` `parse_file` |
| Fleet config | `fleet.yaml` | a fleet repo or `robot_fleet/` | `robot_fleet/robot_fleet/config.py:159` `load` |
| Fleet site layer | `site/site.yaml`, `site/robots/<id>.yaml`, `site/robots.mk`, `site/world.yaml` | a fleet repo | `robot_fleet/robot_fleet/fleet_repo.py:53, 59` |
| Plan presets | `presets.local.json` or `presets.json` | `robot_fleet/` or a fleet repo | `robot_fleet/robot_fleet/preset_store.py:68` |
| Fleet presets for demos | `demos/fleet.<name>.yaml` | `robot_fleet/demos/` | `robot_fleet/Makefile:58` (`make fleets`) |
| makekit variant | `variants/<name>.yaml` | a repo that uses makekit | `makekit/scripts/variant.py:25` `load_variant` |
| Dashboard build settings | `NEXT_PUBLIC_*` environment words | set by `make run` | `robotapp/frontend/lib/fleetConfig.ts:2-4, 11-22` |

`mkdocs.yml` is not covered here.

## 2. Robot profile: `profile/<robot>.yaml`

Facts about one robot body. Every number is a `Fact` with `value`, `source` (`sourced` or `assumed`) and `ref` (the [profile page](../20-robot_body/internals/profile.md) explains this).

| Field | Meaning | Where |
|---|---|---|
| `name` | required: identifies the robot in logs and ports | `profile/loader.py:185` |
| `extends` | a parent profile path, relative to this file; the parent is merged first | `profile/loader.py:56, 190` |
| `joints` | list in the order of `/joint_states` | `profile/loader.py:191` |
| `poses`, `cameras` | named joint poses; camera name, topic, size | `profile/loader.py:192-194` |
| `contract`, `ports`, `tool`, `hardware_facts` | maps of facts; `ports.slot` is the slot of section 1 of [ports](ports.md); `ports.family` groups variants that share a slot | `profile/loader.py:195-196, 199-200` |
| `capabilities`, `allow_assumed_limits` | what the robot can do; allow guessed limits | `profile/loader.py:197-198` |

Real example, `aiworker_robot/profile/ffw_bg2.yaml:561-563`: `ports:` then `slot:` then `value: 1`.

## 3. Robot declaration: `robot.yaml` and `variants/`

One file for the family, one file per variant. A variant has `extends:` pointing at the family file (`unified/declaration.py:233-236`).

| Field | Meaning | Where |
|---|---|---|
| allowed top-level keys | `robot`, `status`, `default_variant`, `capabilities`, `safety`, `poses`, `frames`, `backends`, `profile`, `shadow`, `behaviours`; any other key is an error | `unified/declaration.py:30-31, 315-316` |
| `status` | `supported` (strict checks) or `skeleton` (may be incomplete) | `unified/declaration.py:32, 132-135` |
| `default_variant` | variant used when none is named; a wrong name is an error, not a silent default | `unified/declaration.py:224-227` |
| `backends` | at least one for a supported robot | `unified/declaration.py:140-142` |
| `profile` | path of the profile file; the joints and poses are read from it | `unified/declaration.py:243` `_expand_profile` |

Real example: `aiworker_robot/robot.yaml:11-12` has `robot: aiworker` and `default_variant: ffw_sg2`; the four variant files are `variants/ffw_bg2.yaml`, `ffw_sg2.yaml`, `ffw_sg2_pi05.yaml`, `ffw_sh5.yaml`.

## 4. World file

| Field | Meaning | Where |
|---|---|---|
| `world.engine` | `mujoco` (default) or `isaac` | `multiworld/plan.py:33, 303-305` |
| `world.distro` | release for the port formula | `multiworld/plan.py:302` |
| `world.view` | must be true or false | `multiworld/plan.py:307-308` |
| `world.python_path` | folders added to `sys.path` so backends import | `multiworld/plan.py:310-313` |
| `world.places`, `world.fragment`, `world.cameras`, `world.cameras_port` | places file, extra MuJoCo XML, cameras, camera port | `multiworld/plan.py:306, 317-325`, `ports/worlds.py:50` |
| `robots[]` | per robot: `name`, `declaration`, `variant`, `slot`, `port`, `prefix`, `pose`, `camera_views`, optional `backend`, `driver_class`, `service_class`, `rename`, `style` | `multiworld/plan.py:271-289` |

Real example: `fleet_pangyo7f/worlds/five_robots_7f/world.yaml:22-26` names `omni300` with `declaration: omni/robot.yaml`, `variant: omni300`, `slot: 3`, `port: 8232`.

## 5. Shared-box member: `box_member.yaml`

| Field | Meaning | Where |
|---|---|---|
| allowed keys | `robot`, `ros`, `apt`, `venv`, `venvs`, `code`, `issac`, `issac_pins`, `profile` | `box/members.py:20` |
| file name | `box_member.yaml`; a repo without it is not a member | `box/members.py:16, 179-182` |
| `ros` default | `humble`, `jazzy` | `box/members.py:17` |
| `code` default | `robot_body`, `robot_agent`, `embodiplan` | `box/members.py:18` |

## 6. ROS release file: `sim/docker/ros/<distro>.env`

Single-token `KEY=value` lines, read by make (`include`), by bash and by `docker --env-file` (`humble.env:1`).

| Key | Meaning | Example (real) |
|---|---|---|
| `ROS_DISTRO`, `UBUNTU`, `PYTHON`, `BASE_FROM` | the release and its base image | `humble.env`: `humble`, `22.04`, `3.10`, `ros:humble-ros-base` |
| `RMW_IMPLEMENTATION` | middleware of the simulator | `rmw_fastrtps_cpp` |
| `RUN_DOMAIN_ID`, `SCENE_PORT` | ROS domain and scene port of `make run SIM=mujoco` | humble 51 / 9011 (`humble.env:15-16`); jazzy 52 / 9012 (`jazzy.env:14-15`) |
| `MATRIX_DOMAIN_ID`, `MATRIX_PORT` | values of a parallel proof run | 61 / 8111 (`humble.env:17-18`) |
| `REAL_RMW_IMPLEMENTATION`, `REAL_DOMAIN_ID`, `REAL_ZENOH_ENDPOINT` | the real robot (jazzy only) | `rmw_zenoh_cpp`, 30, `tcp/<lab-router-ip>:7447` (`jazzy.env:24-26`) |
| `ASSUMED` | keys that are guesses, not yet seen on a real container | `jazzy.env:19` |

## 7. Machine settings: `env.local.mk`

A makefile fragment for one computer. Not committed. A value on the make command line wins over it where a Makefile reads it with `?=`.

| Repo | Reads it | Git-ignored |
|---|---|---|
| `robot_body` | `Makefile:2` (`-include env.local.mk`) | `.gitignore:6` |
| `robot_fleet` | `Makefile:23`, `mk/fleet.mk:25` | `.gitignore:3` |
| `aiworker_robot` | `Makefile:7` | `.gitignore:8` |
| `fleet_pangyo7f` | through `robot_fleet/mk/fleet.mk:25` | `.gitignore:3` |
| `makekit` | none; its template `templates/env.local.mk.example.tpl` shows `MAKEKIT_DIR = /path/to/makekit` | n/a |
| `robot_agent`, `robotapp` | not read (searched with grep) | n/a |

Settings the docs and Makefiles name for it: `PY`, `ROBOT_AGENT_DIR` (`robot_fleet/Makefile:20`), `MAKEKIT_DIR` (`makekit/docs/design.md`), `API_HOST` and `BOX_WORKDIR_MODE` (`robot_body/docs/makefile.md:256`, `docs/container_contract.md:65`), `RUN_CMD` (`robot_body/Makefile:58`).

## 8. Skill manifest: `configs/manifest.yaml`

Loaded without importing the robot package (`contract/manifest.py:366-372`). Loading checks everything and raises one `ManifestError` listing every bad field by path (`manifest.py:25-26`).

| Field | Meaning | Where |
|---|---|---|
| `robot`, `version`, `language`, `languages` | name, version, default language and all languages (must include the default) | `manifest.py:5-8` |
| `capabilities`, `geometry`, `planner` | what the robot has, distances, planner hints (`seed_memory` path relative to the file) | `manifest.py:9-12` |
| `skills[]` | `name`, `action`, `params`, `pre`, `hold`, `effects`, `verify`, `interruptible`, `errors`, `version` | `manifest.py:13-23`; reader `_skill` at `manifest.py:695` |
| unknown keys | kept in `extra`, reported as warnings by `check_manifest`, not rejected | `manifest.py:26-28` |

`errors:` of a skill uses the names of [error codes](error-codes.md).

## 9. Pack declarations and skill config overrides

| File | Meaning | Where |
|---|---|---|
| pack `index.yaml` | `{root, packs: {name: {dir}}, schema_1_base, schema_1_lift, schema_1_keep}`; the chain is core, then base, then robot, merged | `core/pack/loader.py:74-80`, docstring `loader.py:1-9` |
| pack section files | one `<section>.yaml` per section, or one file with a `pack:` header | `contract/pack_files.py:28-30` |
| `skill_configs_override.json` | the site's overrides of skill config groups, saved by the dashboard; shared by machines (`SharedJson`) | `core/config_manager.py:32`, `core/config_layers.py:12` |
| `skill_configs.json` | the common config file, only when the robot's `CONFIG_LAYERS` has `merge: true` (a real example: [Common and site config](../30-robot_agent/internals/config-layers.md)) | `core/config_layers.py:15-22` |
| known config groups | `GRIP_CONFIGS`, `LIFT_CONFIGS`, `HEAD_CONFIGS`, `ARM_CONFIGS`, `MOBILE_CONFIGS`, `FIND_CONFIGS`, `ENV`, `QA_CONFIGS`, `HRI_CONFIGS` | `core/config_manager.py:13-16` |

## 10. Who may command: `api.local`

A small text file of one machine. It is read on every use, so an edit needs no restart; no HTTP route writes it (`trusted_dashboards.py:9-12`). `make api-*` edits it.

| Line | Meaning | Where |
|---|---|---|
| `host=127.0.0.1` or `host=0.0.0.0` | who the API listens to at the next `make run`; a second `host=` is an error | `trusted_dashboards.py:169-174` (second `host=`: `:171-172`) |
| `admin=<address>` | the one other computer that may edit every setting | `trusted_dashboards.py:175-178` |
| `http://host:port` or `*` | one trusted dashboard origin per line; `*` lets any page control the robot (a warning is shown) | `trusted_dashboards.py:179-185, 212-213` |
| `#` | comment | `trusted_dashboards.py:157-158` |
| missing file | the defaults: host `127.0.0.1`, origins `http://localhost:3007` and `http://127.0.0.1:3007` | `trusted_dashboards.py:23-25, 207-208` |
| malformed file | the defaults plus a warning, never `*` | `trusted_dashboards.py:209-210` |

The path is `$ROBOT_API_FILE`, else `api.local` in the `robot_agent` checkout (`api/dashboards.py:58-60`). `robot_fleet` keeps an identical copy of the tool (`trusted_dashboards.py:3`) and reads `$(CURDIR)/api.local` (`robot_fleet/Makefile:29`).

## 11. Fleet config: `fleet.yaml`

Loaded by `robot_fleet/robot_fleet/config.py:159` (`load`). An empty file is a fleet with no robots (`config.py:165-166`). A file with neither a `source` label nor `assumed: true` is refused (`config.py:169-170`).

| Field | Default | Meaning | Where |
|---|---|---|---|
| `source` or `assumed: true` | none: one is required | where the data comes from | `config.py:96-97, 169` |
| `robots[].id` | required | `[a-z0-9_]+`, and not `all` | `config.py:39, 45-52` |
| `robots[].url` | required | base URL of the robot's `robot_agent` | `config.py:40` |
| `robots[].real` | `true` | a robot that does not say `real: false` is REAL: every motion needs approval | `config.py:41` |
| `robots[].start_hint`, `travel` | none | how to start it; driving data (needs `source` or `assumed`) | `config.py:42-43, 19-35` |
| `places`, `exclusive`, `per_robot_objects` | empty | logical places per robot; places one robot at a time; objects that exist once per robot | `config.py:99-105` |
| `policy.approval` | `required` | `required` or `auto`; `auto` is refused while any robot is real | `config.py:65, 125-126` |
| `policy.on_fail` | `continue_independent` | or `stop_all` | `config.py:64` |
| `policy.assign` | `first_idle` | or `earliest_finish` | `config.py:78` |
| `policy.liveness_s`, `est_window`, `wait_margin_s`, `max_wait_s`, `health_k`, `avoid_failing` | 10.0, 5, 0.0, 120.0, 2, false | scheduling and health numbers | `config.py:67-86` |
| `policy.fleet_voice`, `robot_voice` | true, `off` | what the manager says; `off`, `failures` or `all` | `config.py:73-74` |
| `policy.event_log` | none | `{dir, max_mb: 50, keep: 5}`: a durable event log when present | `config.py:55-60, 92` |
| `world_camera_url` | none | `http(s)` URL of the world camera service | `config.py:108-118` |

Real example, `fleet_pangyo7f/fleet.yaml:1-5` and `:53-55`:

```yaml linenums="1" title="fleet_pangyo7f/fleet.yaml, lines 1-5"
--8<-- "fleet_pangyo7f/fleet.yaml:1:5"
```

```yaml linenums="53" title="fleet_pangyo7f/fleet.yaml, lines 53-55"
--8<-- "fleet_pangyo7f/fleet.yaml:53:55"
```

`save` writes the file back without comments (`config.py:174-187`). In a fleet repo the file is generated by `make fleet`, `add`, `edit` and `delete` (`fleet_repo.py:103-117`).

## 12. Fleet site layer (a fleet repo)

| File | Meaning | Where |
|---|---|---|
| `site/site.yaml` | `name`, `distro`, `approval`, `manager_url`, `world_camera_url`, `exclusive`, `repos_dir`, and a `box:` block (container, workdir, python per repo, pythonpath, env, `serve_module`, `serve_args`) | read at `fleet_repo.py:59`; real example `fleet_pangyo7f/site/site.yaml:1-40` |
| `site/robots/<id>.yaml` | one robot: `id`, `repo`, `variant`, `real`, `pose`, `slot`, `ports`, `ros_domain`, `places`, `link` | `fleet_repo.py:31-50, 53` |
| `site/robots.mk` | generated: `ROBOTS`, `REPO_<id>`, `VARIANT_<id>`, `API_<id>`, `SCENE_<id>`, `ROS_<id>`, `REAL_<id>`; first line says do not edit | `fleet_repo.py:120`; read by `robot_fleet/mk/fleet.mk` (`-include site/robots.mk`) |
| `site/world.yaml` | generated, `assumed`, not in robot_body's world format | `fleet_repo.py:130` |

All four are rewritten together by `write_files` (`fleet_repo.py:153-163`); a refused change puts the files back (`snapshot`, `restore`, `fleet_repo.py:141-150`).

## 13. Plan presets and demo fleets

| File | Meaning | Where |
|---|---|---|
| presets file | JSON `{"source": ..., "presets": [...]}`; written atomically on every change; a broken file is set aside | `preset_store.py:68-75` (read), `:63-66` (write) |
| path choice | `--presets`, else `$FLEET_PRESETS_FILE`, else `presets.local.json` of the checkout | `robot_fleet/__main__.py:45` |
| path in a fleet repo | `presets.json` when it exists | `robot_fleet/mk/fleet.mk:76` |
| `demos/fleet.<name>.yaml` | presets of a fleet config for `make run FLEET=<name>`; the line `# needs: ...` is shown by `make fleets` | `robot_fleet/Makefile:58, 102-108`; files: `fleet.pangyo3`, `sim_one`, `sim_two_humble`, `sim`, `symbolic_one`, `symbolic` |

## 14. makekit variant and the `variants/` name

| Item | Meaning | Where |
|---|---|---|
| `variants/<name>.yaml` (makekit) | flat `key: value` lines; `extends: <other>`; each key becomes `VARIANT_<key>` in make | `makekit/scripts/variant.py:11-36`, `makekit/mk/core.mk:40-61` |
| `VERSION` | the makekit version (`0.3.0` when read) | `makekit/VERSION` |

??? note "Details: the folder name `variants/` means two things"
    In `aiworker_robot` the files are robot declarations of section 3 (nested YAML), not makekit variants. makekit reads them only when `VARIANT` is set (`core.mk:41-50`). `make VARIANT=ffw_sg2` was not tried in that repo (**Not run**).

## 15. Dashboard build settings

`robotapp` has no config file. `make run FLEET=1` gives `next dev` two words that Next inlines (`robotapp/Makefile:64-67`):

| Word | Meaning | Where |
|---|---|---|
| `NEXT_PUBLIC_FLEET_URL` | the fleet manager to use; empty = none | `frontend/lib/fleetConfig.ts:2, 11` |
| `NEXT_PUBLIC_FLEET_NAME` | name in the drop-down (default `fleet`) | `frontend/lib/fleetConfig.ts:3, 22` |
| `NEXT_PUBLIC_FLEET_EDITOR` | `1` shows the fleet creation form | `frontend/lib/fleetConfig.ts:4, 14` |
| `NEXT_PUBLIC_HIDE_CHAT` | `1` hides the chat panel | `frontend/lib/fleetConfig.ts:17` |

## Sources and status

- Read from code: the loaders and files named in the tables.
- Run: `grep`, `sed`, a read-only Python import of `FailureCode` and the port formula (see the other reference pages). No loader was called on a real file.
- **Not run:** loading any profile, declaration, world or fleet file; `make VARIANT=...`.
- Note: `robot_body/test.yaml` is a lesson script of the site, not a robot setting; it is left out.

## Check yourself

1. Which file makes a robot REAL in the fleet, and what is the default when the field is missing?
2. What happens when `api.local` has a line that is not an address?
3. Which Makefiles read `env.local.mk`, and is it committed?
4. What does a variant file need so that `load_declaration` accepts it?

??? note "Answers"
    1. `fleet.yaml`, field `robots[].real`; a robot that does not declare it is real (`config.py:41`).
    2. The file counts as malformed: the defaults apply plus a warning (`trusted_dashboards.py:209-210`); the error names the line (`:182-183`).
    3. `robot_body`, `robot_fleet` (and so fleet repos), `aiworker_robot`; no, it is git-ignored (section 7).
    4. An `extends:` that points at the family file (`declaration.py:233-236`).

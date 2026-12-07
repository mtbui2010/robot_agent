# Common config layer

One set of config groups shared by all sites of a robot, with a site changing only the keys it needs.
Off by default: without the switch nothing changes ([config_manager.py](../robot_agent/core/config_manager.py)).

## The switch

The robot package's tasks module (`<pkg>.configs.tasks`) may define:

```python
CONFIG_LAYERS = {'merge': True,
                 'required': ['ENV', 'MAP', 'CALIB_PARAMS', 'HOME_LOC'],   # site-only groups
                 'common_file': 'skill_configs.json'}                      # in the robot's common dir
```

No `CONFIG_LAYERS`, or `merge` false: `ConfigManager.get(name)` is what it always was (the site's
`skill_configs_override.json` group replaces the WHOLE group, else the tasks value).

## Resolution (switch on), group G

- Base = the group in the common file (next to `skills.json`, `buttons.json`), else the tasks value (so groups computed in Python keep working).
- G in `required` (site-only, no common value): the site's value; if the site lacks it, today's tasks value, and G is reported **missing** (never blocks, never raises).
- Otherwise, base and the site's G both dicts: start from a copy of base; per key of the site's G: `null` deletes the key, any other value replaces that key WHOLE (nested dicts and lists are replaced, not merged).
- The site has no G: base. A non-dict group: the site's value replaces.
- The common file is re-read when it changes; a site switch (`reload_from`) re-resolves.
- At startup, one log line per missing required group: `[ConfigManager] site <name>: required config group <G> is missing`.

## API (all answers hide secrets, a save keeps them: [secrets.md](secrets.md))

`PUT` / `PATCH /skill-configs/{name}` keep their meaning for the SITE part (switch on: the body is the site's own part of the group).
With the switch off the three routes below answer 404 (GET) / 400 (PUT) `config layers are off for this robot`.

`GET /skill-configs/layers`
```json
{"merge": true, "required": ["ENV", "MAP"],
 "common": {"GRIP_CONFIGS": {"force": 5, "speed": 1}},
 "site": {"GRIP_CONFIGS": {"force": 8, "speed": null}},
 "missing": ["MAP"],
 "shadowed": {"GRIP_CONFIGS": ["force", "speed"]},
 "common_readonly": false,
 "protected": ["ENV", "GRIP_CONFIGS", "vlm"]}
```
`common` and `site` hold the raw layers (not merged); `missing` = required groups the active site lacks;
`shadowed` = per group, the keys the site overrides. `common_readonly` = this process cannot write the common
file (the file exists and is not writable, or is a symlink to a target that is not, or does not exist and its folder
is not writable): a robot may read a common file it links read-only, e.g. the simulator linking the real repo's file.

`PUT /skill-configs/common/{name}` body `{"value": {...}}`: writes the group into the common file (atomic, `.bak` kept).
A required group answers 400. When `common_readonly` is true it answers 403 `common config is read-only here: edit it
in the repository or on the real robot's dashboard` before anything is written (the site routes and `.../impact` are unaffected). Answer:
```json
{"ok": true, "inheriting_sites": ["lab2"], "overriding_sites": ["lab1"]}
```
(plus `"warning"` when a stored secret was not kept). Sites are the sibling folders of the active site's folder;
a site is overriding when its `skill_configs_override.json` has any key of the group, else inheriting.

`DELETE /skill-configs/site/{name}`: removes the group from the ACTIVE site's file entirely (the removal is saved
and not brought back by other machines' saves or a re-read). The group then falls back to common / tasks; a required
group is reported in `missing` again (and logged at the next load). Answer: `{"ok": true, "value": <effective group now, or null>}`.
Switch off: 400. `PUT /skill-configs/{name}` with `{}` is unchanged: an explicit empty value, a required group saved
so counts as present (use DELETE to make it missing).

`value` must be a JSON object (else 400).

`GET /skill-configs/common/{name}/impact`: dry run, nothing written. Answer:
```json
{"inheriting_sites": ["lab2"], "overriding_sites": ["lab1"],
 "sites": [{"site": "lab1", "keys": ["force"]}], "in_common": true, "protected": false}
```
`sites` = every site folder whose file holds part of the group, with the key names of that part (what a delete loses).
A required group: 400. A group unknown everywhere answers an empty impact (`sites: []`, `in_common: false`), not 404,
so a new group can use the same Save -> impact -> Confirm flow. `?to=NEW` is the rename's dry run: it adds `"to"`
and refuses exactly as the rename does (below).

## Whole groups: add, rename, delete

- **Add**: `PUT /skill-configs/common/{name}` with `{"value": {}}` (the UI asks the impact first, "no site affected").
- **Rename**: `POST /skill-configs/common/{name}/rename` body `{"to": "NEW"}`. The group is renamed (same place in the file)
  in the common file AND in every site file that holds it, so no site loses an override. Answer: the impact above
  plus `"ok": true` and `"to"`; `sites` is the list of sites renamed.
- **Delete**: `DELETE /skill-configs/common/{name}`: the group goes from the common file AND from every site file;
  `sites[].keys` are the keys lost. Answer: the impact plus `"ok": true`.
- Files are written atomically with a `.bak` (see [shared_json](../robot_agent/core/shared_json.py)), all or nothing: every file
  is checked writable first, and if a write still fails the files already written are put back (400 `... nothing was changed`).
- Refused: layers off 400; common read-only 403 (same text as PUT common); a required group 400; a **protected** group 400
  (`"X" is read by the robot, it cannot be renamed or deleted (its keys can still be edited)`); an unknown group 404;
  rename `to` empty, with a "/" or already used by a group of the common file, the tasks module or any site 400.
- **Protected** groups = what robot code reads, built in the core ([config_groups.py](../robot_agent/core/config_groups.py)), no names
  hard-coded: the `required` groups, the names of `AI_CARDS`, the upper-case dict / list groups of the tasks module, the core's
  `KNOWN_CONFIGS` and the groups the robot's skills registered (`PROXY_REGISTRY`). `GET /skill-configs/layers` lists them as
  `"protected": [...]`. Groups the user created are free.

## Adopt it

1. Move the shared groups into `<common_dir>/skill_configs.json` (`{group: value}`), site-only ones stay per site.
2. Add `CONFIG_LAYERS` to the tasks module with the site-only groups in `required`.
3. Trim each site's override file to the keys that really differ; `null` removes a common key for that site.

# MAP: AI server warm-up and `SERVER_CONFIGS` for aiworker and MiR

## Goal (and how it is checked)

1. The dashboard's warm-up button works on `aiworker_robot` and `mir_robot` (today: `Skill "warmup_servers" not registered`).
2. Each robot declares its models in `SERVER_CONFIGS`; a model name is written in one place only.
3. `find` uses the camera and visionserve when a detector is declared: 3D on aiworker (so `pick` still works), 2D on MiR.

Check: repo tests with fake servers, then ONE live run on the running servers (warm-up button and `find` in each sim, with
pictures). Ask the owner again, and report free GPU memory, before that live run.

## Decisions (2026-12-04)

| # | Decision |
|---|---|
| 1 | aiworker uses every AI server (VLM, voice, vision, VLA) |
| 2 | MiR uses VLM, voice and vision (no VLA, it has no arm) |
| 3 | This round: the common base plus one vision skill (`find`) per robot; VLA skills come later |
| 4 | `find` follows the configuration: detector declared = vision, none = as today. A broken server is an error, never a silent fall back to sim truth |
| 5 | aiworker `find` returns 3D, MiR `find` returns 2D (seen / box / direction) |
| 6 | Develop with fake servers; one live run at the end, asked for again |
| 7 | `kcare_robot` is out of scope; it keeps its own `warmup_servers`, which wins over the core one |
| 8 | Map approved: run T1-T5 without stopping; the defaults below hold; `robot_body` may be changed if depth needs it |
| 9 | An existing test may change only where behaviour changes as this map says; every such change is listed in the report |
| 10 | Merge into local `main` without asking once a repo is green (verifier; reviewer too for robot_agent); stop that repo on a red test or a conflict with another session's work |
| 11 | Final live run allowed if GPU memory is enough: own aiworker / MiR sim containers, calls to the shared servers; no restart, no server configuration change, no model download |
| 12 | No push |
| 13 | Only `aiworker_robot` and `mir_robot` (not `mir200_robot`); MuJoCo sim, Isaac says clearly "not supported" |
| 14 | `find` object names: from the language pack's name table; a name not in it is an error, never guessed |
| 15 | Several matches: the most confident one, and say how many were seen. Nothing or low confidence: "not found"; no turning or driving |
| 16 | Cameras: aiworker `head_cam`, MiR `front_cam`, changeable by parameter |
| 17 | aiworker passes when, in sim, `find` then `pick` grasps the object and the position error is at most 2 cm |
| 18 | The owner creates the VLM / voice / vision connections in the dashboard; we only check and report what is missing |
| 19 | Hand the owner the commands and clicks to check it, with pictures |
| 20 | Use `kcare_robot`'s `find` and `pick` skills as the reference for T3 / T4 (read only) |

## Findings for T3 / T4

- T1: no depth anywhere today; add it in `aiworker_robot` only. MiR bearing needs the camera `fovy` from its model.
- T2 helper: `robot_agent.core.server_configs.server_role(role, kind)` gives `None` (not declared), a `ServerRole`
  (`role, kind, connection, model, pool, url`) or raises `ServerRoleError`; vision: `PoolProxy(r.pool).predict(model=r.model, ...)`.
- A `SERVER_CONFIGS` entry with an empty model is an error: leave an undecided role out.
- Detector default: `rfdetr-gdino-sam-etri`, the one `kcare_robot` configures (replaces "Grounding DINO family").
- kcare result shape to keep: `{isdone, msg, ins: {asked name: entry}}`; aiworker `pick` needs `body` and `loc_3d`.
- Object names go through the robot's own name table.

## Design

- The core owns the mechanism; the robot owns the model choice. Server addresses stay in connections.
- `SERVER_CONFIGS` is a new config group (`KNOWN_CONFIGS`, a proxy with default `{}`); a robot gives its values in
  `<pkg>.configs.tasks`, the operator's override wins as for every group.
- Entry: `{'<role>': {'kind': 'visions' | 'vlas' | 'vlms', 'connection': '<id>', 'model': '<name>'}}`. Skills name the role, not the model.
- VLMs and voices of the core come from the `vlms` / `voices` connections and are not repeated in `SERVER_CONFIGS`.
- The core registers `warmup_servers` at every start (also over an old `skills.json`) unless the robot has that name.
  Same name and result shape as today, so `robotapp` needs no change. It is not a plan step.

## Editing in the dashboard (read from the code, not run)

- Global Configs lists a new proxied group, so `SERVER_CONFIGS` is editable without a `robotapp` change.
- A saved edit is stored per location, wins over the robot's `configs/tasks.py`, and applies without a restart.
- Robots that share a location share the group: give each robot its own location.
- Nothing validates an entry on save: warm-up and `find` report a badly formed entry as an error.

## Defaults used (change any of them)

- A chosen kind with nothing declared is reported as "skipped: no model declared", never as green (`pool.warm()` with an empty
  vision list calls nothing and succeeds today).
- Detector: an open-vocabulary one on visionserve (Grounding DINO family); the exact name is read from the server in T1.
- The aiworker VLA entry stays empty until a policy exists; the VLA warm-up code is tested with a fake server only.

## Open points

None blocks the start. Not known yet: whether depth needs a change in `robot_body` or only in the aiworker sim service (T1);
the VLA model name (later round).

## Work

| id | kind | blocked by | repo | status | what |
|---|---|---|---|---|---|
| T1 | research | - | read only | todo | depth + camera pose in the aiworker sim; detector name; where `find` can read pictures |
| T2 | code | - | robot_agent | todo | `SERVER_CONFIGS`, warm-up module, core `warmup_servers`, a test that the group is listed, docs, CHANGELOG |
| T3 | code | T1, T2 | aiworker_robot (+ robot_body if T1 says so) | todo | depth, `configs/tasks.py`, vision `find` 3D, manifest |
| T4 | code | T1, T2 | mir_robot | todo | `configs/tasks.py`, `find` 2D, skills table and manifest |
| T5 | check | T2, T3, T4 | all | todo | verifier per repo, reviewer once for the core change, then the live run (ask first) |

Merge order: robot_agent, then robot_body (if touched), then the robot repos. Merge and push are asked one repo at a time.
Other sessions are working in these repos: each ticket uses its own worktree and rebases onto `main` before merge.

## Out of scope

kcare_robot; VLA skills and training; real robots; changing any shared server.

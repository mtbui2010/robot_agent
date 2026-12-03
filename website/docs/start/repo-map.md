---
sources: [robot_agent:pyproject.toml, robot_agent:CHANGELOG.md, robot_agent:tests/test_action_model_agreement.py, robot_agent:robot_agent/api/events.py, kcare_robot:pyproject.toml, kcare_robot:Makefile, embodiplan:pyproject.toml, embodiplan:embodiplan/__init__.py, embodiplan:embodiplan/action_model.py, embodiplan:website/mkdocs.yml, robotapp:scripts/gen_types.sh, robotapp:scripts/dump_openapi.py, robotapp:docs/astro.config.mjs, kcare_sim:website/mkdocs.yml, kcare_sim:README.md, kcare_sim:symbolic/serve.py, symbolic_robot:pyproject.toml, symbolic_robot:symbolic_robot/server.py, symbolic_robot:Makefile]
verified_at: {robot_agent: 3269923, kcare_robot: f4a8384c59d2, embodiplan: 76da520, robotapp: 4a810a3717ab, symbolic_robot: 587664465e76, robot_body: 7704fe7, aiworker_robot: d1fa280}
---
# Repo map and versions

!!! abstract "In this page"
    - The seven repos with a page here (`kcare_sim` is now the simulation part of `kcare_robot`), what each is for, what it depends on, and the commit this site was checked against.
    - The version pins between repos, with the file and line that declares each.
    - `robot_agent` is the hub. Robot packages, the dashboard and the simulators connect to it.

!!! note "Some commits are not on GitHub yet"
    The `robot_agent` pin `3269923` (`main` plus the merge of `live/no-ros`) was pushed to GitHub `main` on 2026-11-20, so its code links resolve. `robot_body` and `aiworker_robot` have no GitHub remote yet (no pin; links point at `main`, not checked), and the simulation part of `kcare_robot` (`sim/`, formerly the repo `kcare_sim`) is on its local `main` only. The other pins are the newest commits of their local remote-tracking branches; nothing was fetched, so these branches may be out of date. The commit ids below are the ones the links use; they do not change.

| Repo | Role | Depends on | Language | Docs | Checked against |
|---|---|---|---|---|---|
| robot_agent | The hub: the robot contract, the planning loops, the run manager, records and the connect layer. Serves the HTTP and WebSocket API. | embodiplan | Python | This site; contributor notes in its `docs/` | `3269923` |
| embodiplan | Planner library: the SAGE planner, baselines and the action model. | none of the other repos | Python | [site](https://mtbui2010.github.io/embodiplan/) | `76da520` |
| kcare_robot | The robot package for one mobile manipulator: skills, manifest and site configs. Runs on the real robot. | robot_agent, visionserve (a local sibling), embodiplan (optional extra `planner`) | Python | [repo page](../repos/kcare-robot.md); `docs/` in the repo | `f4a8384c59d2` |
| robotapp | Web dashboard for any `robot_agent` backend. | the HTTP and WebSocket API of robot_agent only | TypeScript (Next.js) | [site](https://mtbui2010.github.io/robotapp/) | `4a810a3717ab` |
| aiworker_robot | The robot repo for the ROBOTIS AI Worker FFW-BG2: manifest, skills, MuJoCo sim (three workshop scenes), containers. Isaac is unverified. | robot_agent, robot_body (make and ports) | Python | [repo page](../repos/aiworker-robot.md); `docs/` in the repo | `d1fa280` (local main, no remote) |
| robot_body | The shared body: RobotProfile, backend interface (MuJoCo, Isaac, symbolic, fake, real), safety clip, sim-service core, ports, `mk/robot.mk`. | none (never imports robot_agent) | Python | [repo page](../repos/robot-body.md); `docs/` in the repo | `7704fe7` (local main, no remote) |
| symbolic_robot | The official symbolic simulator and planner benchmark: home and factory domains. | robot_agent (server and domain packs, in-process benchmark), embodiplan (benchmark planners) | Python | [repo page](../repos/symbolic-robot.md); `docs/` in the repo; site source in `website/` (publication not verified) | `587664465e76` |

The `embodiplan` docs commit `f0aecfc` is newer than the code commit above; the code is the same at both (`git diff --stat 76da520 HEAD -- embodiplan pyproject.toml` is empty).

```mermaid
flowchart LR
  RA[robot_agent<br/>hub] --> EP[embodiplan<br/>planner library]
  KR[kcare_robot<br/>robot package] --> RA
  KR -. optional planner extra .-> EP
  APP[robotapp<br/>dashboard] -- HTTP / WebSocket --> RA
  AW[aiworker_robot<br/>robot package + MuJoCo sim] --> RA
  KR --> RB[robot_body<br/>profile, backends, ports]
  AW --> RB
  SR[symbolic_robot<br/>symbolic simulator] --> RA
  SR -. benchmark planners .-> EP
```

An arrow points from the repo that depends on another to the one it depends on. Dotted arrows are optional or partial.

## Version compatibility

| Consumer | Needs | Declared in |
|---|---|---|
| robot_agent | `embodiplan>=0.2.1,<0.3`, as a core dependency | [`pyproject.toml:24`](https://github.com/mtbui2010/robot_agent/blob/5058637/pyproject.toml#L24) |
| robot_agent | the same pin again in the optional extra `sage` | [`pyproject.toml:59`](https://github.com/mtbui2010/robot_agent/blob/5058637/pyproject.toml#L59) |
| robot_agent | `numpy==1.26.4`, because ROS 2 extensions are built for numpy 1.x | [`pyproject.toml:19`](https://github.com/mtbui2010/robot_agent/blob/3269923/pyproject.toml#L19) |
| kcare_robot | `robot_agent` and `visionserve` with no version; `numpy==1.26.4`; `opencv-python<5` | [`pyproject.toml:22-28`](https://github.com/mtbui2010/kcare_robot/blob/f4a8384c59d2/pyproject.toml#L22-L28) |
| kcare_robot | extra `planner`: `embodiplan>=0.2.1,<0.3` | [`pyproject.toml:35`](https://github.com/mtbui2010/kcare_robot/blob/f4a8384c59d2/pyproject.toml#L35) |
| kcare_robot | `make install` checks the same range (`EMBODIPLAN_MIN 0.2.1`, `EMBODIPLAN_MAX 0.3`) | [`Makefile:22-23`](https://github.com/mtbui2010/kcare_robot/blob/f4a8384c59d2/Makefile#L22-L23) |
| embodiplan | provides version `0.2.7` | [`pyproject.toml:7`](https://github.com/mtbui2010/embodiplan/blob/76da520/pyproject.toml#L7) |
| embodiplan | `ACTION_MODEL_VERSION = "1.0"` | [`embodiplan/action_model.py:29`](https://github.com/mtbui2010/embodiplan/blob/76da520/embodiplan/action_model.py#L29) |
| robotapp | an OpenAPI snapshot of the `robot_agent` API, regenerated by a script | [`scripts/gen_types.sh`](https://github.com/mtbui2010/robotapp/blob/4a810a3717ab/scripts/gen_types.sh) |
| robotapp | the `/ws/agent` events: no version pin; `EVENT_SCHEMA_VERSION = '1.0.0'` exists in `robot_agent` | [`api/events.py:26`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/api/events.py#L26) |
| symbolic_robot (and the older `sim/symbolic/` of kcare_robot) | a `robot_agent` that reads the switch `ROBOT_AGENT_ROS=off`; no version | [`server.py:74`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/symbolic_robot/server.py#L74) |

What was verified in the files at these commits:

- `embodiplan` is declared twice in `robot_agent`: as a core dependency (line 24) and again in the `sage` extra (line 59). Both use the same range. The core entry means a plain `pip install -e .` already needs `embodiplan`, which is not on PyPI; install it first with `pip install -e ../embodiplan`.
- A test, `test_embodiplan_pin` in [`tests/test_action_model_agreement.py`](https://github.com/mtbui2010/robot_agent/blob/3269923/tests/test_action_model_agreement.py#L285-L287), checks that `pyproject.toml` holds the pin and that both repos report the same `ACTION_MODEL_VERSION`. It was read, not run.
- `robot_agent` has `version = "0.1.0"`, and its [`CHANGELOG.md`](https://github.com/mtbui2010/robot_agent/blob/3269923/CHANGELOG.md#L1-L4) promises SemVer for the contract, the manifest format and the event schema, but lists only "Unreleased". No contract version has been released yet.
- The switch `ROBOT_AGENT_ROS` is in `robot_agent` at `3269923` ([`runtime.py:141-150`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/runtime.py#L141-L150)). It was not in the earlier pin `ad501cf15ece`, which imported `rclpy` unconditionally. The default is `on`, so a real robot behaves as before; with `off` (also `0`, `false`, `no`) the hub imports no `rclpy` and starts no node. The two simulator repos above set it, so they need a hub at this revision or later. Read from the code; no simulator was started here.
- No test or check was found for the `numpy` pin.

See also [Architecture](architecture.md) and [Glossary](glossary.md).

# Repository map

**In one sentence:** six repositories, four of them are the framework and two are demos that show how to use it.

All repositories sit side by side in one parent folder (for example `workdir/`). The demos find the framework by the relative path `../robot_body` and `../robot_fleet`; you can override it with `ROBOT_BODY_DIR` or `ROBOT_FLEET_DIR`.

```
workdir/
├── robot_body/        FRAMEWORK  the body
├── robot_agent/       FRAMEWORK  the brain
├── robot_fleet/       FRAMEWORK  the fleet manager
├── robotapp/          FRAMEWORK  the dashboard
├── visionserve/       AI SERVE   computer-vision models as a service
├── vlaserve/          AI SERVE   VLA policies as a service
├── aiworker_robot/    DEMO       one robot (ROBOTIS AI Worker)
└── fleet_pangyo7f/    DEMO       a fleet of five simulated robots
```

## What each one holds

| Repository | One job | Look here first | Start it with |
|---|---|---|---|
| `robot_body` | The shared body: robot profile, simulator and real backends, ports, container format | `robot_body/` (code), `mk/` (shared make rules), `docker/`, `worlds/`, `docs/` | `make test`, `make new-robot NAME=<name>` |
| `robot_agent` | The brain: planning, execution, interaction, an HTTP API. No robot names inside | `robot_agent/` with `contract/`, `core/`, `options/`, `interact/`, `api/`, `connect/`; `docs/`; `tools/` | `make ci` (lint + tests) |
| `robot_fleet` | The manager above several robots. One robot per process, talks to each over HTTP | `robot_fleet/`, `fleet.yaml`, `mk/`, `demos/`, `docs/SPEC.md` | `make run` |
| `robotapp` | A Next.js dashboard for any `robot_agent` backend. Optional | `frontend/`, `docs/`, `scripts/` | `make run`, `make run FLEET=1` |
| `visionserve` | AI serve: CV models (detect, grasp) behind an HTTP API, ONNX Runtime, a Go binary. Optional | `cmd/`, `internal/`, `models/`, `Makefile`, `docs/` | `make serve` ([page](../55-ai-serve/visionserve.md)) |
| `vlaserve` | AI serve: VLA policies behind an HTTP API that returns action chunks, Python. Optional | `vlaserve/`, `mk/`, `deploy/`, `Makefile` | `make help` ([page](../55-ai-serve/vlaserve.md)) |
| `aiworker_robot` | Demo: skills, simulation and VLA training for the ROBOTIS AI Worker | `aiworker_robot/`, `robot.yaml`, `variants/`, `profile/`, `sim/`, `mk/` | `make help`, `make sim`, `make test` |
| `fleet_pangyo7f` | Demo: five simulated robots on the Pangyo 7F map | `fleet.yaml`, `site/`, `worlds/`, `presets.json` | `make run SIM=mujoco` |

## Who uses whom

```
robotapp  --HTTP-->  robot_agent   (OpenAPI of one robot)
robotapp  --HTTP-->  robot_fleet   (OpenAPI of the manager)
robot_fleet --HTTP/WebSocket--> robot_agent  (one per robot)
robot_agent  uses the contract of robot_body, never the other way round
aiworker_robot   includes robot_body's make rules (mk/robot.mk)
fleet_pangyo7f   includes robot_fleet's make rules (mk/fleet.mk)
```

- `robot_fleet` imports only `robot_agent.contract` from the brain. It never imports the engine.
- `robot_body` knows nothing about the brain: it does not import `robot_agent`.
- `robotapp` may call only the two OpenAPIs above.

Other robot repositories use the same framework (the framework docs name `kcare_robot`, `mir_robot`, `gocart_robot` and `omni_robot`). They are not covered in this guide.

## Sources

| Claim | File |
|---|---|
| Roles and "body does not import brain" | `robot_body/CLAUDE.md` |
| Layers inside `robot_agent` | `robot_agent/docs/architecture.md` |
| `robot_fleet` imports only the contract; talks to robots over HTTP | `robot_fleet/CLAUDE.md` rule 1 |
| `robotapp` calls only two OpenAPIs | `robotapp/CLAUDE.md` rule 1 |
| Demos find the framework by relative path | `aiworker_robot/Makefile` (`ROBOT_BODY_DIR`), `fleet_pangyo7f/Makefile` (`ROBOT_FLEET_DIR`) |

**Not run:** read from folders, Makefiles and CLAUDE.md files only.

# Ports, repo by repo

**Level: Use.** Read the [repository map](../00-start-here/repo-map.md) first; this page is a lookup table.

**In one sentence:** every network port the seven repositories define or assume, who listens on it, where it is written, and the clashes and mismatches found while reading.

Most robot ports are not typed by hand. `robot_body` computes them from a **slot** (a number 0..9 given to one robot), a **distro offset** `d` (humble 0, jazzy 1) and a **mode offset** `m` (mujoco 0, issac 1, symbolic 2). The other repos read the result or copy it into a file.

## Find it fast

| I look for | Section |
|---|---|
| The formula, and the ports of one slot | [1](#1-the-slot-formula-robot_body) |
| Ports of the robot library (and ROS domains) | [2](#2-robot_body) |
| Defaults of the brain's transports (8888, 8443, 11434) | [3](#3-robot_agent) |
| The fleet manager port (8100) | [4](#4-robot_fleet), [7](#7-fleet_pangyo7f-demo-fleet-slots-3-to-7) |
| The dashboard ports (3007, 3001) | [5](#5-robotapp) |
| The real AI Worker ports (8210, 9010) | [6](#6-aiworker_robot-demo-slot-1) |
| Two things that want the same port | [9](#9-clashes-and-mismatches-found) |

## 1. The slot formula (robot_body)

The one line that computes everything is `robot_body/robot_body/ports/slots.py:38` (`ports_for`). Offsets: `DISTRO_OFFSET` at `slots.py:6`, `MODE_OFFSET` at `slots.py:9`, `MAX_SLOT = 9` at `slots.py:16`.

![The ports of slot 3 (omni300), computed from the slot formula](img/rf-port-slot.svg)

*Example thread: robot `omni300` of `fleet_pangyo7f`, slot 3, distro humble, mode issac. Teal: the number the world file copies (`world.yaml:26`, `port: 8232`); the brain port is that number plus 100 (`site/robots.mk:30`, `API_omni300 := 8332`). Real output of `ports_for(3, "humble", "issac")`: `real=8230 api=8232 scene=9031 ros_domain=91`.*

| Value | Formula | Slot 0 | Slot 1 | Where |
|---|---|---|---|---|
| real robot API | `8200 + 10s` | 8200 | 8210 | `slots.py:38` |
| sim API | `8201 + 10s + m` | 8201 / 8202 / 8203 | 8211 / 8212 / 8213 | `slots.py:38` |
| proof port (parallel proof run) | `8101 + 10s + d` | 8101 / 8102 | 8111 / 8112 | `slots.py:38` |
| scene port (MuJoCo scene server behind the API) | `9001 + 10s + d` | 9001 / 9002 | 9011 / 9012 | `slots.py:38` |
| shadow scene port | `9101 + 10s + d` | 9101 / 9102 | 9111 / 9112 | `slots.py:15, 45` |
| world camera port (read only) | fixed `8199`, or `world.cameras_port` | 8199 | 8199 | `slots.py:13`, `ports/worlds.py:50` |
| ROS domain | `31 + 20s + d` | 31 / 32 | 51 / 52 | `slots.py:38` |
| proof domain | `41 + 20s + d` | 41 / 42 | 61 / 62 | `slots.py:38` |
| sim ROS domain (isolated, loopback) | `40 + slot` | 40 | 41 | `simros/isolation.py:16, 28` |

Real output of `ports_for(slot, "humble")` for every slot (Python import only, nothing started):

```text
0 Ports(real=8200, api=8201, proof=8101, scene=9001, ros_domain=31, proof_domain=41)
1 Ports(real=8210, api=8211, proof=8111, scene=9011, ros_domain=51, proof_domain=61)
2 Ports(real=8220, api=8221, proof=8121, scene=9021, ros_domain=71, proof_domain=81)
3 Ports(real=8230, api=8231, proof=8131, scene=9031, ros_domain=91, proof_domain=101)
...
9 Ports(real=8290, api=8291, proof=8191, scene=9091, ros_domain=211, proof_domain=221)
```

`api` here is the mujoco one (`m = 0`). The sim API port follows the mode, not the distro (`slots.py:27`). `registry_problems()` (`slots.py:73`) checks that no formula value repeats; it returned `[]` when run.

Slots taken by the robot repos read for this page (from their profile files):

| Slot | Robot | Where |
|---|---|---|
| 0 | kcare | `kcare_robot/profile/kcare.yaml:491` |
| 1 | aiworker (both `ffw_bg2` and `ffw_sg2`) | `aiworker_robot/profile/ffw_bg2.yaml:562-563`, `ffw_sg2.yaml:616-617` |
| 2 | mir | `mir_robot/profile/mir200.yaml:51` |
| 3 | omni | `omni_robot/profile/omni.yaml:57` |
| 4 | gocart (variants use 4, 5, 6, 7 in the fleet) | `gocart_robot/profile/gocart.yaml:44`, `fleet_pangyo7f/worlds/five_robots_7f/world.yaml` |

## 2. robot_body

| Port | What listens | Where defined |
|---|---|---|
| 8200 + 10s | the real robot's `robot_agent` API | `ports/slots.py:38` |
| 8201 + 10s + m | the simulated robot's API (one per mode) | `ports/slots.py:9, 38` |
| 8101 + 10s + d | proof service of a parallel proof run | `ports/slots.py:38`; `aiworker_robot/sim/docker/ros/humble.env:18` (`MATRIX_PORT=8111`) |
| 9001 + 10s + d | MuJoCo scene server (thin service) | `ports/slots.py:38` |
| 9101 + 10s + d | the scene server of a shadow sim (`SHADOW=mujoco`) | `ports/slots.py:15` |
| 8199 | read-only camera service of a world with `world.cameras` | `ports/slots.py:13`, `multiworld/launcher.py:102` |
| the entry's `port:` | a robot of a multi-robot world; an explicit `port` wins over the slot's | `ports/worlds.py:33-41` |
| none published | containers use the host network: no `-p` mapping in the repo | `docker/compose.yml:8` (`network_mode: host`) |

`make terminate <port>` accepts 1..65535 (`mk/robot.mk:93`). A world file with two robots on one port is refused (`multiworld/plan.py:95`, `_port_problems`).

ROS domains (not TCP ports, same collision problem):

| Domain | Meaning | Where |
|---|---|---|
| 30 | the real AI Worker (set in the demo, jazzy) | `aiworker_robot/sim/docker/ros/jazzy.env:25` |
| 31 + 20s + d | the container's domain per slot | `ports/slots.py:38` |
| 40 + slot | the sim's own isolated ROS nodes | `simros/isolation.py:16` |
| 41 + 20s + d | proof domain | `ports/slots.py:38` |

## 3. robot_agent

`robot_agent` has no entry point and no fixed API port: the robot repo that uses it chooses `PORT` (`robot_agent/app_factory.py:12`). The numbers below are defaults of libraries, demos and examples.

| Port | What | Where defined |
|---|---|---|
| 8888 | default of the HTTP, TCP, WebSocket and ZeroMQ transports (server `host='0.0.0.0'`) | `connect/http/server.py:33`, `connect/tcp_ip/server.py:29`, `connect/websocket/server.py:32`, `connect/zmq/server.py:32` |
| 8888 | default of the matching clients (`localhost`) | `connect/tcp_ip/client.py:24`, `connect/websocket/client.py:31`, `connect/zmq/client.py:27` |
| 8443 | WebRTC default | `connect/webrtc/client.py:15` |
| 3007 | the dashboard origin that is trusted by default | `api/trusted_dashboards.py:23` |
| 9000 | suggested port of an external skill server | `new_skill.py:159` |
| 8001 | example agent port in a printed `curl` hint and in the README | `new_skill.py:475`, `README.md:217` |
| 11434 | default URL of a local Ollama server | `connect/llm/llama.py:5`, `connect/pool.py:174` |

All paths in this table are under `robot_agent/robot_agent/` except the README.

## 4. robot_fleet

| Port | What listens | Where defined |
|---|---|---|
| 8100 | the fleet manager (HTTP and `ws://.../ws/fleet`) | `robot_fleet/__main__.py:17`, `Makefile:27`, `mk/fleet.mk:18`, `fleet_cli.py:64, 267` |
| any | each robot's `robot_agent` API, written as a `url:` per robot in `fleet.yaml` | `config.py:40` (`RobotCfg.url`); example `robot_fleet/fleet.yaml:4, 9` (8201 and 8211) |
| optional | the world camera service, `world_camera_url` | `config.py:108` |
| 8101 | **suggested** for a second manager in a comment | `Makefile:20` (see clashes) |

The manager listens on `127.0.0.1` unless `HOST=0.0.0.0` is given (`Makefile:18, 32`). A fleet repo refuses two robots on one slot or one port: `robot_fleet/fleet_repo.py:63-80` (`used_ports`, `check_robot`).

## 5. robotapp

| Port | What listens | Where defined |
|---|---|---|
| 3007 | the dashboard dev server (`make run`) | `Makefile:36` |
| 3001 | the dev and start server of `npm run dev` / `npm start` | `frontend/package.json:6, 8` |
| 8100 | default fleet manager URL (`FLEET=1`, `FLEET_PORT`) | `frontend/lib/fleet.ts:21`, `Makefile:40` |
| 8001 | default robot agent URL when the page is served from a host | `frontend/lib/api.ts:140, 146`; `frontend/components/DevicePanel.tsx:373` |
| 11434, 11435, 8000 | example URLs of an Ollama, a VisionServe and a speech server in the settings forms (services outside these repos) | `frontend/components/DevicePanel.tsx:171, 631, 633` |

## 6. aiworker_robot (demo, slot 1)

| Port | What listens | Where defined |
|---|---|---|
| 8210 | the REAL robot's API (`robot_agent`) | slot 1 real; `mk/common.mk:50` reads it; named in `Makefile:74` |
| 9010 | the REAL robot's motion service (starts DISARMED, loopback) | `mk/real.mk:20` |
| 8211 | sim API, `SIM=mujoco` | slot 1, `m = 0` (`Makefile:80` text) |
| 8212 | sim API, `SIM=issac` | slot 1, `m = 1` |
| 9011 / 9012 | MuJoCo scene server (humble / jazzy) | `sim/docker/ros/humble.env:16`, `jazzy.env:15` |
| 9013 | the SG2 service on the host, `make sim-sg2` | `mk/mujoco.mk:55` |
| 8111 / 8112 | proof port (humble / jazzy) | `sim/docker/ros/humble.env:18`, `jazzy.env:17` |
| 7447 | Zenoh router of the real robot (`tcp/<lab-router-ip>:7447`; `127.0.0.1` on the robot PC) | `sim/docker/ros/jazzy.env:26`, `mk/real.mk:29, 43-47` |
| 0 | `make check` one-shot: any free port | `mk/mujoco.mk:48` |

## 7. fleet_pangyo7f (demo fleet, slots 3 to 7)

| Port | What listens | Where defined |
|---|---|---|
| 8100 | the fleet manager | `site/site.yaml:4`, `help.mk:10` |
| 8232, 8242, 8252, 8262, 8272 | the robots' world services (omni300, gocart180, 250, 1000, 1500); they are the **issac** API port of slots 3 to 7 | `worlds/five_robots_7f/world.yaml:26, 35, 43, 51, 59`; same numbers in `world_isaac.yaml:24, 34, 44, 54, 64` |
| 8332, 8342, 8352, 8362, 8372 | the five brains (`robot_agent`), service port + 100 | `site/robots.mk:30, 18, 24, 6, 12`; urls in `fleet.yaml:4-16` |
| 9031, 9041, 9051, 9061, 9071 | scene ports of the five robots (humble) | `site/robots.mk:31, 19, 25, 7, 13` |
| 8199 | the world's top-down camera service | `fleet.yaml:55`, `site/site.yaml:5` (default of `slots.py:13`) |

The repo states the same ranges: `help.mk:10` ("manager 8100; world services 8232..8272; agents 8332..8372 (service port + 100)") and `README.md:19`.

## 8. makekit

No port found in `makekit/Makefile`, `mk/`, `scripts/` or `templates/` (searched for four-digit numbers near the word port). makekit opens no port.

## 8b. AI serve (shared services)

| Port | Service | Where the default is |
|---|---|---|
| 11434 | ollama (language and vision-language models) | `robot_agent/robot_agent/connect/llm/llama.py:5` |
| 8000 | speaches (Whisper speech-to-text) | `robot_agent/robot_agent/connect/stt/__init__.py:9` |
| 11435 | visionserve | `visionserve/internal/server/server.go:25` |
| 11450 | vlaserve | `vlaserve/vlaserve/cli.py:23` |

Details: [AI serve](../55-ai-serve/overview.md). Read, not run.

## 9. Clashes and mismatches found

| # | What | Where | Kind |
|---|---|---|---|
| 1 | `robot_fleet/Makefile:20` suggests `make run PORT=8101` for a second manager. 8101 is the proof port of slot 0 humble (`8101 + 10s + d`, slot 0, d = 0). A parallel proof run and the second manager would meet. | `robot_fleet/Makefile:20`, `ports/slots.py:38` | clash in a suggestion |
| 2 | The sim ROS domain `40 + slot` meets the proof domains `41 + 20s + d` for slots 1 and 2 (41, 42). `robot_body/docs/simros.md:57` says they do not run together today. | `simros/isolation.py:16`, `robot_body/docs/simros.md:57` | documented overlap |
| 3 | robotapp has two default ports for the same app: 3007 for `make run` and 3001 for `npm run dev`. | `robotapp/Makefile:36`, `frontend/package.json:6` | mismatch |
| 4 | robotapp's page assumes a robot agent on 8001 (`frontend/lib/api.ts:146`); no repo here listens on 8001 by default (robots use 82xx). The user must give the URL. | `frontend/lib/api.ts:140-146` | mismatch |
| 5 | In `fleet_pangyo7f` the MuJoCo world and the Isaac world use the same ports (the issac API ports of slots 3-7); only one world may run. `Makefile:20` says so and `run` stops the other first. | `Makefile:20, 43-44` | by design |
| 6 | `ffw_bg2` and `ffw_sg2` share slot 1 and so every port; they must never run together. `ports check` treats them as one family. | `aiworker_robot/profile/ffw_sg2.yaml:616-619`, `ffw_bg2.yaml:566` | by design |
| 7 | The real motion service port 9010 is not a value of the slot formula, so `ports check` cannot see a clash with it. | `mk/real.mk:20` | not covered by the registry |
| 8 | Four transports of `robot_agent` all default to 8888; two of them on one machine need an explicit port. | `connect/*/server.py` | default |

No clash was found inside the formula itself: `registry_problems()` returned `[]`.

## Sources and status

- Read from code: `slots.py`, `worlds.py`, `isolation.py`, the Makefiles and `mk/` files named above, the `.env` files of `aiworker_robot`, `fleet_pangyo7f/site/*`, `worlds/five_robots_7f/*.yaml`, `robotapp/frontend/lib/*.ts`, `robot_agent/robot_agent/connect/*`.
- Run: `python3 -I` import of `ports_for` and `registry_problems` (printed above); `grep` for port numbers.
- **Not run:** `python -m robot_body.ports check` over the real robot profiles; nothing was started or probed on a port. The slot table of other robot repos (kcare, mir, omni, gocart) is read from their profile files only; those repos are outside this guide.

## Check yourself

1. What are the real API port and the MuJoCo sim API port of slot 3?
2. Why do `fleet_pangyo7f` robots listen on 8232 and not on 8231?
3. Which port does the fleet manager use by default, and which port does the comment in `robot_fleet/Makefile` suggest for a second one? What is wrong with that suggestion?
4. Do the Docker containers publish ports with `-p`?

??? note "Answers"
    1. Real 8230, mujoco 8231 (`8200 + 30`, `8201 + 30 + 0`; checked by running `ports_for(3, "humble")`).
    2. The world file gives `port: 8232` (`world.yaml:26`), the slot's issac API port; the comment says the slot's mujoco port stays free (`world.yaml:20-21`).
    3. 8100; 8101, which is the proof port of slot 0 humble (clash 1 above).
    4. No: the box uses the host network (`robot_body/docker/compose.yml:8`).

---
sources: [robot_agent:pyproject.toml, robot_agent:Makefile, robot_agent:robot_agent/runtime.py, robot_agent:robot_agent/app_factory.py, robot_agent:robot_agent/connect/llm/__init__.py, robot_agent:tests/fakes.py, kcare_robot:Makefile, kcare_robot:README.md, kcare_robot:CLAUDE.md, kcare_robot:kcare_robot/main.py, kcare_robot:pyproject.toml, robotapp:Makefile, robotapp:CLAUDE.md, robotapp:frontend/lib/api.ts, kcare_robot:sim/README.md, kcare_robot:sim/Makefile, kcare_robot:sim/mk/mujoco.mk, kcare_robot:sim/mk/issac.mk, kcare_robot:sim/docs/mujoco_flow.md, kcare_robot:sim/docs/issac_flow.md, kcare_robot:sim/scripts/setup_sim.sh, kcare_robot:sim/README.md, kcare_robot:sim/scripts/run_house.sh, kcare_robot:sim/scripts/sync_kcare_code.sh, kcare_robot:sim/symbolic/serve.py, symbolic_robot:README.md, symbolic_robot:Makefile, symbolic_robot:symbolic_robot/server.py, embodiplan:pyproject.toml]
verified_at: {robot_agent: 3269923, kcare_robot: d4f5577b342e, robotapp: 4a810a3717ab, robot_body: 7704fe7, aiworker_robot: 701c456 (local main - not yet on GitHub), symbolic_robot: 587664465e76, embodiplan: 76da520}
---
# Run the whole system

This page lists, for four set-ups, what each repo needs to start, in which order, and how to check that each step is up. Only the first set-up was run for this page. The other three are taken from each repo's own Makefile and README and are marked "not run".

!!! abstract "In this page"
    - **A. Fully offline** runs the hub's loop on a fake robot with a scripted language model. No ROS, no GPU, no server. It is the only set-up run for this page, and its real output is shown.
    - **B. Symbolic simulator with the hub**, **C. Physics simulation** and **D. Real robot** are not run. B needs a hub that can start without ROS 2 (the switch `ROBOT_AGENT_ROS=off`, in the hub since `3269923`; see below). C needs a GPU, ROS 2, MuJoCo and docker. D needs the robot and ROS 2.
    - **One rule for every robot repo (`make run`):** no `SIM=` means the real robot; the simulator needs `SIM=mujoco|issac|symbolic` or `make sim`; `ROS_DISTRO` alone never starts a sim. Ports: real robot 8200 (slot 0) or 8210 (slot 1); sim API 8201 / 8202 / 8203 for slot 0. See [the map](map.md#make-run).
    - Where the repos do not say what to do, this page says "not documented" and points at the file.

!!! note "A hub that starts without ROS 2"
    From `3269923` the hub reads `ROBOT_AGENT_ROS`. With `off` (also `0`, `false`, `no`) it imports no `rclpy` and starts no node; the default is `on`, so a real robot behaves as before ([`runtime.py:141-150`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/runtime.py#L141-L150)). The older pin `ad501cf15ece` had no switch: it stopped with an error when ROS 2 was missing. The two symbolic simulators set the switch ([`symbolic_robot/server.py:74`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/symbolic_robot/server.py#L74), [`kcare_robot/sim/symbolic/serve.py:56`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/sim/symbolic/serve.py#L56)), so they need a hub at that revision or later. The MuJoCo set-up in this workspace runs against a synced copy of the hub; it was not compared with `3269923`. The switch was read in the code; no simulator was started. See [known pitfalls](../reference/known-pitfalls.md).

## What each set-up needs

| | A. Offline fake robot | B. Symbolic simulator | C. Physics simulation | D. Real robot |
|---|---|---|---|---|
| Hub (`robot_agent`) | Python source tree only | Yes, `3269923` or later (it has the ROS switch) | Yes, from a sibling checkout, used in a container (how each robot repo gets it into the container: see section C) | Yes, `main` |
| ROS 2 | No | No | Yes, Humble, in the container | Yes |
| GPU | No | No | Yes (MuJoCo rendering with EGL; a vision server if you call `find`) | Not documented for the robot; the vision service is not documented |
| MuJoCo | No | No | Yes | No |
| Language model server | No (scripted) | Yes for planner runs: Ollama; the default address is on the same machine | Yes: connections point at the model servers | Yes: an `llm` entry in the site's `connections.json` |
| Dashboard | Cannot connect (no server) | Yes | Yes | Yes |
| Run for this page | **Yes** | No | No | No |

The language model is chosen by an `llm` entry in the site's [`connections.json`](glossary.md#connections-json). The hub starts the backend named in the entry's `name` key: `llama`, `chatgpt` or `openai`, or `gemini` ([`connect/llm/__init__.py:6-10`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/connect/llm/__init__.py#L6-L10)).

### Which process talks to which

The picture shows the four set-ups side by side. In A everything is one Python process. In B the simulator server and the hub are one process and there is no ROS. In C and D the hub talks to ROS 2: to the simulator bridge in a container in C, to the robot's drivers in D. The dashboard connects only to the hub's API port (a URL you add in the dashboard).

```mermaid
flowchart TD
    subgraph SA["A. Offline fake robot, one process"]
        A1["test script<br/>AssistLoop"] --> A2["FakeRobot and<br/>scripted FakeLLM"]
    end
    subgraph SB["B. Symbolic simulator, no ROS"]
        B1["simulator server<br/>with the hub API<br/>ROBOT_AGENT_ROS=off"] --> B2["symbolic world<br/>in the same process"]
    end
    subgraph SC["C. Physics simulation, in a container"]
        C1["robot repo API<br/>sim port, e.g. 8201"] -- "ROS 2" --> C2["MuJoCo sim<br/>in the container"]
        C3["VLA drawer node<br/>only with VLA=1"] --> C4["vla-serve<br/>port 11450"]
    end
    subgraph SD["D. Real robot"]
        D1["kcare_robot hub API<br/>real port 8200"] -- "ROS 2" --> D2["robot drivers"]
        D1 --> D3["vision service<br/>how to start: not documented"]
    end
    UI["dashboard in a browser<br/>robotapp, port 3007"]
    LLM["language model server<br/>llm entry in connections.json"]
    UI -- "HTTP and /ws/agent" --> B1
    UI -- "HTTP and /ws/agent" --> C1
    UI -- "HTTP and /ws/agent" --> D1
    B1 --> LLM
    C1 --> LLM
    D1 --> LLM
```

Drawn from this page and the repos' Makefiles and scripts at the pins above, not from a recorded run; only A was run. The symbolic simulator listens on port 8091 by default and the examples use 8121; the picture leaves the port out. Left out: which process starts first on the real robot (not documented, see the end of this page) and where the language model server runs (it is an address in a config, not fixed). The link from the VLA node to the hub in C is not drawn because this page does not say how they connect.

## A. Fully offline with the hub's fake robot

This runs the [AssistLoop](glossary.md#assistloop) from the hub on the hub's symbolic fake robot. The language model and the planner are scripted by the test code (the fakes are in [`tests/fakes.py`](https://github.com/mtbui2010/robot_agent/blob/3269923/tests/fakes.py)). Nothing is started, so the dashboard cannot connect to this set-up. It shows what the loop does with understanding, the [gate](glossary.md#certified-gate), a failed step and a [replan](glossary.md#replan).

What it needs: a Python 3 with `pyyaml`. It needs no `numpy`, no `fastapi`, no ROS and no network. The script stubs the module `requests`, because `embodiplan` imports it and the scripted planner never calls it. On the machine used to check this page the default `python3` has no `pyyaml`, so the run used `/usr/bin/python3`.

1. Put the hub and the planner library side by side: a folder `<workdir>` that holds `robot_agent` and `embodiplan`. (`embodiplan` does not have to be installed; the script adds both folders to `sys.path`.)
2. Save this script as `fake_run.py` outside both repos. It mirrors `make_assist` in the hub's `tests/conftest.py`, except that it leaves the engine's default options as they are. `look_then_ask`, `bring_ask` and `bt_goal` are on by default; `conftest.py` now turns them off for the older tests. For this request they change nothing in the output below.

```python
"""AssistLoop (planner 'sage') on robot_agent's symbolic FakeRobot: scripted LLM + scripted planner, no ROS/LLM/network.
Usage: REPOS=<dir holding robot_agent and embodiplan> python -B fake_run.py <out_dir>   (mirrors tests/conftest.py make_assist)"""
import json, os, sys, types
from pathlib import Path
REPOS, OUT = Path(os.environ["REPOS"]), sys.argv[1]
sys.path[:0] = [str(REPOS / "robot_agent"), str(REPOS / "robot_agent" / "tests"), str(REPOS / "embodiplan")]
sys.modules.setdefault("requests", types.ModuleType("requests"))   # embodiplan imports it; nothing here calls it
from fakes import FakeLLM, FakeRobot, ScriptedPlanner, FakeState, FakeSkillRegistry, load_env, run_task, done, steps
import robot_agent.state as state_mod, robot_agent.core.planning.assist_loop as AL, robot_agent.core.planning.loop as LP
import robot_agent.skill_configs as sc
from robot_agent.core.run_control import begin_run
st = FakeState(Path(OUT))
for m in (AL, LP, state_mod): m.current = lambda: st
for m in (AL, LP): m.host_id = lambda: "test"
env = load_env(); sc.ENV = env
AL.reconcile_world = lambda node, world, threshold=0.8: world
begin_run()
DT, DS, CT = "dining table@kitchen", "desk@study room", "counter@kitchen"
robot = FakeRobot(env, {"apple": CT, "mug": DS, "banana": DT})          # the apple is NOT on the desk
llm = FakeLLM({"status": "clear", "reason": "", "question": "",
               "goals": [{"type": "on", "object": "apple", "from": "desk", "to": "dining table"}]})
planner = ScriptedPlanner(steps(f"MoveTo {DS}", "Find apple", "Pick apple", f"MoveTo {DT}", f"Place {DT}"),
                          replans=[steps(f"MoveTo {CT}", "Find apple", "Pick apple", f"MoveTo {DT}", f"Place {DT}")])
agent = types.SimpleNamespace(skill_registry=FakeSkillRegistry(robot), device_manager=types.SimpleNamespace(_ros_node=None),
                              _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
loop = AL.AssistLoop(agent, emit=None, log_dir=OUT + "/runs", live_path=OUT + "/live.jsonl", memory_path=OUT + "/om.json",
                     mute_skill_tts=False, speak_backend=False, vlm_enabled=False)
loop._llm_client, loop._make_planner = llm, (lambda: planner)
evs = run_task(loop, "Bring the apple from the desk to the dining table.")
for e in evs:
    print(json.dumps({k: e[k] for k in ("event", "index", "action", "object", "skill", "status", "ok", "reason", "problems") if k in e})[:200])
print("TRACE", robot.trace)
print("DONE", done(evs).get("status"))
```

3. Run it from the folder that holds the script, not from inside a repo, and give it an **empty** `<out_d>` each time: the loop writes its object memory there, and a second run in the same folder searches in another order (in the check for this page a second run ended `failed`). `-B` and `PYTHONDONTWRITEBYTECODE=1` keep Python from writing bytecode files into the repos. Do not add `-I`: it ignores `PYTHONDONTWRITEBYTECODE`.

```bash
REPOS=<workdir> PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B fake_run.py <out_dir>
```

4. Check the output. A good run prints 33 event lines, then `TRACE` and `DONE success`. This is the real output of the run for this page, repeated at `robot_agent` `3269923` with `embodiplan` `76da520` and identical to the earlier run at `ad501cf15ece` (the script cuts each line at 200 characters, so the `replan` line is cut):

```text
teleop stop_all: 'FakeState' object has no attribute 'cm'
{"event": "task_start"}
{"event": "reconcile"}
{"event": "status"}
{"event": "understand", "status": "clear", "reason": ""}
{"event": "status"}
{"event": "gate", "problems": []}
{"event": "plan"}
{"event": "step_start", "index": 0, "action": "MoveTo", "object": "desk@study room", "skill": "move"}
{"event": "step_verify", "index": 0}
{"event": "step_done", "index": 0, "status": "success"}
{"event": "step_start", "index": 1, "action": "Find", "object": "apple", "skill": "find"}
{"event": "step_verify", "index": 1}
{"event": "step_done", "index": 1, "status": "failed", "reason": "apple not found"}
{"event": "search", "object": "apple"}
{"event": "replan", "reason": "E: Find apple failed. R: apple not found; it is not at desk@study room. Look next at sofa@living room. S: robot at desk@study room, holding nothing; goals: on apple from
{"event": "step_start", "index": 1, "action": "MoveTo", "object": "counter@kitchen", "skill": "move"}
{"event": "step_verify", "index": 1}
{"event": "step_done", "index": 1, "status": "success"}
{"event": "step_start", "index": 2, "action": "Find", "object": "apple", "skill": "find"}
{"event": "step_verify", "index": 2}
{"event": "step_done", "index": 2, "status": "success"}
{"event": "step_start", "index": 3, "action": "Pick", "object": "apple", "skill": "pick"}
{"event": "step_verify", "index": 3}
{"event": "step_done", "index": 3, "status": "success"}
{"event": "step_start", "index": 4, "action": "MoveTo", "object": "dining table@kitchen", "skill": "move"}
{"event": "step_verify", "index": 4}
{"event": "step_done", "index": 4, "status": "success"}
{"event": "step_start", "index": 5, "action": "Place", "object": "dining table@kitchen", "skill": "place"}
{"event": "step_verify", "index": 5}
{"event": "step_done", "index": 5, "status": "success"}
{"event": "status"}
{"event": "goal_check", "ok": true}
{"event": "done", "status": "success"}
TRACE [('move', 'desk@study room', True, 'arrived at desk@study room'), ('find', 'apple', False, 'apple not found'), ('move', 'counter@kitchen', True, 'arrived at counter@kitchen'), ('find', 'apple', True, ''), ('pick', 'apple', True, 'grasped'), ('move', 'dining table@kitchen', True, 'arrived at dining table@kitchen'), ('place', 'dining table@kitchen', True, 'placed'), ('find', 'apple', True, '')]
DONE success
```

How to read it:

- The first line is a warning from the test double (`FakeState` has no `cm`). It is harmless for this run and is printed first because it goes to the error stream.
- `understand` with `clear`, then `gate` with an empty `problems` list: the command was understood and the plan passed the gate. See [Checks before motion](../concepts/checks-before-motion.md).
- The first `Find apple` fails ("apple not found", the apple is not on the desk). The loop sends `search` and `replan`, and the second plan goes to the counter. See [Closed loop](../concepts/closed-loop.md) and [Belief and reconcile](../concepts/belief-and-reconcile.md).
- `goal_check` with `ok: true`, then `done` with `success`. The `TRACE` line is what the fake robot was asked to do, in order.

This is a scripted result on a fake robot. It says nothing about a real robot or a simulator. The repeat ran in a clean checkout of `3269923` (only the site files differed). `pytest` is not installed here, so `tests/test_assist_loop_fake_robot.py` was not run.

## B. The symbolic simulator with the hub

Not run. It needs a hub with the ROS switch (see the note at the top): `3269923` or later. The simulator serves the hub's API.

Two symbolic simulators exist. `symbolic_robot` is the official one (and the benchmark). The `sim/symbolic/` folder of `kcare_robot` (the symbolic mode that came from the old `kcare_sim`) is the older copy that `symbolic_robot` replaces. The README of `symbolic_robot` says its server is a headless backend for benchmark runs and not for live demos ([README](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/README.md#L3-L5)); it offers the hub's API (`/ws/agent`, `/skill/<name>`), so the dashboard can connect to it, but connecting the dashboard to it is not documented.

| Order | Piece | Needs | Command (from the repo) | How to check |
|---|---|---|---|---|
| 1 | `embodiplan` | Python | `pip install -e ../embodiplan` (not on PyPI; [`pyproject.toml:22-24`](https://github.com/mtbui2010/robot_agent/blob/3269923/pyproject.toml#L22-L24) of the hub) | `import embodiplan` works |
| 2 | `robot_agent` with the ROS switch | Python, `numpy==1.26.4`. The switch is in `3269923` and later; the symbolic_robot README does not name a revision | The simulator is pointed at it with `ROBOT_AGENT_DIR` in `env.local.mk` ([Makefile](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/Makefile#L16-L32)) | Not documented |
| 3 | `symbolic_robot` | Python 3.10 or newer, `pip install -e .[server]` ([README](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/README.md#L33-L35)) | none; it is started in step 5 | `python -m symbolic_robot list` prints domains and profiles |
| 4 | a language model server | Ollama; the server writes an `llm` entry for it into the site's `connections.json` before the hub boots ([`server.py:83-88`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/symbolic_robot/server.py#L83-L88)). The address defaults to the same machine ([`server.py:17`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/symbolic_robot/server.py#L17)) | start Ollama (not documented in this repo) | Not documented |
| 5 | the simulator server | the above | `make run ROBOT=home PORT=8121` (`ROBOT=factory` for the factory domain, default port 8091) | The Makefile waits up to 90 seconds for `GET /agent/mobile_pose/get` and prints `up: ...`; `make status` and `make logs` also work ([`Makefile`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/Makefile#L54-L72)) |
| 6 | the dashboard | Node (section D, step 6) | `make run-frontend` in `robotapp` | Add `http://<hub_host>:<port>` as a robot in the dashboard (not documented for `symbolic_robot`) |

To stop it, run `make terminate PORT=8121`. It stops only the instance this Makefile started, by its pid file.

The older copy in `kcare_robot` is started with `make run SIM=symbolic` (API port 8203, slot 0, symbolic mode), after `make install SIM=symbolic` makes its python environment. It needs `robot_agent` and the `kcare_robot` configs on disk, and a file `sim/symbolic/env.local.mk` that sets `PY`, `ROBOT_AGENT_DIR` and `KCARE_ROBOT_DIR` (moved from `symbolic/env.local.mk`, per `docs/sim/MIGRATION.md` in `kcare_robot`). Real output, captured on 2026-12-03 from `make -n run SIM=symbolic` in `kcare_robot` (nothing was started): it installs the environment, checks that the python exists, stops a previous symbolic server only if it left a pid file, refuses if port 8203 is held by another process, then runs `python -m symbolic.serve --check`. This was **not run for real**.

Safety: a symbolic simulator moves nothing. Still, the dashboard sends real commands to whatever URL is active; check the active robot's name before you press Run.

## C. The physics simulation (`make run SIM=mujoco`)

Not run. This section is written from the committed files and from `make -n` dry runs captured on 2026-12-03; no container was started (no docker on the machine that wrote this page). It needs docker, the NVIDIA container runtime, ROS 2 inside the container, MuJoCo and a GPU for rendering.

The old repo `kcare_sim` is gone: its house is now the simulation part (`sim/`) of `kcare_robot`, and `aiworker_robot` has its own MuJoCo sim. Both follow the same rules, from `robot_body`'s `mk/robot.mk` ([map, picture 3](map.md#make-run)):

| Command (from the robot repo root) | What it does |
|---|---|
| `make install SIM=mujoco` | makes the container for the ROS release and the python environment of that sim (`aiworker_robot`: container `aiworker_<distro>`, venvs `aiworker_venv`, `mujoco_venv` inside it) |
| `make run SIM=mujoco` or `make sim` | stops our old sim on the API port (only ours), checks the container, starts the sim and the brain's API inside it |
| `make status SIM=mujoco`, `make logs SIM=mujoco`, `make terminate SIM=mujoco` | the same four commands, for the sim |
| `make run SIM=mujoco ROS_DISTRO=jazzy` | the Jazzy release; `ROS_DISTRO` alone never starts a sim |

Ports follow the slot formula: `kcare_robot` is slot 0 (sim API 8201 mujoco, 8202 issac, 8203 symbolic) and `aiworker_robot` is slot 1 (8211 mujoco, 8212 issac). Dashboard: add `http://<host>:<sim API port>` as a robot. The old port 8001 is no longer used by the scheme.

Real dry-run output of `aiworker_robot` (`DOCKER=echo make -n run SIM=mujoco`, 2026-12-03), the last line of which starts the scene server and the API in the container. It was captured before motion became the default; the current recipe also passes `MOTION=1` (read from `mk/mujoco.mk`, not re-run):

```text
echo exec -w /sim -e SCENE=workbench_pick_place -e ROBOT=ffw_bg2 -e PORT=8211 -e SCENE_PORT=9011 -e ROS_DISTRO=humble -e ROS_DOMAIN_ID=51 aiworker_humble bash scripts/run_scene.sh start
```

What each robot repo adds:

- **kcare_robot** (`sim/`): the MuJoCo house with the robot's own ROS names, an Isaac mode and a symbolic mode. The two VLA drawer nodes start only when asked (`VLA=1` in the old flow; not re-checked after the merge) and need `vlaserve` on port 11450 with a policy loaded. See [kcare_robot, simulation part](../repos/kcare-robot.md#simulation-part).
- **aiworker_robot**: a MuJoCo scene server (three workshop scenes) and the API, with four ROS camera topics and 16 skills. Motion is on by default (`MOTION=0` turns it off) and then listens on this machine only (local `main`, not yet on GitHub). See [aiworker_robot](../repos/aiworker-robot.md). The first run builds the image, runs pip and downloads about 85 MB of robot model.

**Isaac Lab (not run for this page).** `make run SIM=issac` exists in both repos. In `aiworker_robot` it is a view of the scene, with no API and no control; its `docs/isaac.md` (local `main`, not yet on GitHub) says the scene path was run in a container and the `make run` wrapper only as a dry run.

The code of the hub, the robot package and the planner library reaches the container from sibling folders (`aiworker_code.pth` in `aiworker_robot`). How `kcare_robot` does it after the merge (the old synced copy `sim/kcare_code`) was not re-checked.

## D. The real robot

Not run, and not run on a real robot. The robot package here is `kcare_robot`. Read its [`CLAUDE.md`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/CLAUDE.md#L4) first: it says the package runs on the real robot, so changes must stay backward compatible.

| Order | Piece | Needs | Command (from the repo) | How to check |
|---|---|---|---|---|
| 1 | the robot's own ROS 2 drivers and workspace | ROS 2 Humble and the robot maker's colcon workspace (`rosinterfaces` and the maker's messages) | Not documented in these repos | Not documented |
| 2 | `embodiplan`, `robot_agent`, `visionserve` | Python; `numpy==1.26.4`; Python version equal to the one ROS was built for | `make install` in `kcare_robot` creates a conda env and installs the three from sibling folders or PyPI ([`Makefile:541-556`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/Makefile#L541-L556)); `make check-deps` checks they exist first | The install ends by importing every non-ROS dependency ([README](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/README.md#L159-L170)) |
| 3 | the pre-flight check | ROS 2 sourced | `make doctor` | It checks ROS 2, `rosinterfaces` and that every skill imports ([`Makefile:676-677`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/Makefile#L676-L677)) |
| 4 | a vision service and a language model server | `visionserve` is a dependency of `kcare_robot`; the `llm` entries are in the site's `connections.json` | Not documented in these repos how to start them | Not documented |
| 5 | the hub with the robot package | the above | `make run` in `kcare_robot` (no `SIM`, so the real robot; real port 8200 from the ports registry). At the pinned commit `d4f5577b342e` it started `uvicorn kcare_robot.main:app --host 0.0.0.0 --port 8001 --reload` ([`Makefile:609-610`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/Makefile#L609-L610)). In the local `main` (not pushed) a dry run `make -n run` (2026-12-03) calls `bash sim/scripts/kcare_container.sh real-run` with `PORT=8200`; that script was not read and not run. `aiworker_robot` has no real launcher: `make run` there is refused | `make smoke-live` lists the registered skills with `curl` against the API port, `http://localhost:8001/skills` at that commit ([`Makefile:685-687`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/Makefile#L685-L687)) |
| 6 | the dashboard | Node and npm | `make install-frontend` then `make run-frontend` in `robotapp` (port 3007, [`Makefile:14-18`](https://github.com/mtbui2010/robotapp/blob/4a810a3717ab/Makefile#L14-L18)) | Open the dashboard and add the hub as a robot with its URL `http://<hub_host>:8001`. The dashboard keeps the list of robots in the browser ([`api.ts:11-61`](https://github.com/mtbui2010/robotapp/blob/4a810a3717ab/frontend/lib/api.ts#L11-L61)) |

The hub itself has no entry point; the robot package starts it by calling `create_app` ([`app_factory.py:1-12`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/app_factory.py#L1-L12), [`kcare_robot/main.py:29`](https://github.com/mtbui2010/kcare_robot/blob/d4f5577b342e/kcare_robot/main.py#L29)). Install the hub's own parts with `pip install -e .` or `make install` ([`Makefile:132-137`](https://github.com/mtbui2010/robot_agent/blob/3269923/Makefile#L132-L137)); `make install` does not install `embodiplan`, so install it first.

Safety, from the repos' own rules:

- Two dashboards driving one robot is unsafe: Cancel stops both ([`robotapp/CLAUDE.md` rule 7](https://github.com/mtbui2010/robotapp/blob/4a810a3717ab/CLAUDE.md#L14)).
- Ask before motion on a real robot ([rule 8](https://github.com/mtbui2010/robotapp/blob/4a810a3717ab/CLAUDE.md#L15)).
- Start with a plan-only run, if the dashboard offers it: the `plan_only` field of `/ws/agent` generates a plan without executing it ([`agent.py:442`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/api/agent.py#L442)).

## Not documented

| Question | Where it should be, and what is there |
|---|---|
| Which `robot_agent` revision do the simulators run against? | A hub with the `ROBOT_AGENT_ROS=off` switch: `3269923` or later. The old symbolic server (`sim/symbolic/serve.py` of `kcare_robot`) and [`symbolic_robot/README.md`](https://github.com/mtbui2010/symbolic_robot/blob/587664465e76/README.md#L35) only say "with the `ROBOT_AGENT_ROS=off` switch" and name no revision. What the MuJoCo set-up's synced copy contains was not compared. |
| In which order do the robot drivers, the vision service, the language model server and the hub start on the real robot? | Not in `kcare_robot/README.md` or its `Makefile`. They give `make doctor` then `make run` only. |
| How to start Ollama for the symbolic set-up? | Not in `symbolic_robot` or the symbolic mode of `kcare_robot`. They only write the entry into `connections.json`. |

See also [Architecture](architecture.md), [Robot, hardware and simulators](../contracts/robot-and-simulators.md) and [Repo map](repo-map.md).

---
sources: [robot_agent:README.md, robot_agent:CLAUDE.md, robot_agent:robot_agent/runtime.py, robot_agent:robot_agent/connect/pool.py, robot_agent:robot_agent/core/teleop.py, robotapp:README.md, robotapp:docs/architecture.md, kcare_sim:README.md, symbolic_robot:README.md, visionserve:README.md, vlaserve:README.md, vlaserve:vlaserve/cli.py, robot_teleop:docs/design.md, embodiplan:README.md]
---
# The map: how the ten repos fit together

!!! abstract "In this page"
    - **One picture, four blocks.** Read it first. Each block opens into a smaller picture below it.
    - **Three zoom levels:** the map (level 0), five pictures that each answer one question (level 1), and one picture inside each repo (level 2).
    - **Why the design is convenient**, each point with the evidence a newcomer can look at.

## Level 0: the whole system in four blocks

```mermaid
flowchart TB
  P["<b>PEOPLE</b><br/>robotapp: dashboard<br/>robot_fleet: many robots"]
  C["<b>CORE</b><br/>robot_agent: the hub<br/>embodiplan: planner library"]
  R["<b>ROBOTS</b><br/>kcare_robot: real robot<br/>kcare_sim: MuJoCo house<br/>symbolic_robot: benchmark world<br/>robot_teleop: SpaceMouse"]
  A["<b>AI SERVERS</b><br/>visionserve: vision<br/>vlaserve: VLA policy<br/>Ollama, Whisper: language, speech"]
  P -- "HTTP / WebSocket" --> C
  C -- "robot package" --> R
  C -- "HTTP" --> A
  R -. "VLA actions" .-> A
```

Read it from the top: a person asks, the core decides and checks, a robot (real or simulated) acts, and AI servers help the core and the robot. An arrow points from the one that asks to the one that answers. A dotted arrow is an optional link.

| Block | Repos | One sentence for a newcomer |
|---|---|---|
| People | [robotapp](../repos/robotapp.md), robot_fleet | Where you type a task and watch the cameras, the plan and the map. |
| Core | robot_agent (this site), [embodiplan](../repos/embodiplan.md) | Turns a sentence into a checked plan and runs it. Holds no robot-specific data. |
| Robots | [kcare_robot](../repos/kcare-robot.md), [kcare_sim](../repos/kcare-sim.md), [symbolic_robot](../repos/symbolic-robot.md), robot_teleop | The thing that acts: the real robot, the same software in a physics house, a fast made-up world for benchmarks, or a hand controller for recording data. |
| AI servers | visionserve, vlaserve, Ollama and Whisper | Programs that run on your own machine and answer over HTTP. No cloud account is needed. |

## Level 1: five questions, five small pictures

Each picture has at most six boxes. The first two are drawn below; the other three are planned and listed in [what is not done yet](#what-is-not-done-yet).

### 1. I say one sentence. What happens?

```mermaid
sequenceDiagram
  participant You as You (robotapp)
  participant Hub as robot_agent
  participant Plan as embodiplan + language model
  participant Pack as robot package (skills)
  participant Robot as robot or simulator
  You->>Hub: "bring the apple to the table"
  Hub->>Plan: understand, then plan steps
  Plan-->>Hub: list of steps
  Hub->>Hub: check the plan before any motion
  Hub->>Pack: run step 1, 2, 3 ...
  Pack->>Robot: ROS 2 or simulator call
  Robot-->>Hub: result of each step (success or a failure code)
  Hub-->>You: events live, then a replayable record
```

The same sentence goes through the same boxes whether the robot is real or simulated. Only the last box changes.

### 2. How do I go from the simulator to the real robot?

```mermaid
flowchart LR
  Pack["kcare_robot<br/>same skills, same config"] --> Names["ROS 2 names of the real robot<br/>/kaair_worker/..."]
  Names --> Sim["kcare_sim<br/>MuJoCo house"]
  Names --> Real["real robot<br/>drivers"]
```

`kcare_sim` keeps the real robot's ROS names, so the robot package runs unchanged on both sides ([kcare_sim README](https://github.com/mtbui2010/kcare_sim)). The page [Run the whole system](run-the-system.md) lists what each set-up needs.

## Level 2: inside one repo

The plan is one picture of the inside of each repo, on that repo's own site, with a link back to this page. This site already has [Architecture](architecture.md) for `robot_agent`, and short pages for [robotapp](../repos/robotapp.md), [embodiplan](../repos/embodiplan.md), [kcare_robot](../repos/kcare-robot.md), [kcare_sim](../repos/kcare-sim.md) and [symbolic_robot](../repos/symbolic-robot.md); whether each of those has such a picture was not checked. `visionserve` and `vlaserve` have their own sites, not checked either. `robot_teleop` and `robot_fleet` have no page on this site.

## Why it is convenient, with evidence you can look at

Each point is a design choice found in the repos' files. It is not measured and not compared with another framework. "Looked at" means the picture or output below was captured by running the code; a point with "to capture" has no real picture yet and none is drawn.

| # | Convenience | What backs it | Real picture or output |
|---|---|---|---|
| 1 | Add a robot without editing the core | `CLAUDE.md` rules 1 and 14 forbid robot names in the core; `tools/lint_arch.py` enforces it | To capture: the lint failing on an added robot name |
| 2 | A dashboard you do not have to build | robotapp is a static page; you choose the backend URL in the browser | Looked at: the picture below |
| 3 | Try it with no robot and no ROS | `ROBOT_AGENT_ROS=off` ([`runtime.py:141-150`](https://github.com/mtbui2010/robot_agent/blob/3269923/robot_agent/runtime.py#L141-L150)) | Looked at: the real output on [Run the whole system, set-up A](run-the-system.md#a-fully-offline-with-the-hubs-fake-robot) |
| 4 | The simulator runs the real robot's code | `kcare_sim` keeps the ROS names of the real robot | Sim frame: the picture below. The real-robot half of a side-by-side is to capture |
| 5 | Change the planner or the language model | `embodiplan` has several algorithms and backends behind one call | To capture: one task, two backends |
| 6 | The plan is checked before the robot moves | the gate in the hub ([Checks before motion](../concepts/checks-before-motion.md)) | Looked at: the gate, a failed step and a replan in the real output on [set-up A](run-the-system.md#a-fully-offline-with-the-hubs-fake-robot) |
| 7 | AI servers run on your machine, with a fallback | `connect/pool.py` tries the next server and waits before retrying a failed one | To capture: a server card marked failed with the fallback in use |
| 8 | Settings per site, in one place | a site override replaces a whole config group | To capture: two sites, one skill |
| 9 | Hand control has a safety latch | switching teleop on from the dashboard needs `confirm: true`; no skill moves the arm while it is on (the latch is in `robot_agent/api/teleop.py:34-35`; the teleop node itself is described in `docs/design.md` of the `robot_teleop` repo) | To capture: needs the robot or a stand-in node |
| 10 | A new controller is one small node | a device only has to publish `sensor_msgs/Joy` | To capture: `--raw` output of the keyboard device |
| 11 | Many robots from one place | `robot_fleet` runs one process per robot | To capture: two or three symbolic robots in the fleet page |

### Point 2 and point 4: the dashboard on the simulated house

![The robotapp dashboard connected to a robot_agent backend that serves the kcare_sim MuJoCo house: head and arm cameras, an overview camera and a top-down map, in a grid of two columns](../assets/img/dashboard-overview.png)

Captured on 2026-12-02 with headless Chrome. The page is a `robotapp` development server on port 3100; its backend is the `robot_agent` that was already running on `localhost:8001` and serving `kcare_sim`. The four tiles are `head_rgb`, `arm_rgb`, `sim_overview` and `sim_topdown`. Nothing was typed or clicked; the page is as it opens. The robot is simulated: this is not a picture of the real robot.

## What is not done yet

- The other three level-1 pictures: hand-recorded data with robot_teleop, the VLA path with vlaserve, and many robots with robot_fleet.
- The pictures marked "to capture" in the table. Points 4 (real-robot half) and 9 need the real robot or a stand-in node.
- A level-2 picture in each repo, and a site for `robot_teleop` (it has none).
- Port numbers: `vlaserve` listens on 11450 and `visionserve` on 11435 by default. The pictures above leave ports out so they stay readable.

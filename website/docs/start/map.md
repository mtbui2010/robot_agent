---
sources: [robot_agent:README.md, robot_agent:CLAUDE.md, robot_agent:robot_agent/app_factory.py, robot_agent:robot_agent/runtime.py, robot_agent:robot_agent/connect/pool.py, robot_agent:robot_agent/core/teleop.py, robot_agent:robot_agent/api/teleop.py, robot_agent:robot_agent/core/planning/phases/gate.py, robot_body:CLAUDE.md, robot_body:docs/ports.md, robot_body:docs/makefile.md, robot_body:docs/hardware.md, robot_body:docs/service.md, robot_body:mk/robot.mk, aiworker_robot:docs/commands.md, kcare_robot:docs/sim/MIGRATION.md, robotapp:frontend/lib/api.ts, robot_fleet:robot_fleet/orchestrator.py, robot_teleop:README.md, vlaserve:vlaserve/cli.py]
verified_at: {robot_agent: 047f973, kcare_robot: 6706828, robotapp: cfa0b3e, robot_fleet: 4c8807f, robot_teleop: dbbc448, vlaserve: 8e235ba, robot_body: main, aiworker_robot: main}
---
# The map: how the repos fit together

This is the technical map. The same system told as a human body, for a first read, is [The robot as a body](body.md).

!!! abstract "In this page"
    - **One picture, five blocks** (level 0): PEOPLE, BRAIN, ROBOT REPOS, BODY, WORLD. Every block is clickable: it jumps to the text about it, and the `</>` badge opens its code on GitHub.
    - **Three detail pictures** (level 1), each answering one question: who talks to the brain, how a sentence reaches the robot, and what `make run` does.
    - **Why the design is convenient**, each point with evidence a newcomer can look at.
    - `kcare_sim` is no longer a repo of its own. Its code is the simulation part of `kcare_robot` (`sim/`), the same way `aiworker_robot` keeps its sim in `sim/`.

## Level 0: the whole system in five blocks

<!-- fig:overview -->
<figure class="fd-fig" id="fig-overview"><svg class="fd" role="img" aria-label="The whole system in five blocks. Click a block to read about it; the &lt;/&gt; badge opens its code." width="754" height="110" viewBox="0 0 754 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">PEOPLE</text><text class="hd" x="154" y="20">BRAIN</text><text class="hd" x="298" y="20">ROBOT REPOS</text><text class="hd" x="454" y="20">BODY</text><text class="hd" x="618" y="20">WORLD</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="116.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">HTTP</text><path class="edge" d="M254,68.0 C276.0,68.0 276.0,68.0 298,68.0" marker-end="url(#arr)"/><rect class="lbg" x="254.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="276.0" y="71.0" text-anchor="middle">skills</text><path class="edge" d="M410,68.0 C432.0,68.0 432.0,68.0 454,68.0" marker-end="url(#arr)"/><rect class="lbg" x="416.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="432.0" y="71.0" text-anchor="middle">uses</text><path class="edge" d="M574,68.0 C596.0,68.0 596.0,68.0 618,68.0" marker-end="url(#arr)"/><rect class="lbg" x="574.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="596.0" y="71.0" text-anchor="middle">motion</text><a class="blk" href="#people"><title>3 repos: details</title><rect class="nb " x="10" y="31.0" width="100" height="74" rx="6"/><text class="t" x="60.0" y="50.0" text-anchor="middle">3 repos</text><text class="s" x="60.0" y="65.0" text-anchor="middle">robotapp</text><text class="s" x="60.0" y="80.0" text-anchor="middle">robot_fleet</text><text class="s" x="60.0" y="95.0" text-anchor="middle">robot_teleop</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L160-L164" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="82" y="23.0" width="28" height="15" rx="3"/><text class="ct" x="96" y="35.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#brain"><title>robot_agent: details</title><rect class="nb new" x="154" y="38.5" width="100" height="59" rx="6"/><text class="t" x="204.0" y="57.5" text-anchor="middle">robot_agent</text><text class="s" x="204.0" y="72.5" text-anchor="middle">embodiplan</text><text class="s" x="204.0" y="87.5" text-anchor="middle">AI servers</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/app_factory.py#L50-L66" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="226" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="240" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#robot-repos"><title>3 robot repos: details</title><rect class="nb " x="298" y="31.0" width="112" height="74" rx="6"/><text class="t" x="354.0" y="50.0" text-anchor="middle">3 robot repos</text><text class="s" x="354.0" y="65.0" text-anchor="middle">kcare_robot</text><text class="s" x="354.0" y="80.0" text-anchor="middle">aiworker_robot</text><text class="s" x="354.0" y="95.0" text-anchor="middle">symbolic_robot</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/6706828465f2/kcare_robot/main.py#L18-L29" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="382" y="23.0" width="28" height="15" rx="3"/><text class="ct" x="396" y="35.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#body"><title>robot_body: details</title><rect class="nb " x="454" y="38.5" width="120" height="59" rx="6"/><text class="t" x="514.0" y="57.5" text-anchor="middle">robot_body</text><text class="s" x="514.0" y="72.5" text-anchor="middle">profile, backends</text><text class="s" x="514.0" y="87.5" text-anchor="middle">safety clip</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/robot_body/service/core.py#L20-L33" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="546" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="560" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#world"><title>the world: details</title><rect class="nb " x="618" y="38.5" width="126" height="59" rx="6"/><text class="t" x="681.0" y="57.5" text-anchor="middle">the world</text><text class="s" x="681.0" y="72.5" text-anchor="middle">real robot (ROS 2)</text><text class="s" x="681.0" y="87.5" text-anchor="middle">or a sim engine</text></a></svg><figcaption>The whole system in five blocks. Click a block to read about it; the </> badge opens its code.</figcaption></figure>
<!-- /fig:overview -->

Read it from the left: a person asks, the brain decides and checks, a robot repo turns each step into a skill, the body is where limits are meant to be applied (not yet on the real robot, see [BODY](#body)), and the world (a real robot or a simulator) moves. A dotted arrow in the pictures below is a link that is not plain HTTP.

| Block | Repos | One sentence for a newcomer |
|---|---|---|
| PEOPLE | `robotapp`, `robot_fleet`, `robot_teleop` | Where you type a task and watch cameras, where many robots are managed, where a hand controller records data. |
| BRAIN | `robot_agent`, `embodiplan`, and the AI servers it calls | Turns a sentence into a checked plan and runs it. Holds no robot-specific data. |
| ROBOT REPOS | `kcare_robot`, `aiworker_robot`, `symbolic_robot` | One repo per robot: its skills, its config, its real profile, its simulation, and its containers. |
| BODY | `robot_body` | The shared "body" of a robot: a robot as data, one backend interface, and the last safety clip. It knows nothing about the brain. |
| WORLD | the real robot (ROS 2), or a sim engine (MuJoCo, Isaac, symbolic) | Where things actually move. |

### PEOPLE {#people}

In the body: [Senses and voice](body.md#senses), [Many bodies](body.md#fleet) and [Learning by hand](body.md#learning).

Three repos let a person or a group reach the brain. They only talk to it through its API; none of them imports it.

- <a id="robotapp"></a>**robotapp** is a web dashboard. It keeps a list of robots (a name and a URL each) in the browser and opens a WebSocket to the active one, for the camera and for events. The page needs no server of its own; you choose the backend URL in the browser. Code: [`frontend/lib/api.ts:160-164`](https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L160-L164).
- <a id="robot-fleet"></a>**robot_fleet** manages many robots. Its orchestrator decides who does which goal and when; each robot decides how. Code: [`robot_fleet/orchestrator.py:1-5`](https://github.com/mtbui2010/robot_fleet/blob/4c8807f60faceadabda49ce884debe3e90aa20c5/robot_fleet/orchestrator.py#L1-L5). Start: `python -m robot_fleet serve --config fleet.yaml --port 8100` (default port 8100).
- <a id="robot-teleop"></a>**robot_teleop** drives a robot arm and gripper with a SpaceMouse to make recorded data. Its input devices turn a device into `sensor_msgs/Joy` on `/joy`. The brain lists a teleop function and can switch it on; switching on needs `confirm: true` ([`api/teleop.py:34-35`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/api/teleop.py#L34-L35)). Code: [`core/teleop.py:1-8`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/core/teleop.py#L1-L8).

Code: [`robotapp/frontend/lib/api.ts:160-164`](https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L160-L164)

### BRAIN {#brain}

In the body: the [Brain](body.md#brain), the [Nerves](body.md#nerves) and, with the AI servers, [Understanding](body.md#understanding).

`robot_agent` is the robot-agnostic core: it understands a request, asks a planner (`embodiplan`) for steps, checks them, runs them through the robot's skills and writes a record. It has no entry point of its own. A robot repo starts it by calling `create_app(robot_pkg=...)`, which loads that robot's package, so one core serves any robot. Input: a request over HTTP or WebSocket. Output: skill calls, events, and a replayable record. The brain never imports a robot by name: rule 1 of its `CLAUDE.md` forbids it and `tools/lint_arch.py` checks it.

Real code, `create_app` of the brain ([`app_factory.py:50-66`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/app_factory.py#L50-L66)):

```python
def create_app(robot_pkg: str,
               data_dir: Optional[Path] = None,
               config_dir: Optional[Path] = None,
               location: Optional[str] = None) -> FastAPI:
    """Build a FastAPI app bound to `robot_pkg`. ..."""
    from .runtime import bootstrap
    agent_state = bootstrap(robot_pkg=robot_pkg, data_dir=data_dir)
    app.state.agent_state = agent_state
```

Code: [`robot_agent/app_factory.py:50-66`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/app_factory.py#L50-L66)

#### Plan, then gate {#brain-gate}

Before any motion, the plan is simulated as written on a copy of the world. Each step is checked by the shared action model; a critical problem goes back to the planner for a repair. This is the first safety layer; the body (below) is the last. Details: [Checks before motion](../concepts/checks-before-motion.md).

Code: [`core/planning/phases/gate.py:20-30`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/core/planning/phases/gate.py#L20-L30)

#### AI servers {#ai-servers}

In the body: [Understanding](body.md#understanding); `vlaserve` serves the [VLA skill](body.md#vla).

The brain calls programs that run on your own machine over HTTP: `visionserve` (vision models, default port 11435), `vlaserve` (a vision-language-action policy, default port 11450), and Ollama and Whisper (language and speech). Each is a server pool in `connect/pool.py`: a failed server is skipped for 60 seconds and the next one is tried ([`pool.py:164-167`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/connect/pool.py#L164-L167)). The `vlaserve` default port is in code: `DEFAULT_PORT = 11450` ([`vlaserve/cli.py:23`](https://github.com/mtbui2010/vlaserve/blob/8e235ba33cbbb503d2deacc9f350f679d2a8f708/vlaserve/cli.py#L23)). The `visionserve` port 11435 appears in its client code (`internal/cli/check.go:32`); no single line was pinned for it, so its block has no badge.

Code: [`robot_agent/connect/pool.py:161-170`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/connect/pool.py#L161-L170)

### ROBOT REPOS {#robot-repos}

In the body: the [Skills](body.md#skills), the [VLA skills](body.md#vla) and part of the [Practice room](body.md#practice).

A robot repo is the robot as software: its skills (`def skill(node, **params) -> dict`), its manifest, its adapter, its site configs, and, now, its simulation and its containers. It starts the brain with two lines. Three exist:

- **kcare_robot**: the real KCare mobile manipulator, plus its simulation part (`sim/`: MuJoCo house, Isaac, symbolic). See [kcare_robot](../repos/kcare-robot.md).
- **aiworker_robot**: the ROBOTIS AI Worker FFW-BG2: a MuJoCo sim with three workshop scenes, 16 skills for it and an API for the brain. Isaac is a view only. No real-robot launcher. See [aiworker_robot](../repos/aiworker-robot.md).
- **symbolic_robot**: a fast symbolic world and planner benchmark. See [symbolic_robot](../repos/symbolic-robot.md).

Real code, the whole of `kcare_robot/main.py` that matters ([`main.py:18-29`](https://github.com/mtbui2010/kcare_robot/blob/6706828465f2/kcare_robot/main.py#L18-L29)):

```python
from pathlib import Path

from robot_agent import create_app

CONFIG_DIR = Path(__file__).parent / 'configs'

app = create_app(robot_pkg='kcare_robot', config_dir=CONFIG_DIR)
```

Code: [`kcare_robot/main.py:18-29`](https://github.com/mtbui2010/kcare_robot/blob/6706828465f2/kcare_robot/main.py#L18-L29)

### BODY {#body}

In the body: the [Body frame](body.md#body). The reflexes described below are used by simulation code and tests; they are **not** in the real robot's path today.

[`robot_body`](../repos/robot-body.md) is what a robot has in common whether it is simulated or real. It holds the **RobotProfile** (the robot as data, every value labelled `sourced` with a reference or `assumed` with a note), **one backend interface** (MuJoCo, Isaac, symbolic, fake; and for a real robot a `HardwareBackend` with an injected `Transport`), the **sim-service core**, the **ports registry** and **`mk/robot.mk`**, the shared `make run` dispatch. The brain commands; the body knows nothing about the brain and clips every target to the profile limits, and a missing limit means refuse. The real-robot backend starts disarmed, has a watchdog and a latched emergency stop.

Real code, one step of the sim-service core: command in, clip, step, state out ([`service/core.py:20-33`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/service/core.py#L20-L33)):

```python
def tick(self, dt, publish=True):
    """Apply the newest command, advance the sim, publish the state (unless told not to);
    returns seconds moved."""
    self.apply_command()
    advanced = self._backend.step(dt)  # a fixed-step engine may advance less than dt
    if self._motion is not None:  # goals follow their curve with the time really advanced
        self._advance_goals(advanced)
    if publish:  # the loop publishes at the state rate, not at every physics step
        self.publish_state()
```

Code: [`robot_body/service/core.py:20-33`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/service/core.py#L20-L33) and the real-robot clip [`backend/hardware.py:105-131`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L105-L131).

!!! warning "How far the robot repos use the body today (not checked end to end)"
    In the files read for this page, the robot repos use `robot_body` for `mk/robot.mk` and the ports registry. `kcare_robot` routes the house joints through the body's service core only with `HOUSE_CORE=1`, which is off by default (`sim/scripts/house_bridge.py:80`, local main). The scene server of `aiworker_robot` also moves its simulated robot through `robot_body` (local `main`, not yet on GitHub). No real `Transport` exists yet, so the real-robot path of `HardwareBackend` has no launcher. The links to `robot_body` on this page point at `main`, not at a pinned commit.

### WORLD {#world}

In the body: what the [Eyes](body.md#eyes) see, and the [Practice room](body.md#practice) when it is simulated.

Where motion really happens: the real robot over ROS 2, or a simulation engine (MuJoCo, Isaac, a symbolic world). The brain does not know which. The ROS types stay below the `connect/` folder, and skills use the brain's own bus port (`robot_agent.contract.bus`, rule 16 of its `CLAUDE.md`). Nothing here has a code badge: it is outside these repos.

## Level 1: three questions, three pictures

### 1. Who talks to the brain? {#q-who}

<!-- fig:who -->
<figure class="fd-fig" id="fig-who"><svg class="fd" role="img" aria-label="Who talks to the brain. Dashed arrows are links that are not plain HTTP." width="439" height="286" viewBox="0 0 439 286"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">PEOPLE</text><text class="hd" x="158" y="20">BRAIN</text><text class="hd" x="302" y="20">AI SERVERS</text><path class="edge" d="M114,68.0 C136.0,68.0 136.0,156.0 158,156.0" marker-end="url(#arr)"/><rect class="lbg" x="120.6" y="103.0" width="30.8" height="16" rx="3"/><text class="lab" x="136.0" y="115.0" text-anchor="middle">HTTP</text><path class="edge" d="M114,156.0 C136.0,156.0 136.0,156.0 158,156.0" marker-end="url(#arr)"/><rect class="lbg" x="117.5" y="147.0" width="37.0" height="16" rx="3"/><text class="lab" x="136.0" y="159.0" text-anchor="middle">goals</text><path class="edge dash" d="M114,244.0 C136.0,244.0 136.0,156.0 158,156.0" marker-end="url(#arr)"/><rect class="lbg" x="123.7" y="191.0" width="24.6" height="16" rx="3"/><text class="lab" x="136.0" y="203.0" text-anchor="middle">ROS</text><path class="edge" d="M258,156.0 C280.0,156.0 280.0,68.0 302,68.0" marker-end="url(#arr)"/><rect class="lbg" x="264.6" y="103.0" width="30.8" height="16" rx="3"/><text class="lab" x="280.0" y="115.0" text-anchor="middle">HTTP</text><path class="edge dash" d="M258,156.0 C280.0,156.0 280.0,156.0 302,156.0" marker-end="url(#arr)"/><rect class="lbg" x="267.7" y="147.0" width="24.6" height="16" rx="3"/><text class="lab" x="280.0" y="159.0" text-anchor="middle">VLA</text><path class="edge" d="M258,156.0 C280.0,156.0 280.0,244.0 302,244.0" marker-end="url(#arr)"/><rect class="lbg" x="264.6" y="191.0" width="30.8" height="16" rx="3"/><text class="lab" x="280.0" y="203.0" text-anchor="middle">HTTP</text><a class="blk" href="#robotapp"><title>robotapp: details</title><rect class="nb " x="10" y="46.0" width="104" height="44" rx="6"/><text class="t" x="62.0" y="65.0" text-anchor="middle">robotapp</text><text class="s" x="62.0" y="80.0" text-anchor="middle">dashboard</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L160-L164" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="100" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#robot-fleet"><title>robot_fleet: details</title><rect class="nb " x="10" y="134.0" width="104" height="44" rx="6"/><text class="t" x="62.0" y="153.0" text-anchor="middle">robot_fleet</text><text class="s" x="62.0" y="168.0" text-anchor="middle">many robots</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_fleet/blob/4c8807f60faceadabda49ce884debe3e90aa20c5/robot_fleet/orchestrator.py#L1-L5" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="126.0" width="28" height="15" rx="3"/><text class="ct" x="100" y="138.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#robot-teleop"><title>robot_teleop: details</title><rect class="nb " x="10" y="222.0" width="104" height="44" rx="6"/><text class="t" x="62.0" y="241.0" text-anchor="middle">robot_teleop</text><text class="s" x="62.0" y="256.0" text-anchor="middle">SpaceMouse</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/core/teleop.py#L1-L8" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="214.0" width="28" height="15" rx="3"/><text class="ct" x="100" y="226.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#brain"><title>robot_agent: details</title><rect class="nb new" x="158" y="126.5" width="100" height="59" rx="6"/><text class="t" x="208.0" y="145.5" text-anchor="middle">robot_agent</text><text class="s" x="208.0" y="160.5" text-anchor="middle">one HTTP API</text><text class="s" x="208.0" y="175.5" text-anchor="middle">per robot</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/connect/pool.py#L161-L170" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="230" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="244" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#ai-servers"><title>visionserve: details</title><rect class="nb " x="302" y="46.0" width="127" height="44" rx="6"/><text class="t" x="365.5" y="65.0" text-anchor="middle">visionserve</text><text class="s" x="365.5" y="80.0" text-anchor="middle">port 11435</text></a><a class="blk" href="#ai-servers"><title>vlaserve: details</title><rect class="nb " x="302" y="134.0" width="127" height="44" rx="6"/><text class="t" x="365.5" y="153.0" text-anchor="middle">vlaserve</text><text class="s" x="365.5" y="168.0" text-anchor="middle">port 11450</text></a><a class="cb-link" href="https://github.com/mtbui2010/vlaserve/blob/8e235ba33cbbb503d2deacc9f350f679d2a8f708/vlaserve/cli.py#L23" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="401" y="126.0" width="28" height="15" rx="3"/><text class="ct" x="415" y="138.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#ai-servers"><title>Ollama, Whisper: details</title><rect class="nb " x="302" y="222.0" width="127" height="44" rx="6"/><text class="t" x="365.5" y="241.0" text-anchor="middle">Ollama, Whisper</text><text class="s" x="365.5" y="256.0" text-anchor="middle">language, speech</text></a></svg><figcaption>Who talks to the brain. Dashed arrows are links that are not plain HTTP.</figcaption></figure>
<!-- /fig:who -->

Above: people on the left, AI servers on the right. A dashboard and a fleet manager reach the brain over HTTP and WebSocket; a teleop node reaches it over ROS topics. Sections: [robotapp](#robotapp), [robot_fleet](#robot-fleet), [robot_teleop](#robot-teleop), [BRAIN](#brain), [AI servers](#ai-servers).

### 2. How does a sentence go down to the robot? {#q-down}

<!-- fig:down -->
<figure class="fd-fig" id="fig-down"><svg class="fd" role="img" aria-label="One sentence on its way down to the robot. The body block is not in the real robot's path yet." width="749" height="110" viewBox="0 0 749 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">YOU</text><text class="hd" x="154" y="20">BRAIN</text><text class="hd" x="325" y="20">ROBOT REPO</text><text class="hd" x="488" y="20">BODY</text><text class="hd" x="639" y="20">WORLD</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="116.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">text</text><path class="edge" d="M281,68.0 C303.0,68.0 303.0,68.0 325,68.0" marker-end="url(#arr)"/><rect class="lbg" x="284.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="303.0" y="71.0" text-anchor="middle">steps</text><path class="edge" d="M444,68.0 C466.0,68.0 466.0,68.0 488,68.0" marker-end="url(#arr)"/><rect class="lbg" x="441.3" y="59.0" width="49.4" height="16" rx="3"/><text class="lab" x="466.0" y="71.0" text-anchor="middle">targets</text><path class="edge" d="M595,68.0 C617.0,68.0 617.0,68.0 639,68.0" marker-end="url(#arr)"/><rect class="lbg" x="592.3" y="59.0" width="49.4" height="16" rx="3"/><text class="lab" x="617.0" y="71.0" text-anchor="middle">clipped</text><a class="blk" href="#robotapp"><title>robotapp: details</title><rect class="nb " x="10" y="46.0" width="100" height="44" rx="6"/><text class="t" x="60.0" y="65.0" text-anchor="middle">robotapp</text><text class="s" x="60.0" y="80.0" text-anchor="middle">one sentence</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L861" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="82" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="96" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#brain-gate"><title>plan, then gate: details</title><rect class="nb new" x="154" y="38.5" width="127" height="59" rx="6"/><text class="t" x="217.5" y="57.5" text-anchor="middle">plan, then gate</text><text class="s" x="217.5" y="72.5" text-anchor="middle">embodiplan plans</text><text class="s" x="217.5" y="87.5" text-anchor="middle">plan checked</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/core/planning/phases/gate.py#L20-L30" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="253" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="267" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#robot-repos"><title>adapter, skill: details</title><rect class="nb " x="325" y="38.5" width="119" height="59" rx="6"/><text class="t" x="384.5" y="57.5" text-anchor="middle">adapter, skill</text><text class="s" x="384.5" y="72.5" text-anchor="middle">step becomes a</text><text class="s" x="384.5" y="87.5" text-anchor="middle">skill call</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/6706828465f2/kcare_robot/configs/adapter.py#L224-L225" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="416" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="430" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#body"><title>clip: details</title><rect class="nb " x="488" y="38.5" width="107" height="59" rx="6"/><text class="t" x="541.5" y="57.5" text-anchor="middle">clip</text><text class="s" x="541.5" y="72.5" text-anchor="middle">profile limits</text><text class="s" x="541.5" y="87.5" text-anchor="middle">watchdog, estop</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L105-L131" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="567" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="581" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#world"><title>the world: details</title><rect class="nb " x="639" y="46.0" width="100" height="44" rx="6"/><text class="t" x="689.0" y="65.0" text-anchor="middle">the world</text><text class="s" x="689.0" y="80.0" text-anchor="middle">robot or sim</text></a></svg><figcaption>One sentence on its way down to the robot. The body block is not in the real robot's path yet.</figcaption></figure>
<!-- /fig:down -->

"Bring the apple to the table" is typed in the dashboard. The brain understands it, asks the planner for steps, and checks them (the [gate](#brain-gate)). The robot repo's adapter turns each step into a skill call. The picture shows the intended path: the body clips the skill's targets to the profile. Today that clip is used by simulation code and tests only; on the real robot the skill's targets go to the robot's own drivers ([Body frame](body.md#body)).

### 3. What does `make run` do? {#make-run}

<!-- fig:makerun -->
<figure class="fd-fig" id="fig-makerun"><svg class="fd" role="img" aria-label="What &lt;code&gt;make run SIM=mujoco&lt;/code&gt; does, in order. Without &lt;code&gt;SIM&lt;/code&gt; it stops at the second block." width="770" height="198" viewBox="0 0 770 198"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">COMMAND</text><text class="hd" x="174" y="20">DISPATCH</text><text class="hd" x="332" y="20">PORTS</text><text class="hd" x="490" y="20">STOP OLD</text><text class="hd" x="634" y="20">START</text><path class="edge" d="M130,68.0 C152.0,68.0 152.0,68.0 174,68.0" marker-end="url(#arr)"/><rect class="lbg" x="136.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="152.0" y="71.0" text-anchor="middle">goal</text><path class="edge" d="M231.0,97.5 L231.0,126.5" marker-end="url(#arr)"/><rect class="lbg" x="213.4" y="103.0" width="43.2" height="16" rx="3"/><text class="lab" x="235.0" y="115.0" text-anchor="middle">no SIM</text><path class="edge" d="M288,68.0 C310.0,68.0 310.0,68.0 332,68.0" marker-end="url(#arr)"/><rect class="lbg" x="291.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="310.0" y="71.0" text-anchor="middle">valid</text><path class="edge" d="M446,68.0 C468.0,68.0 468.0,68.0 490,68.0" marker-end="url(#arr)"/><rect class="lbg" x="452.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="468.0" y="71.0" text-anchor="middle">port</text><path class="edge" d="M590,68.0 C612.0,68.0 612.0,68.0 634,68.0" marker-end="url(#arr)"/><rect class="lbg" x="596.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="612.0" y="71.0" text-anchor="middle">free</text><a class="blk" href="#make-run"><title>make run: details</title><rect class="nb " x="10" y="38.5" width="120" height="59" rx="6"/><text class="t" x="70.0" y="57.5" text-anchor="middle">make run</text><text class="s" x="70.0" y="72.5" text-anchor="middle">SIM=mujoco</text><text class="s" x="70.0" y="87.5" text-anchor="middle">ROS_DISTRO=humble</text></a><a class="blk" href="#mk-dispatch"><title>robot.mk: details</title><rect class="nb new" x="174" y="38.5" width="114" height="59" rx="6"/><text class="t" x="231.0" y="57.5" text-anchor="middle">robot.mk</text><text class="s" x="231.0" y="72.5" text-anchor="middle">checks SIM and</text><text class="s" x="231.0" y="87.5" text-anchor="middle">ROS_DISTRO</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/mk/robot.mk#L23-L49" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="260" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="274" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mk-dispatch"><title>no SIM: details</title><rect class="nb stop" x="174" y="126.5" width="114" height="59" rx="6"/><text class="t" x="231.0" y="145.5" text-anchor="middle">no SIM</text><text class="s" x="231.0" y="160.5" text-anchor="middle">refused, nothing</text><text class="s" x="231.0" y="175.5" text-anchor="middle">runs</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/mk/robot.mk#L41-L44" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="260" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="274" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mk-ports"><title>ports show: details</title><rect class="nb " x="332" y="38.5" width="114" height="59" rx="6"/><text class="t" x="389.0" y="57.5" text-anchor="middle">ports show</text><text class="s" x="389.0" y="72.5" text-anchor="middle">slot gives API</text><text class="s" x="389.0" y="87.5" text-anchor="middle">port, ROS domain</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/slots.py#L22-L36" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="418" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="432" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mk-terminate"><title>terminate: details</title><rect class="nb " x="490" y="38.5" width="100" height="59" rx="6"/><text class="t" x="540.0" y="57.5" text-anchor="middle">terminate</text><text class="s" x="540.0" y="72.5" text-anchor="middle">only our own</text><text class="s" x="540.0" y="87.5" text-anchor="middle">process</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/owner.py#L11-L28" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="562" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="576" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mk-start"><title>ensure, start: details</title><rect class="nb " x="634" y="38.5" width="126" height="59" rx="6"/><text class="t" x="697.0" y="57.5" text-anchor="middle">ensure, start</text><text class="s" x="697.0" y="72.5" text-anchor="middle">container up, then</text><text class="s" x="697.0" y="87.5" text-anchor="middle">SIM_CMD in it</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/main/mk/sim_ctl.mk#L30-L42" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="732" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="746" y="42.5" text-anchor="middle">&lt;/&gt;</text></a></svg><figcaption>What <code>make run SIM=mujoco</code> does, in order. Without <code>SIM</code> it stops at the second block.</figcaption></figure>
<!-- /fig:makerun -->

Every robot repo answers to the same four commands: `make run`, `terminate`, `status`, `logs`. The shared part is `mk/robot.mk` of `robot_body`, included by the robot repo's Makefile. Without `SIM=` the command means the **real robot**; the simulator starts only with `SIM=mujoco|issac|symbolic` or `make sim`. `ROS_DISTRO` alone never starts a sim.

#### 1. Dispatch {#mk-dispatch}

`robot.mk` first checks the mode. A wrong `SIM` stops every goal; a wrong `ROS_DISTRO` stops a sim goal. With no `SIM`, a repo without a real launcher stops before any recipe: no docker, no port tool, no kill. Real output, captured on 2026-12-03 in `aiworker_robot` (`make -n`, nothing was started):

```text
$ make -n run
robot_body/mk/robot.mk:43: *** real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac> or make sim.  Stop.
$ make -n run SIM=bogus
robot_body/mk/robot.mk:35: *** unknown SIM=bogus: valid: mujoco issac.  Stop.
```

Code: [`mk/robot.mk:23-49`](https://github.com/mtbui2010/robot_body/blob/main/mk/robot.mk#L23-L49)

#### 2. Ports {#mk-ports}

One slot per robot, one offset per ROS distro, one offset per sim mode. The real robot is `8200 + 10*slot`; a sim API is `8201 + 10*slot + mode` (mujoco 0, issac 1, symbolic 2). Real output of the registry, captured on 2026-12-03:

```text
$ python -m robot_body.ports show --slot 0 --distro humble --mode mujoco
real=8200 api=8201 proof=8101 scene=9001 ros_domain=31 proof_domain=41
$ python -m robot_body.ports show --slot 1 --distro jazzy --mode issac --json
{"api": 8212, "proof": 8112, "proof_domain": 62, "real": 8210, "ros_domain": 52, "scene": 9012}
```

Slot 0 is `kcare_robot` (real 8200, sim 8201 mujoco, 8202 issac, 8203 symbolic); slot 1 is `aiworker_robot` (8210 real; 8211 mujoco, 8212 issac). Source of the formula: [`ports/slots.py:22-36`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/slots.py#L22-L36).

Code: [`robot_body/ports/slots.py:22-36`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/slots.py#L22-L36)

#### 3. Terminate, ours only {#mk-terminate}

Before a start, the old sim on the API port is stopped, but only if it is ours. The decision is a pure function: the process must carry our marker (`ROBOT_BODY_SIM=<robot>-<distro>`) and a per-launch secret token; a foreign process on the port is reported `refused` and never touched. This is why `make run SIM=...` cannot kill the real robot's API on 8200.

Code: [`robot_body/ports/owner.py:11-28`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/owner.py#L11-L28)

#### 4. Ensure, then start {#mk-start}

`ensure` checks the container is running (the robot repo brings it up, not the body). `start` runs the mode's command inside it with the marker and the ROS domain. The order is fixed, so `make -j` cannot start a sim before the port is cleared. A dry run of the real `aiworker_robot` recipe (`DOCKER=echo make -n run SIM=mujoco`, 2026-12-03) ends with the line below. It was captured before motion became the default; the current recipe also passes `MOTION=1` (read from `mk/mujoco.mk`, not re-run):

```text
echo exec -w /sim -e SCENE=workbench_pick_place -e ROBOT=ffw_bg2 -e PORT=8211 -e SCENE_PORT=9011 -e ROS_DISTRO=humble -e ROS_DOMAIN_ID=51 aiworker_humble bash scripts/run_scene.sh start
```

The container steps and `make run` inside a container were **not run** (no docker on the machine that wrote this page).

Code: [`mk/sim_ctl.mk:30-42`](https://github.com/mtbui2010/robot_body/blob/main/mk/sim_ctl.mk#L30-L42)

## Level 2: inside one repo

Each repo's inside is on its own page: [Architecture](architecture.md) for `robot_agent`, [robotapp](../repos/robotapp.md), [embodiplan](../repos/embodiplan.md), [kcare_robot](../repos/kcare-robot.md), [aiworker_robot](../repos/aiworker-robot.md), [robot_body](../repos/robot-body.md) and [symbolic_robot](../repos/symbolic-robot.md). `visionserve` and `vlaserve` have their own sites (not checked). `robot_teleop` and `robot_fleet` have no page on this site.

## Why it is convenient, with evidence you can look at

Each point is a design choice found in the repos' files. It is not measured and not compared with another framework. "Looked at" means the picture or output was captured by running the code; "to capture" means there is no real picture yet and none is drawn.

| # | Convenience | What backs it | Real picture or output |
|---|---|---|---|
| 1 | Add a robot without editing the core | `CLAUDE.md` rules 1 and 14 forbid robot names in the core ([`CLAUDE.md:8`, `:21`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/CLAUDE.md#L8)); `tools/lint_arch.py` enforces it | To capture: the lint failing on an added robot name |
| 2 | A dashboard you do not have to build | robotapp is a static page; the list of robots is kept in the browser ([`api.ts:8-25`](https://github.com/mtbui2010/robotapp/blob/cfa0b3e610842/frontend/lib/api.ts#L8-L25)) | Looked at: the picture below |
| 3 | Try it with no robot and no ROS | `ROBOT_AGENT_ROS=off` ([`runtime.py:141-149`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/runtime.py#L141-L149)) | Looked at: the real output on [Run the whole system, set-up A](run-the-system.md#a-fully-offline-with-the-hubs-fake-robot) |
| 4 | Real and simulated robot share one set of commands | one `mk/robot.mk`: `make run` is the real robot, `make run SIM=<mode>` a sim ([`robot.mk:23-49`](https://github.com/mtbui2010/robot_body/blob/main/mk/robot.mk#L23-L49)) | Looked at: the `make -n` output in [level 1, picture 3](#mk-dispatch) |
| 5 | Change the planner or the language model | `embodiplan` has eleven planning algorithms behind one call ([`README.md:19`](https://github.com/mtbui2010/embodiplan/blob/7ad4ae2e39807ece40706362af0b5a4af87ba1dc/README.md#L19)) | To capture: one task, two backends |
| 6 | The plan is checked before the robot moves | the gate in the brain ([`gate.py:20-30`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/core/planning/phases/gate.py#L20-L30), [Checks before motion](../concepts/checks-before-motion.md)) | Looked at: the gate, a failed step and a replan in the real output on [set-up A](run-the-system.md#a-fully-offline-with-the-hubs-fake-robot) |
| 7 | AI servers run on your machine, with a fallback | `connect/pool.py` tries the next server and waits before retrying a failed one ([`pool.py:164-167`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/connect/pool.py#L164-L167)) | To capture: a server card marked failed with the fallback in use |
| 8 | Settings per site, in one place | a skill setting is read from a per-site override file first, then the robot's defaults ([`skill_configs.py:3-6`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/skill_configs.py#L3-L6)) | To capture: two sites, one skill |
| 9 | Hand control has a safety latch | switching teleop on needs `confirm: true`, and is refused while a run is in flight ([`api/teleop.py:33-39`](https://github.com/mtbui2010/robot_agent/blob/047f9737cc21/robot_agent/api/teleop.py#L33-L39)) | To capture: needs the robot or a stand-in node |
| 10 | A new controller is one small node | an input device only has to publish `sensor_msgs/Joy` ([`devices/__init__.py:1`](https://github.com/mtbui2010/robot_teleop/blob/dbbc448ef97429240109a0d19382fe390246de8c/robot_teleop/devices/__init__.py#L1)) | To capture: `--raw` output of the keyboard device |
| 11 | Many robots from one place | the fleet orchestrator decides who and when, each robot decides how ([`orchestrator.py:1-5`](https://github.com/mtbui2010/robot_fleet/blob/4c8807f60faceadabda49ce884debe3e90aa20c5/robot_fleet/orchestrator.py#L1-L5)) | To capture: two or three symbolic robots in the fleet page |
| 12 | The body's safety clip does not depend on the brain (not yet in the real robot's path) | the body clips every target to the profile and refuses a missing limit; the real backend starts disarmed ([`hardware.py:105-131`](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L105-L131)) | Looked at: `python -m robot_body.profile check` on the two real profiles, 2026-12-03: `ok aiworker: 19 joints`, `ok kcare: 11 joints` (see [robot_body](../repos/robot-body.md)) |

### Point 2: the dashboard on a simulated house

![The robotapp dashboard connected to a robot_agent backend that serves a simulated MuJoCo house: head and arm cameras, an overview camera and a top-down map, in a grid of two columns](../assets/img/dashboard-overview.png)

Captured on 2026-12-02 with headless Chrome. The page is a `robotapp` development server on port 3100; its backend is a `robot_agent` that was already running on `localhost:8001` and serving the simulated house (before the repo merge: that house is now the simulation part of `kcare_robot`, and the ports follow the new scheme above). The four tiles are `head_rgb`, `arm_rgb`, `sim_overview` and `sim_topdown`. Nothing was typed or clicked. The robot is simulated: this is not a picture of the real robot.

## What is not done yet

- Pictures marked "to capture" in the table. Points 9 and 10 need the real robot or a stand-in node.
- A level-1 picture for hand-recorded data with robot_teleop, one for the VLA path with vlaserve, and one for many robots with robot_fleet.
- Whether every robot repo is fully wired to `robot_body` (see the warning in [BODY](#body)), and `make run` inside a container: not run.
- The code links to `robot_body` point at `main`; their line numbers were not checked again.

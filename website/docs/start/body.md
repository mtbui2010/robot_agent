---
hide:
  - navigation
sources: [robot_agent:robot_agent/api/agent.py, robot_agent:robot_agent/api/skills.py, robot_agent:robot_agent/core/unified_agent.py, robot_agent:robot_agent/core/planning/planner_names.py, robot_agent:robot_agent/core/planning/assist_loop.py, robot_agent:robot_agent/core/planning/loop.py, robot_agent:robot_agent/core/planning/phases/execute.py, robot_agent:robot_agent/core/tts.py, robot_agent:robot_agent/connect/stt/__init__.py, robot_agent:robot_agent/connect/pool.py, robot_agent:robot_agent/connect/ros/node.py, robot_agent:robot_agent/connect/bus_factory.py, robot_agent:robot_agent/api/recordings.py, robotapp:frontend/lib/api.ts, robotapp:frontend/lib/hriVoice.ts, robotapp:frontend/components/ButtonPanel.tsx, robotapp:frontend/components/MapPanel.tsx, kcare_robot:kcare_robot/configs/skills_config.py, kcare_robot:kcare_robot/skills/, kcare_robot:kcare_robot/configs/tasks.py, kcare_robot:sim/scripts/house_bridge.py, kcare_robot:sim/scripts/vla_pick_node.py, aiworker_robot:aiworker_robot/configs/skills_config.py, robot_body:robot_body/backend/hardware.py, robot_body:robot_body/backend/transport.py, robot_teleop:docs/raw_data.md, vlaserve:vlaserve/server.py, symbolic_robot:README.md, robot_fleet:robot_fleet/orchestrator.py]
verified_at: {robot_agent: c38f6b3, robotapp: fb9501f, kcare_robot: 4d8c55c, aiworker_robot: 701c456 (local main - not yet on GitHub), robot_body: 5e851f2, robot_teleop: dbbc448, vlaserve: 8e235ba, symbolic_robot: 5063ef8, robot_fleet: bbb9b80}
---
# The robot as a body

Many repos make up one robot system. This page compares them to a human body, so you can tell which repo does what. Read it first. Then read [the map of the repos](map.md), which shows the same system in technical words.

!!! abstract "In this page"
    - **One picture** of the body. Click a block to read about it. The `</>` badge opens its code on GitHub.
    - **One section per part**: what it does, what goes in and out, a real example, and the code.
    - **One request followed** from the senses to the body.
    - **Two ways to command** the robot: step by step, or autonomous.
    - **What is not true yet.** The comparison is a help, not a promise. Nothing here was run on a robot for this page: it is read from the code.

<!-- python3 website/tools/body_figures.py body --code -->
<figure style="overflow-x:auto"><svg class="fd" role="img" aria-label="The robot as a body" width="770" height="233.2" viewBox="0 0 770 233.2"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">SENSES</text><text class="hd" x="166" y="20">BRAIN</text><text class="hd" x="330" y="20">NERVES</text><text class="hd" x="488" y="20">SKILLS</text><text class="hd" x="646" y="20">BODY</text><path class="edge" d="M122,68.0 C144.0,68.0 144.0,68.0 166,68.0" marker-end="url(#arr)"/><rect class="lbg" x="128.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="144.0" y="71.0" text-anchor="middle">asks</text><path class="edge" d="M226.0,97.5 L226.0,154.2" marker-end="url(#arr)"/><rect class="lbg" x="202.2" y="116.85" width="55.6" height="16" rx="3"/><text class="lab" x="230.0" y="128.85" text-anchor="middle">consults</text><path class="edge" d="M286,68.0 C308.0,68.0 308.0,68.0 330,68.0" marker-end="url(#arr)"/><rect class="lbg" x="292.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="308.0" y="71.0" text-anchor="middle">send</text><path class="edge" d="M444,68.0 C466.0,68.0 466.0,68.0 488,68.0" marker-end="url(#arr)"/><rect class="lbg" x="453.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="466.0" y="71.0" text-anchor="middle">run</text><path class="edge" d="M545.0,97.5 L545.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="533.6" y="120.6" width="30.8" height="16" rx="3"/><text class="lab" x="549.0" y="132.6" text-anchor="middle">uses</text><path class="edge dash" d="M602,68.0 C624.0,68.0 624.0,68.0 646,68.0" marker-end="url(#arr)"/><rect class="lbg" x="611.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="624.0" y="71.0" text-anchor="middle">sim</text><path class="edge" d="M703.0,97.5 L703.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="694.7" y="120.6" width="24.6" height="16" rx="3"/><text class="lab" x="707.0" y="132.6" text-anchor="middle">has</text><a class="blk" href="#senses"><title>Senses, voice: details</title><rect class="nb " x="10" y="38.5" width="112" height="59" rx="6"/><text class="t" x="66.0" y="57.5" text-anchor="middle">Senses, voice</text><text class="s" x="66.0" y="72.5" text-anchor="middle">robotapp</text><text class="s" x="66.0" y="87.5" text-anchor="middle">talks to people</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/api.ts#L860-L862" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="94" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="108" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#brain"><title>Brain: details</title><rect class="nb " x="166" y="38.5" width="120" height="59" rx="6"/><text class="t" x="226.0" y="57.5" text-anchor="middle">Brain</text><text class="s" x="226.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="226.0" y="87.5" text-anchor="middle">commands</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/assist_loop.py#L386-L392" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="258" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="272" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#understanding"><title>Understanding: details</title><rect class="nb " x="166" y="154.2" width="120" height="74" rx="6"/><text class="t" x="226.0" y="173.2" text-anchor="middle">Understanding</text><text class="s" x="226.0" y="188.2" text-anchor="middle">embodiplan</text><text class="s" x="226.0" y="203.2" text-anchor="middle">vision, language,</text><text class="s" x="226.0" y="218.2" text-anchor="middle">speech servers</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/backends/pyplanner_sage.py#L222-L223" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="258" y="146.2" width="28" height="15" rx="3"/><text class="ct" x="272" y="158.2" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#nerves"><title>Nerves: details</title><rect class="nb " x="330" y="38.5" width="114" height="59" rx="6"/><text class="t" x="387.0" y="57.5" text-anchor="middle">Nerves</text><text class="s" x="387.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="387.0" y="87.5" text-anchor="middle">bus, connections</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/ros/node.py#L301-L320" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="416" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="430" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#skills"><title>Skills: details</title><rect class="nb " x="488" y="38.5" width="114" height="59" rx="6"/><text class="t" x="545.0" y="57.5" text-anchor="middle">Skills</text><text class="s" x="545.0" y="72.5" text-anchor="middle">kcare_robot</text><text class="s" x="545.0" y="87.5" text-anchor="middle">aiworker_robot</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/configs/skills_config.py#L6-L40" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="574" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="588" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#vla"><title>VLA skill: details</title><rect class="nb " x="488" y="161.7" width="114" height="59" rx="6"/><text class="t" x="545.0" y="180.7" text-anchor="middle">VLA skill</text><text class="s" x="545.0" y="195.7" text-anchor="middle">vlaserve</text><text class="s" x="545.0" y="210.7" text-anchor="middle">practised motion</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/pi05_act.py#L19-L22" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="574" y="153.7" width="28" height="15" rx="3"/><text class="ct" x="588" y="165.7" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#body"><title>Body frame: details</title><rect class="nb " x="646" y="38.5" width="114" height="59" rx="6"/><text class="t" x="703.0" y="57.5" text-anchor="middle">Body frame</text><text class="s" x="703.0" y="72.5" text-anchor="middle">robot_body</text><text class="s" x="703.0" y="87.5" text-anchor="middle">limits, reflexes</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L105-L131" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="732" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="746" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#eyes"><title>Eyes: details</title><rect class="nb " x="646" y="161.7" width="114" height="59" rx="6"/><text class="t" x="703.0" y="180.7" text-anchor="middle">Eyes</text><text class="s" x="703.0" y="195.7" text-anchor="middle">cameras and</text><text class="s" x="703.0" y="210.7" text-anchor="middle">sensors</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/_recognition_helpers.py#L52-L71" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="732" y="153.7" width="28" height="15" rx="3"/><text class="ct" x="746" y="165.7" text-anchor="middle">&lt;/&gt;</text></a></svg></figure>

The picture is simplified. In code, the brain calls a skill function directly, and the skill uses the nerves to reach the hardware. The dashed arrow means: today this link is used by simulation code, not by the real robot's skills (see [Body frame](#body)).

## The parts {#parts}

### Senses and voice {#senses}

<div class="part" markdown="1">

<figure class="part-fig" markdown="1">
<div markdown="1">
[![The robotapp dashboard: a chat window with the typed task, a plan list with two steps done and one running, and three simulated camera images](../assets/img/body-senses-dashboard-mock.jpg)](../assets/img/body-senses-dashboard-mock.jpg)
</div>
<figcaption markdown="1">Mocked dashboard, not a real run: a static build of the `robotapp` dashboard (exported 2026-12-05) with made-up events and camera stills from the simulation (aiworker_robot, 2026-12-04). No robot and no service was running.</figcaption>
</figure>

<div class="part-text" markdown="1">

This is how a person and the robot talk.

- **Does.** The dashboard `robotapp` takes your typed task, shows the plan and the steps, and shows the cameras. When the robot asks a question, you can answer by typing, by a button, or by voice.
- **In.** Text, clicks, and speech. For speech, the browser either recognises it itself, or records it and sends it to a speech-to-text server behind `robot_agent`.
- **Out.** A message to the brain over HTTP or WebSocket. Events come back, some with a sentence to say aloud.
- **Voice of the robot.** The browser can speak it. On the backend, text-to-speech uses gTTS, which needs the internet: [`core/tts.py`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/tts.py#L20-L38) for `GET /tts`, and [`utils.text2voice`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/utils.py#L110-L130) for the robot's speaker.
- **Example.** A run is one WebSocket: `new WebSocket(.../ws/agent)`.

Code: [`robotapp/frontend/lib/api.ts:860-862`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/api.ts#L860-L862), browser speech recognition [`hriVoice.ts:183-190`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/hriVoice.ts#L183-L190), recording for the server [`hriVoice.ts:293-300`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/hriVoice.ts#L293-L300), the receiving route [`api/agent.py:170`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/api/agent.py#L170). In the map: [PEOPLE](map.md#people).

</div>
</div>

### Brain {#brain}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:brain -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Brain: task in, skill calls out" width="429" height="110" viewBox="0 0 429 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">IN</text><text class="hd" x="155" y="20">BRAIN</text><text class="hd" x="319" y="20">OUT</text><path class="edge" d="M111,68.0 C133.0,68.0 133.0,68.0 155,68.0" marker-end="url(#arr)"/><rect class="lbg" x="117.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="133.0" y="71.0" text-anchor="middle">asks</text><path class="edge" d="M275,68.0 C297.0,68.0 297.0,68.0 319,68.0" marker-end="url(#arr)"/><rect class="lbg" x="278.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="297.0" y="71.0" text-anchor="middle">calls</text><a class="blk" href="#brain"><title>Task: details</title><rect class="nb " x="10" y="38.5" width="101" height="59" rx="6"/><text class="t" x="60.5" y="57.5" text-anchor="middle">Task</text><text class="s" x="60.5" y="72.5" text-anchor="middle">words from the</text><text class="s" x="60.5" y="87.5" text-anchor="middle">dashboard</text></a><a class="blk" href="#brain"><title>Brain loop: details</title><rect class="nb " x="155" y="38.5" width="120" height="59" rx="6"/><text class="t" x="215.0" y="57.5" text-anchor="middle">Brain loop</text><text class="s" x="215.0" y="72.5" text-anchor="middle">understand, plan,</text><text class="s" x="215.0" y="87.5" text-anchor="middle">execute, check</text></a><a class="blk" href="#brain"><title>Skill calls: details</title><rect class="nb " x="319" y="38.5" width="100" height="59" rx="6"/><text class="t" x="369.0" y="57.5" text-anchor="middle">Skill calls</text><text class="s" x="369.0" y="72.5" text-anchor="middle">events and a</text><text class="s" x="369.0" y="87.5" text-anchor="middle">run record</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robot_agent 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

The brain commands. It is the loop inside `robot_agent`.

- **Does.** Understands a task, asks a planner for steps, checks the plan, runs one step at a time, looks whether it worked, and corrects. It keeps a record of the run.
- **In.** A task in words, and the robot described as data (its manifest and adapter).
- **Out.** Skill calls, events for the dashboard, and a run record.
- **Example.** The autonomous loop runs four phases in this order: understand, plan, execute, final check.

```python
if (yield from self._understand_phase(r)):            # 1. understand + clarify
    return
if (yield from self._plan_phase(r)):                  # 2. the planner plans, the checker certifies
    return
if (yield from self._execute_phase(r)):               # 3. guard each step, recover, replan
    return
yield self._final_check(r)                            # 4. done only when the goals are seen to hold
```

Code: [`core/planning/assist_loop.py:386-392`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/assist_loop.py#L386-L392). In the map: [BRAIN](map.md#brain).

</div>
</div>

### Nerves {#nerves}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:nerves -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Nerves: skill request to hardware link" width="421" height="110" viewBox="0 0 421 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">IN</text><text class="hd" x="154" y="20">NERVES</text><text class="hd" x="299" y="20">OUT</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="113.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">sends</text><path class="edge" d="M255,68.0 C277.0,68.0 277.0,68.0 299,68.0" marker-end="url(#arr)"/><rect class="lbg" x="261.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="277.0" y="71.0" text-anchor="middle">goes</text><a class="blk" href="#nerves"><title>Skill: details</title><rect class="nb " x="10" y="38.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="57.5" text-anchor="middle">Skill</text><text class="s" x="60.0" y="72.5" text-anchor="middle">asks for a</text><text class="s" x="60.0" y="87.5" text-anchor="middle">device agent</text></a><a class="blk" href="#nerves"><title>Nerves: details</title><rect class="nb " x="154" y="38.5" width="101" height="59" rx="6"/><text class="t" x="204.5" y="57.5" text-anchor="middle">Nerves</text><text class="s" x="204.5" y="72.5" text-anchor="middle">device agents,</text><text class="s" x="204.5" y="87.5" text-anchor="middle">robot bus</text></a><a class="blk" href="#nerves"><title>Hardware link: details</title><rect class="nb " x="299" y="38.5" width="112" height="59" rx="6"/><text class="t" x="355.0" y="57.5" text-anchor="middle">Hardware link</text><text class="s" x="355.0" y="72.5" text-anchor="middle">ROS 2, HTTP,</text><text class="s" x="355.0" y="87.5" text-anchor="middle">WebSocket</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robot_agent 2026-12-03, kcare_robot 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

The nerves carry orders to the hardware and signals back.

- **Does.** `robot_agent/connect/` turns each named connection of a site into a **device agent**. A skill calls `node.agents['<name>']` and does not need to open any link itself. There is also a neutral **robot bus** (`robot_agent.contract.bus`) for cameras, joints, commands and controllers.
- **In.** A skill's request, in plain values.
- **Out.** A ROS 2 action, topic or service, or another kind of connection (HTTP, WebSocket, and more). Results and sensor values come back.
- **Example.** The base skill sends `node.agents['mobile_move'].send({'x': x, 'y': y, ...})`, which becomes a ROS 2 action goal.

Code: the skill side [`skills/mobile.py:34-41`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/mobile.py#L34-L41), the sending agent [`connect/ros/node.py:301-320`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/ros/node.py#L301-L320), the bus [`connect/bus_factory.py:41-59`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/bus_factory.py#L41-L59). In the map: [BRAIN](map.md#brain), [WORLD](map.md#world).

</div>
</div>

### Understanding {#understanding}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:understanding -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Understanding: words and pictures to advice" width="436" height="110" viewBox="0 0 436 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">ASKS</text><text class="hd" x="168" y="20">HELPERS</text><text class="hd" x="326" y="20">ANSWERS</text><path class="edge" d="M124,68.0 C146.0,68.0 146.0,68.0 168,68.0" marker-end="url(#arr)"/><rect class="lbg" x="133.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="146.0" y="71.0" text-anchor="middle">ask</text><path class="edge" d="M282,68.0 C304.0,68.0 304.0,68.0 326,68.0" marker-end="url(#arr)"/><rect class="lbg" x="282.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="304.0" y="71.0" text-anchor="middle">advise</text><a class="blk" href="#understanding"><title>Brain, skills: details</title><rect class="nb " x="10" y="38.5" width="114" height="59" rx="6"/><text class="t" x="67.0" y="57.5" text-anchor="middle">Brain, skills</text><text class="s" x="67.0" y="72.5" text-anchor="middle">words, pictures,</text><text class="s" x="67.0" y="87.5" text-anchor="middle">sound</text></a><a class="blk" href="#understanding"><title>Helpers: details</title><rect class="nb " x="168" y="38.5" width="114" height="59" rx="6"/><text class="t" x="225.0" y="57.5" text-anchor="middle">Helpers</text><text class="s" x="225.0" y="72.5" text-anchor="middle">embodiplan, LLM,</text><text class="s" x="225.0" y="87.5" text-anchor="middle">visionserve, STT</text></a><a class="blk" href="#understanding"><title>Advice: details</title><rect class="nb " x="326" y="38.5" width="100" height="59" rx="6"/><text class="t" x="376.0" y="57.5" text-anchor="middle">Advice</text><text class="s" x="376.0" y="72.5" text-anchor="middle">goals, steps,</text><text class="s" x="376.0" y="87.5" text-anchor="middle">boxes, text</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robot_agent 2026-12-03, kcare_robot 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

These are the helpers that make sense of words and pictures. They advise. They do not move the robot.

| Helper | What it is for | Who calls it | Where in code |
|---|---|---|---|
| `embodiplan` | A planner library (a Python package, not a server) | The brain | [`backends/pyplanner_sage.py:222-223`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/backends/pyplanner_sage.py#L222-L223) |
| Ollama, or a cloud model | The language and vision-language model (LLM, VLM). Ollama's default address is port 11434 on the same machine | The brain, and skills | [`connect/llm/llama.py:5`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/llm/llama.py#L5), [`connect/pool.py:24`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/pool.py#L24) |
| `visionserve` | Vision models: finding objects in a picture, and more. Default port 11435 | The robot's skills | [`_recognition_helpers.py:557-563`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/_recognition_helpers.py#L557-L563) |
| `speaches` (or another Whisper server) | Speech to text. It is **not** the robot's voice: that is gTTS, see [Senses](#senses) | The brain | [`connect/stt/__init__.py:1-17`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/stt/__init__.py#L1-L17) |

- **In.** Text, a picture, or recorded sound.
- **Out.** Goals, a list of steps, detected objects, or a transcript.
- **Example.** The kcare `find` skill sends a head camera picture and the words to look for to `visionserve`, and gets boxes back.

Code: [`backends/pyplanner_sage.py:222-223`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/backends/pyplanner_sage.py#L222-L223). In the map: [AI servers](map.md#ai-servers). The VLA server is a part of its own: [VLA skill](#vla).

</div>
</div>

### Body frame {#body}

<div class="part" markdown="1">

<figure class="part-fig" markdown="1">
<div markdown="1">
[![The simulated aiworker robot in MuJoCo: a torso on a lift column with two arms and grippers, standing at a workbench](../assets/img/body-frame-aiworker-scene.jpg)](../assets/img/body-frame-aiworker-scene.jpg)
</div>
<figcaption markdown="1">Real image from the simulation (aiworker_robot, MuJoCo, 2026-12-04): a robot frame with a lift column and two arms. A simulation, not a real robot. It shows a frame, not that `robot_body` guards it (see the warning above).</figcaption>
</figure>

<div class="part-text" markdown="1">

The frame holds the limits and the reflexes. It is the repo `robot_body`.

- **Does.** Describes a robot as data (joints and limits), offers one interface to a simulator or to hardware, and clips every target to the limits. Its hardware backend starts disarmed, disarms when the link goes silent (a watchdog), and latches an emergency stop.
- **In.** Joint targets.
- **Out.** Clipped targets sent on, or a refusal. Joint states back.
- **Example.** `set_joint_targets` refuses while the emergency stop is latched or while disarmed. Otherwise it clips, and only then sends.
- **Be careful.** `robot_body` is used by simulation code and by tests. No skill of `kcare_robot`'s real robot package imports it, and the repo has no transport to a real robot (only an interface and a fake one). So these reflexes do **not** protect the real robot today.

Code: [`backend/hardware.py:105-131`](https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L105-L131), the emergency stop [`hardware.py:83-92`](https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L83-L92), the transports [`transport.py:6-35`](https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/transport.py#L6-L35). More: [robot_body](../repos/robot-body.md). In the map: [BODY](map.md#body).

</div>
</div>

### Eyes {#eyes}

<div class="part" markdown="1">

<figure class="part-fig" markdown="1">
<div class="part-fig-pair" markdown="1">
[![Head camera of the simulated aiworker robot: a table with a yellow box, a blue cylinder, a red box and a green square](../assets/img/body-eyes-head-cam.jpg)](../assets/img/body-eyes-head-cam.jpg)
[![Right wrist camera of the simulated aiworker robot: the table edge and a blue gripper finger](../assets/img/body-eyes-wrist-cam.jpg)](../assets/img/body-eyes-wrist-cam.jpg)
</div>
<figcaption markdown="1">Real image from the simulation (aiworker_robot, 2026-12-04): the head camera (left) and the right wrist camera (right). A simulation, not a real robot, and not the kcare head camera of the example.</figcaption>
</figure>

<div class="part-text" markdown="1">

The eyes look at the world. They are cameras and sensors on the robot, not a repo.

- **Does.** Gives pictures, depth and positions to skills, to the checks after a step, and to the dashboard.
- **In.** The world.
- **Out.** Images, depth, camera parameters, joint states, the base position.
- **Example.** The kcare head camera is read as three agents at once: `head_rgb`, `head_depth`, `head_cam_params`.

Code: [`_recognition_helpers.py:52-71`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/_recognition_helpers.py#L52-L71). An HTTP connection can also be marked as a camera ([`device_manager.py:188`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/device_manager.py#L188)). In the map: [WORLD](map.md#world).

</div>
</div>

### Skills {#skills}

<div class="part" markdown="1">

<figure class="part-fig" markdown="1">
<div markdown="1">
[![The simulated aiworker robot at a workbench with a blue box, a red box, small blocks and cylinders to sort](../assets/img/body-skills-bin-sorting.jpg)](../assets/img/body-skills-bin-sorting.jpg)
</div>
<figcaption markdown="1">Real image from the simulation (aiworker_robot, 2026-12-04): the bin-sorting scene its pick and place skills work in. It is the start of the scene, not a recorded pick. Simulation only.</figcaption>
</figure>

<div class="part-text" markdown="1">

A skill is one thing the robot knows how to do: move, find, pick, place, ask.

- **Does.** A Python function, `def skill(node, **params) -> dict`. Each robot has its own set, in its own repo.
- **In.** The parameters of one step, and the node with the device agents.
- **Out.** A result such as `{'isdone': True, ...}`, or a failure with a message.
- **Example.** The `kcare_robot` table maps the name `move` to the function `move` in `skills/mobile.py`. `aiworker_robot` has 16 skills, among them `movej`, `movel`, `grip`, `lift`, `find`, `pick` and `place`. They work in its MuJoCo simulation only, and `find` reads the simulator's own positions, not the cameras. The moving ones need motion on: `make run SIM=mujoco` turns it on (`MOTION=0` turns it off). Read from `configs/skills_config.py`, `mk/mujoco.mk` and `docs/motion_sim.md` of its local `main`, **not yet on GitHub**; not run for this page.
- **Shared pieces.** `robot_agent` holds what skills have in common: helper functions in `robot_agent/skills`, and declared data (words, rules, checks) in `robot_agent/packs`. The skill functions of the table come from the robot repo.

Code: [`kcare_robot/configs/skills_config.py:6-40`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/configs/skills_config.py#L6-L40), `aiworker_robot/configs/skills_config.py` (not yet on GitHub), how one is called [`core/skill_registry.py:218-227`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/skill_registry.py#L218-L227). More: [kcare_robot](../repos/kcare-robot.md), [aiworker_robot](../repos/aiworker-robot.md), [Add a skill](../guides/add-a-skill.md). In the map: [ROBOT REPOS](map.md#robot-repos).

</div>
</div>

### VLA skill {#vla}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:vla -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="VLA skill: as designed, not connected on main" width="435" height="110" viewBox="0 0 435 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">IN</text><text class="hd" x="174" y="20">MODEL</text><text class="hd" x="318" y="20">OUT</text><path class="edge dash" d="M130,68.0 C152.0,68.0 152.0,68.0 174,68.0" marker-end="url(#arr)"/><rect class="lbg" x="136.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="152.0" y="71.0" text-anchor="middle">asks</text><path class="edge" d="M274,68.0 C296.0,68.0 296.0,68.0 318,68.0" marker-end="url(#arr)"/><rect class="lbg" x="277.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="296.0" y="71.0" text-anchor="middle">sends</text><a class="blk" href="#vla"><title>Skill call: details</title><rect class="nb " x="10" y="38.5" width="120" height="59" rx="6"/><text class="t" x="70.0" y="57.5" text-anchor="middle">Skill call</text><text class="s" x="70.0" y="72.5" text-anchor="middle">sentence, camera,</text><text class="s" x="70.0" y="87.5" text-anchor="middle">joint states</text></a><a class="blk" href="#vla"><title>vlaserve: details</title><rect class="nb " x="174" y="38.5" width="100" height="59" rx="6"/><text class="t" x="224.0" y="57.5" text-anchor="middle">vlaserve</text><text class="s" x="224.0" y="72.5" text-anchor="middle">trained model</text><text class="s" x="224.0" y="87.5" text-anchor="middle">answers</text></a><a class="blk" href="#vla"><title>Actions: details</title><rect class="nb " x="318" y="38.5" width="107" height="59" rx="6"/><text class="t" x="371.5" y="57.5" text-anchor="middle">Actions</text><text class="s" x="371.5" y="72.5" text-anchor="middle">a chunk, then a</text><text class="s" x="371.5" y="87.5" text-anchor="middle">skill result</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: kcare_robot 2026-12-03, vlaserve 2026-12-02.</figcaption></figure>

<div class="part-text" markdown="1">

A VLA (vision-language-action) skill is like a movement you have practised until you no longer think about it. A trained model reads the words and the camera pictures and gives the motion directly. This is the intended design.

!!! warning "Not connected on `main` (as of 2026-12-03, checked by reading code, not run)"
    `vla_stack` and `pi0.5_act` ask for things the published `vlaserve` does not have. They pass `blend_steps` and `action_names` to its `ChunkExecutor` ([`vla_stack.py:211-215`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/vla_stack.py#L211-L215)), which takes neither ([`client.py:207-210`](https://github.com/mtbui2010/vlaserve/blob/8e235ba/vlaserve/client.py#L207-L210)). With changed stop settings they import `vlaserve.stop` ([`vla_stack.py:116`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/vla_stack.py#L116)), which does not exist there. `vlaserve` on `main` has only a LeRobot backend.

- **Does (as designed).** Calls a model served by `vlaserve` (default port 11450) many times a second and sends the actions to the arm.
- **In.** A task sentence, camera pictures, joint states.
- **Out.** A chunk of actions, then a skill result.
- **The skills today**, all in `kcare_robot`:

| Skill | What it does | State |
|---|---|---|
| `vla_stack` | Stacks cups with a trained pi0.5 model | Its docstring says **NOT tested on the robot** |
| `pi0.5_act` | Runs a multi-task model on the sentence you give | Its docstring says **NOT tested on the robot** |
| `vla_pick_approach` | Asks a policy to bring the wrist camera to an object | The node that answers it in these repos is the simulator's `vla_pick_node.py`; the real robot's side was not checked |
| `pick_vla` | `vla_pick_approach` to reach, then `fine_move` to grasp. If the policy does not settle, the scripted approach runs instead | Not run for this page |

!!! danger "`vla_stack` and `pi0.5_act` move the arm by default"
    `execute` is `True` unless you say otherwise. `vla_stack::execute=False` is a dry run that sends nothing. Someone must be at the emergency stop for a real run.

- **Example.** `pi0.5_act::open the middle drawer`: the text after `::` is the task.
- **Not in the autonomous plan.** The manifest and the name map of `kcare_robot` do not name these four skills, so the planner does not choose them. A person calls them by name.

Code: [`skills/pi05_act.py:1-22`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/pi05_act.py#L1-L22), [`skills/vla_stack.py:254-256`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/vla_stack.py#L254-L256), [`skills/pick.py:605-636`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/pick.py#L605-L636), the default [`configs/tasks.py:330`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/configs/tasks.py#L330), the sim node [`vla_pick_node.py:1-20`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/sim/scripts/vla_pick_node.py#L1-L20), the server [`vlaserve/server.py:190-197`](https://github.com/mtbui2010/vlaserve/blob/8e235ba/vlaserve/server.py#L190-L197). In the map: [AI servers](map.md#ai-servers).

</div>
</div>

### Learning by hand {#learning}

<div class="part part-single" markdown="1">

A person shows the robot a movement. The recordings train a model. The model becomes a [VLA skill](#vla). The picture shows the intended chain.

!!! warning "The chain is not connected on `main` (as of 2026-12-03, checked by reading code, not run)"
    Teach, record, export and train have code. Serving a model to the kcare skills does not match: see the warning in [VLA skill](#vla). The openpi training image says it follows an openpi backend of `vlaserve` ([`openpi-train.Dockerfile:11`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/docker/openpi-train.Dockerfile#L11)). That backend is not on `vlaserve`'s `main`.

<!-- python3 website/tools/body_figures.py ladder --code -->
<figure style="overflow-x:auto"><svg class="fd" role="img" aria-label="How a practised skill is learned" width="729" height="110" viewBox="0 0 729 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">TEACH</text><text class="hd" x="166" y="20">RECORD</text><text class="hd" x="317" y="20">TRAIN</text><text class="hd" x="468" y="20">SERVE</text><text class="hd" x="612" y="20">USE</text><path class="edge" d="M122,68.0 C144.0,68.0 144.0,68.0 166,68.0" marker-end="url(#arr)"/><rect class="lbg" x="125.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="144.0" y="71.0" text-anchor="middle">makes</text><path class="edge" d="M273,68.0 C295.0,68.0 295.0,68.0 317,68.0" marker-end="url(#arr)"/><rect class="lbg" x="276.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="295.0" y="71.0" text-anchor="middle">feeds</text><path class="edge" d="M424,68.0 C446.0,68.0 446.0,68.0 468,68.0" marker-end="url(#arr)"/><rect class="lbg" x="427.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="446.0" y="71.0" text-anchor="middle">model</text><path class="edge" d="M568,68.0 C590.0,68.0 590.0,68.0 612,68.0" marker-end="url(#arr)"/><rect class="lbg" x="574.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="590.0" y="71.0" text-anchor="middle">acts</text><a class="blk" href="#learning"><title>Teach by hand: details</title><rect class="nb " x="10" y="46.0" width="112" height="44" rx="6"/><text class="t" x="66.0" y="65.0" text-anchor="middle">Teach by hand</text><text class="s" x="66.0" y="80.0" text-anchor="middle">robot_teleop</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_teleop/blob/dbbc448/robot_teleop/servo_teleop.py#L1-L11" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="94" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="108" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#learning"><title>Recordings: details</title><rect class="nb " x="166" y="38.5" width="107" height="59" rx="6"/><text class="t" x="219.5" y="57.5" text-anchor="middle">Recordings</text><text class="s" x="219.5" y="72.5" text-anchor="middle">camera, joints,</text><text class="s" x="219.5" y="87.5" text-anchor="middle">task text</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_teleop/blob/dbbc448/robot_teleop/recorder.py#L1-L9" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="245" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="259" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#learning"><title>Training: details</title><rect class="nb " x="317" y="38.5" width="107" height="59" rx="6"/><text class="t" x="370.5" y="57.5" text-anchor="middle">Training</text><text class="s" x="370.5" y="72.5" text-anchor="middle">pi0.5 and other</text><text class="s" x="370.5" y="87.5" text-anchor="middle">policies</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/Makefile#L103-L109" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="396" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="410" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#vla"><title>vlaserve: details</title><rect class="nb " x="468" y="38.5" width="100" height="59" rx="6"/><text class="t" x="518.0" y="57.5" text-anchor="middle">vlaserve</text><text class="s" x="518.0" y="72.5" text-anchor="middle">answers with</text><text class="s" x="518.0" y="87.5" text-anchor="middle">actions</text></a><a class="cb-link" href="https://github.com/mtbui2010/vlaserve/blob/8e235ba/vlaserve/server.py#L190-L197" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="540" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="554" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#vla"><title>VLA skill: details</title><rect class="nb " x="612" y="38.5" width="107" height="59" rx="6"/><text class="t" x="665.5" y="57.5" text-anchor="middle">VLA skill</text><text class="s" x="665.5" y="72.5" text-anchor="middle">called like any</text><text class="s" x="665.5" y="87.5" text-anchor="middle">other skill</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/vla_stack.py#L254-L256" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="691" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="705" y="42.5" text-anchor="middle">&lt;/&gt;</text></a></svg></figure>

<p class="fig-caption">Diagram: how the parts connect, not a run. Source: robot_teleop 2026-12-02, robot_agent 2026-12-03, vlaserve 2026-12-02, kcare_robot 2026-12-03.</p>

- **Teach.** `robot_teleop` drives the arm and gripper with a SpaceMouse.
- **Record.** Its recorder node saves camera pictures, joint states and the task sentence. It moves nothing. The dashboard can start and stop it, and trim or exclude episodes.
- **Export and train.** An export tool writes a LeRobot dataset. `robot_agent` has two docker images for training (openpi, or LeRobot).
- **Serve and use.** `vlaserve` loads a LeRobot-format model and answers `POST /v1/act`. A skill is meant to call it.
- **In.** A person's hand motions. **Out (intended).** A model that a skill can call.
- **Not checked.** None of these steps was run for this page.

Code: [`servo_teleop.py:1-11`](https://github.com/mtbui2010/robot_teleop/blob/dbbc448/robot_teleop/servo_teleop.py#L1-L11), [`recorder.py:1-9`](https://github.com/mtbui2010/robot_teleop/blob/dbbc448/robot_teleop/recorder.py#L1-L9), [`api/recordings.py:57-70`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/api/recordings.py#L57-L70), [`tools/export_lerobot.py:1-9`](https://github.com/mtbui2010/robot_teleop/blob/dbbc448/tools/export_lerobot.py#L1-L9), the training images [`Makefile:103-109`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/Makefile#L103-L109). In the map: [robot_teleop](map.md#robot-teleop).

</div>

### Practice room {#practice}

<div class="part" markdown="1">

<figure class="part-fig" markdown="1">
<div markdown="1">
[![A simulated home in MuJoCo seen from above: a wheeled robot with one arm stands between a television unit and a kitchen table](../assets/img/body-practice-kcare-house.jpg)](../assets/img/body-practice-kcare-house.jpg)
</div>
<figcaption markdown="1">Real image from the simulation (kcare_robot, MuJoCo house, 2026-12-04): the service's overview camera at the start pose of an evidence run. Simulation, not the real robot.</figcaption>
</figure>

<div class="part-text" markdown="1">

A safe place to try things without the real robot.

- **Does.** Two kinds. A **physics simulation** moves a model of the robot: `kcare_robot/sim/` (MuJoCo, Isaac, symbolic) and `aiworker_robot/sim/`. A **symbolic simulator**, `symbolic_robot`, moves nothing: it draws success or failure from declared probabilities, for benchmarks.
- **In.** The same orders the real robot would get (physics), or skill calls (symbolic).
- **Out.** Simulated sensor values and results.
- **Example.** The house bridge answers on the same ROS 2 names as the real robot, so `move` and `find` run unchanged. That is what its docstring says; it was not run for this page.

Code: [`sim/scripts/house_bridge.py:1-12`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/sim/scripts/house_bridge.py#L1-L12), [`symbolic_robot/server.py:1-5`](https://github.com/mtbui2010/symbolic_robot/blob/5063ef8/symbolic_robot/server.py#L1-L5). More: [kcare_robot, simulation part](../repos/kcare-robot.md#simulation-part), [symbolic_robot](../repos/symbolic-robot.md). In the map: [WORLD](map.md#world).

</div>
</div>

### Many bodies {#fleet}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:fleet -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Many bodies: who and when, not how" width="409" height="110" viewBox="0 0 409 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">GOALS</text><text class="hd" x="154" y="20">FLEET</text><text class="hd" x="299" y="20">ROBOTS</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="113.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">goals</text><path class="edge" d="M255,68.0 C277.0,68.0 277.0,68.0 299,68.0" marker-end="url(#arr)"/><rect class="lbg" x="264.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="277.0" y="71.0" text-anchor="middle">one</text><a class="blk" href="#fleet"><title>Group goals: details</title><rect class="nb " x="10" y="38.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="57.5" text-anchor="middle">Group goals</text><text class="s" x="60.0" y="72.5" text-anchor="middle">one list for</text><text class="s" x="60.0" y="87.5" text-anchor="middle">the group</text></a><a class="blk" href="#fleet"><title>robot_fleet: details</title><rect class="nb " x="154" y="38.5" width="101" height="59" rx="6"/><text class="t" x="204.5" y="57.5" text-anchor="middle">robot_fleet</text><text class="s" x="204.5" y="72.5" text-anchor="middle">who does which</text><text class="s" x="204.5" y="87.5" text-anchor="middle">goal, and when</text></a><a class="blk" href="#fleet"><title>Each robot: details</title><rect class="nb " x="299" y="38.5" width="100" height="59" rx="6"/><text class="t" x="349.0" y="57.5" text-anchor="middle">Each robot</text><text class="s" x="349.0" y="72.5" text-anchor="middle">its own brain</text><text class="s" x="349.0" y="87.5" text-anchor="middle">decides how</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robot_fleet 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

One place that manages several robots.

- **Does.** `robot_fleet` decides **who** does which goal and **when**. Each robot's own brain decides **how**.
- **In.** Goals for a group.
- **Out.** One goal at a time to a robot, over the robot's API.
- **Example.** A started goal is never moved to another robot.

Code: [`robot_fleet/orchestrator.py:1-4`](https://github.com/mtbui2010/robot_fleet/blob/bbb9b80/robot_fleet/orchestrator.py#L1-L4). In the map: [robot_fleet](map.md#robot-fleet).

</div>
</div>

## One request, from the senses to the body {#one-request}

You type "Bring the apple from the desk to the dining table", with the planner `sage` and the robot `kcare_robot`. This is the path read from the code. It was **not run end to end**; [Architecture](architecture.md#one-command-from-the-dashboard-to-the-robot-and-back) follows it line by line.

1. **[Senses](#senses).** The dashboard sends the sentence over `/ws/agent`.
2. **[Brain](#brain).** `robot_agent` starts a run and picks the autonomous loop.
3. **[Understanding](#understanding).** A language model turns the sentence into goals. If something is unclear, the robot asks you. The planner (`embodiplan`) writes the steps.
4. **Brain.** The whole plan is checked on a copy of the world before anything moves.
5. **[Skills](#skills).** For each step, the robot's adapter picks a skill and its parameters. A step "move to the desk" becomes the skill `move`.
6. **[Nerves](#nerves).** The skill sends its target through the device agent `mobile_move`.
7. **[Eyes](#eyes).** To find the apple, the `find` skill reads the cameras and asks `visionserve` where the apple is.
8. **The body.** The robot's own ROS 2 drivers move it. `robot_body` is **not** in this path on the real robot.
9. **Brain.** After each step it checks the result. A failure leads to a retry, a question, a new plan, or a stop.
10. **Senses.** The dashboard shows each step and can say it aloud.

## Two ways to command {#modes}

<!-- python3 website/tools/body_figures.py modes --code -->
<figure style="overflow-x:auto"><svg class="fd" role="img" aria-label="Two ways to command the robot" width="731" height="224.39999999999998" viewBox="0 0 731 224.39999999999998"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">ASK</text><text class="hd" x="158" y="20">DECIDE</text><text class="hd" x="322" y="20">ACT</text><text class="hd" x="473" y="20">OBSERVE</text><text class="hd" x="621" y="20">CORRECT</text><path class="edge" d="M114,68.0 C218.0,68.0 218.0,68.0 322,68.0" marker-end="url(#arr)"/><rect class="lbg" x="202.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="218.0" y="71.0" text-anchor="middle">runs</text><path class="edge" d="M429,68.0 C451.0,68.0 451.0,68.0 473,68.0" marker-end="url(#arr)"/><rect class="lbg" x="435.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="451.0" y="71.0" text-anchor="middle">then</text><path class="edge" d="M114,182.4 C136.0,182.4 136.0,182.4 158,182.4" marker-end="url(#arr)"/><rect class="lbg" x="120.6" y="173.4" width="30.8" height="16" rx="3"/><text class="lab" x="136.0" y="185.4" text-anchor="middle">goal</text><path class="edge" d="M278,182.4 C300.0,182.4 300.0,182.4 322,182.4" marker-end="url(#arr)"/><rect class="lbg" x="284.6" y="173.4" width="30.8" height="16" rx="3"/><text class="lab" x="300.0" y="185.4" text-anchor="middle">plan</text><path class="edge" d="M429,182.4 C451.0,182.4 451.0,182.4 473,182.4" marker-end="url(#arr)"/><rect class="lbg" x="435.6" y="173.4" width="30.8" height="16" rx="3"/><text class="lab" x="451.0" y="185.4" text-anchor="middle">then</text><path class="edge" d="M577,182.4 C599.0,182.4 599.0,182.4 621,182.4" marker-end="url(#arr)"/><rect class="lbg" x="583.6" y="173.4" width="30.8" height="16" rx="3"/><text class="lab" x="599.0" y="185.4" text-anchor="middle">miss</text><a class="blk" href="#mode-step"><title>Step by step: details</title><rect class="nb " x="10" y="38.5" width="104" height="59" rx="6"/><text class="t" x="62.0" y="57.5" text-anchor="middle">Step by step</text><text class="s" x="62.0" y="72.5" text-anchor="middle">a person picks</text><text class="s" x="62.0" y="87.5" text-anchor="middle">one skill</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/components/AgentPanel.tsx#L219" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="100" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-step"><title>Run it: details</title><rect class="nb " x="322" y="46.0" width="107" height="44" rx="6"/><text class="t" x="375.5" y="65.0" text-anchor="middle">Run it</text><text class="s" x="375.5" y="80.0" text-anchor="middle">that skill only</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/api/agent.py#L484-L486" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="401" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="415" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-step"><title>Person looks: details</title><rect class="nb " x="473" y="38.5" width="104" height="59" rx="6"/><text class="t" x="525.0" y="57.5" text-anchor="middle">Person looks</text><text class="s" x="525.0" y="72.5" text-anchor="middle">and picks the</text><text class="s" x="525.0" y="87.5" text-anchor="middle">next step</text></a><a class="blk" href="#mode-auto"><title>Autonomous: details</title><rect class="nb " x="10" y="152.9" width="104" height="59" rx="6"/><text class="t" x="62.0" y="171.9" text-anchor="middle">Autonomous</text><text class="s" x="62.0" y="186.9" text-anchor="middle">a person says</text><text class="s" x="62.0" y="201.9" text-anchor="middle">the goal</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/unified_agent.py#L389-L410" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="144.9" width="28" height="15" rx="3"/><text class="ct" x="100" y="156.9" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-auto"><title>Reason: details</title><rect class="nb " x="158" y="152.9" width="120" height="59" rx="6"/><text class="t" x="218.0" y="171.9" text-anchor="middle">Reason</text><text class="s" x="218.0" y="186.9" text-anchor="middle">understand, plan,</text><text class="s" x="218.0" y="201.9" text-anchor="middle">check</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/assist_loop.py#L386-L389" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="250" y="144.9" width="28" height="15" rx="3"/><text class="ct" x="264" y="156.9" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-auto"><title>Act: details</title><rect class="nb " x="322" y="152.9" width="107" height="59" rx="6"/><text class="t" x="375.5" y="171.9" text-anchor="middle">Act</text><text class="s" x="375.5" y="186.9" text-anchor="middle">one step</text><text class="s" x="375.5" y="201.9" text-anchor="middle">at a time</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/phases/execute.py#L258-L265" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="401" y="144.9" width="28" height="15" rx="3"/><text class="ct" x="415" y="156.9" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-auto"><title>Observe: details</title><rect class="nb " x="473" y="152.9" width="104" height="59" rx="6"/><text class="t" x="525.0" y="171.9" text-anchor="middle">Observe</text><text class="s" x="525.0" y="186.9" text-anchor="middle">did the step</text><text class="s" x="525.0" y="201.9" text-anchor="middle">really happen?</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/phases/execute.py#L273-L277" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="549" y="144.9" width="28" height="15" rx="3"/><text class="ct" x="563" y="156.9" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#mode-auto"><title>Correct: details</title><rect class="nb " x="621" y="152.9" width="100" height="59" rx="6"/><text class="t" x="671.0" y="171.9" text-anchor="middle">Correct</text><text class="s" x="671.0" y="186.9" text-anchor="middle">retry, ask</text><text class="s" x="671.0" y="201.9" text-anchor="middle">or replan</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/phases/execute.py#L278-L280" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="693" y="144.9" width="28" height="15" rx="3"/><text class="ct" x="707" y="156.9" text-anchor="middle">&lt;/&gt;</text></a></svg></figure>

### Step by step {#mode-step}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:mode-step -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Step by step: a person picks each skill" width="429" height="110" viewBox="0 0 429 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">PERSON</text><text class="hd" x="154" y="20">RUN</text><text class="hd" x="299" y="20">RESULT</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="110.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">direct</text><path class="edge" d="M255,68.0 C277.0,68.0 277.0,68.0 299,68.0" marker-end="url(#arr)"/><rect class="lbg" x="255.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="277.0" y="71.0" text-anchor="middle">result</text><a class="blk" href="#mode-step"><title>Person: details</title><rect class="nb " x="10" y="38.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="57.5" text-anchor="middle">Person</text><text class="s" x="60.0" y="72.5" text-anchor="middle">types</text><text class="s" x="60.0" y="87.5" text-anchor="middle">skill::params</text></a><a class="blk" href="#mode-step"><title>Run it: details</title><rect class="nb " x="154" y="38.5" width="101" height="59" rx="6"/><text class="t" x="204.5" y="57.5" text-anchor="middle">Run it</text><text class="s" x="204.5" y="72.5" text-anchor="middle">no planner, no</text><text class="s" x="204.5" y="87.5" text-anchor="middle">plan check</text></a><a class="blk" href="#mode-step"><title>Result: details</title><rect class="nb " x="299" y="38.5" width="120" height="59" rx="6"/><text class="t" x="359.0" y="57.5" text-anchor="middle">Result</text><text class="s" x="359.0" y="72.5" text-anchor="middle">the person looks,</text><text class="s" x="359.0" y="87.5" text-anchor="middle">picks the next</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robotapp 2026-12-03, robot_agent 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

A **person** chooses what runs. No language model plans, and the plan is not checked first. You look at the result and choose the next one.

In the dashboard, type a line `skill::params` in the Agent panel, then press **Run** or Ctrl+Enter. For example `find::apple`. The dashboard sends it over `/ws/agent` with `direct: true`.

- Each line with `::` is one step, and `&&` puts steps side by side. The steps run in order and stop at the first failure. It is a run, with a record.
- A line that is only `---` splits the text into several plans. The first runs now. Each next one waits until you click **Run plan N**.
- The quick buttons send their saved plan the same way. A button may hold several steps.

The Map tab and the **Warm up** button use another route, `POST /skill/<name>` (`runSkill`). One skill runs and its result dict comes back. No run is started, and this route does not refuse while another run is active.

Code: the Run button [`AgentPanel.tsx:219`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/components/AgentPanel.tsx#L219), Ctrl+Enter [`AgentPanel.tsx:413`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/components/AgentPanel.tsx#L413), the message [`page.tsx:265-269`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/app/page.tsx#L265-L269), the `---` split [`planSequence.ts:6-20`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/planSequence.ts#L6-L20) and [`SequenceBar.tsx:33-34`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/components/SequenceBar.tsx#L33-L34), the quick buttons [`page.tsx:866-867`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/app/page.tsx#L866-L867). In the brain: `direct` picks `run_direct` [`api/agent.py:484-486`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/api/agent.py#L484-L486), which runs the steps [`core/unified_agent.py:593-628`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/unified_agent.py#L593-L628), read line by line [`unified_agent.py:724-735`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/unified_agent.py#L724-L735). The other route: [`api.ts:815-822`](https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/api.ts#L815-L822), [`api/skills.py:199-205`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/api/skills.py#L199-L205).

</div>
</div>

### Autonomous {#mode-auto}

<div class="part" markdown="1">

<!-- python3 website/tools/body_figures.py part:mode-auto -->
<figure class="part-fig"><div class="part-fig-box"><svg class="fd" role="img" aria-label="Autonomous: a person says the goal" width="441" height="110" viewBox="0 0 441 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">GOAL</text><text class="hd" x="154" y="20">LOOP</text><text class="hd" x="324" y="20">RESULT</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="116.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">goal</text><path class="edge" d="M280,68.0 C302.0,68.0 302.0,68.0 324,68.0" marker-end="url(#arr)"/><rect class="lbg" x="283.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="302.0" y="71.0" text-anchor="middle">done?</text><a class="blk" href="#mode-auto"><title>Goal: details</title><rect class="nb " x="10" y="38.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="57.5" text-anchor="middle">Goal</text><text class="s" x="60.0" y="72.5" text-anchor="middle">a person says</text><text class="s" x="60.0" y="87.5" text-anchor="middle">what to reach</text></a><a class="blk" href="#mode-auto"><title>Brain loop: details</title><rect class="nb " x="154" y="38.5" width="126" height="59" rx="6"/><text class="t" x="217.0" y="57.5" text-anchor="middle">Brain loop</text><text class="s" x="217.0" y="72.5" text-anchor="middle">understand, plan,</text><text class="s" x="217.0" y="87.5" text-anchor="middle">check, run, verify</text></a><a class="blk" href="#mode-auto"><title>Result: details</title><rect class="nb " x="324" y="38.5" width="107" height="59" rx="6"/><text class="t" x="377.5" y="57.5" text-anchor="middle">Result</text><text class="s" x="377.5" y="72.5" text-anchor="middle">goals seen to</text><text class="s" x="377.5" y="87.5" text-anchor="middle">hold, or a stop</text></a></svg></div><figcaption>Diagram: how the parts connect, not a run. Source: robot_agent 2026-12-03.</figcaption></figure>

<div class="part-text" markdown="1">

A person says the **goal**. The brain reasons, acts, observes and corrects.

| Planner choice | Loop | What it adds |
|---|---|---|
| `sage` (the dashboard's default) | AssistLoop | Understanding, questions to you, a check of the plan, a guard on each step, a final look at the goals |
| `sage_plain` (old name `grace`) | ClosedLoop | The same planner: plan, check, run, verify, replan. No understanding step and no questions |
| `direct` | ClosedLoop | The same closed loop with another planner (one LLM prompt) |

**`Direct` is not the step-by-step mode.** The planner choice `direct` still runs a closed loop; only the planner differs. The step-by-step mode is the message field `direct: true`, which uses no planner at all.

There is also an older **open-loop** path, the default when a request names no planner (and is not plan-only, and `ROBOT_AGENT_CLOSED_LOOP` is not `1`): a language model writes the plan once and the steps run in order, with no check of the plan and no replan.

Code: [`planner_names.py:23`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/planner_names.py#L23), [`core/unified_agent.py:389-410`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/unified_agent.py#L389-L410), the open loop [`unified_agent.py:412-473`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/unified_agent.py#L412-L473), one step of the AssistLoop [`phases/execute.py:258-280`](https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/phases/execute.py#L258-L280). More: [The closed loop](../concepts/closed-loop.md), [Planners](../concepts/planners.md).

</div>
</div>

## What is not true yet {#not-yet}

The body picture shows how the parts are meant to fit. These points are not true, or not shown, today.

- **The body frame does not guard the real robot.** `robot_body` is used by simulation code and tests. No real-robot skill of `kcare_robot` goes through it, and it has no real transport.
- **Even in simulation it is partly optional.** The kcare house sends its joints through `robot_body`'s service core only with `HOUSE_CORE=1`, which is off by default ([`house_bridge.py:80-81`](https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/sim/scripts/house_bridge.py#L80-L81)).
- **`vla_stack` and `pi0.5_act` are not tested on the robot.** Their default is to move the arm (`execute` is `True`).
- **Teach, train, serve, skill is not connected on `main`** (as of 2026-12-03, checked by reading code, not run). The kcare VLA skills use `ChunkExecutor` arguments and a `vlaserve.stop` module that the published `vlaserve` does not have; it has a LeRobot backend only, no openpi one. See [VLA skill](#vla).
- **The autonomous mode does not pick VLA skills** in `kcare_robot`.
- **Step by step has no plan check.** Nothing simulates your command before it runs. Each skill's own checks are what is left.
- **The robot's backend voice needs the internet** (gTTS).
- **`aiworker_robot`'s skills move a simulation only.** It has no launcher for the real robot, its `find` is not vision, and its motion has no stop route and no collision check (local `main`, not yet on GitHub).
- **Nothing on this page was run.** No real robot, no simulator, no model server. It is read from the code at the commits in each link.

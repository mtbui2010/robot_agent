# One command, end to end

**Level: Understand.** New here? Read [Home](../index.md) first. For the call from a script: [Control from Python](../70-how-to/control-from-python.md). Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repositories). A **Config** tab appears only where a real yaml file fits.

**In one sentence:** a command reaches the robot by one of two lanes, a **sentence** (prompt lane) or a **skill name with values** (typed lane), and both lanes meet at one place, the **skill call**, after which the path to the motors is the same.

!!! warning "Read from code, nothing was run"
    - No robot, simulator or server was started for this page. Every statement comes from reading files, tests and recorded test fixtures.
    - Three steps of the shared tail were **not traced**. They are marked in section 5.
    - Skill: a named action of the robot (`move`, `find`, `pick`). Skill call: the registry runs one skill with its values.

![Two lanes meet at the skill call](img/df-overview.svg)

*Left to right: where a command comes in, which lane it takes, the skill call where the lanes meet, then the body and ROS. The step between the skill call and the limit check (skill to joints) is the one not traced (section 5).*

| | Prompt lane | Typed lane |
|---|---|---|
| You give | a sentence ("put the mug on the table") | a skill name and its values (`find::apple`) |
| Enters by | WebSocket `/ws/agent` only | CLI, `POST /skill/{name}`, a Python script, a dashboard panel |
| Who decides the skill | the planner, then the mapper | you |
| Section | 1, 2, 3 | 4 |

Both lanes then share section 5. Section 6 compares them.

## 1. Prompt lane: the sentence enters

=== "Idea"

    **In one line:** the dashboard sends the sentence as one WebSocket message; the server starts a run and hands it to `UnifiedAgent.run`.

    ![The prompt lane, from chat box to skill call](img/df-prompt.svg)

    *Steps 1 to 4 of the lane. This section covers the first two blocks; sections 2 and 3 cover the rest.*

    ![The dashboard chat panel on the simulated AI Worker](img/ui-chat.png)

    *Real screenshot, 2026-12-23: the dashboard connected to the MuJoCo simulation. The **Chat** panel (right) is where the sentence is typed; "plan only" is ticked, so nothing moves. Nothing was sent in this shot.*

    | # | Step | What happens | Where |
    |---|---|---|---|
    | 1 | Chat box | the page builds one JSON message with `prompt`, `lang`, `direct`, `planner`, `plan_only` | `app/page.tsx:319-323` |
    | 1 | Socket | it opens `ws://<robot>/ws/agent` and sends the message once | `lib/api.ts:1081-1083` |
    | 2 | Endpoint | the server reads `prompt` and `planner` from the first message | `api/agent.py:441-452` |
    | 2 | Run | `run_start.begin` starts one run per robot; an empty prompt starts nothing | `api/agent.py:473` |
    | 2 | Dispatch | `direct` runs the text as written; otherwise `ua.run(...)` plans first | `api/agent.py:492-497` |

    A prompt has **no HTTP route**. It enters only through the WebSocket. `GET /planner/prompt` (`api/planner.py:18`) only shows the prompt text the planner would build; it starts no run. The fleet has no typed per-robot goal route either: `POST /fleet/requests` takes text (`robot_fleet/api.py:46-48`, `:153-156`), so it is a prompt too.

    ??? note "Details: the planner name, and where the code and an old note disagree"
        - The request name is renamed on the server. `grace` becomes `sage_plain` (the plain loop around the SAGE planner); `sage` becomes `assist` (the same loop with a layer that asks questions) (`planner_names.py:25-26`, `:55-61`).
        - The dashboard's stored default is `sage` (`lib/planner.ts:9`, comment "SAGE + assist"), so it arrives as `assist`. The `'grace'` in `page.tsx:577` is only the default of the `run(...)` function. The brief for this page said the default is `grace`: the code says `sage`.
        - The chat box also sends `direct`: true skips the planner and runs the text as a plan (`api/agent.py:493-494`). Section 6 uses that.
        - Not checked: whether the dashboard ever sends `planner: 'steps'`. The server has that planner (`step_request.py:23`), reached by a client that sends it or by `ROBOT_AGENT_PLANNER=steps`.

=== "Real code"

    ```ts linenums="319" title="robotapp/frontend/app/page.tsx, lines 319-323 (the message the chat box sends)"
    --8<-- "robotapp/frontend/app/page.tsx:319:323"
    ```

    ```ts linenums="1081" title="robotapp/frontend/lib/api.ts, lines 1081-1083 (the run socket)"
    --8<-- "robotapp/frontend/lib/api.ts:1081:1083"
    ```

    ```python linenums="441" title="robot_agent/robot_agent/api/agent.py, lines 441-452 (the endpoint reads the message)"
    --8<-- "robot_agent/robot_agent/api/agent.py:441:452"
    ```

    ```python linenums="473" title="robot_agent/robot_agent/api/agent.py, lines 473-476 (one run per robot)"
    --8<-- "robot_agent/robot_agent/api/agent.py:473:476"
    ```

    ```python linenums="492" title="robot_agent/robot_agent/api/agent.py, lines 492-497 (direct, or plan first)"
    --8<-- "robot_agent/robot_agent/api/agent.py:492:497"
    ```

    ```python linenums="21" title="robot_agent/robot_agent/core/planning/planner_names.py, lines 21-26 (the names)"
    --8<-- "robot_agent/robot_agent/core/planning/planner_names.py:21:26"
    ```

    ```ts linenums="8" title="robotapp/frontend/lib/planner.ts, lines 8-9 (the dashboard default)"
    --8<-- "robotapp/frontend/lib/planner.ts:8:9"
    ```

## 2. Prompt lane: see and plan

=== "Idea"

    **In one line:** the planner gets **text** (the task, a text description of what the robot sees, and the names of visible objects) and returns a list of steps. It does **not** get the camera picture.

    <!-- no-diagram: the planner block of the figure in section 1 shows this step; the table below is the new content -->

    !!! warning "The RGB image does not reach the planner"
        - The loop passes `r.task`, the text `obs` and the list `visible` to `generate_plan` (`loop.py:632`).
        - `obs` is text: the robot adapter's text, plus `"Robot state: "` and the world state as text (`loop.py:622`).
        - The direct planner says it plainly: "obs / visible_objects are unused" (`llm_direct.py:91-92`).
        - A search for `image`, `rgb` and `base64` in `core/planning/backends/` finds nothing.

    | Goes to the planner | Does not |
    |---|---|
    | `task`: the sentence | the RGB image |
    | `obs`: text, plus `Robot state: ...` | the depth image |
    | `visible`: a list of object names | |

    The picture has one later use: the optional VLM post-check after a step. It asks the robot's `vlm_ask` a yes/no question about "what the robot sees" (`legacy_adapter.py:173-175`), and falls back to the `Find` skill when that is unsure (`verify_vlm.py:10-13`). Whether the robot's `vlm_ask` attaches the RGB frame is robot code: **not traced**.

    **A plan is a list of steps.** Two shapes exist:

    | Shape | Example | Made by |
    |---|---|---|
    | SAGE steps: dicts `{action, object, target, reason}` | `{"action": "MoveTo", "object": "desk@study room"}` | the SAGE planner (`sage_plain`, `assist`) |
    | Direct text: one `skill::inputs` per line | `move::dining table` | the `direct` planner or a typed plan |

    ??? note "Details: a plan that is not ready, and where a real plan comes from"
        - Plan-only: the loop stops after the plan and sends `done` with status `planned` (`loop.py:651-656`). The dashboard defaults to plan-only (`lib/planner.ts` `storedPlanOnly`).
        - Screen: `mapper.screen(steps)` makes warnings for steps the robot cannot run (`loop.py:641`). Certify: unrunnable steps get one `replan`, else the run fails before the first move (`loop.py:676-700`).
        - **Gap:** no plan from a real robot or simulator run was available. The two samples are a test string (`test_plan_check.py:12`) and a recorded test fixture (a scripted run on a fake robot, section 3).

=== "Real code"

    ```python linenums="616" title="robot_agent/robot_agent/core/planning/loop.py, lines 616-632 (see, then ask the planner)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:616:632"
    ```

    ```python linenums="196" title="robot_agent/robot_agent/core/planning/robot.py, lines 196-201 (observe returns text and names)"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:196:201"
    ```

    ```python linenums="85" title="robot_agent/robot_agent/core/planning/backends/llm_direct.py, lines 85-94 (the direct planner)"
    --8<-- "robot_agent/robot_agent/core/planning/backends/llm_direct.py:85:94"
    ```

    The shape of a SAGE step, from the spec (`docs/ACTION_MAPPER_SPEC.md`):

    ```python linenums="35" title="robot_agent/docs/ACTION_MAPPER_SPEC.md, lines 35-40 (a plan step)"
    --8<-- "robot_agent/docs/ACTION_MAPPER_SPEC.md:35:40"
    ```

    A plan in text form, from a real test (`test_plan_check.py`):

    ```python linenums="11" title="robot_agent/tests/test_plan_check.py, lines 11-13 (a plan as text)"
    --8<-- "robot_agent/tests/test_plan_check.py:11:13"
    ```

    The one later use of the picture:

    ```python linenums="173" title="robot_agent/robot_agent/contract/legacy_adapter.py, lines 173-179 (vlm_ask)"
    --8<-- "robot_agent/robot_agent/contract/legacy_adapter.py:173:179"
    ```

## 3. Prompt lane: from a plan step to a skill call

=== "Idea"

    **In one line:** the mapper turns each plan step into `(skill_name, params)`; the loop then calls `run_skill`, and that is the skill call.

    <!-- no-diagram: the mapper block of the figure in section 1 shows this step; the table below shows a real step and its call -->

    | Plan step (a real test run) | Skill call made from it |
    |---|---|
    | `{"action": "MoveTo", "object": "desk@study room"}` | `move` with `{"inputs": "desk@study room"}` |
    | `{"action": "Find", "object": "mug"}` | `find` with `{"inputs": "mug", "min_conf": 0.55}` |

    *Source: the recorded test run `pick_fails_twice_replan` (task "Put the mug on the dining table."). It uses a scripted fake robot (`fakebot`), not the `aiworker_robot`, so the skill names are the fake robot's. The `min_conf` value is added by that robot's code.*

    **How the mapping works.**

    - A step that already names its skill (direct planner) is only checked, then used (`mapper.py:133-134`).
    - Any other step goes to the robot's adapter `bind` (`mapper.py:138-141`). The adapter looks the action up in `SKILL_MAP`, and turns the object into `params = {"inputs": ...}` (`legacy_adapter.py:100-113`).
    - An action with no entry raises `Unmappable`; the step does not run.
    - For `aiworker_robot`, `SKILL_MAP` has seven entries, for example `'Pick': 'pick'` and `'MoveTo': 'move_to'` (`sage_namemap.py:4-15`). The robot has no base, so `move_to` only names the place and moves nothing.

    ??? note "Details: the name map is Python, so this section has no Config tab"
        `sage_namemap.py` is a Python module, not yaml or json. The check for this site allows only config files in a Config tab, so the map is shown under **Real code**. The comment at `sage_namemap.py:4` says "the manifest wins when it names the action too": the manifest side of that rule was **not read**.

=== "Real code"

    ```python linenums="133" title="robot_agent/robot_agent/core/planning/mapper.py, lines 133-143 (direct step, or the adapter)"
    --8<-- "robot_agent/robot_agent/core/planning/mapper.py:133:143"
    ```

    ```python linenums="93" title="robot_agent/robot_agent/contract/legacy_adapter.py, lines 93-121 (bind: action to skill and params)"
    --8<-- "robot_agent/robot_agent/contract/legacy_adapter.py:93:121"
    ```

    ```python linenums="4" title="aiworker_robot/aiworker_robot/configs/sage_namemap.py, lines 4-17 (SKILL_MAP)"
    --8<-- "aiworker_robot/aiworker_robot/configs/sage_namemap.py:4:17"
    ```

    ```python linenums="774" title="robot_agent/robot_agent/core/planning/loop.py, lines 774-780 (the skill call)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:774:780"
    ```

    The real step and its call, from the recorded test run (scripted, fake robot):

    ```json linenums="483" title="robot_agent/tests/golden/cassettes/pick_fails_twice_replan.cassette.json, lines 483-492 (plan steps)"
    --8<-- "robot_agent/tests/golden/cassettes/pick_fails_twice_replan.cassette.json:483:492"
    ```

    ```json linenums="118" title="robot_agent/tests/golden/cassettes/pick_fails_twice_replan.cassette.json, lines 118-127 (the call the robot received)"
    --8<-- "robot_agent/tests/golden/cassettes/pick_fails_twice_replan.cassette.json:118:127"
    ```

## 4. Typed lane: four doors, no planner

=== "Idea"

    **In one line:** you name the skill; four doors lead to the same `execute` of the skill registry, with no planner and no mapper.

    ![The typed lane: four doors to one execute](img/df-typed.svg)

    ![The typed command box of the dashboard](img/ui-typed.png)

    *Real screenshot, 2026-12-23 (simulation): the right-hand box takes one `skill::params` line, here `find::yellow cube`; **Run** was not pressed. The left box takes a whole plan as `skill::inputs` lines.*

    *Each door ends at `state.sr.execute(name, params)`. Example: `find::apple estimate_grasp=true`, the example in the CLI's own help. The block "Dashboard button" stands for a dashboard panel that calls `runSkill`.*

    | Door | You give | It calls | Where |
    |---|---|---|---|
    | CLI | `find::apple estimate_grasp=true` | `state.sr.execute(name, params, node=...)` | `cli.py:127-129` |
    | HTTP | `POST /skill/{name}` with a JSON body | `state.sr.execute(name, params, node=node)` | `api/skills.py:229-238` |
    | Python script | `robot_control.py --skill NAME k=v` | `POST /skill/NAME` | `examples/robot_control.py:33-35`, `:96-97` |
    | Dashboard panel | a map click, an object tile, a device panel | `api.runSkill(name, params)`, then `POST /skill/<name>` | `lib/api.ts:998-1002` |

    - The CLI turns `find::apple estimate_grasp=true` into `('find', {'inputs': 'apple', 'estimate_grasp': True})` (`cli.py:71-81`, `_coerce`).
    - The dashboard panels that call it: the map (`MapPanel.tsx:283`), object tiles (`mapObjects.tsx:50`), the device panel (`DevicePanel.tsx:554`).
    - `POST /skill/{name}` first calls `begin_run`. If a Stop is still in flight, it returns a refusal and runs nothing (`api/skills.py:236-237`).

    ??? note "Details: doors that are not typed skill calls"
        - Dashboard **poses** run through `POST /poses/{id}/run` (`api.ts:756`), not `/skill`. Not followed further.
        - Dashboard **buttons** are stored as a label and a `plan` text (`api/buttons.py:101-104`), so they are text, not a typed skill call. How a button press is sent: not traced.
        - **Fleet:** only `POST /fleet/requests` with `text` and `lang` (`robot_fleet/api.py:46-48`). No typed route for one robot's skill was found in `robot_fleet` (a search of the route list, `api.py:143-223`); the `fleet_pangyo7f` repo was not searched again for this page.
        - Reminder from [Control from Python](../70-how-to/control-from-python.md): there is no login; a call that moves the robot must come from the robot's own network.

=== "Real code"

    ```python linenums="71" title="robot_agent/robot_agent/cli.py, lines 71-82 (argv to name and params)"
    --8<-- "robot_agent/robot_agent/cli.py:71:82"
    ```

    ```python linenums="127" title="robot_agent/robot_agent/cli.py, lines 127-129 (the CLI call)"
    --8<-- "robot_agent/robot_agent/cli.py:127:129"
    ```

    ```python linenums="229" title="robot_agent/robot_agent/api/skills.py, lines 229-240 (POST /skill/{name})"
    --8<-- "robot_agent/robot_agent/api/skills.py:229:240"
    ```

    ```python linenums="33" title="robot_agent/examples/robot_control.py, lines 33-35 (skill)"
    --8<-- "robot_agent/examples/robot_control.py:33:35"
    ```

    ```ts linenums="997" title="robotapp/frontend/lib/api.ts, lines 997-1004 (runSkill)"
    --8<-- "robotapp/frontend/lib/api.ts:997:1004"
    ```

    ```ts linenums="283" title="robotapp/frontend/components/MapPanel.tsx, lines 283-284 (a map click)"
    --8<-- "robotapp/frontend/components/MapPanel.tsx:283:284"
    ```

## 5. Shared tail: skill call to ROS

=== "Idea"

    **The same path on the AI Worker, with every link.** Skills (top), the links they use (middle), what is on the other side (bottom), and how the vision path finds a 3D point. The figure keeps its text size: on a narrow page, scroll it sideways.

    <div class="big-figure"><img src="img/skill-to-hardware.svg" alt="AI Worker skills, their links to VisionServe, vlaserve, the motion service and ROS, and the vision path"></div>

    *Read from code, not run. The old name `pyconnect` is gone: the bus is `get_bus()` in `connect/` (`ROBOT_AGENT_BUS`: `ros2` or `fake`). The VLA skill sends joint topics itself and does not go through the motion service. Not traced: the inside of the `pick` and `grip` skills, and which `robot_body` backend serves the real robot.*

    **In one line:** the registry runs the skill's code; the skill's targets are checked against the joint limits in `robot_body`; the driver sends them to ROS. The middle of this path was **not traced**.

    ![The shared tail, from skill call to ROS action](img/df-tail.svg)

    *Left to right. The block "Joint targets" is marked not traced. For the SG2 the ROS action is `/<controller>/follow_joint_trajectory`.*

    | Step | What happens | Where |
    |---|---|---|
    | Estop gate | with the emergency stop latched, nothing runs | `skill_registry.py:217-218` |
    | Run the skill | an `internal` skill is imported and called with `func(node=node, **params)`; an HTTP skill goes to `call_http_skill` | `skill_registry.py:258-288` |
    | Answer | the registry returns a **dict** (`isdone`, `msg`); the prompt lane turns it into a `SkillResult` (`ok`, `code`, `msg`, `data`) with `run_skill`; the typed lane keeps the dict (`step_answer`) | `robot.py:317-336`, `contract/types.py:67-76` |
    | Skill to joints | **not traced** (see the box) | n/a |
    | Limit check (sim, service) | `clip_to_limits` clips each target to the profile's lower and upper limit | `backend/base.py:46-50` |
    | Limit check (real hardware) | `_clip_all` clips each target from the **real** position read now: a step limit, then the position limit | `backend/hardware.py:120-130`, `backend/safety.py:56-68` |
    | Driver | hardware: `Transport.send(clipped)`; sim: `apply_joint_trajectory(controller, joint_names, points)` | `hardware.py:105-117`, `simros/bridge.py:56-58` |
    | ROS call | a `FollowJointTrajectory` goal to `/<controller>/follow_joint_trajectory` | `ffw_sg2.yaml:611-614` |

    !!! note "Not traced"
        - **Skill to joints.** Which skill turns a target pose into joint targets (an inverse-kinematics call), and where, was not found. A kinematics module exists in `robot_body/kinematics/chain.py`, and `aiworker_robot/tests/test_pick_skill.py` exists; neither was read.
        - **A lead, not a finding.** The `aiworker_robot` skills use a `MotionClient`. Its docstring says "Moves go through POST /command" to the robot service (`skills/_motion_client.py:3-4`). That service clips targets with `clip_to_limits` (`service/motion.py:113`). What sits between the skill and that call was not read.
        - **Which backend runs.** `fake`, `mujoco`, `isaac` and `hardware` backends exist in `robot_body/backend/`. How one is chosen at run time was not traced.
        - **A real joint vector from a run.** None was found in a run log. The joint **names** are real (Config tab).

    ??? note "Details: what the limit check does and does not do"
        - `clip_to_limits` clips: a target above `upper` becomes `upper`. The comment calls the body "the last line of defence" (`base.py:47`).
        - The hardware path is stricter. It reads the real position, refuses when the position is unknown (`hardware.py:127-128`), and allows only a small step per command: `min(max_step, max_velocity * dt)` (`safety.py:47-53`).
        - The hardware path also refuses a command when disarmed or when the estop is latched (`hardware.py:109-112`).
        - Which of the two paths a given skill reaches depends on the backend chosen: **not traced**.
        - The estop gate at the top of the tail applies to both lanes, since both call `execute`.

=== "Real code"

    ```python linenums="205" title="robot_agent/robot_agent/core/skill_registry.py, lines 205-218 (execute, and the estop gate)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:205:218"
    ```

    ```python linenums="258" title="robot_agent/robot_agent/core/skill_registry.py, lines 258-268 (run an internal skill)"
    --8<-- "robot_agent/robot_agent/core/skill_registry.py:258:268"
    ```

    ```python linenums="317" title="robot_agent/robot_agent/core/planning/robot.py, lines 317-336 (run_skill: dict to SkillResult)"
    --8<-- "robot_agent/robot_agent/core/planning/robot.py:317:336"
    ```

    ```python linenums="67" title="robot_agent/robot_agent/contract/types.py, lines 67-76 (SkillResult)"
    --8<-- "robot_agent/robot_agent/contract/types.py:67:76"
    ```

    ```python linenums="46" title="robot_body/robot_body/backend/base.py, lines 46-50 (clip_to_limits)"
    --8<-- "robot_body/robot_body/backend/base.py:46:50"
    ```

    ```python linenums="105" title="robot_body/robot_body/backend/hardware.py, lines 105-117 (validate, clip, send)"
    --8<-- "robot_body/robot_body/backend/hardware.py:105:117"
    ```

    ```python linenums="120" title="robot_body/robot_body/backend/hardware.py, lines 120-130 (_clip_all)"
    --8<-- "robot_body/robot_body/backend/hardware.py:120:130"
    ```

    ```python linenums="56" title="robot_body/robot_body/backend/safety.py, lines 56-68 (clip_target)"
    --8<-- "robot_body/robot_body/backend/safety.py:56:68"
    ```

    ```python linenums="56" title="robot_body/robot_body/simros/bridge.py, lines 56-58 (the driver's call in the sim)"
    --8<-- "robot_body/robot_body/simros/bridge.py:56:58"
    ```

    ```python linenums="1" title="aiworker_robot/aiworker_robot/skills/_motion_client.py, lines 1-4 (the lead: moves go through POST /command)"
    --8<-- "aiworker_robot/aiworker_robot/skills/_motion_client.py:1:4"
    ```

    ```python linenums="99" title="robot_body/robot_body/service/motion.py, lines 99-113 (the service clips targets)"
    --8<-- "robot_body/robot_body/service/motion.py:99:113"
    ```

=== "Config"

    Real files of the `ffw_sg2` (SG2) robot. The profile names the four controllers and the ROS action:

    ```yaml linenums="603" title="aiworker_robot/profile/ffw_sg2.yaml, lines 603-614 (controllers and action_pattern)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:603:614"
    ```

    The executor file lists the joint names of the left arm and its action topic:

    ```yaml linenums="1" title="aiworker_robot/profile/ffw_sg2/ffw_sg2_follower_initial_positions.yaml, lines 1-19 (left arm joints, action topic)"
    --8<-- "aiworker_robot/profile/ffw_sg2/ffw_sg2_follower_initial_positions.yaml:1:19"
    ```

    The `home` row is the file's own start pose (all zeros), not a skill's target.

## 6. Where the two lanes differ

=== "Idea"

    **In one line:** the prompt lane adds a planner, a plan check and a step check around the skill call; the typed lane does not. The skill call and everything after it are the same.

    <!-- no-diagram: a comparison table is the content here; the two lanes are drawn in the figures of sections 1 and 4 -->

    | Question | Prompt lane | Typed lane |
    |---|---|---|
    | Is a planner used? | yes; not when `direct` is set | no |
    | Is the plan screened and certified before moving? | yes (`loop.py:641`, `:676-700`) | no; only "skill not registered" and the estop gate |
    | Is each step verified after it runs? | yes (`loop.py:789`) | no |
    | Does it have a `run_id` and a run record? | yes: `run_start.begin` makes a run; the loop's events carry `run_id` (`loop.py:602-603`) | **only if a run is already open** (`record.py:511-516`) |
    | Are the joint limits applied? | yes, in the shared tail | yes, the same tail |
    | Is the estop gate applied? | yes | yes |

    !!! note "The code and the first brief disagree on the run record"
        The brief for this page said both lanes have a `run_id` and a RunRecord. In the code, `observed_skill` records a skill call only when `current_record()` finds an open run, and does nothing otherwise. `POST /skill/{name}` does not start a run in the code read (`api/skills.py:229-240`). So a typed call that arrives while no run is open leaves no run record. Not run, so not seen on a live server.

    ??? note "Details: why a typed call still stops on a Stop"
        `execute_skill` wraps the call in `stopped_work.running(name)` and checks `begin_run` first (`api/skills.py:235-237`). The registry does the same inside `execute` (`skill_registry.py:210`). That is how a Stop reaches a typed call.

=== "Real code"

    ```python linenums="641" title="robot_agent/robot_agent/core/planning/loop.py, lines 641-642 (screen the plan)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:641:642"
    ```

    ```python linenums="789" title="robot_agent/robot_agent/core/planning/loop.py, lines 789-791 (verify the step)"
    --8<-- "robot_agent/robot_agent/core/planning/loop.py:789:791"
    ```

    ```python linenums="511" title="robot_agent/robot_agent/observe/record.py, lines 511-516 (a record only when a run is open)"
    --8<-- "robot_agent/robot_agent/observe/record.py:511:516"
    ```

    ```python linenums="229" title="robot_agent/robot_agent/api/skills.py, lines 229-238 (the typed call: no planner, no screen)"
    --8<-- "robot_agent/robot_agent/api/skills.py:229:238"
    ```

## Sources and status

- **Read:** `robotapp/frontend/{app/page.tsx,lib/api.ts,lib/planner.ts,components/MapPanel.tsx,components/mapObjects.tsx}`; `robot_agent/robot_agent/{cli.py,api/agent.py,api/skills.py,api/run_start.py,api/buttons.py,api/planner.py,core/unified_agent.py,core/skill_registry.py,core/run_control.py,core/planning/{loop,mapper,robot,planner_names,verify_vlm}.py,core/planning/backends/llm_direct.py,contract/{legacy_adapter,types}.py,observe/record.py}`; `robot_agent/docs/ACTION_MAPPER_SPEC.md`; `robot_agent/examples/robot_control.py`; `robot_agent/tests/test_plan_check.py` and the recorded test run `tests/golden/cassettes/pick_fails_twice_replan.cassette.json`; `aiworker_robot/aiworker_robot/configs/sage_namemap.py`, `skills/_motion_client.py` (docstring only), `profile/ffw_sg2.yaml`, `profile/ffw_sg2/ffw_sg2_follower_initial_positions.yaml`; `robot_body/robot_body/{backend/{base,hardware,safety,transport}.py,service/motion.py,simros/{bridge,contract}.py}`; `robot_fleet/robot_fleet/api.py`.
- **Not run:** no robot, simulator or server was started, and no test was run. The screenshots of the dashboard are not taken yet.
- **Corrections to the first brief (the code wins):** the dashboard default planner is `sage` (becomes `assist`), not `grace`; the typed lane has no run record of its own; the registry returns a dict, and `SkillResult` is built by `run_skill` in the prompt lane.
- **Gaps:** skill to joints; which backend is chosen; a real joint vector; a real plan from a robot run; the manifest rule in `sage_namemap.py:4`; how `vlm_ask` gets its image.
- Cassette: a test fixture recorded with a scripted fake robot (`fakebot`). It shows the shape of a step and its skill call, not an `aiworker_robot` run.

## Check yourself

1. How can a sentence reach the robot, and how can a skill name reach it?
2. Does the planner see the camera picture? What does it see?
3. A typed call `find::apple` runs. Which of these are skipped: the planner, the plan screen, the joint limit check?
4. Which three facts about the shared tail were not traced?

??? success "Answers"
    1. A sentence: only by the WebSocket `/ws/agent` (the dashboard chat box, or `robot_control.py --plan`). A skill name: CLI, `POST /skill/{name}`, a Python script, or a dashboard panel.
    2. No. It sees the task text, a text description of the scene (`obs`) and the names of visible objects. A picture can be used only later, by the optional VLM post-check.
    3. The planner and the plan screen are skipped. The joint limit check is not: it sits in the shared tail, after the skill call.
    4. Which skill turns a pose into joint targets; which backend is chosen at run time; a real joint vector from a run.

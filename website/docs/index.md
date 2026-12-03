---
hide:
  - navigation
---

# robot_agent framework

**A robot-agnostic core that turns a typed request into checked robot actions, with the robot, the planner, the dashboard and the simulators plugged in around it.**

You give it a task in words, for example "Bring the apple from the desk to the dining table". It understands the request, asks a planner for a list of steps, checks the plan before the robot moves, runs the steps through the robot's own skills, and writes a record of the run that you can replay on a laptop. It is written for people who integrate a new robot, researchers who use or benchmark task planners, and the team that operates the dashboard.

## The robot as a body

In the body, this repo, `robot_agent`, is the **brain** and the **nerves**. Click a block to read about that part, or start with [The robot as a body](start/body.md).

<!-- python3 website/tools/body_figures.py body --code -->
<figure style="overflow-x:auto"><svg class="fd" role="img" aria-label="The robot as a body" width="770" height="233.2" viewBox="0 0 770 233.2"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">SENSES</text><text class="hd" x="166" y="20">BRAIN</text><text class="hd" x="330" y="20">NERVES</text><text class="hd" x="488" y="20">SKILLS</text><text class="hd" x="646" y="20">BODY</text><path class="edge" d="M122,68.0 C144.0,68.0 144.0,68.0 166,68.0" marker-end="url(#arr)"/><rect class="lbg" x="128.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="144.0" y="71.0" text-anchor="middle">asks</text><path class="edge" d="M226.0,97.5 L226.0,154.2" marker-end="url(#arr)"/><rect class="lbg" x="202.2" y="116.85" width="55.6" height="16" rx="3"/><text class="lab" x="230.0" y="128.85" text-anchor="middle">consults</text><path class="edge" d="M286,68.0 C308.0,68.0 308.0,68.0 330,68.0" marker-end="url(#arr)"/><rect class="lbg" x="286.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="308.0" y="71.0" text-anchor="middle">orders</text><path class="edge" d="M444,68.0 C466.0,68.0 466.0,68.0 488,68.0" marker-end="url(#arr)"/><rect class="lbg" x="447.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="466.0" y="71.0" text-anchor="middle">calls</text><path class="edge" d="M545.0,97.5 L545.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="533.6" y="120.6" width="30.8" height="16" rx="3"/><text class="lab" x="549.0" y="132.6" text-anchor="middle">uses</text><path class="edge dash" d="M602,68.0 C624.0,68.0 624.0,68.0 646,68.0" marker-end="url(#arr)"/><rect class="lbg" x="611.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="624.0" y="71.0" text-anchor="middle">sim</text><path class="edge" d="M703.0,97.5 L703.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="694.7" y="120.6" width="24.6" height="16" rx="3"/><text class="lab" x="707.0" y="132.6" text-anchor="middle">has</text><a class="blk" href="start/body/#senses"><title>Senses, voice: details</title><rect class="nb " x="10" y="38.5" width="112" height="59" rx="6"/><text class="t" x="66.0" y="57.5" text-anchor="middle">Senses, voice</text><text class="s" x="66.0" y="72.5" text-anchor="middle">robotapp</text><text class="s" x="66.0" y="87.5" text-anchor="middle">talks to people</text></a><a class="cb-link" href="https://github.com/mtbui2010/robotapp/blob/fb9501f/frontend/lib/api.ts#L860-L862" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="94" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="108" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#brain"><title>Brain: details</title><rect class="nb " x="166" y="38.5" width="120" height="59" rx="6"/><text class="t" x="226.0" y="57.5" text-anchor="middle">Brain</text><text class="s" x="226.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="226.0" y="87.5" text-anchor="middle">commands</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/assist_loop.py#L386-L392" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="258" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="272" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#understanding"><title>Understanding: details</title><rect class="nb " x="166" y="154.2" width="120" height="74" rx="6"/><text class="t" x="226.0" y="173.2" text-anchor="middle">Understanding</text><text class="s" x="226.0" y="188.2" text-anchor="middle">embodiplan</text><text class="s" x="226.0" y="203.2" text-anchor="middle">vision, language,</text><text class="s" x="226.0" y="218.2" text-anchor="middle">speech servers</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/core/planning/backends/pyplanner_sage.py#L222-L223" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="258" y="146.2" width="28" height="15" rx="3"/><text class="ct" x="272" y="158.2" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#nerves"><title>Nerves: details</title><rect class="nb " x="330" y="38.5" width="114" height="59" rx="6"/><text class="t" x="387.0" y="57.5" text-anchor="middle">Nerves</text><text class="s" x="387.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="387.0" y="87.5" text-anchor="middle">bus, connections</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_agent/blob/c38f6b3/robot_agent/connect/ros/node.py#L301-L320" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="416" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="430" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#skills"><title>Skills: details</title><rect class="nb " x="488" y="38.5" width="114" height="59" rx="6"/><text class="t" x="545.0" y="57.5" text-anchor="middle">Skills</text><text class="s" x="545.0" y="72.5" text-anchor="middle">kcare_robot</text><text class="s" x="545.0" y="87.5" text-anchor="middle">aiworker_robot</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/configs/skills_config.py#L6-L40" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="574" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="588" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#vla"><title>VLA skill: details</title><rect class="nb " x="488" y="161.7" width="114" height="59" rx="6"/><text class="t" x="545.0" y="180.7" text-anchor="middle">VLA skill</text><text class="s" x="545.0" y="195.7" text-anchor="middle">vlaserve</text><text class="s" x="545.0" y="210.7" text-anchor="middle">practised motion</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/pi05_act.py#L19-L22" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="574" y="153.7" width="28" height="15" rx="3"/><text class="ct" x="588" y="165.7" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#body"><title>Body frame: details</title><rect class="nb " x="646" y="38.5" width="114" height="59" rx="6"/><text class="t" x="703.0" y="57.5" text-anchor="middle">Body frame</text><text class="s" x="703.0" y="72.5" text-anchor="middle">robot_body</text><text class="s" x="703.0" y="87.5" text-anchor="middle">limits, reflexes</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L105-L131" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="732" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="746" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="start/body/#eyes"><title>Eyes: details</title><rect class="nb " x="646" y="161.7" width="114" height="59" rx="6"/><text class="t" x="703.0" y="180.7" text-anchor="middle">Eyes</text><text class="s" x="703.0" y="195.7" text-anchor="middle">cameras and</text><text class="s" x="703.0" y="210.7" text-anchor="middle">sensors</text></a><a class="cb-link" href="https://github.com/mtbui2010/kcare_robot/blob/4d8c55c/kcare_robot/skills/_recognition_helpers.py#L52-L71" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="732" y="153.7" width="28" height="15" rx="3"/><text class="ct" x="746" y="165.7" text-anchor="middle">&lt;/&gt;</text></a></svg></figure>

The picture is a simplification, and some of it is [not true yet](start/body.md#not-yet): for example, the body frame does not guard the real robot today. Which repo depends on which is in [Repo map and versions](start/repo-map.md).

## One core, many robots

The core is built to be independent of any one robot, model, language or benchmark. Everything specific is declared as data, in a **pack**, and each entry can carry a source label. In 2026 the core was refactored ("level B") to move the household vocabulary out of the loop code and into such a pack. The recorded checks say the behaviour did not change. What is checked, and what is not claimed, is on one page: [One core, many robots](concepts/generality.md).


## Start here

0. [The robot as a body](start/body.md): which repo is which part of the body, and the two ways to command the robot. Read this first if you are new. Then [The map of the repos](start/map.md): the same system in five technical blocks (PEOPLE, BRAIN, ROBOT REPOS, BODY, WORLD), with smaller pictures for each question.
1. [Key ideas](start/key-ideas.md): seven ideas that explain the design, each with a place in the code.
2. [Architecture](start/architecture.md): the layers, and one command followed from the dashboard to the robot and back.
   Then read [One core, many robots](concepts/generality.md): what is core, what is declared data, and how to check it.
3. [Run the whole system](start/run-the-system.md): what each set-up needs. Only the offline set-up was run.
4. [Repo map and versions](start/repo-map.md): the repos, their version pins and the commits this site was checked against.
5. [Glossary](start/glossary.md): every internal term in plain words.

## Where to go

| If you want to ... | Read |
|---|---|
| Integrate a new robot | [Add a robot](guides/add-a-robot.md), then [A robot as data](concepts/robot-as-data.md) and [Contract: robot package and core](contracts/robot-package.md). Add behaviour with [Add a skill](guides/add-a-skill.md). |
| Benchmark a planner | [Benchmark a planner](guides/benchmark-a-planner.md) and [Add a planner](guides/add-a-planner.md), with [Planners and loops](concepts/planners.md) behind them. |
| Understand a failed run | [Debug a failed run](guides/debug-a-failed-run.md), [Skills, results, failure codes](concepts/skills-and-failures.md), [Checks before motion](concepts/checks-before-motion.md) and [Runs and records](concepts/runs-and-records.md). |
| Operate the dashboard | [Contract: dashboard and core](contracts/dashboard-api.md), the [dashboard repo page](repos/robotapp.md) and the dashboard's own [site](https://mtbui2010.github.io/robotapp/). |
| Know what is broken today | [Known pitfalls](reference/known-pitfalls.md). |

## Verified so far

What was run for these pages was offline, on the machine used to write them:

- The hub's planning loop on its **fake robot**, with a scripted language model and a scripted planner. A failed `Find` led to a search, a replan and a successful end. See [The closed loop](concepts/closed-loop.md) and [Run the whole system](start/run-the-system.md). The run was repeated on the current engine (`robot_agent` `3269923`, `embodiplan` `76da520`) and printed the same events.
- Failure, check and record behaviour on the same fake robot: [Skills, results, failure codes](concepts/skills-and-failures.md), [Checks before motion](concepts/checks-before-motion.md), [Runs and records](concepts/runs-and-records.md) (including an offline replay) and [Debug a failed run](guides/debug-a-failed-run.md).
- A small robot package and a manifest check, without ROS: [Add a robot](guides/add-a-robot.md) and [A robot as data](concepts/robot-as-data.md).
- The **symbolic simulator** (`symbolic_robot`): listing its domains and planners, and small smoke runs of the household benchmark with the two reference planners that need no language model. They show the output format only, not results. They were run at an older `symbolic_robot` commit and were not repeated. See [symbolic_robot](repos/symbolic-robot.md) and [Benchmark a planner](guides/benchmark-a-planner.md).

## Not yet

- **No real robot, no ROS, no MuJoCo and no real language model** were used. Pages that describe those parts are read from code and are marked "not run".
- **The pages were not written from a test run.** Where a test is mentioned, the page says what the test checks, from reading it. For the record, `pytest tests` on the merged code `3269923` gave 2827 passed and 4 skipped (run on 2026-11-20, with a fake robot and scripted planner; no real robot, no real language model).
- The pages describe the **committed code at the pinned commits**. The `robot_agent` pin `3269923` (`main` plus the merge of `live/no-ros`) was pushed to GitHub `main` on 2026-11-20, so its code links resolve. The other pins were on the remote-tracking branches known locally when the pages were checked.
- Known defects are written as current behaviour in [Known pitfalls](reference/known-pitfalls.md).

## The repos

The physics simulation that used to be the repo `kcare_sim` is now the simulation part (`sim/`) of `kcare_robot`: see [kcare_robot](repos/kcare-robot.md#simulation-part).

| Repo | Role | GitHub | Page here |
|---|---|---|---|
| `robot_agent` | The hub: robot contract, planning loops, run manager, records, API | [repo](https://github.com/mtbui2010/robot_agent) | This site |
| `embodiplan` | Planner library and the action model | [repo](https://github.com/mtbui2010/embodiplan) | [embodiplan](repos/embodiplan.md) |
| `kcare_robot` | Robot package for one real mobile manipulator | [repo](https://github.com/mtbui2010/kcare_robot) | [kcare_robot](repos/kcare-robot.md) |
| `robotapp` | Web dashboard | [repo](https://github.com/mtbui2010/robotapp) | [robotapp](repos/robotapp.md) |
| `aiworker_robot` | Robot repo for the ROBOTIS AI Worker: MuJoCo sim with three workshop scenes | [repo](https://github.com/mtbui2010/aiworker_robot) | [aiworker_robot](repos/aiworker-robot.md) |
| `robot_body` | The shared body of a robot: profile, backends, safety clip, ports, `make run` rules | [repo](https://github.com/mtbui2010/robot_body) | [robot_body](repos/robot-body.md) |
| `symbolic_robot` | Symbolic simulator and planner benchmark | [repo](https://github.com/mtbui2010/symbolic_robot) | [symbolic_robot](repos/symbolic-robot.md) |

More detail, including which repos have their own documentation site, is in [Other repos](repos/index.md).

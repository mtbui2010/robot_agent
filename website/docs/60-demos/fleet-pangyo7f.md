# Demo: a fleet of five robots (`fleet_pangyo7f`)

**Level: Use + Understand.** New here? Read [Home](../index.md). The tool that runs a fleet: [Fleet manager overview](../40-robot_fleet/overview.md). The dashboard: [robotapp overview](../50-robotapp/overview.md). Each section has two tabs: **Idea** (short) and **Real code** (lines embedded from the repositories); a third tab, **Config**, shows the real `.yaml` or `.json` file when the section has one.

**In one sentence:** `fleet_pangyo7f` is a small repo of **data and port numbers** that puts five simulated robots on one map (7th floor, Pangyo), so the fleet manager can send them goals.

!!! warning "Simulation only; nothing here was run"
    - This page is read from files. `make run` in any mode was **not run**.
    - The README says it too: "Known gaps (nothing of this fleet was run)" (`fleet_pangyo7f/README.md:65`).
    - Old logs in `run/` show the five brains and the manager **came up**. No goal was sent: the manager log has `GET` lines and one `POST /fleet/presets/check` (a check, nothing moves), and no `/start`, `/run` or `/requests`. "A robot reached a goal" is **not found in the repository**.
    - `make run` with no `SIM` is the **real** fleet: refused without `CONFIRM_REAL=1`; then only the manager starts (`robot_fleet/mk/fleet.mk:111-112`). All five robots here are `real: false`.
    - A script in section 5 can start the preset. If a real robot is ever added, it moves too.

## 1. The picture

=== "Idea"

    **In one line:** a dashboard talks to one manager; the manager talks to five brains; the brains drive five robots in one shared world.

    ![Dashboard, manager, brains, world, map](img/demo-fleet-overview.svg)

    *Teal: the manager that decides who does what. Orange: the real-fleet mode, refused unless you say `CONFIRM_REAL=1`.*

    | Part | Repo | Port | What it is |
    |---|---|---|---|
    | Dashboard | `robotapp` | 3007 | `make run FLEET=1` in `robotapp` picks the manager (`README.md:13`) |
    | Manager | `robot_fleet` | **8100** | one HTTP server; knows the five robots and the places |
    | Brain (one per robot) | `robot_agent` | **8332 .. 8372** | plans and runs the steps of one robot |
    | World | `robot_body` | **8232 .. 8272** | one MuJoCo (or Isaac) process that holds all five robots |
    | World camera | `robot_body` | 8199 | read-only top-down view (`site/site.yaml:5`) |

    Rule: brain port = world-service port **+ 100** (`README.md:19`).

=== "Real code"

    ```text linenums="1" title="fleet_pangyo7f/help.mk, lines 1-11 (the modes and the ports)"
    --8<-- "fleet_pangyo7f/help.mk:1:11"
    ```

    ```markdown linenums="12" title="fleet_pangyo7f/README.md, lines 12-14 (the dashboard)"
    --8<-- "fleet_pangyo7f/README.md:12:14"
    ```

    ```markdown linenums="18" title="fleet_pangyo7f/README.md, lines 18-20 (the ports, brain = service + 100)"
    --8<-- "fleet_pangyo7f/README.md:18:20"
    ```

=== "Config"

    The site file of the fleet: manager URL, camera and doors. It is read, not run.

    ```yaml linenums="1" title="fleet_pangyo7f/site/site.yaml, lines 1-9 (the site: manager, camera, doors)"
    --8<-- "fleet_pangyo7f/site/site.yaml:1:9"
    ```

## 2. The five robots

=== "Idea"

    **In one line:** the manager calls each brain by the `url` in `fleet.yaml`; each brain talks to its own service in the one world file.

    ![Manager, five robots, one world](img/demo-fleet-robots.svg)

    *Read left to right: the manager, the five robots with their ports, the one world file.*

    | Robot | Variant | Slot | Brain | World service | Start x, y (m) | Goal place |
    |---|---|---|---|---|---|---|
    | `omni300` | `omni_robot` | 3 | 8332 | 8232 | 6.15, 17.45 | `door_front_06` |
    | `gocart180` | `gocart_robot` | 4 | 8342 | 8242 | 18.27, 4.60 | `door_front_02` |
    | `gocart250` | `gocart_robot` | 5 | 8352 | 8252 | 17.57, 19.30 | `door_front_01` |
    | `gocart1000` | `gocart_robot` | 6 | 8362 | 8262 | 39.20, 9.85 | `hall_02` |
    | `gocart1500` | `gocart_robot` | 7 | 8372 | 8272 | 3.20, 11.25 | `hall_01` |

    From `README.md:39-45` and `worlds/five_robots_7f/world.yaml`. Poses are `assumed`, in the map frame `pangyo_7f`. All five touch no real robot.

=== "Real code"

    ```markdown linenums="39" title="fleet_pangyo7f/README.md, lines 39-45 (robots, slots, ports, poses, goals)"
    --8<-- "fleet_pangyo7f/README.md:39:45"
    ```

=== "Config"

    The manager reads `fleet.yaml` (id, url, real) and the world file holds the robots and their poses. Both are read, not run.

    ```yaml linenums="1" title="fleet_pangyo7f/fleet.yaml, lines 1-16 (what the manager loads: id, url, real)"
    --8<-- "fleet_pangyo7f/fleet.yaml:1:16"
    ```

    ```yaml linenums="22" title="fleet_pangyo7f/worlds/five_robots_7f/world.yaml, lines 22-38 (two robots of the world)"
    --8<-- "fleet_pangyo7f/worlds/five_robots_7f/world.yaml:22:38"
    ```

## 3. One goal: where it goes

=== "Idea"

    **In one line:** a Quick task becomes one plan text per robot; the manager sends each text to its brain, and the brain moves the robot.

    ![One goal from the Quick task button to the world](img/dm-fleet-goal.svg)

    *Real example: the Quick task `default` gives `gocart180` the step `goto::door_front_02` (`presets.json`). The orange block is a known gap, not a run result.*

    | Step | Who | What happens | Where (read from code) |
    |---|---|---|---|
    | 1 | Dashboard | "Quick tasks" loads `presets.json`: one plan per robot, all in parallel | `presets.json` |
    | 2 | Manager | sends the plan text of each robot to its brain | `preset_exec.py:385` (`run_plan_job`) |
    | 3 | Brain | gets the text on a WebSocket `url + /ws/agent` and runs the step | `spoke.py:46`, `spoke_plan.py:58` |
    | 4 | World | the brain's commands move the robot in the shared world | `worlds/five_robots_7f/world.yaml` |
    | 5 | Brain | a place its repo does not map ends `absent` | `README.md:67-68` |

    The manager never moves a robot itself (`README.md:30`). The brains do.

    ??? note "Details: doors, and which goals will end `absent`"
        - Three places are `exclusive` (one robot at a time): `door_front_02`, `door_front_01`, `door_front_06` (`fleet.yaml:49-52`). Approval is `auto` (`fleet.yaml:54`).
        - `gocart_robot` maps only `door_front_02`, `door_front_01` and `hall_02`. So `hall_01` (for `gocart1500`) and `door_front_06` (for `omni300`) end `absent` until that repo maps them. `omni_robot` has no `WORLD` or `MAP`: `goto` to any Pangyo place ends `absent` (`README.md:67-68`).
        - These are README statements, not run results.

=== "Real code"

    ```python linenums="380" title="robot_fleet/robot_fleet/preset_exec.py, lines 380-387 (the manager sends the text)"
    --8<-- "robot_fleet/robot_fleet/preset_exec.py:380:387"
    ```

    ```python linenums="58" title="robot_fleet/robot_fleet/spoke_plan.py, lines 58-61 (run_plan: the direct plan message)"
    --8<-- "robot_fleet/robot_fleet/spoke_plan.py:58:61"
    ```

    ```python linenums="40" title="robot_fleet/robot_fleet/spoke.py, lines 40-46 (the brain's WebSocket address)"
    --8<-- "robot_fleet/robot_fleet/spoke.py:40:46"
    ```

    ```markdown linenums="65" title="fleet_pangyo7f/README.md, lines 65-68 (the known gaps)"
    --8<-- "fleet_pangyo7f/README.md:65:68"
    ```

    ```markdown linenums="30" title="fleet_pangyo7f/README.md, lines 30-30 (the fleet never moves a robot itself)"
    --8<-- "fleet_pangyo7f/README.md:30:30"
    ```

=== "Config"

    `presets.json` is the saved Quick task; `fleet.yaml` marks the exclusive doors. Both are read, not run.

    ```json linenums="1" title="fleet_pangyo7f/presets.json, lines 1-11 (the Quick task default)"
    --8<-- "fleet_pangyo7f/presets.json:1:11"
    ```

    ```yaml linenums="49" title="fleet_pangyo7f/fleet.yaml, lines 49-54 (exclusive doors, approval auto)"
    --8<-- "fleet_pangyo7f/fleet.yaml:49:54"
    ```

## 4. Start here (nothing below was run, except `make help` and `make -n`)

=== "Idea"

    **In one line:** `make run SIM=<mode>` clears the other world, starts the world, the five brains and the manager; with no `SIM` it refuses.

    ![The steps of make run SIM=mujoco](img/dm2-fl-start.svg)

    *Order read from `make -n run SIM=mujoco`. Orange: no `SIM` is the real fleet, refused without `CONFIRM_REAL=1`.*

    | I want to | Command | Note |
    |---|---|---|
    | See the modes | `make help` | I ran it; it prints the list of `help.mk` (section 1) |
    | MuJoCo world + 5 brains | `make run SIM=mujoco` | world on the host, brains in box `sim_humble` |
    | Isaac world | `make run SIM=isaac OMNI_KIT_ACCEPT_EULA=YES` | needs a free GPU |
    | One sim process per robot | `make run SIM=procs` | each robot repo's own `make run` |
    | Check / stop | `make status` / `make stop SIM=<same mode>` | `status` asks the manager on 8100 |
    | Dashboard | in `robotapp`: `make run FLEET=1`, open `http://localhost:3007` | `README.md:13` (section 1) |

    One world at a time: both worlds use the same ports. `SIM=mujoco` first stops the Isaac world (`Makefile:43`), and `SIM=isaac` stops the MuJoCo one (`Makefile:35`).

    ??? note "Details: what `make run SIM=mujoco` would do (output of `make -n`, trimmed)"
        I ran `make -n run SIM=mujoco` again on 2026-12-23 (it prints, starts nothing). The order of its lines:

        ```text
        make -C .../robot_body IN=box SIM= WORLD=.../world_isaac.yaml stop-world     (stop the Isaac world)
        bash .../robot_fleet/install/ensure_env.sh ensure                           (make sure the Python env exists)
        python -m robot_fleet.box_brains install --fleet-dir .                      (check the box)
        python -m robot_fleet.fleet_cli terminate --fleet-dir . --port 8100 ...      (stop an old manager)
        python -m robot_fleet.box_brains stop --fleet-dir .                         (stop old brains)
        python -m robot_fleet.box_brains world-up --fleet-dir . || ... run-world ...  (start the world)
        python -m robot_fleet.box_brains start --fleet-dir .                         (the five brains)
        python -m robot_fleet serve --config fleet.yaml --presets presets.json --host 127.0.0.1 --port 8100 ...
        ```

        A real start, `run/last-run-mujoco.log` (2026-12-18), trimmed:

        ```text
        brain gocart1000 up on 8362 (box pid 10222, service 8262)
        brain omni300 up on 8332 (box pid 10501, service 8232)
        RUNNING fleet_pangyo7f mujoco: API http://127.0.0.1:8100, 5 robots, approval in fleet.yaml, ...
        ```

=== "Real code"

    ```make linenums="37" title="fleet_pangyo7f/Makefile, lines 37-55 (one world at a time)"
    --8<-- "fleet_pangyo7f/Makefile:37:55"
    ```

    ```make linenums="109" title="robot_fleet/mk/fleet.mk, lines 109-113 (no SIM is refused)"
    --8<-- "robot_fleet/mk/fleet.mk:109:113"
    ```

    ```make linenums="72" title="robot_fleet/mk/fleet.mk, lines 72-78 (SERVE: the manager starts on 8100)"
    --8<-- "robot_fleet/mk/fleet.mk:72:78"
    ```

## 5. Control with Python

=== "Idea"

    **In one line:** two entries, both plain HTTP from this PC: one robot's brain (same script as the one-robot demo), or the manager on 8100 for the whole fleet.

    ![Two ways to command the fleet from Python](img/dm2-fl-control.svg)

    *Teal: the manager. Orange: the calls that start motion. Nothing here was run.*

    **Way 1: one robot.** Use `robot_agent/examples/robot_control.py` with the brain port of the robot table (section 2). The brain checks a plan and moves nothing:

    ```text
    python3 robot_agent/examples/robot_control.py --robot 127.0.0.1:8342 --check 'goto::door_front_02'
    ```

    The same script with `--plan` or `--skill` moves `gocart180`. The recipe and the failure table: [How to control a robot from Python](../70-how-to/control-from-python.md).

    **Way 2: the manager.** It has routes that send goals. The dashboard's Quick task uses the preset routes:

    | Route | Body | Moves robots? |
    |---|---|---|
    | `GET /fleet/robots`, `GET /fleet/presets`, `GET /fleet/preset-run` | none | No |
    | `POST /fleet/presets/check` | `{text}` | No: "Nothing moves, nothing is saved" |
    | `POST /fleet/presets/{name}/start` | `{operator}` | **Yes**: starts a saved preset (`default`) |
    | `POST /fleet/presets/run` | `{operator, text}` | **Yes**: runs a text that is not saved |
    | `POST /fleet/requests` | `{text, lang?}` | **Yes**: free text, understood in the background, then approved |
    | `POST /fleet/stop`, `POST /fleet/estop` | none | Stops. Open to every caller |

    Who may call: any program on this computer or its local network, with no login. A web page must be on the trusted list (`robot_fleet/docs/API.md`, "Who may command"). The robot list can be edited only from the manager computer.

    The run starts by itself only with `approval: auto`, every robot `real: false`, a checked first item and no warning; every later item waits for **Next** (`robot_fleet/docs/API.md:284-285`). The ready-made script `robot_fleet/examples/fleet_control.py` asks you to press Enter at each Next.

    ```python
    # Not run. Standard library only. The manager listens on 127.0.0.1:8100.
    import json
    import urllib.request

    FLEET = "http://127.0.0.1:8100"

    def post(path, body):
        request = urllib.request.Request(FLEET + path, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)

    text = json.load(open("presets.json"))["presets"][0]["text"]  # the saved goal set `default`
    print(post("/fleet/presets/check", {"text": text}))  # moves nothing, saves nothing
    # print(post("/fleet/presets/default/start", {"operator": "me"}))  # the five simulated robots move
    ```

    ??? note "Details: what is not known"
        - No run of these calls exists in the repository. The manager log in `run/fleet-8100.log` holds `GET` lines and one `POST /fleet/presets/check`; the brain logs of `gocart180`, `gocart250` and `omni300` hold one `POST /plan/check` each, no `/ws/agent`.
        - The old log `run/brains/mir250/brain.log` has `WebSocket /ws/agent` lines, but `mir250` is not in this fleet.
        - Use `fleet_control.py --run default --operator <name>` for a run you can watch; `--stop` stops the preset run and `--estop` stops every robot.

=== "Real code"

    ```python linenums="20" title="robot_agent/examples/robot_control.py, lines 20-25 (call: one robot's brain)"
    --8<-- "robot_agent/examples/robot_control.py:20:25"
    ```

    ```python linenums="82" title="robot_agent/examples/robot_control.py, lines 82-90 (--robot and the modes)"
    --8<-- "robot_agent/examples/robot_control.py:82:90"
    ```

    ```python linenums="143" title="robot_fleet/robot_fleet/api.py, lines 143-146 (GET /fleet/robots)"
    --8<-- "robot_fleet/robot_fleet/api.py:143:146"
    ```

    ```python linenums="153" title="robot_fleet/robot_fleet/api.py, lines 153-159 (POST /fleet/requests: free text)"
    --8<-- "robot_fleet/robot_fleet/api.py:153:159"
    ```

    ```python linenums="237" title="robot_fleet/robot_fleet/api_presets.py, lines 237-240 (the check route)"
    --8<-- "robot_fleet/robot_fleet/api_presets.py:237:240"
    ```

    ```python linenums="256" title="robot_fleet/robot_fleet/api_presets.py, lines 256-263 (the start routes)"
    --8<-- "robot_fleet/robot_fleet/api_presets.py:256:263"
    ```

    ```python linenums="20" title="robot_fleet/robot_fleet/dashboards.py, lines 20-25 (open and local-only routes)"
    --8<-- "robot_fleet/robot_fleet/dashboards.py:20:25"
    ```

    ```python linenums="225" title="robot_fleet/robot_fleet/trusted_dashboards.py, lines 225-237 (who may command)"
    --8<-- "robot_fleet/robot_fleet/trusted_dashboards.py:225:237"
    ```

    ```python linenums="27" title="robot_fleet/examples/fleet_control.py, lines 27-36 (call: the manager)"
    --8<-- "robot_fleet/examples/fleet_control.py:27:36"
    ```

    ```python linenums="52" title="robot_fleet/examples/fleet_control.py, lines 52-56 (start a preset)"
    --8<-- "robot_fleet/examples/fleet_control.py:52:56"
    ```

## 6. Where in the repo

=== "Idea"

    **In one line:** the repo holds facts only; a generator writes `fleet.yaml` and `site/robots.mk` from one file per robot.

    ![From a robot file to a served fleet](img/dm2-fl-ties.svg)

    *Real example: `site/robots/omni300.yaml` (slot 3) becomes the line `url: http://127.0.0.1:8332` in `fleet.yaml`. Teal: the generator, which lives in `robot_fleet`.*

    | Path | What it holds |
    |---|---|
    | `Makefile`, `help.mk` | variables only; rules come from `robot_fleet/mk/fleet.mk` |
    | `fleet.yaml` | what the manager loads: robots, places, `exclusive`, `policy` |
    | `site/site.yaml`, `site/robots/<id>.yaml` | site facts, one file per robot (slot, ports, pose) |
    | `site/robots.mk` | the same facts as Make variables; "generated, do not edit" (`site/robots.mk:1`) |
    | `worlds/five_robots_7f/world.yaml` | the world: five robots, poses, ports |
    | `presets.json` | the goal set `default` |
    | `run/` | old logs: `last-run-mujoco.log`, `fleet-8100.log`, `brains/*/brain.log` |

    ??? note "Details: how the files tie the framework repos together"
        The repos are tied by **names and ports in these files**, not by code in this repo.

        | File | Says | Used by |
        |---|---|---|
        | `site/site.yaml` | ROS `distro: humble`, `approval: auto`, manager URL, the `box:` | `robot_fleet.box_brains` |
        | `site/robots/<id>.yaml` | `repo`, `variant`, `pose`, `slot`, `ports`, `places` | the generator `make fleet` |
        | `fleet.yaml` | robot `id`, `url`, `real`, places, `policy` | `python -m robot_fleet serve` (`fleet.mk:76`) |

        From `site/robots/omni300.yaml:9-17`: `slot: 3`, `ports:` with `api: 8332`, `service: 8232`, `scene: 9031`, `ros_domain: 91`. `fleet.yaml:15-17` lists it to the manager as `url: http://127.0.0.1:8332`, `real: false`. Slot and ports are never typed by hand: the generator takes the next free slot from `python -m robot_body.ports show`.

    ??? note "Details: known gaps and where the sources disagree"
        - `site/world.yaml` is `assumed` and not in robot_body's world format. The old `worlds/three_robots_7f/world.yaml` (three robots) is not used.
        - **Disagreement (code wins):** `README.md:70` says `box.python` for `omni_robot` is `/envs/omni_venv/bin/python`. `site/site.yaml:17` says `/envs/gocart_venv/bin/python` ("omni_venv does not exist in sim_humble").
        - **Disagreement (code wins):** `CHANGELOG.md:13` says the Isaac world file uses ports 8442..8482. A newer entry (`CHANGELOG.md:10`) and `world_isaac.yaml:4` say it uses the ports of `world.yaml` (8232..8272).
        - The repo has no `CLAUDE.md`, `docs/` or `mk/` folder.

=== "Real code"

    ```make linenums="1" title="fleet_pangyo7f/site/robots.mk, lines 1-3 (generated: do not edit)"
    --8<-- "fleet_pangyo7f/site/robots.mk:1:3"
    ```

    ```make linenums="72" title="robot_fleet/mk/fleet.mk, lines 72-78 (the serve line reads fleet.yaml)"
    --8<-- "robot_fleet/mk/fleet.mk:72:78"
    ```

    ```markdown linenums="69" title="fleet_pangyo7f/README.md, lines 69-70 (the omni_venv claim)"
    --8<-- "fleet_pangyo7f/README.md:69:70"
    ```

    ```markdown linenums="10" title="fleet_pangyo7f/CHANGELOG.md, lines 10-13 (the Isaac ports claims)"
    --8<-- "fleet_pangyo7f/CHANGELOG.md:10:13"
    ```

=== "Config"

    The per-robot file, the file the manager loads, the box python and the Isaac world file. All are read, not run.

    ```yaml linenums="1" title="fleet_pangyo7f/site/robots/omni300.yaml, lines 1-17 (one robot's facts)"
    --8<-- "fleet_pangyo7f/site/robots/omni300.yaml:1:17"
    ```

    ```yaml linenums="15" title="fleet_pangyo7f/fleet.yaml, lines 15-17 (the same robot for the manager)"
    --8<-- "fleet_pangyo7f/fleet.yaml:15:17"
    ```

    ```yaml linenums="14" title="fleet_pangyo7f/site/site.yaml, lines 14-17 (box.python)"
    --8<-- "fleet_pangyo7f/site/site.yaml:14:17"
    ```

    ```yaml linenums="1" title="fleet_pangyo7f/worlds/five_robots_7f/world_isaac.yaml, lines 1-4 (same ports as world.yaml)"
    --8<-- "fleet_pangyo7f/worlds/five_robots_7f/world_isaac.yaml:1:4"
    ```

## Sources and status

Written from `fleet_pangyo7f/README.md`, `help.mk`, `Makefile`, `fleet.yaml`, `presets.json`, `site/`, `worlds/`, `run/`, and from `robot_fleet`: `mk/fleet.mk`, `robot_fleet/spoke.py`, `spoke_plan.py`, `preset_exec.py`, `api.py`, `api_presets.py`, `dashboards.py`, `trusted_dashboards.py`, `docs/API.md`, `examples/fleet_control.py`. **Run:** `make help`, `make -n run SIM=mujoco`. **Not run:** any `make run`, `make status`, the tests, the dashboard, any goal, any Python call of section 5.

## Check yourself

1. Which ports belong to the manager, the five brains and the world services?
2. Why can you not run the MuJoCo world and the Isaac world together?
3. Which manager route starts the saved Quick task `default`, and what does `POST /fleet/presets/check` do?

??? success "Answers"
    1. Manager 8100; brains 8332 to 8372; world services 8232 to 8272 (brain = service + 100).
    2. They use the same ports, so each mode stops the other first.
    3. `POST /fleet/presets/default/start` with `{"operator": "<name>"}`. The check route judges a text and moves nothing.

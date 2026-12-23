# How to add a robot

**Level: Use.** Read the [repo map](../00-start-here/repo-map.md) first, so you know what a "thin robot repo" is.

**Goal:** one command in `robot_body` writes a new, working, simulation-only robot repository next to it. You then replace its guessed numbers with real ones.

!!! warning "Simulation only"
    The new robot is a two-wheel placeholder. It has no Dockerfile and no real driver. A real robot needs step 8.

![Steps to add a robot](img/ht-add-robot.svg)

*Teal: the one step that writes files. Orange: a refusal and a risk. The example name is `demo`.*

| | |
|---|---|
| Command | `make new-robot NAME=<name> [DIR=<parent>] [SLOT=<0..9>] [KIND=mobile]` (run in `robot_body`) |
| Writes | one folder `<parent>/<name>_robot`, with `git init -b main`, **nothing committed** |
| Refuses | a bad or taken name, an existing folder, a taken slot. It then writes nothing. |
| Needs | `robot_body` and its Python; `robot_agent` and `embodiplan` in the same parent folder (the simulator container mounts only that folder) |

## Steps

=== "Idea"

    **In one line:** you type a name; the generator checks it, picks a free port slot, fills about 40 template files and runs `git init`. Then you replace the guesses.

    ![What the generator does with the name demo](img/ht2-robot-steps.svg)

    *Teal: the one block that writes files. Numbers are from a read-only probe of this workspace: slots 0 to 4 are used by five robots, so the lowest free slot is 5, and the templates make 40 files.*

    | # | Do this | Check it worked |
    |---|---|---|
    | 1 | Pick a name: 2 to 24 characters of `a-z 0-9 _`, start with a letter, no `__`, not ending in `_robot`. `robot`, `test`, `tests` are reserved. | `demo` is fine, `demo_robot` is refused |
    | 2 | Dry run: `make -n new-robot NAME=demo` | prints the recipe; no `demo_robot` folder appears |
    | 3 | Look at the ports of one slot: `PYTHONPATH=. python3 -B -m robot_body.ports show --slot 1 --distro humble` | `real=8210 api=8211 proof=8111 scene=9011 ros_domain=51 proof_domain=61` |
    | 4 | Generate: `make new-robot NAME=<name>` (add `SLOT=4` to ask for a slot) | `made <parent>/<name>_robot (git, branch main, nothing committed)` |
    | 5 | Look at what you got (box below) | the folder exists; `git log` in it is empty |
    | 6 | Replace each `source: assumed` value in `profile/<name>.yaml` with a real value and its source | `python -m robot_body.profile check profile/<name>.yaml` prints `ok ...` |
    | 7 | In the new repo: `make test PY=<python>`, `make check-robot PY=...`, `make run SIM=mujoco` | `RUNNING <name> mujoco: API http://127.0.0.1:<port>` |
    | 8 | Real hardware only: write `docs/VENDOR_STUDY.md`, then replace the driver stub | the backend **starts DISARMED** and refuses every command until a person arms it |

    Step 3 is a formula, no network, no server. It shows the ports of the slot you name. It does **not** list the free slots. The generator finds those itself: it picks the lowest free slot and sees only robots checked out beside the new repo or beside `robot_body` (`_pick_slot`, line 72).

    Step 7 is read from `robot_body/docs/new_robot.md` and is **Not run** here (it starts a simulator). `make check-robot` should show only `owner.screenshots` and `owner.video` as `FAIL`: a person must take those.

    ??? note "Details: what step 5 shows"
        | File or folder | What it is |
        |---|---|
        | `robot.yaml`, `variants/v1.yaml` | the robot's declaration and one variant; every value is `assumed` |
        | `profile/<name>.yaml` | the **RobotProfile**: joints, a `ready` pose, `ports.slot`, cameras, `tool`, `hardware_facts` ([profile page](../20-robot_body/internals/profile.md)) |
        | `<name>_robot/skills/` | six mobile skills `goto stop pause resume where_am_i call_lift` ([add a skill](add-a-skill.md)) |
        | `<name>_robot/configs/` | `skills_config.py`, `manifest.yaml`, `tasks.py`, two `skill_configs*.json` |
        | `sim/scenes/` | a primitives-only MuJoCo model: two wheels, a camera, a fixed outside camera, two objects |
        | `docs/ROBOT_CARD.md` | the list of OPEN questions you must answer |
        | `tests/`, `Makefile` | tests and a few-line Makefile wired by `mk/thin_robot.mk` |

    ??? note "Details: the dry run and the profile shape"
        `make -n` prints and runs nothing. A real dry run (the Python path is this machine's; the last line is empty because no `DIR`, `SLOT`, `KIND` was given):

        ```text
        $ cd robot_body && make -n new-robot NAME=demo
        name='demo'
        [ -n "$name" ] || { echo "usage: make new-robot NAME=<name> ..."; exit 2; }
        PYTHONPATH=<workdir>/robot_body <conda>/envs/kcare_mujoco/bin/python -B -m robot_body.newrobot "$name" \
        ```

        Every profile number has the shape `{value, source, ref}`. The generated profile passes the check. A read-only probe rendered the template for `demo` and loaded it:

        ```text
        $ python -m robot_body.profile check demo.yaml
        ok demo: 2 joints
        ```

        A real check on another robot: `python -m robot_body.profile check ../aiworker_robot/profile/ffw_sg2.yaml` printed `ok aiworker: 19 joints`.

        Name rule: `check_name` (line 50), `RESERVED` (line 31). Success text: `__main__.py` (**Not run**). `PY` default: `robot_body/Makefile`, line 3.

    For a robot that will run on real hardware, first read the maker's official way to run it and write `docs/VENDOR_STUDY.md` (rule R15, `robot_body/docs/vendor_first.md`). The skeleton does not do this for you. Rules for real robots: `robot_body/docs/hardware.md`.

=== "Real code"

    **Step 1. The name rule.** The pattern, the length and the reserved words, then the two checks that refuse a name.

    ```python linenums="28" title="robot_body/robot_body/newrobot/generate.py, lines 28-34 (NAME, RESERVED)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:28:34"
    ```

    ```python linenums="50" title="robot_body/robot_body/newrobot/generate.py, lines 50-56 (check_name)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:50:56"
    ```

    **Step 2. The make target.** `make -n` prints this recipe. `given` lets only a value typed on the make line count. The Python path comes from `PY` (line 3).

    ```make linenums="1" title="robot_body/Makefile, lines 1-9 (PY default)"
    --8<-- "robot_body/Makefile:1:9"
    ```

    ```make linenums="74" title="robot_body/Makefile, lines 74-80 (new-robot)"
    --8<-- "robot_body/Makefile:74:80"
    ```

    **Step 3. The ports of a slot, and how the free slot is picked.**

    ```python linenums="24" title="robot_body/robot_body/ports/slots.py, lines 24-39 (ports_for)"
    --8<-- "robot_body/robot_body/ports/slots.py:24:39"
    ```

    ```python linenums="29" title="robot_body/robot_body/ports/__main__.py, lines 29-50 (cmd_show)"
    --8<-- "robot_body/robot_body/ports/__main__.py:29:50"
    ```

    ```python linenums="72" title="robot_body/robot_body/newrobot/generate.py, lines 72-84 (_pick_slot)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:72:84"
    ```

    ```python linenums="51" title="robot_body/robot_body/newrobot/registry.py, lines 51-74 (_repos, taken_slots)"
    --8<-- "robot_body/robot_body/newrobot/registry.py:51:74"
    ```

    **Step 4. Generate.** Every refusal comes before the first write. The folder is made last, then `git init`.

    ```python linenums="126" title="robot_body/robot_body/newrobot/generate.py, lines 126-149 (new_robot)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:126:149"
    ```

    ```python linenums="35" title="robot_body/robot_body/newrobot/__main__.py, lines 35-50 (the messages)"
    --8<-- "robot_body/robot_body/newrobot/__main__.py:35:50"
    ```

    **Step 5. What you got.** A template is a file ending in `.tmpl`; `@@WORD@@` is filled. The new repo's own Makefile is a template too:

    ```python linenums="111" title="robot_body/robot_body/newrobot/generate.py, lines 111-123 (render, _files)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:111:123"
    ```

    ```make linenums="1" title="robot_body/robot_body/newrobot/templates/Makefile.tmpl, lines 1-20 (the new Makefile)"
    --8<-- "robot_body/robot_body/newrobot/templates/Makefile.tmpl:1:20"
    ```

    **Step 6. The profile.** The template of `profile/<name>.yaml` (every value `assumed`), a real filled-in `ports.slot` of `aiworker_robot` (**Config** tab), and the check that prints `ok ...`.

    ```yaml linenums="1" title="robot_body/robot_body/newrobot/templates/profile/@@NAME@@.yaml.tmpl, lines 1-13 (header, first joint)"
    --8<-- "robot_body/robot_body/newrobot/templates/profile/@@NAME@@.yaml.tmpl:1:13"
    ```

    ```yaml linenums="42" title="robot_body/robot_body/newrobot/templates/profile/@@NAME@@.yaml.tmpl, lines 42-54 (ports, limits flag, facts)"
    --8<-- "robot_body/robot_body/newrobot/templates/profile/@@NAME@@.yaml.tmpl:42:54"
    ```

    ```python linenums="22" title="robot_body/robot_body/profile/__main__.py, lines 22-32 (the check)"
    --8<-- "robot_body/robot_body/profile/__main__.py:22:32"
    ```

    **Step 7. Test and run.** The run is declared by `RUN_SPEC_mujoco`; the last line comes from `verdict_line`. The card lists what a person must still do.

    ```make linenums="45" title="robot_body/mk/thin_robot.mk, lines 45-56 (RUN_SPEC_mujoco)"
    --8<-- "robot_body/mk/thin_robot.mk:45:56"
    ```

    ```python linenums="166" title="robot_body/robot_body/ports/verdict.py, lines 166-179 (verdict_line)"
    --8<-- "robot_body/robot_body/ports/verdict.py:166:179"
    ```

    ```make linenums="13" title="robot_body/mk/card.mk, lines 13-16 (check-robot)"
    --8<-- "robot_body/mk/card.mk:13:16"
    ```

    ```markdown linenums="18" title="robot_body/robot_body/newrobot/templates/docs/ROBOT_CARD.md.tmpl, lines 18-22 (what stays FAIL)"
    --8<-- "robot_body/robot_body/newrobot/templates/docs/ROBOT_CARD.md.tmpl:18:22"
    ```

    **Step 8. Real hardware: the backend starts disarmed.** This is the base class real robots build on, not something the generator writes.

    ```python linenums="13" title="robot_body/robot_body/backend/hardware.py, lines 13-34 (HardwareBackend.__init__)"
    --8<-- "robot_body/robot_body/backend/hardware.py:13:34"
    ```

    ```python linenums="105" title="robot_body/robot_body/backend/hardware.py, lines 105-117 (set_joint_targets)"
    --8<-- "robot_body/robot_body/backend/hardware.py:105:117"
    ```

=== "Config"

    A real, filled-in `ports.slot` of `aiworker_robot` (read, not run). Compare it with the template values in step 6.

    ```yaml linenums="615" title="aiworker_robot/profile/ffw_sg2.yaml, lines 615-621 (a real ports.slot)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:615:621"
    ```

## If it did not work

=== "Idea"

    **In one line:** the generator checks in a fixed order and writes nothing until every check passes, so a refusal never leaves half a repo.

    ![Where each refusal comes from](img/ht2-robot-refusals.svg)

    *Teal: the first write, reached only after four checks. Orange: a refusal, printed as one line `new-robot refused: ...` with exit code 1. Block sub-lines are function names in `generate.py` and `registry.py`.*

    | You see | Cause | Do this |
    |---|---|---|
    | `new-robot refused: invalid name ...` | name rule (step 1) | pick a short name: `demo`, not `demo_robot` |
    | `new-robot refused: ... exists: nothing is written into an existing folder` | the folder is there, even if empty | choose another name or `DIR` |
    | `new-robot refused: the robot 'x' already exists: ...` | a repo `<x>_robot` or a `robot.yaml` with `robot: x` is already beside it | use the existing one |
    | `new-robot refused: slot N is taken by ...` | another robot owns that slot | leave `SLOT` out, or choose a free one |
    | `usage: make new-robot NAME=<name> ...`, exit 2 | `NAME` was exported in the shell, not typed on the make line | type `NAME=<name>` after `make` (helper `given`) |
    | `no folder <parent> (DIR=<parent>)` | the parent folder is never created | create it yourself |
    | `make help`, `make test`, `make ci` work; you wonder about makekit | the new Makefile asks for makekit >= 0.2.0 (`MAKEKIT_MIN`); if it is missing, `robot_body/mk/robot_goals_fallback.mk` gives the same three goals | optional: set `MAKEKIT_DIR` in `env.local.mk`, or clone `makekit` beside the repo |

    Real refusal texts, from a read-only call of `check_name` and `_pick_slot` on this workspace (nothing was written):

    ```text
    demo_robot -> invalid name 'demo_robot': give the short name (the repo is <name>_robot)
    x          -> invalid name 'x': 2..24 of a-z, 0-9 and single _, starting with a letter
    slot 0     -> slot 0 is taken by kcare_robot
    slot 12    -> slot must be 0..9, got 12
    ```

    The other texts are read from the code, not triggered. For failures of `make run`, see [debug](debug.md).

=== "Real code"

    **Invalid name.** Two messages: a bad shape or length, and a word that would confuse (`robot`, `demo_robot`).

    ```python linenums="50" title="robot_body/robot_body/newrobot/generate.py, lines 50-56 (check_name)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:50:56"
    ```

    **Folder exists, no parent folder, bad path.** The parent is never made for you.

    ```python linenums="59" title="robot_body/robot_body/newrobot/generate.py, lines 59-69 (_check_target)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:59:69"
    ```

    **The robot already exists.** `robot_with_name` matches by folder name, then by `robot:` in `robot.yaml`.

    ```python linenums="134" title="robot_body/robot_body/newrobot/generate.py, lines 134-137 (twin check)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:134:137"
    ```

    ```python linenums="77" title="robot_body/robot_body/newrobot/registry.py, lines 77-85 (robot_with_name)"
    --8<-- "robot_body/robot_body/newrobot/registry.py:77:85"
    ```

    **Slot taken, slot out of range, no free slot.**

    ```python linenums="72" title="robot_body/robot_body/newrobot/generate.py, lines 72-84 (_pick_slot)"
    --8<-- "robot_body/robot_body/newrobot/generate.py:72:84"
    ```

    **How a refusal is printed:** one line, exit 1, nothing written.

    ```python linenums="35" title="robot_body/robot_body/newrobot/__main__.py, lines 35-40 (Refused)"
    --8<-- "robot_body/robot_body/newrobot/__main__.py:35:40"
    ```

    **The usage line, exit 2.** `given` reads only a value typed on the make line.

    ```make linenums="74" title="robot_body/Makefile, lines 74-80 (new-robot, given)"
    --8<-- "robot_body/Makefile:74:80"
    ```

    **makekit.** The new Makefile asks for a minimum version. `makekit_find.mk` builds the problem sentence; the fallback file gives `help`, `test`, `ci` without makekit.

    ```make linenums="11" title="robot_body/robot_body/newrobot/templates/Makefile.tmpl, lines 11-12 (MAKEKIT_MIN)"
    --8<-- "robot_body/robot_body/newrobot/templates/Makefile.tmpl:11:12"
    ```

    ```make linenums="5" title="robot_body/mk/makekit_find.mk, lines 5-13 (MAKEKIT_PROBLEM)"
    --8<-- "robot_body/mk/makekit_find.mk:5:13"
    ```

    ```make linenums="1" title="robot_body/mk/robot_goals_fallback.mk, lines 1-8 (fallback goals)"
    --8<-- "robot_body/mk/robot_goals_fallback.mk:1:8"
    ```

## Sources and status

- Read: `robot_body/docs/new_robot.md`, `robot_body/Makefile`, `robot_body/robot_body/newrobot/{generate,registry,__main__}.py`, `newrobot/templates/`, `robot_body/docs/ports.md`, `robot_body/mk/{makekit_find,thin_robot,card}.mk`, `robot_body/robot_body/backend/hardware.py`.
- Run: `make -n new-robot NAME=demo`; `python -m robot_body.newrobot --help`; `python -m robot_body.ports show --slot 1 --distro humble` (and `--slot 5`: `real=8250 api=8251 proof=8151 scene=9051 ros_domain=131 proof_domain=141`); `python -m robot_body.profile check` on `aiworker_robot` and on a rendered `demo` profile; a read-only Python probe of `check_name`, `taken_slots` and `_pick_slot`.
- **Not run:** `make new-robot` itself and all of step 7 (a simulator).
- Old text said step 3 "sees free slots". The code shows the ports of one slot only; the free slot is found by `_pick_slot`. Corrected above.

## Check yourself

1. How do you see what `make new-robot` would do without writing anything?
2. Why does `NAME=demo make new-robot` (an exported variable) not work?
3. What state is the repo in after generation: committed or not, real or simulated?

??? success "Answers"
    1. `make -n new-robot NAME=<name>` prints the recipe and writes nothing.
    2. Only values typed on the make line count (`given`, `robot_body/Makefile:75`); the command stops with the usage line and exit 2.
    3. `git init -b main` with nothing committed; simulation only, every value `assumed`.

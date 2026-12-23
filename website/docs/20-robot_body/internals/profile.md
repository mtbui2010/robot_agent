# Internals: the RobotProfile

**Level: Internals.** Read [Home](../../index.md) first. Each block below has two tabs: **Idea** (what it is and why) and **Real code** (the lines that run today, embedded from the repository); a third tab, **Config**, shows the real `.yaml` or `.json` file when the block has one.

**In one sentence:** a robot is one YAML file of *facts*; the loader merges and builds it, the checker lists every broken rule, and only a clean `RobotProfile` reaches the backends.

![From profile file to backends](../img/profile-flow.svg)

*Read left to right with the real file `tests/fixtures/profiles/aiworker.yaml` (19 joints). Orange border: the stage that refuses. Teal border: the object everything else uses.*

## 1. The Fact: a value that says where it came from

=== "Idea"

    **In one line:** every number in a profile carries its origin, so a guess is allowed but it must say it is a guess.

    ![A fact: value, origin, proof](../img/body-fact.svg)

    *Read left to right with two real facts from `tests/fixtures/profiles/aiworker.yaml`: an `upper` limit that was read from a file, and a `home` that is a guess. Teal border: the step that decides. Orange border: what is refused.*

    | Field of a `Fact` | The rule to remember | Where |
    |---|---|---|
    | `value` | The number or name. `None` means *unknown*, and the feature stays off. | `Fact`:17 |
    | `source` | Only `sourced` (read from somewhere) or `assumed` (our guess); the tuple `SOURCES` lists them. | `Fact`:17 |
    | `ref` | `sourced`: a `file:line` or URL. `assumed`: the note that says why. | `Fact`:17 |

    This is the rule "never fabricate numbers" made into a data structure. A bare number with no `source` is refused by the checker (section 4). Two real facts in YAML are in the **Config** tab.

=== "Real code"

    ```python linenums="16" title="robot_body/profile/schema.py, lines 16-31"
    --8<-- "robot_body/robot_body/profile/schema.py:16:31"
    ```

=== "Config"

    The **real** profile of the AI Worker FFW-SG2, from the robot's own repository (read, not run). The first joint, `lift_joint`: its limits and `home` are `sourced` (from the robot's URDF), its speed and step caps are `assumed` (our conservative choice).

    ```yaml linenums="10" title="aiworker_robot/profile/ffw_sg2.yaml, lines 10-35 (the joint lift_joint)"
    --8<-- "aiworker_robot/profile/ffw_sg2.yaml:10:35"
    ```

    The file has 19 joints in this form, then the tool and `hardware_facts`. It lives in the robot repository, not in `robot_body`: `robot_body` holds no robot names in its code (`robot_body/CLAUDE.md`), and its own test files under `tests/fixtures/profiles/` (for example `aiworker.yaml`, `broken_*.yaml`) are copies for testing the loader and the checker.

## 2. The shape of the data

=== "Idea"

    **In one line:** a profile is a small tree of frozen dataclasses (they cannot change after loading), and the order of the joints is part of the contract.

    ![One profile: joints, cameras, ports, frozen](../img/bp-profile-shape.svg)

    *Read left to right with the real file `tests/fixtures/profiles/aiworker.yaml`: it builds into one `RobotProfile` with 19 joints (the first is `lift_joint`), 1 camera (`head`) and a `ports` fact (slot 1). Teal border: the object everything reads. Orange border: an edit after loading is refused. Class names are in the table below.*

    | Class | What it holds | Where |
    |---|---|---|
    | `JointSpec` | name, kind (`revolute` or `prismatic`), unit, `lower`, `upper`, `home`; optional `max_velocity`, `max_step`, `gain`, `damping`, `effort_limit` | `JointSpec`:35 |
    | `CameraSpec` | name, topic, size | `CameraSpec`:60 |
    | `RobotProfile` | joints (in file order), named poses, cameras, `contract`, `ports`, `capabilities`, `allow_assumed_limits`, optional `tool` and `hardware_facts` | `RobotProfile`:69 |
    | the joint order | it is the order of `/joint_states`, so a joint index is a contract | `RobotProfile`:70 |

    ??? note "Details: why frozen"
        A backend and the checker read the same object. If one of them could edit it, a limit could change after it was checked.

        A real try (read-only: load `aiworker.yaml`, then assign `p.name = 'x'`, run on 2026-12-23):
        ```
        19 ['lift_joint', 'head_joint1', 'head_joint2']
        FrozenInstanceError cannot assign to field 'name'
        ```
        The first line is the joint count and the first three names, in file order.

=== "Real code"

    ```python linenums="34" title="robot_body/profile/schema.py, lines 34-65 (JointSpec and CameraSpec)"
    --8<-- "robot_body/robot_body/profile/schema.py:34:65"
    ```

    ```python linenums="68" title="robot_body/profile/schema.py, lines 68-85"
    --8<-- "robot_body/robot_body/profile/schema.py:68:85"
    ```

## 3. Loading: `load_profile` (`loader.py:18`)

=== "Idea"

    **In one line:** read the file, add its parent underneath, turn plain numbers into Facts, then check every rule at once.

    ![From a profile file to a checked profile](../img/profile-load.svg)

    *Read left to right with a real file: `robot_body/verify/world_video/gocart/variants/gocart250.yaml` extends `../robot.yaml` and replaces only `footprint_radius` and `wheel_separation` (both marked `assumed`). Teal border: the step that decides. Orange border: what is refused. Function names are in the table below.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1. Parent first | The parent is loaded first; the child wins **key by key**. | `_resolve`:54, `_merge`:69 |
    | 2. Lists by name | `joints` and `cameras` merge **by `name`**: parent order, new names appended. | `_merge_named`:82 |
    | 3. A Fact is whole | A Fact or a plain list is replaced as a whole, never half-merged. | `_merge`:69 |
    | 4. Unknown stays unknown | A missing optional fact stays `None`. A bare number becomes a Fact with an empty source, so the checker rejects it. | `_build`:182 |
    | 5. Safe flag is strict | `allow_assumed_limits` must be a real YAML boolean; the string `"false"` is refused. | `_strict_bool`:106 |
    | 6. All reasons together | Every broken rule is raised at once as one `ProfileError`. | `check=True`:27 |

    ??? note "Details: the one case that surprises people"
        A cycle `a -> b -> a` in `extends` is refused (line 48). A flag that loosens safety must be written clearly, which is why a quoted `"false"` is an error and not silently converted.

=== "Real code"

    ```python linenums="18" title="robot_body/profile/loader.py, lines 18-31 (load_profile)"
    --8<-- "robot_body/robot_body/profile/loader.py:18:31"
    ```

    ```python linenums="54" title="robot_body/profile/loader.py, lines 54-79 (extends and merge)"
    --8<-- "robot_body/robot_body/profile/loader.py:54:79"
    ```

    ```python linenums="34" title="robot_body/profile/loader.py, lines 34-52 (read a file, the cycle check)"
    --8<-- "robot_body/robot_body/profile/loader.py:34:52"
    ```

    ```python linenums="82" title="robot_body/profile/loader.py, lines 82-112 (merge by name, strict flag)"
    --8<-- "robot_body/robot_body/profile/loader.py:82:112"
    ```

    ```python linenums="182" title="robot_body/profile/loader.py, lines 182-200 (_build)"
    --8<-- "robot_body/robot_body/profile/loader.py:182:200"
    ```

## 4. The checker: `check_profile` (`check.py:10`)

=== "Idea"

    **In one line:** the checker returns a list of reasons; an empty list means the profile is fine, and you fix a broken file in one pass.

    ![From a profile to a list of reasons](../img/bp-profile-check.svg)

    *Read left to right with the real fixture `tests/fixtures/profiles/broken_home_outside.yaml`: joint `a` has limits -1.0 to 1.0 and a `home` of 2.0, so the list gets one reason. The checker does not stop at the first fault; it keeps going and returns everything. Teal border: the list that decides. Orange border: what is refused. The rules are in the table below.*

    | Rule | Where |
    |---|---|
    | at least one joint | `check_profile`:13 |
    | no duplicate joint, camera or pose names (case and spaces ignored) | `_duplicate_names`:49 |
    | every fact has a known `source`; `sourced` needs a `ref`, `assumed` needs a note | `_check_facts`:59 |
    | `lower < upper`; `home` inside the limits | `_check_joint`:122 |
    | `max_velocity`, `max_step`, `damping`, `effort_limit`, when stated, are positive | `_check_joint`:136 |
    | kind and unit agree: `revolute` = `rad`, `prismatic` = `m` | `_check_units`:144 |
    | a named pose only uses known joints and stays inside their limits | `_check_poses`:156 |
    | `--json` prints sorted keys: the same profile gives the same bytes | `to_dict`:103 |
    | the command prints one `FAIL` line per reason and exits with 1 | `main`:25 (`profile/__main__.py`) |

    ??? note "Details: try it yourself (read-only, in the `robot_body` folder)"
        ```bash
        PYTHONPATH=. python3 -B -m robot_body.profile check tests/fixtures/profiles/aiworker.yaml
        PYTHONPATH=. python3 -B -m robot_body.profile check tests/fixtures/profiles/broken_home_outside.yaml
        PYTHONPATH=. python3 -B -m robot_body.profile check tests/fixtures/profiles/broken_no_source.yaml
        ```
        ```
        ok aiworker: 19 joints
        FAIL tests/fixtures/profiles/broken_home_outside.yaml: joint a: home 2.0 outside limits [-1.0, 1.0]
        FAIL tests/fixtures/profiles/broken_no_source.yaml: joint a: lower: missing source (sourced or assumed)
        ```

=== "Real code"

    ```python linenums="10" title="robot_body/profile/check.py, lines 10-30 (check_profile)"
    --8<-- "robot_body/robot_body/profile/check.py:10:30"
    ```

    ```python linenums="49" title="robot_body/profile/check.py, lines 49-70 (duplicate names, facts)"
    --8<-- "robot_body/robot_body/profile/check.py:49:70"
    ```

    ```python linenums="122" title="robot_body/profile/check.py, lines 122-141 (the rules of one joint)"
    --8<-- "robot_body/robot_body/profile/check.py:122:141"
    ```

    ```python linenums="144" title="robot_body/profile/check.py, lines 144-153 (kind and unit)"
    --8<-- "robot_body/robot_body/profile/check.py:144:153"
    ```

    ```python linenums="156" title="robot_body/profile/check.py, lines 156-171 (named poses)"
    --8<-- "robot_body/robot_body/profile/check.py:156:171"
    ```

    ```python linenums="103" title="robot_body/profile/schema.py, lines 103-122 (to_dict)"
    --8<-- "robot_body/robot_body/profile/schema.py:103:122"
    ```

    ```python linenums="22" title="robot_body/profile/__main__.py, lines 22-32 (one FAIL per reason, exit code)"
    --8<-- "robot_body/robot_body/profile/__main__.py:22:32"
    ```

## 5. Where to extend

- **A new robot:** a new YAML file, no new code. `make new-robot NAME=<name>` makes a thin repository for it.
- **A new rule:** a function in `check.py` that returns reasons, added to `check_profile`, plus a `broken_*.yaml` fixture in `tests/fixtures/profiles/`.
- **A new optional fact group:** a field on `RobotProfile`, a `_fact_map` call in `_build`, a check, and a line in `to_dict`.

## Sources and status

| Claim | File |
|---|---|
| Fact, JointSpec, RobotProfile, order of joints | `robot_body/robot_body/profile/schema.py` |
| extends, merge rules, strict boolean, build | `robot_body/robot_body/profile/loader.py` |
| Rules and reasons | `robot_body/robot_body/profile/check.py` |
| The command and its exit code | `robot_body/robot_body/profile/__main__.py` |
| Output shown above | the three commands in section 4 and the frozen test in section 2, run on 2026-12-23 |

**Run:** the three read-only `profile check` commands above, and one `python3 -I -c` that loads `aiworker.yaml` and tries to assign a field (section 2).
**Not run:** the backends that use the profile, and `make test`. This page does not describe how a backend clips a command; that is in [Backends](backends.md).

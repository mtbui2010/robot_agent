# Internals: common and site config

**Level: Internals.** Read [Overview](../overview.md) first. Each section has two tabs, **Idea** (short) and **Real code** (embedded lines); a third tab, **Config**, shows a real `.yaml` or `.json` file where the section has one.

**In one sentence:** skill settings can live in two files, one **common** to every site of a robot and one for each **site**, and the site changes only the keys it needs.

!!! note "Read from code, not run"
    Nothing was started for this page. The AI Worker example is its data file as it is in the repository; the merge is shown by the code.

## 1. Three layers, one answer

=== "Idea"

    **In one line:** `ConfigManager.get(name)` starts from the robot's default values, takes the common file in their place when it has the group, and then lets the site file change single keys.

    ![Defaults, common file and site file give one result](../img/cl-layers.svg)

    *Read left to right. Teal border: the shared file and the answer. Orange border: groups that are never merged.*

    | Layer | File | Who writes it | What it holds |
    |---|---|---|---|
    | Defaults | `configs/tasks.py` of the robot package | the robot repo | every group, computed in Python if needed |
    | Common | `skill_configs.json` | the robot repo, or the dashboard | groups shared by all sites |
    | Site | `skill_configs_override.json` | the dashboard of this site | only the keys that differ here |

    | A site value of ... | Result |
    |---|---|
    | `null` | the key is **deleted** for this site |
    | any other value | replaces that key **whole** (nested dicts and lists too) |
    | a group in `required` | used **as is**; never merged with the common file |

    ??? note "Details: what happens when the switch is off"
        Without `CONFIG_LAYERS` (or with `merge` false) nothing changes: the site's group replaces the **whole** group, else the default value is used. The layers are opt-in per robot.

=== "Real code"

    ```python linenums="36" title="robot_agent/core/config_layers.py, lines 36-46 (resolve)"
    --8<-- "robot_agent/robot_agent/core/config_layers.py:36:46"
    ```

    ```python linenums="25" title="robot_agent/core/config_layers.py, lines 25-34 (merge_keys)"
    --8<-- "robot_agent/robot_agent/core/config_layers.py:25:34"
    ```

    ```python linenums="67" title="robot_agent/core/config_manager.py, lines 67-72 (the manager calls resolve)"
    --8<-- "robot_agent/robot_agent/core/config_manager.py:67:72"
    ```

## 2. The robot turns it on

=== "Idea"

    <!-- no-diagram: one line of data in the robot package, the table says it all -->

    **In one line:** a robot package opts in with one dictionary named `CONFIG_LAYERS`; the core never names a robot or a group.

    | Key | Meaning |
    |---|---|
    | `merge` | `True` switches the layers on |
    | `required` | groups that belong to one site only (the AI Worker: `ENV`, `MAP`) |
    | `common_file` | name of the common file, `skill_configs.json` by default |

    A group in `required` that the site has not saved is reported as **missing** (a log line at start); it never stops the robot.

=== "Real code"

    ```python linenums="15" title="robot_agent/core/config_layers.py, lines 15-22 (read_switch)"
    --8<-- "robot_agent/robot_agent/core/config_layers.py:15:22"
    ```

    ```python linenums="13" title="aiworker_robot/configs/tasks.py, lines 13-15 (the AI Worker's switch)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:13:15"
    ```

## 3. A real example: the AI Worker

=== "Idea"

    <!-- no-diagram: the two parts are the tabs of this section; the diagram of section 1 shows how they are merged -->

    **In one line:** the AI Worker declares its config groups in `configs/tasks.py`; two of them (`ENV`, `MAP`) are **site** groups, the others are **common**. The robot writes the common and site files from these values at its first start; the repository itself holds no `skill_configs.json`.

    | Kind | Groups in `tasks.py` | Same at every site? |
    |---|---|---|
    | Common | `ARM_CONFIGS` (named arm poses), `HEAD_CONFIGS`, `LIFT_CONFIGS`, `GRIP_CONFIGS` (named positions), `FIND_CONFIGS` | yes; a site changes single keys |
    | Site | `ENV` (the named places of the scene), `MAP` | no, one per location |

    Each value of the profile and data files carries `source` (`sourced` or `assumed`) and `ref` ([The RobotProfile](../../20-robot_body/internals/profile.md)).

    !!! note "The files the robot writes"
        In a robot's config folder they are `common/skill_configs.json` and `locations/<site>/skill_configs_override.json`. The **Config** tab shows a golden copy of them kept in the tests (`tests/data/site_seed_golden.json`, the `sg2_sim` entry). Its `HEAD_CONFIGS.pitch.down` is **30**, while `tasks.py` says **35**: the golden file is older than the code, or a test overrides it; the code wins.

=== "Real code"

    The common groups (named positions for head, lift and gripper):

    ```python linenums="154" title="aiworker_robot/configs/tasks.py, lines 154-157 (common groups)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:154:157"
    ```

    A site group (`ENV`, the first named place of the scene):

    ```python linenums="51" title="aiworker_robot/configs/tasks.py, lines 51-57 (site group ENV, first entry)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:51:57"
    ```

    ```python linenums="1" title="aiworker_robot/site.py, lines 1-12 (what the site folder gets)"
    --8<-- "aiworker_robot/aiworker_robot/site.py:1:12"
    ```

=== "Config"

    The **common** file the robot writes (golden copy, `sg2_sim`): the named positions of gripper, head and lift.

    ```json linenums="3634" title="aiworker_robot/tests/data/site_seed_golden.json, lines 3634-3657 (common/skill_configs.json)"
    --8<-- "aiworker_robot/tests/data/site_seed_golden.json:3634:3657"
    ```

    The **site** file (golden copy): the start of the site's `ENV` group, the named places.

    ```json linenums="3788" title="aiworker_robot/tests/data/site_seed_golden.json, lines 3788-3808 (locations/sg2_sim/skill_configs_override.json)"
    --8<-- "aiworker_robot/tests/data/site_seed_golden.json:3788:3808"
    ```

    The data file that lists the locations and the connections of the AI Worker (read, not run).

    ```yaml linenums="13" title="aiworker_robot/configs/site_connections.yaml, lines 13-35 (the locations)"
    --8<-- "aiworker_robot/aiworker_robot/configs/site_connections.yaml:13:35"
    ```

    The **common** part: the first two camera connections, the same at every location.

    ```yaml linenums="36" title="aiworker_robot/configs/site_connections.yaml, lines 36-48 (connections)"
    --8<-- "aiworker_robot/aiworker_robot/configs/site_connections.yaml:36:48"
    ```

## Check yourself

1. A site file has `"speed": null` for a group that is also in the common file. What happens to `speed` at this site?
2. Why is `MAP` never taken from the common file?
3. A robot package defines no `CONFIG_LAYERS`. What does `get(name)` return?

??? note "Answers"
    1. The key `speed` is deleted for this site; the other keys of the group still come from the common file.
    2. It is listed in `required`: a site-only group, used as the site saved it.
    3. What it always returned: the site's group if it has one (replacing the whole group), else the default value.

## Sources and status

| File | Used for |
|---|---|
| `robot_agent/robot_agent/core/config_layers.py` | the merge rules (`read_switch`, `merge_keys`, `resolve`) |
| `robot_agent/robot_agent/core/config_manager.py` | where the manager calls them |
| `robot_agent/docs/common_config.md` | the written rules, the routes and the protected groups |
| `aiworker_robot/aiworker_robot/configs/tasks.py`, `site.py`, `site_connections.yaml` | the real AI Worker example |

**Not run:** no robot, server or test was started. The routes (`GET /skill-configs/layers` and the others) are in `common_config.md` and were not called. No `skill_configs.json` of a running site was read; the example shows the data file the AI Worker writes it from.

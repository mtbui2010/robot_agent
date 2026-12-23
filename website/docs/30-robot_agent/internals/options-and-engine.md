# Internals: how the engine finds and runs options

**Level: Internals.** Read [layers and options](../concepts.md) and [the loop](loop.md) first. Each block has two tabs: **Idea** (what and why) and **Real code** (the lines that run today, embedded from the repository).

**In one sentence:** an option declares itself in a small file; the engine loads the list by name, reads each option's switches from three places, builds only the switched-on ones, and calls their hooks at fixed points of the loop.

![From an option file to a hook call](../img/agent-option-flow.svg)

*One real option runs through the figure: `reopen_on_miss` (a Find that misses inside a container just opened closes and opens it again once). Teal border: the step that decides whether the option exists in this run. Function names are in the tables.*

The engine's own list, printed by its list command (read-only; I ran it as `PYTHONPATH=. python3 -B -c "from robot_agent.core.options.__main__ import main; main(['list'])"` in the `robot_agent` folder, which is what `python -m robot_agent.core.options list` calls). The three lines for our option:

```text
  90  reopen_on_miss     hooks: on_step_failed  services: -
      keys: enabled (bool, default False, legacy ('reopen_on_miss',))
      A Find that misses inside the container just opened closes and opens it again once (pack data recovery.reopen_on_miss), then looks again.
```

The same list holds **46 options** and the engine knows **31 hook names** (counted in the same run).

## 1. Declare: `Key`, `OptionSpec`, `Option`

=== "Idea"

    **In one line:** a *spec* is a frozen record that says what the option is. A subclass of `Option` holds the behaviour.

    <!-- no-diagram: lookup table, three pieces with no order of steps -->

    | Piece | It says | Where |
    |---|---|---|
    | `Key` | one setting: name, type, default, legacy names (`aliases`), which sources it reads | `Key`:60 |
    | `OptionSpec` | option name, its keys, the hooks it implements, `order`, which key switches it on (`enabled`), services it answers, a one-line `doc` | `OptionSpec`:79 |
    | `Option` | base class; the loop gives each instance `cfg` (resolved keys) and `svc` (engine services) | `Option`:106 |

    The spec refuses a bad declaration at once: an unknown hook name, a duplicate key, or an `enabled` that is not a key (`__post_init__`:88).

    ??? note "Details: an empty `enabled` means always on"
        The `enabled` field names the key that switches the option on, and its default is `""` (`OptionSpec`:79). With `""`, the option has no switch: `OptionConfig.on` (in `config.py`, section 4) returns true as soon as the option is registered. Every option with a switch, like `reopen_on_miss`, writes `enabled="enabled"` and a key that defaults to `False`.

=== "Real code"

    ```python linenums="59" title="robot_agent/robot_agent/core/options/spec.py, lines 59-75"
    --8<-- "robot_agent/robot_agent/core/options/spec.py:59:75"
    ```

    ```python linenums="78" title="robot_agent/robot_agent/core/options/spec.py, lines 78-113"
    --8<-- "robot_agent/robot_agent/core/options/spec.py:78:113"
    ```

## 2. Register and list

=== "Idea"

    **In one line:** `register(SPEC, Class)` puts the option in a global list. A module is only registered when it is imported, so `options/__init__.py` imports every option on purpose, one line each.

    ![An option file becomes an entry of the list](../img/oe-register.svg)

    *Caption: the real file `robot_agent/options/reopen_on_miss.py`. Orange borders: the two ways the option does not reach the list. The 46 is the count printed by the engine's own list command (see the top of this page).*

    | Check at registration | Where |
    |---|---|
    | same option name twice: refused | `register`:27 (line 28) |
    | a key name (legacy alias or `<option>.<key>`) already used by another option: refused | `register`:27 (line 30) |
    | the spec lists a hook or service the class does not define: refused | `register`:27 (line 34) |

    A test pins the list: `test_hooks_frozen.py` holds every option's order, hooks and services (`robot_agent/tests/test_hooks_frozen.py`, **not run**).

=== "Real code"

    ```python linenums="14" title="robot_agent/robot_agent/core/options/registry.py, lines 14-38"
    --8<-- "robot_agent/robot_agent/core/options/registry.py:14:38"
    ```

    ```python linenums="8" title="robot_agent/robot_agent/options/__init__.py, lines 8-21"
    --8<-- "robot_agent/robot_agent/options/__init__.py:8:21"
    ```

## 3. Find: `discover` and `specs`

=== "Idea"

    **In one line:** the engine never writes `import robot_agent.options`. It passes the name as a string to `importlib`, once. Importing runs every `register(...)` line.

    ![The list is built once, then sorted](../img/oe-find.svg)

    *Caption: what the first call of `specs()` does. Orange border: a plug-in that raises an error is logged and skipped. `reopen_on_miss` has `order=90`, so it comes after every option with a lower number.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1 | `discover` runs once: it imports the built-in package by name. | `discover`:40 |
    | 2 | Then it loads third-party options from the entry point group `robot_agent.options`. A broken one is logged and skipped; it cannot stop the robot. | `discover`:40 (lines 55-56) |
    | 3 | `specs()` returns specs sorted by `order`; ties keep registration order. | `specs`:61 |
    | 4 | `REGISTRY` is the one global instance; `register` is its method. | `REGISTRY`:83 |

    ??? note "Details: a plug-in is a module or a function, never a class"
        For each entry point, `ep.load()` imports it. If the loaded object is a function (callable, not a class), the engine calls it with the registry, so the function can call `register`. A module needs no call: importing it already ran its `register(...)` lines. A class is neither called nor registered (`discover`:40, line 53).

=== "Real code"

    ```python linenums="40" title="robot_agent/robot_agent/core/options/registry.py, lines 40-84"
    --8<-- "robot_agent/robot_agent/core/options/registry.py:40:84"
    ```

## 4. Resolve: which switch wins

=== "Idea"

    **In one line:** each key is read from up to three places, **per key**; the first place that has a value wins.

    ![The first source with a value wins](../img/oe-resolve.svg)

    *Caption: the one key of `reopen_on_miss`, `enabled`. Read left to right; the walk stops at the first source that has a value. The names in the blocks are the real ones from `reopen_on_miss.py`.*

    | Order | Source | Name read | Where |
    |---|---|---|---|
    | 1 | run option (sent with the request) | the legacy alias, or `<option>.<key>` | `resolve_key`:48 |
    | 2 | environment | `ROBOT_AGENT_` + first alias in capitals | `_env_name`:30 |
    | 3 | robot manifest | `planner.options.<option>.<key>`, then flat `planner.<alias>` | `_from_manifest`:34 |
    | 4 | default | the key's own default | `resolve_key`:61 |

    A key may list fewer sources. A bool reads `1`, `true`, `yes`, `on` in any case, and anything else is false. An option is on when it has no `enabled` key, or that key is true (`OptionConfig.on`:74). `resolve`:79 returns one `OptionConfig` per option.

    ??? note "Details: an empty value counts as 'not set' only in the manifest"
        In the manifest, `None` and `""` mean "not declared", so the walk goes on (`_from_manifest`:34). In the run option and in the environment, the name only has to be present (`resolve_key`:48, lines 52 and 55). So a variable set to an empty string is a value: it wins over the manifest, and it reads as `False`. I checked this with a read-only script that imports `resolve` and prints (key `reopen_on_miss.enabled`, manifest says `true`):

        ```text
        env 1                        enabled=True  on=True
        env empty + manifest true    enabled=False on=False
        run 0 + manifest true        enabled=False on=False
        env 'enabled' text           enabled=False on=False
        ```

        (Four of the seven lines the script printed, in their real order.) The last line shows that the word `enabled` is not true: only `1`, `true`, `yes`, `on` are. The script is in the session scratchpad, not in a repository.

=== "Real code"

    ```python linenums="30" title="robot_agent/robot_agent/core/options/config.py, lines 30-61"
    --8<-- "robot_agent/robot_agent/core/options/config.py:30:61"
    ```

    ```python linenums="64" title="robot_agent/robot_agent/core/options/config.py, lines 64-82"
    --8<-- "robot_agent/robot_agent/core/options/config.py:64:82"
    ```

## 5. Build: the `Dispatcher` of one loop

=== "Idea"

    **In one line:** when a loop is created, it builds one `Dispatcher`. Switched-off options are never created, so they cost nothing.

    ![A switched-off option is never created](../img/oe-build.svg)

    *Caption: what `AssistLoop` does once, when it is built (`_resolve_options_cfg`, step 5 of the table). The example is `reopen_on_miss` with its default, off: the "Skip it" path is the one taken unless you switch it on.*

    | Step | The rule to remember | Where |
    |---|---|---|
    | 1 | For each registered spec: resolve its keys, skip it if `cfg.on` is false. | `Dispatcher.__init__`:17 |
    | 2 | Create the option with `(cfg, svc)`, and file it under each hook and service it declares, in `order`. | `__init__`:28-34 |
    | 3 | `mirror()` gives every option's keys (on or off) under their legacy names; the loop copies them into `self.cfg`. | `mirror`:37 |
    | 4 | Per-run state of an option lives in `run.opt["<name>"]`, never in new attributes of the run. | `state`:44 |
    | 5 | `AssistLoop` builds it once, in `_resolve_options_cfg`. | `_resolve_options_cfg`:125 |

    ??? note "Details: the keys are read once"
        The keys are resolved **once**, when the loop is built. A manifest merged in later is not seen unless the host calls `refresh_options` (`option_services.py`, described in `docs/options.md`; **not read in code** for this page). So an option switched on in a manifest that arrives after the loop exists stays off until that refresh.

=== "Real code"

    ```python linenums="16" title="robot_agent/robot_agent/core/options/dispatch.py, lines 16-46"
    --8<-- "robot_agent/robot_agent/core/options/dispatch.py:16:46"
    ```

    ```python linenums="125" title="robot_agent/robot_agent/core/planning/loop_config.py, lines 125-138"
    --8<-- "robot_agent/robot_agent/core/planning/loop_config.py:125:138"
    ```

## 6. Call: hooks and services

=== "Idea"

    **In one line:** the loop does not know which options exist. At a fixed point it calls `self.options.<kind>("on_xxx", ...)`. The kind decides how answers combine.

    ![A hook call, from the loop to the first answer](../img/oe-call.svg)

    *Caption: the call site is `_step_failed` in `assist_loop.py` (last block of the Real code tab). The figure shows the `decide_flow` kind of the table; the other kinds differ only in how they combine answers. Teal border: the answer that ends the chain.*

    | Kind | Call | Rule | Where |
    |---|---|---|---|
    | observe | `observe` | all run, results dropped | `observe`:49 |
    | transform | `transform` | chained: each gets the value so far; `None` = unchanged | `transform`:53 |
    | decide | `decide` | first non-`None` answer wins and stops the chain | `decide`:59 |
    | flow | `decide_flow` | same, but the hook is a generator that may `yield` events | `decide_flow`:71 |
    | service | `query` | ask "does anyone answer X?"; first non-`None` wins, else `default` | `query`:89 |
    | service list | `collect` | join the lists of all who answer | `collect`:97 |

    Which kind a hook has is fixed in the `HOOKS` table (`HOOKS`:22; `on_step_failed`:39 is `decide`, flow). `NEXT` and `STOP` (`NEXT`:14) are the signals a flow hook returns to end a step. With no option on, every call returns its neutral value (`NULL`:130), so the loop behaves as if the dispatcher were not there. `tap`:108 wraps the event stream for watcher options such as `trace`.

    In `grep` of `core/planning` I count 60 call sites (`query` 30, `transform` 8, `decide_flow` 8, `observe` 6, `decide` 5, and 3 others).

=== "Real code"

    ```python linenums="11" title="robot_agent/robot_agent/core/options/spec.py, lines 11-39"
    --8<-- "robot_agent/robot_agent/core/options/spec.py:11:39"
    ```

    ```python linenums="49" title="robot_agent/robot_agent/core/options/dispatch.py, lines 49-76"
    --8<-- "robot_agent/robot_agent/core/options/dispatch.py:49:76"
    ```

    ```python linenums="78" title="robot_agent/robot_agent/core/options/dispatch.py, lines 78-102"
    --8<-- "robot_agent/robot_agent/core/options/dispatch.py:78:102"
    ```

    ```python linenums="108" title="robot_agent/robot_agent/core/options/dispatch.py, lines 108-130"
    --8<-- "robot_agent/robot_agent/core/options/dispatch.py:108:130"
    ```

    ```python linenums="513" title="robot_agent/robot_agent/core/planning/assist_loop.py, lines 513-539 (the call site in _step_failed)"
    --8<-- "robot_agent/robot_agent/core/planning/assist_loop.py:513:539"
    ```

## 7. The example option: `reopen_on_miss`

=== "Idea"

    **In one line:** when the loop's step `Find mug` fails with `ABSENT`, the loop asks `decide_flow("on_step_failed", ...)` from inside `_step_failed` (the last code block of section 6). This option answers.

    ![Three guards, then the fix](../img/oe-example.svg)

    *Caption: the body of `on_step_failed` as a path. The example is the one of the test in section 8 (a fridge that opens only part way, the mug is missed). Orange border: a failed guard returns `None`, so the loop treats the step as an ordinary miss (the arrow of the third guard, a second miss in the same container, goes there too but is not drawn).*

    | Line of the option | What it does | Where |
    |---|---|---|
    | declare | name, one key `enabled` (default off), one hook, `order=90` | `SPEC`:30 |
    | guard | do nothing unless: roles `find` and `open` exist, the step is the Find, the code is `ABSENT`, the last done step was the Open of the container the robot is at | `on_step_failed`:41 |
    | data | the remedy (for example `[Close, Open]`) comes from the robot's manifest, `planner.recovery.reopen_on_miss`; none declared = do nothing | `remedy`:23 |
    | once | remembered in `run.opt` per container, so a second miss is a real miss | `on_step_failed`:41 (line 49) |
    | act | insert the remedy steps before the failed Find, record a lab flag, yield a `recover` event, return `NEXT` | `on_step_failed`:41 (lines 54-57) |
    | join | `register(SPEC, ReopenOnMiss)` | `register`:60 |

    The option never names an object or place. It asks the engine through `self.svc` (`role`:27, `lab`:24; the class `LoopServices` implements them by calling the loop, so the option touches no `_private` name of the loop).

    ??? note "Details: the 'done' mark is set before the fix runs"
        `done.add(c)` comes before the remedy steps are inserted (`on_step_failed`:41, lines 53-54). So the remedy is tried once per container even if `Close` or `Open` itself fails: nothing retries it. The remedy list is also checked against the robot's real actions (`set(fix) <= set(plan_actions)`, line 51): one missing action means the option does nothing.

=== "Real code"

    ```python linenums="17" title="robot_agent/robot_agent/options/reopen_on_miss.py, lines 17-60"
    --8<-- "robot_agent/robot_agent/options/reopen_on_miss.py:17:60"
    ```

    ```python linenums="14" title="robot_agent/robot_agent/core/planning/option_services.py, lines 14-31"
    --8<-- "robot_agent/robot_agent/core/planning/option_services.py:14:31"
    ```

## 8. Switching it on and off, and the test that shows it

=== "Idea"

    **In one line:** off is the default. The test runs the real `AssistLoop` with a fake robot whose fridge opens only part way, once off and once on.

    <!-- no-diagram: lookup table, four independent test cases, no order of steps -->

    | Case | What the test asserts | Where |
    |---|---|---|
    | off (default) | no lab entry, the mug is not moved: the partial open is a plain miss | `test_registered_and_off_by_default_the_partial_open_is_a_miss`:41 |
    | on (`reopen_on_miss="1"`) | one lab entry for the fridge, the mug reaches the dining table, `done` is `success` | `test_on_the_container_is_closed_and_opened_again_and_the_mug_is_found`:47 |
    | on, no pack data | nothing happens | `test_on_but_the_pack_declares_nothing_does_nothing`:53 |
    | on, mug really absent | exactly one reopen, no third Open | `test_once_per_container_when_the_mug_is_really_not_there`:58 |

    The three ways to switch it on are the sources of section 4: the run option `reopen_on_miss=1`, the variable `ROBOT_AGENT_REOPEN_ON_MISS`, or `planner.options.reopen_on_miss.enabled` in the manifest. **Not run:** I did not run this test.

=== "Real code"

    ```python linenums="41" title="robot_agent/tests/test_option_reopen_on_miss.py, lines 41-60"
    --8<-- "robot_agent/tests/test_option_reopen_on_miss.py:41:60"
    ```

## Check yourself

1. Why is a file in `robot_agent/options/` not active just because it exists?
2. Order of precedence for a key: which source wins if the run option and the manifest disagree?
3. What does a `decide` hook return to say "I have nothing to say"?
4. A manifest has `planner.options.reopen_on_mis.enabled: true` (typo). Which command reports it?
5. Where does an option keep its per-run memory?

## Sources and status

Read from code: `core/options/{spec,registry,config,dispatch,services,__main__}.py`, `core/planning/{loop_config,option_services,assist_loop}.py`, `options/{__init__,reopen_on_miss}.py`, `tests/test_option_reopen_on_miss.py`, `docs/options.md`, `docs/architecture.md`. `ASSIST_OPTIONS` is the old key list joined with `all_keys()` of the registry (`loop_config.py:46`), so a registered key is also accepted as a run option.

**Run:** the list command as above, a `grep` count of call sites, and one read-only script that imports `resolve` and prints seven resolutions of `reopen_on_miss.enabled` (section 4, Details; it also printed `options: 46`). **Not run:** any test, `make ci`, the `check` sub-command.

Disagreement with an old doc: `docs/options.md` names about 36 options and `docs/architecture.md` talks about 3 modules moved out of the loop (round 19). The registry in code holds 46 options. Trust the code.

??? success "Answers"
    1. It must also be imported by a line in `options/__init__.py` (the registry imports only that package), and its `enabled` key must be true.
    2. The run option, as the first source in `Key.sources` (`config.py:48-61`; the default order is run, environment, manifest).
    3. `None`.
    4. `python -m robot_agent.core.options check MANIFEST.yaml` (`__main__.py:27`; **not run** here).
    5. In `run.opt["<option name>"]` (`Dispatcher.state`, `dispatch.py:44`).

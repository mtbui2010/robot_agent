# vlaserve: Vision-Language-Action policies as a local service

**Level: Internals.** Each block has tabs: **Idea** (what it is and why), **Real code** (lines embedded from the repository) and, when the block has a real `.yaml` or `.json` file, **Config**.

**In one sentence:** `vlaserve` loads a trained VLA policy once, serves it over HTTP on port 11450, and answers each camera-and-state request with a chunk of future actions that the robot then plays.

![From check to a chunk on the robot](img/vlaserve-flow.svg)

*Teal border: the server. Orange border: a profile that does not fit the policy; `check` stops with exit code 1 before anything moves. The numbers come from the code: port 11450 (`cli.py:23`), exit code 1 (`cmd_check`).*

## 1. What it is and the rules

=== "Idea"

    **In one line:** one command serves a policy; a robot sends images and joint state, and gets back a chunk of actions.

    ![The path of one request](img/vlaserve-flow.svg)

    *Same picture as above: check once, serve, then one `/v1/act` request per chunk.*

    | Rule | What it means | Where |
    |---|---|---|
    | Python on purpose | It is the sibling of `visionserve` (Go) but stays Python, because the policies run in LeRobot and PyTorch. | `CLAUDE.md` |
    | Chunk-returning API | A request returns `H` future steps of `D` numbers, not one step. | `server.py` |
    | General across models | Any LeRobot-format checkpoint works by alias, local folder or Hugging Face id; nothing is written per model. | `registry.py` |
    | Eager by default | `compile: true` in a checkpoint is ignored unless `options: {compile: true}`. | `lerobot_backend.py` |
    | Port 11450 | Anyone who can reach the port can move the robot; there is no login. | `cli.py` |

    ??? note "Details: what is verified"
        `HANDOFF.md` says pi0.5 was checked bit-exact on two checkpoints and SmolVLA on one task; other policies are untested. It also says the robot loop was not run on a real robot. This page ran nothing.

=== "Real code"

    ```python linenums="1" title="vlaserve/vlaserve/cli.py, lines 1-10 (the commands)"
    --8<-- "vlaserve/vlaserve/cli.py:1:10"
    ```

    ```python linenums="1" title="vlaserve/vlaserve/server.py, lines 1-11 (the routes)"
    --8<-- "vlaserve/vlaserve/server.py:1:11"
    ```

## 2. Package layout

=== "Idea"

    **In one line:** the Python package is split into a light client for the robot PC and a heavy server for the GPU PC.

    <!-- no-diagram: the table below is the whole layout -->

    | Place | What is there | Where |
    |---|---|---|
    | `vlaserve/` (client) | `PolicyClient`, `ChunkExecutor`, `ActionQueue`, `RunStats`; no torch needed | `client.py`:52 |
    | `vlaserve/` (server) | FastAPI app, `ModelManager`, the routes | `server.py` |
    | `vlaserve/` (models) | alias registry, robot profiles, policy spec, `LeRobotBackend` | `registry.py`, `profiles.py`, `spec.py`, `backends/` |
    | `vlaserve/data/` | `models.yaml` and `profiles/*.yaml`, shipped with the package | `data/models.yaml` |
    | `mk/` | `makekit_fallback.mk`, used when `makekit` is missing | `makekit_fallback.mk` |
    | `deploy/` | `Dockerfile` (port 11450, no weights inside) and its README | `deploy/Dockerfile` |
    | `examples/` | `robot_loop.py` (stub robot I/O), `kaair_sim_eval.py` | `robot_loop.py` |
    | `tests/` | fast tests; GPU tests are skipped unless `-m gpu` | `pyproject.toml` |

    ??? note "Details: msgpack and size"
        Arrays and JPEG images travel as msgpack; the body limit is 64 MiB (`codec.py`).

=== "Real code"

    ```python linenums="52" title="vlaserve/vlaserve/client.py, lines 52-60 (PolicyClient start)"
    --8<-- "vlaserve/vlaserve/client.py:52:60"
    ```

## 3. The CLI commands

=== "Idea"

    **In one line:** `vlaserve` has five commands; only `serve` and `bench` load weights.

    <!-- no-diagram: the table below lists every command -->

    | Command | What it does | Where |
    |---|---|---|
    | `vlaserve list` | Prints aliases (bundled and user file) and robot profiles. | `cmd_list` |
    | `vlaserve inspect MODEL` | Prints path, licence and spec from `config.json`; no weights. | `cmd_inspect` |
    | `vlaserve check MODEL --profile P` | Robot profile against the policy (section 5). | `cmd_check` |
    | `vlaserve serve [MODEL ...]` | Starts uvicorn, optionally preloading models. `--host` 127.0.0.1, `--port` 11450, `--device` cuda. | `cmd_serve` |
    | `vlaserve bench MODEL -n 20` | In-process latency on synthetic inputs, printed as JSON. | `cmd_bench` |

    ??? note "Details: exit codes and warnings"
        `check` returns 0 when compatible and 1 on problems; usage or load errors return 2. A `--host` other than loopback logs a warning. Server commands need torch, lerobot, fastapi and uvicorn; without them the CLI exits 2 with an install hint.

=== "Real code"

    ```python linenums="73" title="vlaserve/vlaserve/cli.py, lines 73-83 (cmd_serve)"
    --8<-- "vlaserve/vlaserve/cli.py:73:83"
    ```

    ```python linenums="121" title="vlaserve/vlaserve/cli.py, lines 121-130 (the sub-commands and defaults)"
    --8<-- "vlaserve/vlaserve/cli.py:121:130"
    ```

## 4. The model registry

=== "Idea"

    **In one line:** a name such as `pi05-libero` becomes a checkpoint folder: first an alias, then a local folder, then a Hugging Face id.

    <!-- no-diagram: the table below is the resolution order -->

    | Step | Rule | Where |
    |---|---|---|
    | 1. Alias | Names in the bundled `models.yaml`, then the user file `~/.config/vlaserve/models.yaml` (it wins). | `registry.py` |
    | 2. Local folder | A folder that holds `config.json`. | `resolve` |
    | 3. Hugging Face id | `org/name`, downloaded to the cache. | `resolve` |
    | Fields | `source`, `revision`, `backend`, `license`, `description`, `profile`, `options`. An unknown key raises. | `registry.py` |
    | Override file | The env var `VLASERVE_REGISTRY` can name another file. | `registry.py` |

    ??? note "Details: a wrong path in a comment"
        The doc comment at `registry.py`:2 says the bundled file is `registry/models.yaml`. The real file is `vlaserve/data/models.yaml` (the code reads it near `registry.py`). `pi05-libero` has no pinned `revision` and no `license`; the licence is read from the checkpoint.

=== "Real code"

    ```python linenums="1" title="vlaserve/vlaserve/registry.py, lines 1-5 (the doc comment with the old path)"
    --8<-- "vlaserve/vlaserve/registry.py:1:5"
    ```

    ```python linenums="85" title="vlaserve/vlaserve/registry.py, lines 85-103 (resolve)"
    --8<-- "vlaserve/vlaserve/registry.py:85:103"
    ```

=== "Config"

    The real bundled file, with the `pi05-libero` entry (read, not run).

    ```yaml linenums="9" title="vlaserve/vlaserve/data/models.yaml, lines 9-13 (pi05-libero)"
    --8<-- "vlaserve/vlaserve/data/models.yaml:9:13"
    ```

    ```yaml linenums="15" title="vlaserve/vlaserve/data/models.yaml, lines 15-24 (the other two aliases)"
    --8<-- "vlaserve/vlaserve/data/models.yaml:15:24"
    ```

## 5. The `check` command

=== "Idea"

    **In one line:** before the robot moves, `check` compares the robot profile with the policy and lists every disagreement.

    <!-- no-diagram: the table below lists each comparison -->

    | Compared | Problem it reports | Where |
    |---|---|---|
    | Camera names | The policy needs a camera the profile does not map, or the profile maps one the policy lacks. | `profiles.py`:59 |
    | `state_dim` | Robot and policy differ. | `profiles.py`:66 |
    | `action_dim` | Robot and policy differ. | `profiles.py`:68 |
    | Joint order | `action_names` differ; the first differing index is shown. | `profiles.py`:70 |
    | Chunk time | A chunk shorter than 100 ms at the profile `fps`. | `profiles.py`:74 |

    **Not compared:** image resolution and channels. Those are checked later, on each request (`spec.py`). Absolute against relative actions is not compared either.

    ??? note "Details: the output"
        Compatible: `OK: profile '<name>' is compatible with <model>`, exit 0. Otherwise `N problem(s) between profile '<name>' and <model>:` and one `  - <problem>` line each, exit 1 (`cli.py`:65). No saved sample output exists in the repository (not found); these strings are read from the code.

=== "Real code"

    ```python linenums="59" title="vlaserve/vlaserve/cli.py, lines 59-70 (cmd_check)"
    --8<-- "vlaserve/vlaserve/cli.py:59:70"
    ```

    ```python linenums="56" title="vlaserve/vlaserve/profiles.py, lines 56-79 (RobotProfile.check)"
    --8<-- "vlaserve/vlaserve/profiles.py:56:79"
    ```

=== "Config"

    A real robot profile: it maps the policy camera names to the robot camera names (read, not run).

    ```yaml linenums="1" title="vlaserve/vlaserve/data/profiles/libero.yaml, lines 1-7"
    --8<-- "vlaserve/vlaserve/data/profiles/libero.yaml:1:7"
    ```

## 6. The HTTP API

=== "Idea"

    **In one line:** control routes speak JSON; `/v1/act` speaks msgpack and returns the chunk.

    <!-- no-diagram: the table below lists every route -->

    | Route | Request | Answer | Where |
    |---|---|---|---|
    | `GET /health` | none | `{"status": "ok", "models": [...]}` | `server.py` |
    | `GET /v1/models` | none | loaded models: path, device, spec, licence, call count | `server.py` |
    | `GET /v1/spec?model=X` | query | spec from `config.json`, no weights | `server.py` |
    | `POST /v1/models/load` | `{"model", "device"?}` | the model description | `server.py` |
    | `POST /v1/models/unload` | `{"model"}` | `{"unloaded": ...}` | `server.py` |
    | `POST /v1/models/reset` | `{"model"}` | `{"reset": ...}`; call at each episode start | `server.py` |
    | `POST /v1/act` | msgpack: model, `observation` (images, state, task), optional seed | msgpack chunk | `server.py`:190 |

    **The chunk:** `actions` is an `(H, D)` float32 array in robot units, with `action_names`, `n_action_steps` and `timings_ms`. `pi05-libero` gives 50 x 7 (chunk 50, 7-d action in its description).

    ??? note "Details: errors and limits"
        Errors are JSON `{"error": <class>, "detail": <msg>}`. Status codes: bad observation or profile mismatch 400, unsupported checkpoint 422, unknown model 404, model not loaded 409, other 500. A client that left before inference gets 499. Images must be `HxWx3` uint8, at most 8192 px. The client resizes (`resize="auto"`) and sends JPEG by default; the server never resizes.

=== "Real code"

    ```python linenums="190" title="vlaserve/vlaserve/server.py, lines 190-210 (POST /v1/act)"
    --8<-- "vlaserve/vlaserve/server.py:190:210"
    ```

    ```python linenums="39" title="vlaserve/vlaserve/server.py, lines 39-40 (error to status)"
    --8<-- "vlaserve/vlaserve/server.py:39:40"
    ```

    ```python linenums="122" title="vlaserve/vlaserve/client.py, lines 122-138 (the client builds the request)"
    --8<-- "vlaserve/vlaserve/client.py:122:138"
    ```

## 7. The Makefile and `mk/`

=== "Idea"

    **In one line:** `make` wraps the CLI with an env, a preflight and a wait for `/health`; run, status, logs and ci come from `makekit`.

    <!-- no-diagram: the tables below are the interface -->

    | Variable | Default | Where |
    |---|---|---|
    | `MODEL` | `pi05-libero` | `Makefile`:22 |
    | `PROFILE` | empty; required by `check` | `Makefile`:23 |
    | `HOST` | `0.0.0.0` | `Makefile`:25 |
    | `PORT` | `11450` | `Makefile`:28 |
    | `GPU` | empty (all GPUs in docker, CUDA default locally) | `Makefile`:31 |
    | `OFFLINE` | `0` | `Makefile`:33 |

    | Target | What it does | Where |
    |---|---|---|
    | `help` | List targets | `Makefile` L82 |
    | `env`, `ensure-env`, `install` | Conda env `vlaserve` (Python 3.12, torch cu128), editable install | `Makefile` L89, 100, 114 |
    | `install-client` | Light client only, no torch | `Makefile` L117 |
    | `list`, `inspect`, `check` | The CLI commands | `Makefile` L122, 125, 128 |
    | `preflight`, `ensure-model` | Check checkpoint and tokenizer; download if missing | `Makefile` L137, 140 |
    | `terminate` | Stop what listens on `PORT` | `Makefile` L144 |
    | `serve`, `serve-fg` | Server in background (waits for `/health`) or in the terminal | `Makefile` L153, 164 |
    | `health`, `ps`, `load`, `rm`, `reset` | `curl` wrappers on the running server | `Makefile` L182 to L194 |
    | `bench`, `test`, `test-gpu` | Latency and tests | `Makefile` L177, 199, 202 |
    | `docker`, `docker-run` and friends | Build and run the image `vlaserve:gpu-cu128` | `Makefile` L207 to L240 |
    | `push-docker*`, `pypi`, `push-pypi-next-version` | Publish (write or upload; not for routine use) | `Makefile` L246 to L318 |
    | `kaair-eval`, `clean` | Sim evaluation; remove caches | `Makefile` L357, 368 |

    ??? note "Details: the two bind defaults"
        The CLI binds `127.0.0.1` (`cli.py`), but the Makefile sets `HOST ?= 0.0.0.0` so a robot PC can reach it, and passes `--host $(HOST)` to the CLI. So `make serve` listens on every interface, and `vlaserve serve` alone does not. The Makefile comment says to use `HOST=127.0.0.1` to close it. There is no login either way. The Dockerfile also starts with `--host 0.0.0.0`.

=== "Real code"

    ```make linenums="22" title="vlaserve/Makefile, lines 22-33 (defaults)"
    --8<-- "vlaserve/Makefile:22:33"
    ```

    ```make linenums="55" title="vlaserve/Makefile, lines 55-66 (serve command and makekit)"
    --8<-- "vlaserve/Makefile:55:66"
    ```

    ```make linenums="153" title="vlaserve/Makefile, lines 153-162 (serve)"
    --8<-- "vlaserve/Makefile:153:162"
    ```

    ```make linenums="1" title="vlaserve/mk/makekit_fallback.mk, lines 1-11 (when makekit is missing)"
    --8<-- "vlaserve/mk/makekit_fallback.mk:1:11"
    ```

## 8. How the framework calls it

=== "Idea"

    **In one line:** the `vla_bin` skill uses the vlaserve client for the control loop, and the AI card and the site file say where the server is.

    ![Who calls vlaserve](img/vlaserve-where.svg)

    *One thread: the AI card `vla_bin` (url `http://127.0.0.1:11450`, model `sg2-bin`) is the default; a site file can replace the address. Teal border: the service. The arrow labels are read from the code; nothing was started.*

    | Piece | What it does | Where |
    |---|---|---|
    | Skill | `aiworker_robot` skill `vla_bin` builds `PolicyClient(url, model)` and runs `ChunkExecutor`. | `vla_bin.py` |
    | URL | On a running robot the card gives url and model; otherwise env `AIWORKER_VLASERVE_URL`, then the built-in `CONFIG`. | `vla_bin.py`:163 |
    | Card | Kind `vlas`, one server line with url and model. | `tasks.py`:30 |
    | Pool | `vla_post` posts JSON to `<url><path>` with the model name added; `VlaProxy.post` tries the servers in turn. | `pool.py`:785, 796 |
    | Remote site | The site `sg2_yujin` points the card to `192.168.6.10:11450` with another model. | `connections.json`:175 |

    ??? note "Details: not verified"
        `vla_post` sends JSON and reads JSON, while `/v1/act` reads msgpack (`server.py`); the skill uses the vlaserve client for `/v1/act`. Which paths other callers send through `vla_post` was not traced. The server on the remote address is shared; the framework never starts or stops it.

=== "Real code"

    ```python linenums="163" title="aiworker_robot/skills/vla_bin.py, lines 163-170 (server)"
    --8<-- "aiworker_robot/aiworker_robot/skills/vla_bin.py:163:170"
    ```

    ```python linenums="30" title="aiworker_robot/configs/tasks.py, lines 30-31 (the vla_bin card)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:30:31"
    ```

    ```python linenums="785" title="robot_agent/connect/pool.py, lines 785-797 (vla_post)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:785:797"
    ```

=== "Config"

    The `vlas` entry of a real site file (read, not run).

    ```json linenums="175" title="aiworker_robot/configs/locations/sg2_yujin/connections.json, lines 175-188"
    --8<-- "aiworker_robot/aiworker_robot/configs/locations/sg2_yujin/connections.json:175:188"
    ```

## Check yourself

1. `make serve` and `vlaserve serve` both start the server. Which one listens on every interface by default, and why?
2. `vlaserve check` says `OK`. Can the robot still send an image the policy refuses? Why?
3. What does `/v1/act` return, and which route do you call at the start of an episode?

??? note "Answers"
    1. `make serve`: the Makefile sets `HOST ?= 0.0.0.0` and passes it to the CLI, whose own default is `127.0.0.1`.
    2. Yes. `check` compares camera names, dimensions, joint order and chunk time, not image size; size is checked per request.
    3. A msgpack chunk: `actions` of shape `(H, D)` plus `action_names`, `n_action_steps` and `timings_ms`. Call `POST /v1/models/reset`.

## Sources and status

| Claim | File |
|---|---|
| CLI, registry, profiles, server, client | `vlaserve/vlaserve/cli.py`, `registry.py`, `profiles.py`, `server.py`, `client.py` |
| Aliases and profile | `vlaserve/vlaserve/data/models.yaml`, `data/profiles/libero.yaml` |
| Make targets | `vlaserve/Makefile`, `vlaserve/mk/makekit_fallback.mk` |
| Callers | `aiworker_robot/skills/vla_bin.py`, `configs/tasks.py`, `robot_agent/connect/pool.py`, `connections.json` of `sg2_yujin` |

**Read:** the files above, `vlaserve/CLAUDE.md`, `README.md` and `HANDOFF.md`.
**Run:** nothing. These are shared services: no server, container or model was started, built, pulled or called, and no `make` target was run.
**Not found:** a saved output of `check`; a real-robot run of the example loop.

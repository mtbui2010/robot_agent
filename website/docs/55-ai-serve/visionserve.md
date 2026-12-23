# visionserve: computer-vision models as a local service

**Level: Internals.** Each section has two tabs, **Idea** (short) and **Real code** (embedded lines); a third tab, **Config**, shows a real `.yaml` file where the section has one.

**In one sentence:** visionserve is one small Go program that downloads vision models (ONNX files) and answers "here is an image, what is in it?" over HTTP on port 11435.

!!! note "Read from code, not run"
    This is a shared service. Nothing was started, built, pulled or called for this page. Everything below is read from the `visionserve` repository and from the framework code that calls it.

## 1. What it is and the rules

=== "Idea"

    **In one line:** an "Ollama for vision": you pull a model once, the server loads it when asked, and a client gets a JSON result.

    ![Image in, ONNX model, result out](img/visionserve-flow.svg)

    *Top row: the model path (pull, serve, run in ONNX Runtime, decode). Bottom row: the image comes in on the predict call. Orange border: a model with a bad licence is refused.*

    | Rule | What it means |
    |---|---|
    | Licence allowlist | Only Apache-2.0, MIT, BSD-3-Clause and BSD-2-Clause. AGPL (YOLO, FastSAM, YOLO-World) is forbidden. Every manifest must name its licence. |
    | ONNX Runtime only | No own inference engine. |
    | No Python in the runtime | A lean Go binary for edge devices. |
    | Port | 11435, on loopback by default. |

    ??? note "Details: the allowlist is case-insensitive"
        The match ignores case (`apache-2.0` is accepted), because Hugging Face cards write the id in lowercase. Anything not in the map (any AGPL spelling, unknown ids, an empty id) is still refused.

=== "Real code"

    ```markdown linenums="7" title="visionserve/CLAUDE.md, lines 7-11 (the top rules)"
    --8<-- "visionserve/CLAUDE.md:7:11"
    ```

    ```go linenums="29" title="visionserve/internal/registry/manifest.go, lines 29-34 (licence allowlist)"
    --8<-- "visionserve/internal/registry/manifest.go:29:34"
    ```

## 2. Folder layout

=== "Idea"

    **In one line:** the binary is in `cmd`, all logic is in `internal`, the public data types are in `pkg`, and the models are plain folders.

    ![Where the folders sit in the flow](img/visionserve-flow.svg)

    *Same flow as above: `internal/catalog` does the pull, `internal/server` serves, `internal/engine` wraps ONNX Runtime.*

    | Folder | What is in it |
    |---|---|
    | `cmd/visionserve` | `main`: one file; it imports each model package so its `init()` registers a factory. |
    | `internal/cli` | The commands: `serve`, `run`, `list`, `ps`, `rm`, `pull` and more. |
    | `internal/server` | The HTTP routes and handlers. |
    | `internal/registry`, `catalog` | Read manifests (and check the licence); the pullable catalog. |
    | `internal/engine`, `models`, `lifecycle` | ONNX Runtime, one package per architecture, load and idle unload. |
    | `pkg/api` | The request and result types, shared with clients. |
    | `models/<name>/` | One folder per model with a `manifest.yaml` (and the weights after a pull). |
    | `clients/python`, `clients/js` | The client libraries. |
    | `deploy/` | Dockerfiles and `docker-compose.yml`. |

    ??? note "Details: adding a model"
        The comment in `main.go` says a new model is one new import line; no other core code changes.

=== "Real code"

    ```go linenums="10" title="visionserve/cmd/visionserve/main.go, lines 10-20 (models register themselves)"
    --8<-- "visionserve/cmd/visionserve/main.go:10:20"
    ```

## 3. The model manifest

=== "Idea"

    **In one line:** each model folder has a `manifest.yaml` that says where the weights come from, how to feed them and how to read the output.

    ![A model goes from not downloaded to loaded](img/visionserve-life.svg)

    *The state of a model, as the server lists it. Pull moves it to disk; load or a first predict moves it into memory.*

    | Field group | Example (rf-detr) |
    |---|---|
    | Who | `name`, `task: detection`, `license: Apache-2.0` |
    | Where from | `source_url`, `sha256`, `model_file` |
    | Input | 560 x 560, `NCHW`, mean and std |
    | Output | `postprocess: detr`, `conf_threshold: 0.5`, `max_detections: 300` |
    | Labels | `coco91.txt` (91 lines, index 0 is N/A) |
    | Runtime | `prefer: [cuda, cpu]`, `idle_unload_seconds: 300` |

    ??? note "Details: the spec"
        The full field list is in `visionserve/docs/manifest-spec.md`. Only the rf-detr manifest was read for this page.

=== "Real code"

    ```go linenums="29" title="visionserve/internal/registry/manifest.go, lines 29-34 (the rule that refuses a licence)"
    --8<-- "visionserve/internal/registry/manifest.go:29:34"
    ```

=== "Config"

    ```yaml linenums="1" title="visionserve/models/rf-detr/manifest.yaml, lines 1-30 (the whole file)"
    --8<-- "visionserve/models/rf-detr/manifest.yaml:1:30"
    ```

## 4. Model lifecycle

=== "Idea"

    **In one line:** `pull` fetches and checks the file, `list` shows what is installed, `ps` shows what is in memory, `rm` unloads it.

    ![Model states](img/visionserve-life.svg)

    *`rm` only unloads from memory; it does not delete the files.*

    | Command | What it does | Make target |
    |---|---|---|
    | `pull <model>` | Downloads the weights and checks the sha256; existing files are not overwritten unless forced. | `make pull` |
    | `list` | Lists the registry (and pullable models). | `make list` |
    | `ps` | Asks a running server (`GET /api/models`) and shows the loaded ones. | `make ps` |
    | `rm <model>` | `POST /api/unload` to a running server. | `make rm` |
    | `ensure-model` | Runs `pull` only when `list` does not say `ready` for the model. `AUTO_PULL=0` turns it off. | `make ensure-model` |
    | `ensure-ort` | Downloads the CPU ONNX Runtime 1.20.1 to `~/.cache/visionserve/ort` if no library is found. `AUTO_INSTALL=0` only reports. | `make ensure-ort` |

    ??? note "Details: the checksum"
        The sha256 check of a pull is in `internal/catalog/pull.go` (not read in detail for this page).

=== "Real code"

    ```go linenums="73" title="visionserve/internal/cli/root.go, lines 73-99 (command dispatch)"
    --8<-- "visionserve/internal/cli/root.go:73:99"
    ```

    ```make linenums="88" title="visionserve/Makefile, lines 88-97 (ensure-ort, ensure-model)"
    --8<-- "visionserve/Makefile:88:97"
    ```

## 5. The HTTP API

=== "Idea"

    **In one line:** a handful of `/api` routes; `predict` takes an image (multipart or base64 JSON) and returns one `Result`.

    ![Image in, result out](img/visionserve-flow.svg)

    *The "Image in" block is `POST /api/predict`; the "Result" block is the `Result` type.*

    | Route | Use |
    |---|---|
    | `GET /api/health` | `{"status":"ok"}`; used for health checks. |
    | `GET /api/models` | List of `{name, task, license, state}`; state is `not_downloaded`, `available` or `loaded`. |
    | `POST /api/load`, `/api/unload` | Body `{"model": "..."}`. |
    | `POST /api/predict` | Multipart (`image`, `depth`, fields) or JSON (`image_base64`, ...). |
    | `POST /api/infer_tensor`, `/api/preprocess`, `/api/explain` | Raw tensor, preprocessing only, explanations. |
    | `POST/GET /api/templates`, `DELETE /api/templates/{name}` | Template sets for instance detection. |

    ??? note "Details: result shape"
        `Result` has `task`, `model`, `device`, `duration_ms` and one of `detections`, `masks`, `grasps`, `classifications`, `embeddings`, `depth_map`. A detection `bbox` is `[x, y, w, h]` in original image pixels. A grasp has `x, y, theta, width, quality`. Large float arrays can come back as base64 with `?encoding=base64`. Errors are `{"error": "..."}`. There is no authentication; CORS is opt-in with `VISIONSERVE_ORIGINS`.

=== "Real code"

    ```go linenums="77" title="visionserve/internal/server/server.go, lines 77-90 (routes)"
    --8<-- "visionserve/internal/server/server.go:77:90"
    ```

    ```go linenums="20" title="visionserve/pkg/api/types.go, lines 20-45 (Result)"
    --8<-- "visionserve/pkg/api/types.go:20:45"
    ```

    ```go linenums="52" title="visionserve/pkg/api/types.go, lines 52-58 (Detection)"
    --8<-- "visionserve/pkg/api/types.go:52:58"
    ```

    ```go linenums="111" title="visionserve/pkg/api/types.go, lines 111-117 (the predict options)"
    --8<-- "visionserve/pkg/api/types.go:111:117"
    ```

## 6. The Makefile

=== "Idea"

    **In one line:** `make` hides the setup: it builds, finds ONNX Runtime, pulls the model if missing, and starts the server.

    ![The make serve path](img/visionserve-flow.svg)

    *`make serve` runs `ensure-ort` and `ensure-model` (the pull), then starts the server.*

    | Target | Line | What it does |
    |---|---|---|
    | `build` | 65 | Compile to `./bin/visionserve`. |
    | `install` | 70 | Install the binary into the Go bin folder. |
    | `run` | 79 | One image through one model. |
    | `ensure-ort` | 88 | Make sure the ONNX Runtime library exists. |
    | `ensure-model` | 94 | Pull the model if its weights are missing. |
    | `serve` | 99 | Start the HTTP server. |
    | `ps`, `rm`, `pull` | 106, 109, 112 | The lifecycle commands. |
    | `terminate` | 115 | Kill any process listening on the port. |
    | `test` | 130 | `go test ./...`. |
    | `docker` | 177 | Build the server image (CPU; `ORT_VARIANT=gpu` for GPU). |
    | `clear-image`, `push-docker` | 240, 255 | Remove local images; push to Docker Hub. |

    | Variable | Line | Default |
    |---|---|---|
    | `MODEL` | 26 | `rf-detr` |
    | `ADDR` | 29 | `127.0.0.1:11435` |
    | `MODELS` | 30 | `./models` |
    | `IDLE` | 33 | `-1` (use each manifest's value; `0` = never unload) |
    | `GPU` | 36 | `1` (falls back to CPU if no CUDA library; `GPU=0` forces CPU) |
    | `AUTO_PULL` | 93 | `1` |
    | `PUSH_VERSION` | 253 | `v0.1.19` |

    ??? note "Details: serve and terminate"
        `run` and `serve` both depend on `terminate`, so they first kill whatever listens on the port. Do not run them against a shared server.

=== "Real code"

    ```make linenums="26" title="visionserve/Makefile, lines 26-36 (the defaults)"
    --8<-- "visionserve/Makefile:26:36"
    ```

    ```make linenums="99" title="visionserve/Makefile, lines 99-113 (serve, list, ps, rm, pull)"
    --8<-- "visionserve/Makefile:99:113"
    ```

    ```make linenums="115" title="visionserve/Makefile, lines 115-123 (terminate)"
    --8<-- "visionserve/Makefile:115:123"
    ```

## 7. Deploy and clients

=== "Idea"

    **In one line:** the container publishes 11435 and mounts a `models` folder; the clients default to the same port.

    ![Who talks to the service](img/visionserve-where.svg)

    *Any client reaches the service over HTTP; the container and a plain binary look the same from outside.*

    | Piece | Default |
    |---|---|
    | Binary | `127.0.0.1:11435` (loopback) |
    | Container | `serve --addr :11435 --models /models`, port `11435:11435`, health check on `/api/health` |
    | GPU image | compose profile `gpu` (service `visionserve-gpu`) |
    | ONNX Runtime in the image | 1.20.1 (`ARG ORT_VERSION` in the Dockerfile) |
    | Python client | `Client(host="http://localhost:11435", timeout=120)` |
    | JS client | `http://127.0.0.1:11435`, timeout 120 s |

    ??? note "Details: why --addr in a container"
        Inside a container the loopback default cannot be reached by the published port, so every `serve` command in the compose file passes `--addr :11435`.

=== "Real code"

    ```python linenums="84" title="visionserve/clients/python/visionserve/client.py, lines 84-88 (default host)"
    --8<-- "visionserve/clients/python/visionserve/client.py:84:88"
    ```

    ```typescript linenums="224" title="visionserve/clients/js/src/client.ts, lines 224-226 (default host)"
    --8<-- "visionserve/clients/js/src/client.ts:224:226"
    ```

=== "Config"

    ```yaml linenums="14" title="visionserve/deploy/docker-compose.yml, lines 14-39 (the cpu service)"
    --8<-- "visionserve/deploy/docker-compose.yml:14:39"
    ```

## 8. How the framework calls it

=== "Idea"

    **In one line:** an AI card of kind `visions` names the server and model; `predict()` of the card calls the visionserve Python client; the device manager checks `/health` when the card is saved.

    ![Who calls visionserve](img/visionserve-where.svg)

    *Top row: the call path. Bottom row: the health check when a connection is saved. Orange border: the server is down.*

    | Step | What happens |
    |---|---|
    | Card | The AI Worker `detector` card: kind `visions`, skills `find` and `pick`, URL `http://127.0.0.1:11435`, model `grounded-sam`. |
    | Call | `Card.predict()` checks the card kind, then sends the call through the card's pool; the line's model is used. |
    | Health | `_connect_visionserve` calls `health()` once when the connection is made. |
    | Down | The connection is saved anyway with an error, and a warning is shown. Nothing starts or stops the server. |

    ??? note "Details: failed servers"
        A card is served by a pool of servers. A failed server is skipped for `cooldown_sec` (default 60 s) and the next one is tried (`robot_agent/connect/pool.py`, module note). Whether a card with only one line then fails the skill was not traced.

=== "Real code"

    ```python linenums="28" title="aiworker_robot/configs/tasks.py, lines 28-29 (the detector card)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:28:29"
    ```

    ```python linenums="74" title="robot_agent/core/ai_cards/call.py, lines 74-83 (predict)"
    --8<-- "robot_agent/robot_agent/core/ai_cards/call.py:74:83"
    ```

    ```python linenums="396" title="robot_agent/core/device_manager.py, lines 396-409 (health check on save)"
    --8<-- "robot_agent/robot_agent/core/device_manager.py:396:409"
    ```

## Check yourself

1. A model manifest says `license: AGPL-3.0`. What does the registry do, and where is the rule?
2. You run `make serve` on the dev PC while another program uses port 11435. What happens first, and why is that a problem on a shared server?
3. The visionserve server is down when you save a `visions` connection. What does the framework do?

??? note "Answers"
    1. It refuses the manifest: only ids in `licenseAllowlist` pass (`internal/registry/manifest.go`).
    2. `serve` depends on `terminate`, which kills the process listening on the port. On a shared server that stops other users' service.
    3. `_connect_visionserve` records the error, the connection is saved anyway, and a warning is reported.

## Sources and status

| Claim | File |
|---|---|
| Rules, allowlist | `visionserve/CLAUDE.md`, `internal/registry/manifest.go` |
| Layout, commands | `cmd/visionserve/main.go`, `internal/cli/root.go`, `client.go` |
| Manifest | `models/rf-detr/manifest.yaml` (only this one) |
| API | `internal/server/server.go`, `handlers.go`, `pkg/api/types.go` |
| Makefile | `visionserve/Makefile` (read to line 262) |
| Deploy, clients | `deploy/docker-compose.yml`, `deploy/Dockerfile`, `clients/python`, `clients/js` |
| Framework side | `aiworker_robot/configs/tasks.py`, `robot_agent/core/ai_cards/call.py`, `core/device_manager.py`, `connect/pool.py` |

**Read:** the files above. **Run:** nothing (no server, build, pull or call; the diagrams were built from JSON). **Not found:** robot-side code inside the visionserve repository. **Not read:** the Makefile after line 262, `make help`, other manifests, the pull checksum code.

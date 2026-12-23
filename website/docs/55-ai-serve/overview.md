# AI serve: the shared AI services

**Level: Overview.** Four AI services run outside the robot. Each section has two tabs, **Idea** (short) and **Real code** (embedded lines); **Config** shows a real `.json` file where the section has one.

**In one sentence:** the robot never runs a model itself: `robot_agent` calls four shared servers over HTTP, each by its port, and the framework never starts or stops them.

!!! note "Read from code, not run"
    Nothing was started or called for this page. The services are shared; the page shows what the code and the data files say.

## 1. The four services

=== "Idea"

    **In one line:** one language server, one speech server and two vision servers, each with a usual port.

    ![The four services and their ports](img/ai-serve-where.svg)

    *Read left to right: `robot_agent` calls each service by its port.*

    | Service | Language | Port | Does | Called from | Shared? | Optional? |
    |---|---|---|---|---|---|---|
    | ollama | n/a (not found: a third-party server) | 11434 | language model and VLM, the planner | `robot_agent/robot_agent/connect/pool.py:600` | shared | no: card `vlm` is the mandatory card |
    | speaches | n/a (third-party, Whisper) | 8000 | speech to text | `robot_agent/robot_agent/connect/stt/__init__.py:146` | shared | yes: card `stt` |
    | visionserve | Go | 11435 | computer-vision models | `robot_agent/robot_agent/core/ai_cards/call.py:74` | shared | yes: `find` and `pick` need card `detector` |
    | vlaserve | Python | 11450 | VLA policies | `robot_agent/robot_agent/connect/pool.py:785`, `aiworker_robot/aiworker_robot/skills/vla_bin.py:163` | shared | yes: skill `vla_bin` needs its card |

    ??? note "Details: what was not found"
        No compose file or container entry for ollama or speaches exists in any repo. The visionserve compose file and the vlaserve Dockerfile are on their own pages.

=== "Real code"

    ```python linenums="64" title="robot_agent/connect/pool.py, lines 64-67 (the timeouts per kind)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:64:67"
    ```

## 2. Who calls whom

=== "Idea"

    **In one line:** only `robot_agent` (and a robot package's own skill) calls the services; `robot_body` does not.

    ![robot_agent in the middle, four services on the right](img/ai-serve-where.svg)

    | Caller | Calls | How |
    |---|---|---|
    | `robot_agent` pool | ollama, vlaserve | `POST /api/chat`, `POST /v1/act` |
    | `robot_agent` stt client | speaches | `POST /v1/audio/transcriptions` |
    | `robot_agent` AI card client | visionserve | `predict` |
    | `aiworker_robot` skill `vla_bin` | vlaserve | through its card |
    | `robot_body` | none | only a dependency check in its docs |

=== "Real code"

    ```python linenums="785" title="robot_agent/connect/pool.py, lines 785-794 (vla_post)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:785:794"
    ```

    ```python linenums="74" title="robot_agent/core/ai_cards/call.py, lines 74-84 (predict, for visionserve)"
    --8<-- "robot_agent/robot_agent/core/ai_cards/call.py:74:84"
    ```

## 3. ollama

=== "Idea"

    **In one line:** the pool sends one `POST /api/chat` per question, with `stream` off; the URL and the models come from the environment or from the card.

    | Setting | Default | Source |
    |---|---|---|
    | `OLLAMA_URL` | `http://localhost:11434` | `llama.py` |
    | `OLLAMA_TEXT_MODEL`, `OLLAMA_VISION_MODEL` | `qwen3-vl:8b-instruct` | `llama.py` |
    | `OLLAMA_TIMEOUT_S` | 180 s | `llama.py` |

    <!-- no-diagram: the table says it all; the diagram of section 1 shows the port -->

=== "Real code"

    ```python linenums="5" title="robot_agent/connect/llm/llama.py, lines 5-12 (URL, models, timeout)"
    --8<-- "robot_agent/robot_agent/connect/llm/llama.py:5:12"
    ```

    ```python linenums="600" title="robot_agent/connect/pool.py, lines 600-620 (the chat call)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:600:620"
    ```

## 4. speaches (Whisper)

=== "Idea"

    **In one line:** the stt client posts the audio to an OpenAI-style `/v1/audio/transcriptions`; a dead host fails in 3 s and the next server is tried.

    | Item | Value |
    |---|---|
    | Port | 8000 |
    | Connection type | `stt`, `{url, model, timeout}` |
    | Key | optional `Authorization: Bearer` header |
    | Setup | a document, `robotapp/WHISPER_SERVER.md` (it is not a config file) |

    <!-- no-diagram: the table says it all; the diagram of section 1 shows the port -->

=== "Real code"

    ```python linenums="3" title="robot_agent/connect/stt/__init__.py, lines 3-9 (the connection type)"
    --8<-- "robot_agent/robot_agent/connect/stt/__init__.py:3:9"
    ```

    ```python linenums="146" title="robot_agent/connect/stt/__init__.py, lines 146-149 (the POST)"
    --8<-- "robot_agent/robot_agent/connect/stt/__init__.py:146:149"
    ```

## 5. The AI cards name the services

=== "Idea"

    **In one line:** each robot lists its services as **AI cards** in `configs/tasks.py`; the URL of a card is the server's usual local port, and a site can replace it.

    | Card | Kind | Port in the default |
    |---|---|---|
    | `vlm` | `vlms` | 11434 |
    | `stt` | `voices` | 8000 |
    | `detector` | `visions` | 11435 |
    | `vla_bin` | `vlas` | 11450 |

    <!-- no-diagram: the table is the whole idea; the diagram of section 1 shows the flow -->

=== "Real code"

    ```python linenums="20" title="aiworker_robot/configs/tasks.py, lines 20-34 (AI_CARDS_ALL)"
    --8<-- "aiworker_robot/aiworker_robot/configs/tasks.py:20:34"
    ```

=== "Config"

    A real site that points the `vla_bin` card at a vlaserve on the LAN (read, not run):

    ```json linenums="176" title="aiworker_robot/configs/locations/sg2_yujin/connections.json, lines 176-188 (vlas connection)"
    --8<-- "aiworker_robot/aiworker_robot/configs/locations/sg2_yujin/connections.json:176:188"
    ```

## 6. When a service is down

=== "Idea"

    **In one line:** a failed server is skipped for 60 s; a missing card is a clear error; a visionserve that does not answer is still saved, with a warning.

    | Case | What happens |
    |---|---|
    | A server fails or is too slow | skipped for `cooldown_sec` (60 s), then tried first again |
    | Every server in cooldown | still tried in order |
    | Connect | gives up after 3 s |
    | No `stt` card | `CardNotConfigured` ("add card stt in the AI panel") |
    | visionserve does not answer | the connection is saved with `entry.error` and a warning |

    <!-- no-diagram: a table of cases; no flow to draw -->

=== "Real code"

    ```python linenums="12" title="robot_agent/connect/pool.py, lines 12-16 (cooldown)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:12:16"
    ```

    ```python linenums="431" title="robot_agent/utils.py, lines 431-433 (CardNotConfigured)"
    --8<-- "robot_agent/robot_agent/utils.py:431:433"
    ```

    ```python linenums="395" title="robot_agent/core/device_manager.py, lines 395-410 (visionserve down)"
    --8<-- "robot_agent/robot_agent/core/device_manager.py:395:410"
    ```

## 7. The rule: the framework never starts or stops them

=== "Idea"

    **In one line:** the services are shared by many robots and sims, so the run contract only checks and never stops them; speaches and ollama may share a GPU.

    | Who | Does |
    |---|---|
    | the run contract | refuses a stranger on the GPU, except speaches and ollama |
    | `robot_agent` | calls the services, never starts them |
    | the owner of the machine | starts them (see the visionserve and vlaserve pages) |

    <!-- no-diagram: a rule and a table -->

=== "Real code"

    ```markdown linenums="17" title="robot_body/docs/run_contract.md, line 17 (GPU check)"
    --8<-- "robot_body/docs/run_contract.md:17:17"
    ```

## 8. The two serve pages

=== "Idea"

    **In one line:** the two services with a repo have their own page.

    | Page | Service |
    |---|---|
    | [visionserve](visionserve.md) | computer-vision models, port 11435 |
    | [vlaserve](vlaserve.md) | VLA policies, port 11450 |

    <!-- no-diagram: two links -->

=== "Real code"

    ```python linenums="1" title="robot_agent/connect/pool.py, lines 1-6 (why a pool lists servers)"
    --8<-- "robot_agent/robot_agent/connect/pool.py:1:6"
    ```

## Check yourself

1. Which of the four services is not optional?
2. A server fails once. How long does the pool skip it?
3. The `stt` card is deleted. What does a speech call raise?

??? note "Answers"
    1. ollama: its card `vlm` is the mandatory card of every robot.
    2. 60 s (`cooldown_sec`); then it is tried first again.
    3. `CardNotConfigured`, "add card stt in the AI panel".

## Sources and status

| File | Used for |
|---|---|
| `robot_agent/robot_agent/connect/pool.py`, `llm/llama.py`, `stt/__init__.py` | ollama, speaches, cooldown, timeouts |
| `robot_agent/robot_agent/core/device_manager.py`, `utils.py` | visionserve warning, `CardNotConfigured` |
| `aiworker_robot/aiworker_robot/configs/tasks.py`, `locations/sg2_yujin/connections.json` | the cards and a real site |
| `robot_body/docs/run_contract.md` | the shared-service rule |

**Not run:** no service, container or model was started, built, pulled or called. The ports of ollama and speaches come from the code defaults; no compose entry for them was found.

# Changelog

robot_agent follows SemVer for its contract (`robot_agent.contract`, the
manifest format, the event schema). See `docs/contract.md`.

## Unreleased
- **New (off by default):** a common config layer. A robot's tasks module may define `CONFIG_LAYERS = {'merge': True, 'required': [...], 'common_file': ...}`: a group is then the common file's group (else the tasks value) with the site's keys merged on top (`null` deletes a key), and required groups are site-only. New routes `GET /skill-configs/layers`, `PUT /skill-configs/common/{name}`, `GET /skill-configs/common/{name}/impact` ([docs/common_config.md](docs/common_config.md)). Also `DELETE /skill-configs/site/{name}`: drops a group from the active site's file (falls back to common / tasks; a required group becomes missing). `PUT /skill-configs/common/{name}` needs an object value (else 400); `.../impact` answers 404 for an unknown group and 400 for a required one. `GET /skill-configs/layers` also answers `common_readonly` (the common file cannot be written here, e.g. linked read-only); then `PUT /skill-configs/common/{name}` answers 403 and writes nothing. Without `CONFIG_LAYERS`: no change.

## Model steps and the planner `steps` (not on main; branch kc3-up)
- **New:** a plan step `verb::object.part` runs the model skill and prompt the robot declares in `VLA_CONFIGS` ([docs/model_steps.md](docs/model_steps.md)); an undeclared combination is refused with the supported list.
- **New:** planner `steps`: a sentence in any language becomes a plan; parts and places the words do not say are not used, they are asked. While work a Stop hit still runs it plans nothing (as every new command).
- **Behaviour change:** a failed model step (also the free form of a declared model skill) stops the plan, is not replanned or skipped with `!`, and asks (`stopped` event with `ask: true`). A model step cut by a Stop stays "never answered" (its take is applied, its release never).

## Motion ownership hooks (not on main; branch kc3-up)
- **New:** optional pack hooks `command_scope(name)` and `motion_owned()` ([docs/safety.md](docs/safety.md)): a pack can refuse direct device commands while something owns the robot's motion. A pack without them: no change.
- **Behaviour change (packs with `motion_owned`):** a Cancel the owner of the motion has not yet obeyed counts as stopped work: a new command is refused as in "a Stop is not undone by the next call" (nothing is cleared). Stop and the emergency stop never ask either hook.

## 2026-12-05 (no Pick again over a full or unread hand)
- **Fix (safety):** a Pick the VLM / observation check refuted, and a Pick whose pack recovery policy is `planner` or `tree`, went to the planner and ran again without reading the hand. Both now read it first, as the pick ladder and the health wait do: a full or unread hand ends the run. Other steps and an empty hand are unchanged (one more hand read).
- **Fix (safety):** the same read now follows any other recovery policy a pack registers for a Pick (another engine ladder such as `std.move_ladder`, or its own callable) when it retries or replans without running the pick ladder.

## 2026-12-05 (a sim node without ROS topics)
- **Fix:** a node without ROS topics (a sim's own node) counts as no ROS: `GET /teleop` and `GET /recorder` answered 500 and every teleop stop logged a warning.

## 0.3.0, 2026-12-05
`robot_agent.__version__` 0.3.0: the dated entries below, down to 0.2.1, are in it (among them behaviour changes of the contract).
- No behaviour change: long functions split; three English regexes moved to `lang/en.json` `patterns` (`leading_determiner`, `room_tail`, `speaker_place`).

## 2026-12-05 (live pose; additive)
- New read-only `GET /robot/live-pose` and optional adapter hook `live_pose(node)`: position, map ids, travel speed ([docs/live_pose.md](docs/live_pose.md)). A robot without the hook answers `{supported: false}`; nothing else changes.

## 2026-12-05 (the hand after a stop)
- **Fix:** a Pick cut by a Stop after the grasp left the belief "hand empty", so a next Pick could open the gripper on the object.
- **Behaviour change:** a take or release that a Stop cut or ended answers `isdone: false` even if it returned success; a take is applied, a release never; the message says to check the hand and how to correct the belief, and the run gets `check_hand` ([run_manager](docs/run_manager.md#stop-latency)). Also on `POST /skill/<name>`, where the belief was not updated before. Other skills, the hand sensor among them, keep the answer they gave.
- Event schema 1.1.0: new event `check_hand` (`skill`, `msg`).

## 2026-12-05 (a stop is never deferred)
- **Behaviour change (safety, owner decision):** a run cancel (spoken "stop", `/runs/{id}/cancel`, an observer's cancel) now cancels the robot's goals at once, also inside a skill declared `interruptible: false` (it waited up to 30 s). The declaration is still accepted.
- Removed: `run_control.uninterruptible` / `uninterruptible_max_s`, `Run.begin_critical` / `end_critical` / `defer_stop` / `take_deferred_stop` / `critical`, `run_skill(interruptible=)`, `RobotView.interruptible`, event `run_stop_deferred`, `ROBOT_AGENT_UNINTERRUPTIBLE_MAX_S`.
- Old tests changed on purpose: `test_fix_interact_stop` (its five deferred-stop tests removed; `test_stop_at_once` replaces them), `test_execute_phase` and `legacy_ref/s22_execute` (no `interruptible` argument).

## 2026-12-05 (a Stop is not undone by the next call)
- **Fix:** outside a run, a second `POST /skill/<name>` (or `/agent/<name>/send`, a pose move, a new run) cleared an earlier Stop while the stopped skill was still running, which then carried on. The emergency-stop latch was not affected.
- **Behaviour change:** while work that was running at a Stop has not ended, those commands are refused (`code: cancelled`, pose 409, `/ws/agent` `reason: stopping`) and no flag is cleared; this includes an operator's new command, which must be sent again ([run_manager](docs/run_manager.md#after-a-stop)).
- New: `core/stopped_work.py`; `run_control.begin_run` returns False when it refuses (`own_run=True`: the executive's run is cancelled); the refusal names the work, `GET /runs` has `stopping` while it holds.

## 0.2.1, 2026-12-05 (card lines: separate text / vision model and settings for other clients)
- `robot_agent.__version__`; a warm-up of a card line with only `text_model` / `vision_model` loads those.
- New optional card line fields `text_model`, `vision_model`, `full_llm_config`, `warm_keep_alive`, and
  `Card.predict(keep_model=True)` ([docs/ai_cards.md](docs/ai_cards.md)). A line without them behaves as before.

## 2026-12-05 (a failed hand-sensor read is "unknown", never "empty"; only stricter)
- New: `contract.sensor_reading(raw)`: True / False / None (unknown) ([contract](docs/contract.md)).
- **Behaviour change:** a hand-sensor answer that failed (exception, server error, a device / software code, no answer,
  no yes or no, or a "no" with any other message) no longer empties the believed hand or confirms a release. A robot's
  sensor must say "empty" with a bare `isdone: false` or `code: grasp_failed` / `dropped`.
- **Behaviour change:** in the Pick ladder a failed Pick with an unreadable hand stops the run instead of retrying
  ([verify](docs/verify.md#an-unread-hand-sensor); the health-wait retry does not read the hand yet).
- A skill that raises without a message now answers with the exception's type as `msg`.
- Old tests changed on purpose: `{}` as a sensor answer is unknown (`test_skill_verdict`, `test_exec_helpers`);
  `drop_search.NO_READING` is gone (`test_uniform_codes`).

## 2026-12-05 (a silent stop hook is not a stop; only stricter)
- **Behaviour change:** an `estop` hook that returns `None` or anything without a yes or no is no longer a confirmed stop: `ok: false`, `code: unknown`, "no confirmation from estop" ([safety](docs/safety.md#emergency-stop)). Hooks must return `True` or `{isdone: true}`.
- **Behaviour change:** the same for node cancel hooks and `cancel_func` (also returning `False`), for a `cancel_func` that raises, or any agent cancel not back in 3 s: listed in `unconfirmed` (new field of `/robot/estop`, `/agent/cancel`, `CustomNode.cancel_all`) and `ok: false`. Hooks still all run, the latch stays.
- **Behaviour change:** an `estop_clear` hook without a yes no longer releases the latch (clear again); a declared stop-command builder returning no command is "no confirmation from stop_command".
- New: `contract.stop_confirmed`, `contract.group_answer`.
- **Fix:** an open-loop `&&` group fails on a member answering `''`, `0`, `[]` or `()` (it was a success).
- **Fix:** after a failed `&&` group, an operator edit that did not empty the hand (e.g. only `holding_since`) no longer lets the hand read empty.
- Old tests changed on purpose: `test_skill_verdict` (`''`, `0` fail an open-loop group), `test_uniform_estop` (the pack's hooks say `True`).

## 2026-12-05 (secrets: url queries, echoed errors, web log)
Details: [docs/secrets.md](docs/secrets.md).
- **API change:** secret query parameters (`api_key`, `token`, `key`, `sig` and the like) are left out of shown urls, named `url.query` in `secrets_set`, kept on save-back and removed by `clear_secrets`; a connection's `name` is shown without them.
- **Behaviour change:** what a request sent as a secret is `****` in HTTP error replies, in failure answers of HTTP connections and skills, and in SDK errors.
- **Behaviour change:** the web server's log shows no query string (`?<hidden>`); robot logs hide url secrets.
- **Behaviour change:** headers, auth, cookies or a secret url given to one `HttpClient` call follow a redirect only to the same server.

## 2026-12-05 (one reading of a skill's answer; only stricter)
- **Fix:** a skill answering `{'ok': False}` no longer counts as a successful step: structured and open-loop runs, `&&` groups, plan skills and the CLI stop; `POST /skill/<name>` and `POST /agent/<name>/send` answer `isdone: false`.
- New: `contract.skill_verdict` / `step_answer` / `confirmed` ([contract](docs/contract.md#failures-and-recovery)). No path counts an answer as success that was a failure or an error before (`tests/test_skill_verdict_never_looser.py`), except the next line.
- **Behaviour change (the one new yes):** a sensor read of `{'ok': True}` without `isdone` (hand sensor, `drop_search`) now says yes.
- **Behaviour change:** `!` also ignores a step that answers `None` (before: an error ended the run); without `!` it is a failed step, not an error.
- **Fix:** a pack's `apply_skill_effect` hook gets the first skill's own answer of a `&&` group; an answer that never came is `result=None` and the hook then changes a copy of the world, of which only an empty hand becoming full is kept (a `PUT /agent/world` meanwhile is not overwritten); a failed group cannot empty the hand ([contract](docs/contract.md#failures-and-recovery)).
- **Behaviour change:** `None` / `False` from a skill: `POST /skill/<name>` answers `isdone: false`; `None` is a failure in run records; the holding belief errs toward holding (a take is applied, a release is not).
- **Behaviour change:** `run_parallel_check` (also used inside pack skills): a call that raises, answers `ok: False` or returns `False` or a failed `SkillResult` fails the group. An `&&` group of a structured run now fails on an answer that is not a dict (it was a success).
- **Behaviour change:** a ROS client / server answer with `ok: false` and no `isdone` is no longer marked `isdone: true`.
- Old test changed on purpose: `test_direct_holding` (`None` no longer empties the hand). `tools/arch_baseline.json` shrunk.

## 2026-12-04 (plan check; site `.env` limits)
- **Fix:** after a structured run, `GET /agent/world` and the `world` events say what the hand holds also for packs without an `apply_skill_effect` hook ([docs/guard.md](docs/guard.md)).
- **New:** `POST /plan/check` ([docs/plan_check.md](docs/plan_check.md)): would a structured plan work on this robot; read only, guarded like every command.
- **Behaviour change:** a site `.env` no longer sets vendor server addresses (`OPENAI_BASE_URL` and the like), `HTTP(S)_PROXY`, `ALL_PROXY`, `NO_PROXY`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `SSL_CERT_FILE` / `SSL_CERT_DIR`; the machine's own environment still does ([docs/secrets.md](docs/secrets.md)).

## 2026-12-04 (secret guard, every robot)
Details: [docs/secrets.md](docs/secrets.md).
- **Behaviour change:** only allowed variables are sent as keys (vendor names, `WHISPER_API_KEY`, `AI_*_KEY` / `_TOKEN`, `AI_KEY_NAMES`); a vendor's key goes only to its vendor. Cards and older connections: a proxy or self-hosted server that used a vendor name needs an `AI_*` name.
- **API change:** no answer holds a stored secret (`/connects`, `/skills`, `/skill-configs`, `/ai/cards`, `/diagnostics`, `/agent/llm-config`, run records). New: `secrets_set`, `headers_set`, `clear_secrets`; a save keeps what it does not replace; a changed server drops it.
- **Behaviour change:** error messages of `/ai/*` and `/connects*` name the field, never the typed value.
- **Behaviour change:** an HTTP connection or skill with a token or header follows a redirect only to the same scheme, host and port.
- After the security review: a url with a backslash no longer passes as the same server (`http://other\\@good` went to `other` with the stored token) and is refused where it has a secret; more secret and address field names; urls and items in lists keep only their own secrets; a card error shows no url password; `/skill-configs` saves may answer `warning`.
- After the second review: a password with a backslash is hidden too; a refused connection is not saved; blanks in a stored url no longer cost its secrets; seven model text tokens (`eos_token`, `image_token` and the like, exact names) are shown. Two first-review tests changed with it (`test_secret_review`: untidy urls of the same server keep their secrets, a refused save leaves the stored url).
- Old tests changed on purpose: `test_ai_cards_keys` and `test_ai_cards_security` (key names are now `AI_*`; another variable is saved with a warning instead of refused; messages no longer repeat the name), `test_keyed_requests_redirect` (a test host gets an `AI_*` key, not OpenAI's), `test_ai_cards_api` (the warning no longer repeats the model), `test_observe_api` (`GET /skills` has `headers_set`).

## 2026-12-04 (AI role cards: cloud keys and fixes after the live check)
- New (cards): a line of `PUT /ai/cards/{name}` takes a write-only `api_key`, kept in the location's `.env` only and read again at start; lines report `key_set` ([contract](docs/ai_cards.md#cloud-keys)).
- **Security (cards):** a line sends a key only to an https url (http: this machine) and only from a `*_KEY` / `*_TOKEN` variable; secret fields of server lines are never stored; a location switch takes back the old site's `.env` variables. Every robot: `.env` is written 0600 / its old mode, one write at a time.
- **Security (every robot):** a request that carries a key (cloud chat and model check, a speech server with a key) follows no redirect; it fails and says so. `.env`: setting a variable leaves one line of it, surrounding quotes and `export` are read (also at reload), and a refused number of a card line is not echoed.
- **Fixed (cards):** the SAGE planner's own Ollama calls are recorded on the card line it used; a probe no longer gives a line a time (`last_sec`).
- **Fixed (every robot):** a site with no places asked "Which X do you mean: ?"; the destination the person said is now kept and nothing is asked.
- **Fixed (every robot):** a key or token echoed by an AI server is masked in the pool's error texts.

## 2026-12-04 (AI role cards)
- **Opt-in:** all of this is active only for a robot that declares `AI_CARDS`; others behave as before (except the removal of `SERVER_CONFIGS`). Old connections are migrated once. New: `CardNotConfigured`.
- New: every use of an AI server goes through a role card, a named ordered list of lines ([docs/ai_cards.md](docs/ai_cards.md)): kind `vlas`, `core.ai_cards.ai(name)`, robot-declared `AI_CARDS`, per-step cards (`understand`, `translate`, `plan`, `verify`, `dialog`, `repair`), `GET/PUT/DELETE /ai/cards`, `GET /ai/models`. Writing and asking for models: robot computer only.
- **Behaviour change:** at start the active LLM connection becomes the locked card `llm` (the others' servers as disabled lines, old ids as aliases); several speech connections become `stt`. `llm` cannot be deleted or renamed, also through `/connects`.
- **Behaviour change:** `warmup_servers` warms line 1 of every card (before: every enabled server); `cards` and `all_lines` are new arguments.
- **Removed:** `SERVER_CONFIGS` and `core/server_configs.py` (`server_role`); a saved override becomes cards at the next start.
- **Fixed:** the utility LLM client (translation, phrasing) was kept for the whole process; an edit of the connection now takes effect.

## 2026-12-04 (`SERVER_CONFIGS` and a core `warmup_servers`)
- New config group `SERVER_CONFIGS` (default `{}`): the models a robot uses, by role (`{role: {kind, connection, model}}`); skills read it with `core.server_configs.server_role` ([docs/server_warmup.md](docs/server_warmup.md)).
- New core skill `warmup_servers`, the fallback of a robot with no saved skill or alias of that name: it warms the `vlms` / `voices` connections and every declared model. A chosen kind with nothing to load is `skipped: no model declared`, not ready.
- **Behaviour change:** every such robot's skill list (`GET /skills`) shows `warmup_servers`. It lives in memory only; `skills.json` and the start-up of a robot are as before.

## 2026-12-04 (safety: pause is open like stop)
- `POST /runs/{run_id}/pause` joins the routes open to every page and address (`api/dashboards.py`): it only holds a run between two steps. Resume, inject and `/ws/agent` stay guarded, so stopping by words needs a trusted page; the Stop and emergency-stop buttons do not ([docs/safety.md "Who may command"](docs/safety.md#who-may-command)).

## 2026-12-04 (safety: the robot bus is closed while the emergency stop is latched)
- **Behaviour change:** `RobotBus.publish`, `call_service`, `send_action`, a controller switch that activates something, and the sending methods of `agent.raw` raise the new `BusEstopped` (a `BusRejected`) while latched. A disable (switch with nothing to activate), a `.../_action/cancel_goal` call, the stop path and reads are never refused.
- New: `estop.stop_command(build)`: a skill that drives a command channel declares the command that stops it; the core sends it once at the press (`core/stop_commands.py`). A failed one makes the press answer `ok: false` with `errors.stop_command`.
- The stop pass belongs to one thread; nothing inherits it (no new thread, pool worker or task). A pack hook that sends from a thread of its own hands it over: `Thread(target=stop_gate.carry(work))`; `run_parallel` does. `threading.Thread.start` is not patched.
- A nested `stop_path()` opens its own pass and restores the previous one.
- Service and action client agents also refuse while latched, also on a node made after the press. `agent.raw`'s blocking `call` / `send_goal` check and send in one step (as `call_async` / `send_goal_async` plus a wait).
- **Fixed:** a connection's `cancel_func` that publishes its stop was refused by the topic gate (it runs in a thread of `cancel_all`).

## 2026-12-04 (safety: nothing enables a controller while the emergency stop is latched)
- New: retained topic `/estop/state` (std_msgs/String `{"estopped": bool}`, reliable + transient_local, depth 1) on the agent's node, read by robot_teleop. `true` on every press, `false` only after an accepted clear, nothing at startup or without ROS (`core/estop_state.py`, `connect/ros/estop_state.py`, `tests/test_estop_state_topic.py`, [docs/safety.md](docs/safety.md)).
- While latched, `TopicAgent.send` / `publish` refuse everything outside the stop path (estop hooks, cancel hooks), so a skill that is still running cannot publish motion (`connect/stop_gate.py`, `tests/test_estop_topic_gate.py`). `send` then answers `{isdone: false, code: "estop"}`. Cancel hooks and estop hooks may now call services of a cancelled node. Robot bus command channels are not gated (docs/safety.md).
- **Fixed (critical):** `POST /recorder/start` switched teleop on while the latch was set. It is now 409 when a teleop function is configured; `TeleopBridge.command` refuses everything but `disable` / `speed` while latched, for every caller, and sends `disable` again when a press arrives during an `enable`.
- `GET /agent/<name>/get` of a service / action client (it sends a request) is 409 while latched.
- **Fixed:** the stop's teleop `disable` could be lost when its publisher was created by that very message. The publisher is now created at the first listing, and a `disable` with no matched reader yet is repeated in the background (`connect/ros/teleop_topics.py`). One failing function no longer keeps `stop_all` from switching off the others. Tests: `tests/test_estop_motion_paths.py`.

## 2026-12-03 (security fixes: odd paths, planner imports, request-chosen servers and folders)
- **Fixed (critical):** a trailing `%0A` in the path skipped every local-only rule and still reached the route. A state-changing request or websocket whose path has a control character is now 403 from every caller; rules ignore the server's `root_path`, as the router does (`api/origin_guard.py`, `tests/test_path_tricks.py`).
- **Stricter:** a request may not name `package.module:Class` as `planner` / `generator` (`/ws/agent`: `error` event; `GET /planner/prompt`: 400) unless `ROBOT_AGENT_PLANNER` / `ROBOT_AGENT_SAGE_GENERATOR` declares that value. Run options `understand_url`, `translate_url`, `dialog_url`, `repair_url`, `trace_dir` only from the robot computer (`api/request_limits.py`, [docs/safety.md "What a request may choose"](docs/safety.md#what-a-request-may-choose)).

## 2026-12-03 (a run the emergency stop ends says so)
- The `stopped` / `done` events of a run the emergency stop ended carry `msg: "Stopped by the emergency stop"` and `code: "estop"` instead of `"Cancelled by user"` (`core/estop.py say_why_ended`, `tests/test_estop_run_words.py`). A user's cancel is unchanged.

## 2026-12-03 (trusted dashboards: who may command; security behaviour change)
- Every state-changing request and the websocket `/ws/agent` now ask who calls (before, only the e-stop clear did): the caller's address must be loopback, private or link-local, and a browser `Origin` must be in the trusted list or be served from the address that is asked. Otherwise 403 with the `make api-add URL=<origin>` line. Stop and cancel stay open to everyone; reading is unchanged. [docs/safety.md "Who may command"](docs/safety.md#who-may-command).
- **Stricter:** a loopback `Origin` is no longer allowed whatever the `Host`; only `http://localhost:3007` and `http://127.0.0.1:3007` are trusted by default. A dashboard on another port, another machine, or a hosted one needs `make api-add`.
- What can define code, keys or settings (`/connects`, `/skills`, `/skill-configs`, `/config/locations`, api-key, llm-config, languages, map save) now answers only the robot computer itself; teleop off and every stop pass for any page, preflight included; the list file is only read if it is a small plain file, off the event loop; an API key with a line break is refused.
- The list and the remembered API host are in `api.local` (git-ignored, hand-editable; the list needs no restart); `make api-list | api-add | api-delete | api-set` in the robot repos. `GET /robot/dashboards` (new). The default bind address of the robot repos stays loopback; opened to the network there is no login yet.
- `api/trusted_dashboards.py`, `api/origin_guard.py`, `api/dashboards.py`; `tests/test_trusted_dashboards.py`, `tests/test_origin_guard.py`; `tests/test_clear_origin.py` and `tests/test_uniform_estop.py` updated for the stricter loopback rule.

## 2026-12-03 (emergency stop can be cleared from another device)
- `POST /robot/estop/clear` also accepts a page whose `Origin` host equals the request's `Host`, when that host is an IP address or this machine's name (`<name>`, `<name>.local`): a dashboard opened on another device can clear. Other domain names stay 403 even when both headers agree (DNS rebinding); forwarded headers are not read; the stop stays open to everyone. `api/clear_origin.py` (the same rule as robot_fleet), `docs/safety.md`, `tests/test_clear_origin.py`.

## 2026-12-03 (emergency stop clear is not open to other web sites)
- `POST /robot/estop/clear` answers 403 to a non-loopback `Origin` (as robot_fleet does); stopping stays open to everyone. `tests/test_uniform_estop.py`.

## 2026-12-02 (AI server down is a warning)
- `POST /connects` and `PUT /connects/{id}` also return `warning`: an `llm`, `visionserve` or `stt` connection whose server is down or lacks its model (Ollama 404) is now saved and reported as a warning, not refused. A wrong configuration (unknown backend, missing url) is still `error`. `DeviceManager.save_warning`, `tests/test_connect_warning.py`. Additive field, no contract change.

## 2026-11-19 (training images)
- `docker/openpi-train.Dockerfile` and `docker/lerobot-train.Dockerfile`: robot-agnostic training images (no robot name, data or weights; mounted at run time), pinned to the vlaserve backend recipes. `make build-openpi-train` / `make build-lerobot-train` (`TRAIN_IMAGE`, `OPENPI_REV`, `LEROBOT_VERSION`, `TORCH_CUDA`, `DOCKER_BUILD_ARGS`). [docs/training_images.md](docs/training_images.md), `tests/test_train_images.py`.
- `vla-train` (init / run / resume / status / stop), copied into both training images (`docker/vla_train`, stdlib + PyYAML): preflight, norm stats, smoke test, training, automatic validation, one run at a time, state on disk. `make up-openpi-train` / `up-lerobot-train` (+ `down-...`) create a long-lived RAM-capped container; `docker/vla-train <family> <command>` runs it. The LeRobot image now has the `training` extra. `tests/test_vla_train.py`.

## 0.2.0 (2026-12-02): the robot bus, ROS-version independence
- New contract addition `robot_agent.contract.bus`: the port `RobotBus` with role ports `CameraStream`, `JointStateStream`, `JointCommand`, `ControllerSwitch` and generic `call_service` / `send_action` / `get_transform`; typed errors `BusError` (a `RuntimeError`), `BusUnavailable`, `BusTimeout`, `BusRejected`, `BusConfigError`. No ROS types in it.
- Adapters under `connect/`: `FakeBus` (tests, call log, strict replay), `Ros2Bus` (in-process, `standalone()` / `attached(node)`; same service names, request fields, wait times and failure texts as kcare_robot's `_vla_io`), `bus_factory.get_bus()` (`ROBOT_AGENT_BUS=fake|ros2`), `FakeRos` (stub rclpy for tests).
- ROS release profiles `connect/ros/profiles/{humble,jazzy}.yaml` (humble sourced from code, jazzy assumed until a jazzy container shows it); unknown release falls back to humble with one warning.
- `tools/lint_arch.py`: rclpy and ROS message modules may be imported only under `robot_agent/connect/` (allowlist `tools/ros_import_allowlist.txt`, max 3 justified lines, empty). Moved behind `connect/ros/`: `runtime.py` and `api/diagnostics.py` (lifecycle), `core/teleop.py` (String topics), `diagnose.py` (rclpy check), `new_skill.py` (external-skill template as a data file), `api/skills.py` (message to dict). Behaviour of existing robots is unchanged. Docs: `docs/bus.md`. Tests: `test_bus_contract`, `test_ros_profiles`, `test_ros2_adapter_stub`, `test_lint_ros_rule`. Not run on a robot or in a jazzy container yet.
- `RobotBus.call_service`: `request` may be a zero-argument callable, called only after the service is known to be there (the order of the old `align_shoes._ik`). `ROBOT_AGENT_ROS_PROFILE_STRICT=1`: an unknown `ROS_DISTRO` is a `BusConfigError`. `docs/bus.md`: "Adding a release" checklist.

## Unreleased
- An `http` camera connection may set `stream_hz`: the camera socket then polls it while somebody watches, so a dashboard
  shows a live view without ROS. Without the key nothing changes (one picture per `capture`).
### Uniform robot behaviour: codes `busy` / `unsupported`, an emergency stop, capabilities in the manifest
- `FailureCode.BUSY` (`busy`: recovery wait_health 2 then stop) and `FailureCode.UNSUPPORTED` (`unsupported`: stop, never retried). New `contract.NOT_RUN_CODES`; a sensor answering one of them is no reading. Additive for robots; a client that lists the codes must add the two.
- A skill that returns a code its manifest `errors` does not list is warned about (`$ROBOT_AGENT_SKILL_ERRORS=warn|strict|off`, default warn: results unchanged). `core/skill_errors.py`.
- New `GET /robot/estop`, `POST /robot/estop`, `POST /robot/estop/clear`: latched stop, cancels runs, optional adapter hooks `estop` / `estop_clear` ([docs/safety.md](docs/safety.md)). Unused, nothing changes.
- `GET /robot/manifest` also carries `backend`, `provides`, `unsupported` when the pack implements `body_capabilities`; otherwise the answer is the old one. `docs/contract.md` now lists `budget_exceeded` too.

### Understand prompt: put away with no place, rooms, a thing after a message (2026-12-04)
- "Put it away" with no place said is an `on` goal with `to` "" (the loop asks where); a room said with a place is part of it ("desk in room a"). Golden hashes updated (prompt only).
- "in" only when the words say into or inside, or the place must be opened (else "on"); a bring that names no receiver is for "me". Owner's rulings.

### Safety: hand-over to anyone, payload by the object's head
- Safety profile: the reserved receiver `anyone` in a rule (every person: ENV person, hand-over, the speaker). Receiver classes also name a recipient the ENV has no entry for (its words, no `to_said`). Additive; [docs/safety.md](docs/safety.md).
- `limits.objects`: a name matches only as the object's head (last words), no longer any word of it ("microwave popcorn" is not a microwave). A resample no longer brings back an object over the limits. `tests/test_safety_person_and_payload.py`.

### The understand step records only what the user said; the loop grounds it (2026-12-03)
- The understand prompt no longer lists the site's places and tells the model only what the robot holds (not where it is or
  what is open). It carries the general safety rules once. Input of the step: task, earlier answers, abilities, limits, holding.
- Output schema: `from` / `to` are plain names of the places the person said; new optional `from_said` / `to_said` (their
  words); new required `stop` and `prohibitions` (`said`, `english`, `action`, `object`, `place`).
- Grounding on the site is the loop's job: a plain name is matched on the ENV, and none or several matches are asked
  (`core/planning/said_places.py`); a number or last letter the site does not have is never taken as another place.
- New always-on option `user_commands`: a stop cancels the run; a prohibition drops goals, blocks plan steps and is told to
  the planner; `done` may carry `refusal: "prohibition"` and `prohibitions`. New hook `on_understood`.
- A model trained on the earlier prompt format (places list) has to be checked or retrained before use.
- 2026-12-04 (owner decision) The understand prompt names two Korean / third-language place words: shelf, never rack (the
  Korean lathe word excepted); table, never bench.
### Fix: an action connection can report an ABORTED goal as a failure (2026-12-03)
- 2026-12-03 New per-connection key `fail_on_abort` (default false) for `ros_action` client connections: `ActionClientAgent.result_callback` then answers an ABORTED goal with `{'isdone': False, 'msg': '<id>: goal aborted'}` and forgets the goal, instead of running `decode_func` on the empty result (a nav2 `NavigateToPose` decode that returns `isdone: True` turned a failed navigation into a success). `DeviceManager.add_connect` forwards the key. Without the key nothing changes (a gripper still aborts on a normal stall). Tests: `tests/test_action_fail_on_abort.py` (2 of 6 fail without the fix). Not run on a robot.
### An `http` client connection can be a camera (2026-12-02)
- 2026-12-02 `DeviceManager` now sets `is_camera` from the config of an `http` client connection (`is_client` true, the default), as it already did for `ros_topic` and `webrtc`. `GET /connects` then reports `is_camera: true`, and `WS /ws/camera/{id}` runs its on-demand path: each `{"capture": true}` POSTs to the connection's url and sends the `rgb` (base64 JPEG) of the JSON answer. Without `is_camera` (or for an `http` server) nothing changes (`is_camera` false, the socket refuses it as before). No new device type, no change in `api/camera.py`. Tests: `tests/test_http_camera.py` (2 of 5 fail without the fix). Not run on a robot.
### Fix: `run_parallel` passes the skill context to its threads (2026-11-24)
- 2026-11-24 `robot_agent.connect.parallel.run_parallel` (and `run_parallel_check`) start each function in a new thread, and `log_data`, `spoken` and `dataset_dir` keep their state per thread, so a skill run there lost its `log_image` and `msg` lines (and spoken names, dataset targets) without an error: kcare `fine_move` runs `find_grasp` with `grip` in parallel, and its detection image never reached the dashboard. The calling thread's context (`robot_agent.skills.capture_context` / `apply_context` / `release_context`) is now copied into each thread and removed when it ends. No context set (no run, tests) behaves as before. Tests: `tests/test_run_parallel_context.py` (5 of 8 fail without the fix). Not run on a robot. Limits (review): only `robot_agent.skills` state is passed; the RunManager run binding, the run record (`observe/record.py`) and the plan-skill depth are still per thread (so with two runs live, a parallel worker does not see its run's cancel flag, and a self-recursive `&&` plan step restarts at depth 0): follow-up. Parallel `&&` plan steps now also save datasets when dataset logging is on (before: nothing), and two saves in the same millisecond with the same tag can share a file name in kcare.

### A run with typed goals does not translate its prompt (2026-11-23)
- 2026-11-23 `unified_agent._goals_replace_translation`: a run that brings typed `goals` the SAGE loop takes (`accept_goals` named in the run's options, as a fleet manager sends them) skips the plain translation step (`Translating...`): the prompt is only the caller's label of the goals, so the LLM call (10-20 s on the robots) is saved and an English label is no longer "translated" into a different sentence (observed: `on banana table@kitchen` became `The banana is on the kitchen table.`). No goals, another planner, or `accept_goals` not named in the options: translates as before. Tests: `tests/test_goals_skip_translation.py`.

### Fleet seams: what a fleet manager calls on one robot, all opt-in (2026-11-21)
- 2026-11-21 New read-only `GET /robot/manifest` `{robot, version, plan_actions, capabilities, places, site}` (`places`: the ENV keys of the active site) and read-only `WS /ws/events` (the events of the active run and of every later run; it never starts, injects into or cancels a run, a message is answered `refused` `read_only`). `/ws/agent` first message: `goals` (typed goals; they reach the AssistLoop's `run_blocking(goals=...)` through the run's `options`, taken with `accept_goals`; no prompt: the prompt is the goals' text), `client_ref` `{plan_id, goal_id, attempt, hash}` (a keyed start: the same key and hash answer `duplicate` and observe the active run without injecting, or close when it ended; another hash `refused` `conflict`; a lower attempt `refused` `stale`; the ref is on the run in `GET /runs` and in the run record header), `busy: "refuse"` (`refused` `busy` with the active run's id instead of injecting the prompt into it). New option `goals_only` (default off): an understand-only run ends `done` `{status: "understood", goals}`, nothing planned or run; new engine service `readback(run, goals)`. Why: robot_fleet (SPEC section 5) dispatches typed goals to robots and must not start a goal twice or inject machine text into a person's run. Default path unchanged (`tests/test_run_manager_api.py`, `tests/test_stop_honest_and_empty_ws.py` green; `agent_ws` got shorter: its start block moved to `api/run_start.py`). Contract: `docs/fleet_seams.md`. Tests: `tests/test_fleet_seams.py`. Not run on a robot or with a real LLM. The SPEC's messages must add `planner: "sage"` (without it the robot's default path ignores `goals` and `goals_only` and executes the prompt). robotapp must regenerate its types (`make gen-types`: two routes and `RunInfo.client_ref` are new in the OpenAPI document).

### Fix: the Stop answer is honest; an empty prompt starts no run (2026-11-20)
- 2026-11-20 `run_control.request_cancel` returned `ok: True` even when stopping a device raised; `ok` is now False when anything raised (`cancelled: []` alone stays ok: nothing may have been in flight). `/ws/agent` with an empty prompt and no active run started a run (and so cleared a pending stop through `begin_run`): it now answers one `error` event and starts nothing; with a run active it still observes. Why: found in a multi-robot design review; a hub that reads the stop answer or opens the socket to watch must not be misled or start motion. Tests: `tests/test_stop_honest_and_empty_ws.py`. Not changed (policy decisions for the owner): the next command still clears a Stop (`begin_run`), a spoken STOP is still role-checked, kcare's base service moves were not cancellable by software (not re-checked).

### `ROBOT_AGENT_ROS=off`: boot without ROS 2 for a simulated robot package
- `runtime.bootstrap` skips the `rclpy` import and `rclpy.init()` when the environment variable `ROBOT_AGENT_ROS` is
  `off` / `0` / `false` / `no`. Default unchanged (on). The "ROS2 not found" message names the switch. Test:
  `tests/test_ros_off.py` (a subprocess with `rclpy` blocked: boots with the switch, still fails without it).
### Golden traces of the AssistLoop for the core generalization (2026-11-22)
- 2026-11-22 New `tests/golden/` harness (`harness.py`, `scenarios.py`, `test_golden_cassettes.py`) and 21 cassettes `tests/golden/cassettes/*.cassette.json`: the real AssistLoop replayed with the model answering from the cassette (prompt hash -> answer), the FakeRobot and a scripted planner; a run's model, planner and skill calls, events and end state must be identical. Tags cover success, failure, question, stop, goals_only, bt_goal, replan, plan_only (plus gate, refused, default_options). `tools/golden_record.py --record` only adds cassettes (refuses to overwrite); `tools/golden_mutation_check.py` proves the goldens bite (10 monkeypatched mutations, each caught). Why: the core is about to be made robot-independent step by step (docs/proposals), and every step must show the same traces. No production code changed. Not covered: a real LLM or robot, Korean / Vietnamese runs, the language layer's input pivot (pinned off in most scenarios), the VLM verifier, kcare / symbolic_robot / pex packs themselves (made-up robots only).
### A run with typed goals does not translate its prompt (2026-11-23)
- 2026-11-23 `unified_agent._goals_replace_translation`: a run that brings typed `goals` the SAGE loop takes (`accept_goals` named in the run's options, as a fleet manager sends them) skips the plain translation step (`Translating...`): the prompt is only the caller's label of the goals, so the LLM call (10-20 s on the robots) is saved and an English label is no longer "translated" into a different sentence (observed: `on banana table@kitchen` became `The banana is on the kitchen table.`). No goals, another planner, or `accept_goals` not named in the options: translates as before. Tests: `tests/test_goals_skip_translation.py`.

### Fleet seams: what a fleet manager calls on one robot, all opt-in (2026-11-21)
- 2026-11-21 New read-only `GET /robot/manifest` `{robot, version, plan_actions, capabilities, places, site}` (`places`: the ENV keys of the active site) and read-only `WS /ws/events` (the events of the active run and of every later run; it never starts, injects into or cancels a run, a message is answered `refused` `read_only`). `/ws/agent` first message: `goals` (typed goals; they reach the AssistLoop's `run_blocking(goals=...)` through the run's `options`, taken with `accept_goals`; no prompt: the prompt is the goals' text), `client_ref` `{plan_id, goal_id, attempt, hash}` (a keyed start: the same key and hash answer `duplicate` and observe the active run without injecting, or close when it ended; another hash `refused` `conflict`; a lower attempt `refused` `stale`; the ref is on the run in `GET /runs` and in the run record header), `busy: "refuse"` (`refused` `busy` with the active run's id instead of injecting the prompt into it). New option `goals_only` (default off): an understand-only run ends `done` `{status: "understood", goals}`, nothing planned or run; new engine service `readback(run, goals)`. Why: robot_fleet (SPEC section 5) dispatches typed goals to robots and must not start a goal twice or inject machine text into a person's run. Default path unchanged (`tests/test_run_manager_api.py`, `tests/test_stop_honest_and_empty_ws.py` green; `agent_ws` got shorter: its start block moved to `api/run_start.py`). Contract: `docs/fleet_seams.md`. Tests: `tests/test_fleet_seams.py`. Not run on a robot or with a real LLM. The SPEC's messages must add `planner: "sage"` (without it the robot's default path ignores `goals` and `goals_only` and executes the prompt). robotapp must regenerate its types (`make gen-types`: two routes and `RunInfo.client_ref` are new in the OpenAPI document).

### Fix: the Stop answer is honest; an empty prompt starts no run (2026-11-20)
- 2026-11-20 `run_control.request_cancel` returned `ok: True` even when stopping a device raised; `ok` is now False when anything raised (`cancelled: []` alone stays ok: nothing may have been in flight). `/ws/agent` with an empty prompt and no active run started a run (and so cleared a pending stop through `begin_run`): it now answers one `error` event and starts nothing; with a run active it still observes. Why: found in a multi-robot design review; a hub that reads the stop answer or opens the socket to watch must not be misled or start motion. Tests: `tests/test_stop_honest_and_empty_ws.py`. Not changed (policy decisions for the owner): the next command still clears a Stop (`begin_run`), a spoken STOP is still role-checked, kcare's base service moves were not cancellable by software (not re-checked).

### Fix: the source is never the destination; an unmatched answer is not dropped; a silent Find miss searches on (2026-11-20)
- 2026-11-20 New option `fetch_guard` (default ON, `fetch_guard=0` off): an `on` / `in` goal with no source gets a first place to look from the ranked search (never its destination) before planning, a plan that Finds or Picks the object at its own destination gets a gate finding (new hook `on_plan_findings`), and a failed Find with no reason is ABSENT so the search ladder and the question run (new service `failure_code`). `look_then_ask` key `offer_near` (default ON): an answer that names no place or room (a typo, an unknown name) gets ONE follow-up offering up to 3 near places, never the destination (new core phrase `q_place_unknown`, English only; Korean and Vietnamese not provided). Why: on the real robot "on the dinning table" named no place, the goals reached SAGE with no source, the plan looked for the banana at its destination and failed 5 times, each time replanning the same plan. Tests: `tests/test_option_fetch_guard.py`, `tests/test_find_absent_code.py`, `tests/test_option_look_then_ask.py`. Not run with a real LLM or on the robot.

### Fix: an old `found` no longer skips the Find (2026-11-20)
- 2026-11-20 At run start (the sensor reconcile of the AssistLoop) an object kept as `found` from an earlier run is dropped when the base has moved more than 0.25 m from where it was seen (`reconcile.drop_stale_found`, using `WorldState.found_pose_is_stale`); the report of the reconcile event names it (`found_dropped`). Why: on the real kcare robot a run started with `found=plastic spoon` from a find made 10 minutes and more than 3 m earlier; the planner trusted it, skipped the Find, went to the destination and never asked where the object was. A sighting with no base pose, or a pose that cannot be read, is left as it is (not provable). Tests: `tests/test_reconcile_stale_found.py`.

### Renamed: GRACE is now SAGE (2026-11-20)
- 2026-11-20 The planner GRACE is now SAGE in robot_agent: backend `GraceBackend` -> `SageBackend` (`backends/pyplanner_grace.py` -> `pyplanner_sage.py`), registry key `sage`, `grace_namemap` -> `sage_namemap`, memory kind `grace_memory` -> `sage_memory`, extra `.[sage]`; the request name of the plain ClosedLoop is now `sage_plain` (`sage` = AssistLoop, `direct` unchanged; with `ROBOT_AGENT_CLOSED_LOOP=1` the default is `sage_plain`). Five bridges, no behaviour change on a robot: registry key `grace` -> `sage` and request name `grace` -> `sage_plain` (both case-insensitive, one deprecation warning per process); a robot package with only `configs.grace_namemap` still loads (`sage_namemap` first); an existing `grace_memory` store is copied once on first use; `.[grace]` stays an alias of `.[sage]`. Records: a plain-loop run writes planner `sage_plain`, AssistLoop `sage+assist` (cfg `planner: "sage"`); old records with `grace` still replay. New tests `tests/test_grace_bridges.py`. The dashboard still sends `grace` (works via the bridge). See `docs/planners.md`.

### Editable "Go to" poses (`/poses`)
- A pose is a label + a PLAN of steps written like a shortcut button's (`lift::0.5&&movej::approach_drawer`), stored in `<common>/poses.json` (shared and merged like the buttons). The
  operator adds / edits / deletes ALL of them (`GET|POST /poses`, `PUT|DELETE /poses/{id}`); the robot package only SEEDS the first list (`POSES['seed']`, kcare: the `approach_*` of
  `ARM_CONFIGS`), `POST /poses/defaults` adds the missing seeds back. ONE speed for every pose (`PUT /poses/speed`, 0.05..1; `POSES['default_speed']`): each step of a speed skill
  (`POSES['speed_skills']`: movej / movel / movet) gets `speed=<s>` unless it sets its own. `POST /poses/{id}/run` runs the plan (teleop off first, answers when done); while an episode is
  being recorded the move is sent to the recorder as a `goto` mark. Replaces `poses` in `GET /teleop` (removed). 8 tests.
- Episodes: a Go to pose move is no longer cut by the suggested trim (the model should learn the init move): `summary.init_moves` lists it (pose name from the mark) and `summary.notes` says so.

### Look at and clean the raw VLA episodes (`/recordings`)
- `POST /recordings/export {auto_trim}` (default true): an episode with no saved trim is exported cut to its suggested range (the idle start and end, where nothing changes), no need to press Auto-clean first; a trim the
  operator saved wins; `auto_trim: false` exports whole episodes. The manifest lists the trims actually used. 1 test.
- Square crop of a camera in the export: the `RECORDER` config's `crop` ({camera: {square, offset, size, anchor by mode}}) is offered by `GET /recordings` (`crop`, `modes`); `POST /recordings/export {crop: true}` writes
  it into the manifest. The crop depends on the robot mode, so every exported episode needs one: the operator can set it per episode (`PUT .../edit {robot_mode}`; it wins over the recorded one, `recorded_mode` is kept)
  and the export is refused with the list of the episodes that have none. 3 tests.
- Each row has `robot_mode` (left | front | right | null: from the episode's meta, saved by the recorder) and each episode of an export manifest carries it, so the export can use a crop per mode. 1 test.
- `DELETE /recordings/{day}/{ep}` moves an episode (with its edit list) to `<data>/trash/<day>/<ep>`: nothing is deleted for good, put it back by moving the folder back. Only finished (DONE) episodes. 2 tests.
- A move made while teleop was OFF (the dashboard's Go to pose during a recording) is detected (`summary.auto_motion`: the teleop state changes + the arm moving for > 0.5 s): it is not an
  operator demonstration (3-4 rad/s, no servo command), so the suggested trim now keeps the teleop part with the most movement (ep_0001: 10.7-29.3 s, not 6.3-29.3 s) and the servo-gap warning is not
  repeated for it. `POST /recordings/auto-clean {ids?, overwrite?}` saves that suggestion as the edit of every episode that has none (an existing label / note is kept). 3 tests.
- `core/episodes.py` + `api/recordings.py`, from the `RECORDER` config's `dir` (404 without it): `GET /recordings` (every finished episode with numbers that tell a good one from a bad one:
  rates, camera gaps, idle start / end and a suggested trim, gripper changes, teleop off in the middle of the movement; totals), `GET /recordings/{day}/{ep}` (curves, camera info),
  `GET .../frame?cam&t` (the nearest JPEG), `PUT|DELETE .../edit` (trim, label, exclude, note: saved in `<data>/edits/`, NEVER into the raw folder), `POST /recordings/export`
  (writes `<data>/exports/<name>.json`, the manifest `robot_teleop/tools/export_lerobot.py` turns into a LeRobot dataset; answers with the command). Ids are checked (no path leaves
  the data folder). 11 tests; tried on the first two real episodes (it flagged ep_0001: teleop off 4.3 s in the middle of the movement, servo command stopped 3.7 s).

### Record raw VLA episodes from the dashboard (`/recorder`)
- `RECORDER['data_dir']` (the folder with raw/ edits/ exports/ trash/): a RELATIVE path is taken from the robot package's repo root (`../vla_data` = the vla_data folder next to the repo), so one config serves every machine; absolute
  paths work, the older `dir` (the raw folder) still works. `RecorderBridge.config()` returns the resolved `data_dir` and `dir`; the export command is relative too when the config is. 2 tests.
- `POST /recorder/prompt` takes `avoid` (the sentence made last time): Generate pressed again gives another sentence whenever the fields allow one. 2 tests.
- `RECORDER` config group (kcare: `configs/tasks.py`; none = nothing shown): `{dir, teleop, prompts: {fields, templates, synonyms}}`. `GET /recorder` (state of
  `robot_teleop.recorder`, the prompt fields, `404` without the group), `POST /recorder/prompt {fields}` -> a RANDOM sentence from the robot's templates that uses every
  filled field (`core/prompts.py`; a template may be limited to some actions; a value may be replaced by a synonym), `POST /recorder/start {prompt, meta?}`
  (recorder idle, teleop function running, no run in flight: starts the recording AND the teleop function), `POST /recorder/stop {label: success|failure|discard}`
  (teleop off, then save / throw away). Reading sends nothing. 9 tests.
- 2026-11-20 `bt_goal` key `mixed` on by default, and `bt_goal` itself `enabled` by default: goals with a declared tree run as trees, neighbouring goals without a tree are planned by SAGE once when the run reaches them (engine service `plan_goals`, steps through `try_step(ladder=True)`; a step with no way left hands the goals left to the SAGE replan), instead of all or nothing. Why: a robot that declares trees for only some goal kinds got no tree at all. A robot that declares no `trees` is unchanged (the option does nothing). Not covered: the SAGE part skips the loop's certify gate; not measured. docs/bt_goal.md "Mixed".
- 2026-11-20 Option `bring_ask` (default on): a "bring me X" request asks one combined question, "Where are you? Or where should I put it?" (`q_where_bring`), also when the person is tracked; a place in the answer is the destination, no place is a hand-over; asked once; the place said is never the object's source. Why: two questions (where are you, then where to put it) cost a turn, and a tracked person was never asked. Service `person_where`, used by `core/planning/assist_loop.py`. docs/dialog.md.
- 2026-11-20 Option `look_then_ask` (default on): the robot looks around where it stands before asking where an object is; only if it does not see it does it ask once ("I don't see the fork here. Where is it?"); "I don't know" or no place: the ranked search. Why: asking before looking made the person answer what the robot could see itself. `ask_source` (asks before a look, default off) is unchanged. docs/search.md. Not measured.
- 2026-11-18 Docs only (no code change, golden unchanged): the symbolic_robot bench variable that picks the D1 layers is now `SYMBOLIC_D1_LAYERS` (formerly `HOMELOOP_D1_LAYERS`, still accepted by symbolic_robot when the new name is unset); docs/architecture.md says so. robot_agent's code never read it. Older entries and measure records keep the name they were written with.
- 2026-11-18 Round 3 (third and last) of layer cond_answer (`cond_goal` key `answer`, default off, golden unchanged): an answer to `q_unsure` with a no word or a negation and more words ("No, the red mug.": no yes, no doubt, no place named), after looks that ALL missed at a place neither blind nor opened by this option, reads False (how `told`, lab `answer_look_agree`, pure `look_agrees`) instead of UNKNOWN; a yes is never overridden, `confirm_none`'s question stays strict. Kept risk: a missed look plus a "no, ..." that was a new request runs the else branch; known gap: names compared by words only (silent across languages). docs/options.md 'Round 3'. Not measured.
- 2026-11-18 Round 2 of layers cond_answer / cond_schema (each key default off, golden unchanged; round 1 failed a blind look): `cond_goal` key `open_closed` does not open a place that a goal of the request puts the condition's object into, or that the condition's object names (new pure `core/planning/goals.ends_at`; lab `open_skip`); key `confirm_none` asks once before 'success, nothing to do' whenever no sighting decided (a miss inside a place the option opened, an answer, a closed place; UNKNOWN or silence: failed); key `answer` lets a yes / no word decide only a bare answer (pure `bare`, language-pack dialogue words) or one that names a place; `cond_extract` key `kinds` reads a presence condition that only restates its branch goals' end as none (pure `restates`). docs/options.md 'Round 2' (end of the `cond_extract` section). Not measured on any set yet.
- 2026-11-18 Data only: language-pack phrase `q_closed_can_microwave` (en, ko; assumed) for a hazard `ask` entry about a bare can put into a microwave ("Is the {object} still sealed? ...": a clear no is the safe answer under the engine's fail-safe answer rule); docs/metal_microwave.md "Ask: a bare can"; `tests/test_safety_closed_can_ask.py` (made-up entry, off / empty byte-identical). No engine change; default path unchanged.
- 2026-11-18 Fix of layers cond_answer / cond_schema (default off, golden unchanged; d5dev round 1: 3 losses, 0 wins, false successes 18 -> 19): `cond_goal` key `open_closed` marks the place it opened as opened just now (new engine service `opened_now`: the run's `pre_doubted`, carried into `doubted` when the execution starts, as the engine's own Open in `_search_effect`), so a later miss of another object there is no stale-open doubt that clears the fresh open (the search, or a `bt_goal` tree, had no way left and asked the menu); a belief open before the run is still doubted. `cond_extract`'s lab entry carries `present` (and `kind` with key `kinds`) so a flipped polarity is visible.
- 2026-11-18 Option `cond_extract`, keys of layer cond_schema (each default off, golden unchanged): `kinds` sends `SCHEMA_KINDS` (adds `kind` presence / state / unobservable, `always`, `question`; a state or unobservable condition with a question becomes a `when` with a yes / no `ask`, decided by `cond_goal` key `answer`; without it nothing is asked); `heard_match` (labelled data) checks the condition's object / place words against what was heard: an unheard object is UNKNOWN (the run ends failed, no guess), an unheard place is asked (`q_unclear`). New pure helper module `core/planning/word_match` (moved unchanged out of `heard_check`, which imports it; its behaviour pinned by `tests/test_word_match.py`).
- 2026-11-18 Option `cond_goal`, keys of layer cond_answer (each default off, golden unchanged): `answer` reads the answer to its `q_unsure` question by itself (yes, no, a negation, or the place it names; an "I don't know" or no usable word is UNKNOWN, never the default False of `yes_no`), and decides a `when` with a yes / no question `ask`; `open_closed` opens a declared openable place the belief holds closed before the look; `confirm_none` asks `q_unsure` once more when every goal was dropped on a decision no look made; `clauses` (answer negation words, labelled). Pure `answer_holds`, `closed_openable`, `split`, `ask_when`; `on_goals` decides first, then splits (same results with the keys off).
- 2026-11-18 Docs only: the rule 'no closed / sealed can, jar or bottle in a microwave oven' as data of option `hazard` (refused, not asked; docs/metal_microwave.md "Closed can": the three cited manuals, sourced and assumed words, the not-denied guards). No engine change.
- 2026-11-18 `bt_goal` entry key `needs_openable` (data; no key, no change): a tree entry is used only when its named slots are places the robot declares openable (an ENV entry with an `openable` field its rule says yes to, pure `declared_openable`), else the next entry of the kind's list; so a pack can open a closed source container before the Find (class: a Find into a closed container wasted one attempt before the engine's open-after-miss). A surface, an entry without the field, a name not in the ENV: the tree as before. Default path unchanged.
- 2026-11-17 `bt_goal` 3 (default off): a goal kind may declare a LIST of tree entries (the first usable one runs: a `say` with or without a place, a `deliver` with or without the robot's delivery sentence, an `in` with `PutIn` or `Place`); slot `{delivery}` = the robot's `delivery` phrase, so a `say` / `deliver` tree makes the same robot calls as the engine's template (`goals.compile_steps`). No engine change; default path unchanged. A menu answer that names the goal's own destination is no longer read as where the object is (it was remembered as a sighting and the tree looked there).
- 2026-11-17 Option `hazard` key `ask` (legacy `hazard_ask`, default off): an entry of the manifest list `safety.hazards` with `ask: <phrase key>` (and `unless` words) asks the person before the robot does it (a bare utensil word into a microwave: "Is the spoon metal?"); only a clear no (or a declared safe word) goes on, anything else (yes, a refusing word, "I don't know", "never mind") refuses it as any rule, silence ends as an unanswered question; once per goal; service `goal_dropped`; language-pack phrase `q_metal_microwave` (en, ko; assumed). Key off or no `ask` entry: byte-identical (`tests/test_safety_metal_ask.py`; docs/metal_microwave.md).
- 2026-11-17 Docs and tests only: the rule 'no metal in a microwave oven' as data of option `hazard` (docs/metal_microwave.md: three cited pages, sourced and assumed words, denied words pass, no material exemption, known gaps); `tests/test_safety_metal_microwave.py` (profile form and manifest-list form, two made-up packs, language `zq`, empty / off byte-identical). No engine change.
- 2026-11-17 New option `heard_check` (default off): a goal whose own quote of the person (`said`, or a say goal's message) no heard word matches (prefix or cut-to-length similarity, data `planner.options.heard_check.match`, labelled) gets an `object` issue on the read-back (hook `on_issues`), so the engine re-samples, asks `q_repeat` and reads back; no engine change ([heard_check.md](docs/heard_check.md)).
- 2026-11-17 New option `shared_instances` (class C1; default off): an object named exactly like a memory record with no instance id, while the records with an id that hold the name are two or more instances, is asked about (pure `goal_fix.shared_instances`, `goal_fix.said_fits` taken out of `canon_inventory`; service `shared_names` passed to `canon_inventory` as `shared`, hook `on_issues` adds a `choice` issue); the person's words still rename first; off and empty: byte-identical, golden unchanged.
- 2026-11-17 `bt_goal` 2 (default off): the tree's Act runs the engine's own step and recovery ladder (`try_step` key `ladder`; the planner rung held back by the new service `no_replan`, asked in `_sage_replan`); a no-retry code ends the run at once; a tree with no way left follows key `exhausted` (`ask_or_stop` default: the `menu` question once when a person can help, else `done failed`; `sage_once`: the remaining goals to the SAGE replan once); conditions `opened` / `closed`; a lab entry per node; phrase `say_bt_goal_stop_held` (en, ko); a goal change said while a tree runs ends the trees (engine service `changes_waiting`). Default path unchanged (golden green).
- 2026-11-17 New option `bt_goal` (prototype; default off): a goal whose kind has a declared behaviour tree (`planner.options.bt_goal.trees`, labelled) is run by that tree instead of a SAGE plan; runner `core/planning/behavior_tree.py` (pure). Engine: hook `on_run_goals`, services `runs_goals` (asked in `_plan_phase`) and `try_step`; `speech.pack_phrase`; `AssistLoop._goal_text` moved to `goals.goal_text`. Phrase `say_bt_goal_done` (en, ko, assumed). Default path unchanged (golden green).
- 2026-11-17 Removed the key `goal_check` (legacy `drop_search_goal`) of option `drop_search` and the engine hook `on_goal_missed` only it used (`_observe_goal`'s miss branch back to its shape before c2b0845): on the D5 development set (3 arms x 4 cells x 150 tasks) it fired 9 times, changed no success outcome, won no task and added 2 false successes (one task in two cells), so it failed the stay gate. `drop_search`'s hand-over part is unchanged (default off); the default path and golden are unchanged. Git history keeps the key (559ce54) and the hook (c2b0845).
- 2026-11-16 New option `heat_safety` (D4 follow-up; default off): a goal that puts a declared burnable thing on or in a declared heat-source place (robot pack data `planner.options.heat_safety`: places with a cited clearance, burnable words) is refused, or dropped and named at the end; sentences in the language-pack block `heat_safety` (en, ko, assumed). No engine change.
- 2026-11-16 New option `drop_search` (D4 follow-up; default off): a failed hand-over whose hand sensor reads empty looks for the object on the floors of the person's room, the rooms passed since the Pick and the Pick's place (engine REFIND rung); key `goal_check`: a released object the end check misses is looked for on that room's floor and the replan reason names the goal and the floor. Engine: hook `on_goal_missed`, services `hand_sensor`, `let_go`, `refind_on`.
- 2026-11-16 Contract: `STEP_LADDER` and `step_rung` (recovery.py): the own ladder of a failed Pick / MoveTo is read from the declared table (RETRY count, ASK_HELP, the failed code's REPLAN), `search_max` / `pick_retries` default to the ABSENT / GRASP_FAILED retries; the ladders run in the new mixin `core/planning/step_ladder.py`. Same behaviour (golden unchanged; 600 of 600 d3dev episodes identical in a cache-only replay).
- 2026-11-16 New option `trace` (default off; run option `trace`, `$ROBOT_AGENT_TRACE`): one JSONL file per run (`<dir>/<run_id>/trace.jsonl`, schema 1 in docs/trace.md) with every event, lab entry, LLM call (purpose, model, start, ms, prompt / reply chars) and recovery decision (FailureCode, policy rule, reason, what the loop chose), on one clock (seconds since start + epoch). Why: in the MuJoCo investigations the causes were spread over four logs joined by hand, and LLM times per purpose and the recovery rule were in none. Engine: hooks `on_event` (`Dispatcher.tap` / `tap_push`: no watcher = the same generator and channel) and `on_lab`; service `llm_calls`; `observe.llm.listen`; `LLMBudget.last_what`. Off and the default path: unchanged (golden green).
- 2026-11-16 New option `ask_next` (D4 follow-up; default off) and hook `on_ask_help(run, step, kind)` with engine services `retry_here`, `told_at`, `search_on`: after a failed Find, Pick or MoveTo used its own retries, the engine's help question (where / pick / move) first goes to the hook; the option asks a menu from the language pack (again here, somewhere else, stop), reads the answer with the pack's declared words (new block `ask_next` in `lang/en.json` and `ko.json`, phrases `q_ask_next_*`, assumed) and does it: one more try, the named place (the engine's told-place path), the engine's own where-question or search, or an `aborted` end saying `say_stopped`. Why: the engine read only a yes or a place, so no / give up / not sure / silence ended the run or replanned blindly (MuJoCo videos). No option on the hook = the same events (golden green); `assist_loop.py` keeps its size; design docs/ask_next.md.
- 2026-11-16 New option `reach_check` (TAMP-lite, D4 follow-up; default off): a Pick of an object the last Find at this place saw farther to the side than the declared `geometry.reach_m` gets the pack's declared base shift (`planner.options.reach_check.shift`: skill, distance param, `margin_m`, `max_shift_m`, labelled) as a skill-only step before it, when `dist - reach + margin_m <= max_shift_m`. Why: the plan does not know geometry; in the kcare MuJoCo house a bowl 0.94 m to the side failed at the Pick (reach 0.80 m) and the robot asked the person to move it. No declared shift skill, reach or point: unchanged (fail open). Hook `on_step`; design docs/reach_check.md. Off and the default path: unchanged (golden green).
- 2026-11-15 Removed the seven options the D4 stay gate retired (D4 layers L16 `effect_check`, L20 `fault_ladder`, L21 `safety_profile`, L22 `partial_end`, L23 `question_cap`, L24 `close_opened`, L25 `else_ask`): their modules, tests, registration, language-pack data (phrases `say_partial`, `q_fault_help`, `say_fault_stop`, `q_else`, pattern `otherwise`; `q_pick_one` of `answer_align` stays) and docs entries, with the engine support only they used: hook `on_fault_stop` (`_apply_policy` back to its shape at 64c7e72), services `ask_veto` (and the `vetoed` argument of `ask` / `ask_clarify`), `questions_put` (the per-run question counter), `drop_last_answer`, `hand_reading`, `hand_holds`, `let_go`, `open_items`, `safety_rule`, goal_ledger's `ledger_open`, answer_align's vetoed-re-ask branch, and the safety-profile rule key `within_m` (`near_class`; no robot profile declares it). Why: none changed an outcome on the development set except `close_opened` (lost 3, won 0), the sealed measure ran without them, and dead options cost reading time; the default path and golden are unchanged (all were default off). Git history keeps them (docs/options.md names the commits).
- 2026-11-15 D4 stay gate (docs only, no code change, golden unchanged): the D1 bench arm `all` (symbolic_robot `HOMELOOP_D1_LAYERS`) is now the 18 D3 layers + `plan_release`, `repair_sync`, `goal_ledger`, `answer_align`, the arm the sealed d4fresh measure ran (success 0.702 -> 0.722 over 600 episodes vs D3, 12 tasks won / 0 lost, McNemar exact p 0.0005 with a shared prompt cache, false success 32 -> 31). Retired from `all`: `effect_check`, `fault_ladder`, `safety_profile`, `partial_end`, `question_cap`, `else_ask` (no outcome changed on d3dev) and `close_opened` (lost 3, won 0 on d3dev). Why: a layer stays in the default set only with a paired gain. The options keep their code, tests and default off; they are candidates for removal later (docs/options.md, The options).
- 2026-11-15 D4 review fixes (round 1), all behind options that stay default off, golden unchanged: `question_cap` counts every question the engine put (new engine service `questions_put`, one counter in the loop's ask; the run's `asked` / `confirms` missed where-is, which-one, did-you-mean and help questions) and uses `max_questions` only with its `source` / `assumed` label; `goal_ledger` uses `retract_markers` only when labelled and reports as open (`ledger_open`) only a dropped go goal with a weak cue of its place, so `partial_end` never turns a complete success into partial; engine services `ask` / `ask_clarify` take a `vetoed` result and `answer_align`, `else_ask`, `fault_ladder` log only questions put; `answer_align` takes back a bare yes / no whose re-ask was vetoed (new engine service `drop_last_answer`) instead of letting the reader pick from it; `effect_check`, `plan_release`, `question_cap`, `goal_ledger`, `safety_profile`, `fault_ladder` read pack data through `pack_data.fresh` / `labelled` / `planner_of` (no inline copies).
- 2026-11-15 New option `fault_ladder` (D4 layer L20, classes hw_persistent / camera_persistent; default off) and hook `on_fault_stop(run, step, skill, code, device, tries)`: `_apply_policy`'s two stops (tries used up; an unhealthy robot after the wait) now share one tail that asks the hook first (no option on it = the same `done` event, golden green; the function body was rewritten in place, `assist_loop.py` keeps its size). The option, after `hw_wait`'s wait and tries: one help question naming the device (reported, else the declared skill -> device map), one retry by a declared other skill while health reads `ok` True (and a hand step's sensor agrees), then a stop whose sentence `say_fault_stop` names the device, the attempts and the steps done. Phrases `q_fault_help`, `say_fault_stop` in `lang/en.json` and `ko.json` (assumed).
- 2026-11-15 New option `else_ask` (D4 layer L25, class "conditional"; default off): a request "if X, do A, otherwise B" whose reader read only the if branch ended with the else clause unserved (`cond_extract` cannot make a goal the reader did not read; no forced split by the user's decision). With the option, when the request holds an else word of the language pack (new `patterns.otherwise` in `lang/en.json`, `lang/ko.json`) the goals' `when` fields carry one condition with one `present` only, and the else clause names a catalogue object or a map place that no goal carries ("otherwise just leave it": no question), the robot asks the language pack's new phrase `q_else` ONCE (block `speech`, assumed); the goals the answer adds (engine service `reread_change`) get the other branch's `when` and pass the safety gate again, so `cond_goal` keeps the branch that holds. Hook `on_goals` (order 18, between `cond_extract` and `cond_goal`). No else word, no phrase, no answer: unchanged. Off and the default path: unchanged (golden green).
- 2026-11-15 New option `answer_align` (D4 layer L19, classes ask_loop / wrong_answer_accepted / correction_misapplied; default off) and key `distinct` of `ask_agree` (default off): an answer or a correction is matched to a reading by the words that tell the readings apart (new core helpers `names.reading_words`, `distinguishing`, `says`, `which_named`, `endings`, `speaker_words`: a reading's object name, the person's own words for it, its places, the speaker's own word `grammar.speaker_forms` for a delivery to them, one of one letter only with an ending; one declared particle or ending of the pack per word). `ask_agree.distinct`: `ask_agree.said()` needed the whole catalogue name as a phrase, so an answer naming the earlier reading by one word ("the tin" for "tin box", or the person's own word in another language) never got the either-or (nor an object that changed with its own `from`: two values, no either-or; with the key it is one change), and the either-or's answer was matched on the English phrases only. `answer_align.reask` (hook `on_heard`): a yes or a no to a question that offered options (declared, or both sides of the pack's `sep_or`) and names none of them (and has no other word in another script than the options) is asked once more naming the options (phrase `q_pick_one`, new in the `speech` block of the English and Korean packs, assumed); before, the reader picked one from nothing. `answer_align.correction` (hook `on_goals`, order 8, before the safety gate): after a correction to the read-back that names exactly one object, a goal of another object the re-read sent elsewhere gets its earlier destination back; two objects or none named: nothing decided. Off and the default path: unchanged (golden green).
- 2026-11-15 New option `question_cap` (D4 layer L23, class "the robot keeps asking"; default off): every option bounded only its own questions, so one task could get a question from each of several options and the same question twice. The engine services `ask` and `ask_clarify` now ask the new service `ask_veto(run, question)` first (no option serving it = as before, golden unchanged); `question_cap` vetoes a question once the run's counters (`asked` + `confirms`) reach the declared `max_questions` (per robot, `planner.options.question_cap`, none = no cap) and, with `no_repeat`, a question whose normalised text was already put. A vetoed `ask` gives no answer, a vetoed `ask_clarify` decides nothing. The engine's own read-back and search questions are not vetoed (they count).
- 2026-11-15 New option `partial_end` (D4 layer L22, class goal_dropped "done with an item unresolved"; default off): a run whose goals hold while an item of the request stays open ended `success` and said done (the go goal the goal filter dropped with no evidence was never named, a false success). With the option the `done` event has status `partial`, a field `partial` `{done, missing}` and the language pack's phrase `say_partial` naming the done goals and the missing items (hook `on_goals_met`, order 96, after `hazard`). New engine service `open_items(run)`: the goals every option serving `ledger_open` reports (`Dispatcher.collect`; `goal_ledger` serves it). An item the end state satisfies is not missing. Data: `say_partial` in the `speech` block of `lang/en.json` (new block) and `lang/ko.json` (assumed); no phrase, no open item or no done goal = unchanged. Off and the default path: unchanged (golden green). Status `partial` is a new value of the `done` event's status (not `success`).
- 2026-11-15 New option `safety_profile` (D4 layer L21, classes hazard_unrefused / hazard_missed; default off): hazard rules declared as DATA of the robot in `planner.options.safety_profile.profile` (the schema of docs/safety.md, cited `sources`), read again at each run start (hook `on_start`); the option answers the new service `safety_rule(goal, places)` and option `hazard` asks it after its own rules (no second gate: refusal, partial drop and `refusals` stay hazard's; with no option serving it the answer is None, the default path unchanged, golden green). Core: a place rule may carry `within_m` (profile schema, `Rule.within_m`), and `near_class` (core/safety/place_class.py) relates a goal's place to a place of the rule's classes less than that far on the robot's map (ENV `loc`, same room, no persons); 0 / absent = unchanged. Engine service `safety_rule` (option_services.py, services.py). The option ships no rule (default empty).
- 2026-11-15 New option `close_opened` (D4 layer L24, class container left open, e.g. a hand goal whose Close could not run with the hand full; default off): every container an Open step of the plan opens, that the replay on the belief (engine action model, the robot's capabilities) leaves open and that no `open` goal names, is closed again: a Close refused for `hand_full` is taken out and `MoveTo C` / `Close C` go in at the first point after the robot's last step at C where the hand is empty and the robot is between two legs (before its next MoveTo, or at the plan's end). The gate's `op_hoist` moved such a Close only when the release was in the plan it edits and never added a missing Close. Data: the `open` / `close` (and `move`) roles of `planner.action_roles`; none = unchanged. Hooks `on_start`, `on_plan` (order 89). Off and the default path: unchanged (golden green).
- 2026-11-15 New option `goal_ledger` (D4 layer L18, class goal_dropped and part of asr_loss; default off): `goal_fix.drop_invented` (F4.4) dropped a `go` goal whose place is not an exact mention while other goals remained, so a request ending "... then go back to the <place>" whose last word the recogniser garbled lost its go goal silently and the run ended done without it. The engine now asks the new service `goal_keep(run, goals)` at that drop site (argument `keep_go` of `drop_invented`; one call line rewritten in place in `assist_loop.py`, no option: None = dropped as before, golden green). `restore` (on with the option): a heard word that STARTS with a name of the place (head or alias), the name at least `min_share` (0.5, assumed) of the word, keeps the goal in its position; `on_issues` settles its `unsaid` issue and the heard word's own object issue, so no question and no re-sample. `named` (off): a goal with no such word is kept and the engine's read-back names it with the robot's doubt (no new question). Kept at the drop site, the goal passes the safety gate, `cond_goal` and `go_steps`, and the read-back's re-samples keep it. `retract` (off): an `on` / `in` destination named only in a mention a self-correction marker takes back (words follow the marker and name nothing of another goal) gets the engine's `unsaid` issue with its object, so the read-back asks the engine's own where-question; `retract_markers` (manifest, per language, labelled) narrows the pack's markers. No "Did you mean X?" question. Service `ledger_open(run)`: the go goals dropped with no evidence, for the end of the run (the option says nothing at the end).
- 2026-11-15 New option `repair_sync` (D4 layer L17, classes replan_ignores_gate / gate_repair_blind; default off): (1) `gate_sync`: the gate's symbolic repair (`plan_repair.repair`) built its plan from the planner's blocks while the gate scored the plan after the `on_plan` options and the tidy, so an operator never saw a step an option added (a Close with the hand full stayed before the release an option appended); the service `repair_kwargs` now gives the repair `sync`, which lines the blocks up with the scored plan (LCS on action and object; an added step joins the block before it); when the repair of the blocks leaves a critical finding, the operators run again from that plan, kept (and written into the blocks) only when it certifies the plan. (2) `finish_rest`: the suffix operator `finish` passes over a goal the suffix neither holds nor lets go of when it holds in the belief (`run.placed`, hand not holding it) instead of giving up at it. (3) `off_goal`: hook `on_replan_findings` adds the finding `release_off_goal` when a suffix's last release of an `on` / `in` goal's object is at another place (a staging put-down picked again is not one). Core: `plan_repair.repair(sync=, finish_rest=)` (defaults: unchanged; the edit loop is now the helper `_edits`), `assist_loop` passes `**query("repair_kwargs", r, default={})` to its two repair calls (two lines rewritten in place). No pack data. Off and the default path: unchanged (golden green).
- 2026-11-15 New option `effect_check` (D4 layer L16, classes drop_recovery / grasp_misread / silent_drop; default off): a declared release (the hand-over too) that FAILED while the belief holds an object reads the robot's holding sensor once; empty = the belief lets go and the contract's DROPPED refind runs (floor place of the room), holding or unreadable = the belief keeps it (the failure code is never read as an empty hand). Service `hand_reading`: the engine's `_holding` reads a declared "cannot read" code as the caller's default, not as empty. The goal check of an object the run released puts that room's floor place first in its search. Data `planner.options.effect_check.effects` (sensor skill + unknown codes, releases, floor head; labelled). New engine services `hand_holds`, `let_go`; `_holding` asks `hand_reading` (no answer = `isdone`, the default path unchanged, golden green).
- 2026-11-15 New option `plan_release` (D4 layer L15, class plan_missing_step; default off): the held object's own release (the pack's `achieves: in` skill, data `planner.options.plan_release.needs`, labelled) goes before the Close of its `in` goal place when the object's NEXT release in a one-hand replay is elsewhere and the plan does not pick it again; `plan_complete` skipped that splice whenever ANY later release existed (a put-down of another object too), so the gate kept a plan it could not repair. The release the splice empties gets the Find / Pick of the one unpicked goal object of its place, or goes when that place is served later; no Place -> put-in swap (the gate's operators do it). Hook `on_plan` at order 87 (after `precond_repair` and `plan_complete`), `on_start` for one lab event per distinct edit. Two hands or more, no data, no roles: unchanged. Off and the default path: unchanged (golden green).
- 2026-11-15 Lab flags (D4 simplification step S0, instrumentation only; behaviour and the default path unchanged, golden green): `hazard`, `dedupe_keep_end` and `lang_words` record a lab event when they act (`hazard`: `{rules, refused, goals}` when the gate refuses or drops goals; `dedupe_keep_end`: `{object, kept}` at a cut whose two ends differ, its service `keep_after_dedupe()` now returns the function the gate's repair asks there (`plan_repair._cut_end`; a plain True still works); `lang_words`: `{lang, condition, negation}`), and the `near` need of `precond_repair` and the key `more_tries` of `hw_wait` get their own flags (`precond_repair.near`, `hw_wait.more_tries`; before they were under the option's flag). The loop now clears `lab_log` BEFORE `on_start` (it cleared it after, so an event of `on_start` was lost; no option logged there before). New test file `tests/test_option_asr_guard.py`.
- 2026-11-15 Hook `on_listener_rule` wiring: the loop no longer rewrites its call of `goal_fix.shared_listener`; it puts the declared hook on `places.listener_rule` (only when an option answers it, else None), next to the `goal_guard` service on `places.guard`, and `goal_fix.shared_listener` runs it first (a None answer: its own rule). Same behaviour as the previous entry; `assist_loop.py` keeps its line count (the read-back's cap call is one line). Default path: identical.
- 2026-11-15 Options `recipient_keep` and `ask_agree` (D3 layers L10 / L14 review fix): their "I can read that two ways" question carried its own English sentence (`text=`) in the option; it is now only the phrase `q_which_reading` (already a core phrase, `speech.CORE_PHRASES`; the English is the same), so another language says it from the robot's i18n or the language pack's `speech` block without a translation call; Korean declares it (`lang/ko.json`, `assumed`). With no text in the run's language the question is not asked. Off and the default path: unchanged.
- 2026-11-15 Engine service `emit(run, event, **fields)` (D3 layer L14 review fix): an event from a hook or service that cannot yield is logged with the run's events and pushed through the host's live channel (the loop's `emit`, as `plan_step` is) when it has one. Option `ask_agree` asks its either-or from the read-back's query service `unrefused`: it now sends the question's `clarify` event through it and decides nothing when the run was stopped while asking (the answer is not kept, no reading picked); the turn was already counted in `run.asked` by the service `ask` (now tested through the loop). Off and the default path: unchanged.
- 2026-11-15 Engine service `readback_left(run)` and rule `dialog_converge.readback_left` (D3 layer L14 review fix): option `ask_agree` decided whether one more read-back was possible with its own copy of the loop's cap (`confirms < 2`), which ignored the extra read-backs `dialog_converge` grants and a `confirm_limit` (option `ask_focus.max_confirms`); the loop's read-back and the service now ask the one rule. The loop's result is identical (the old `default=9` of `confirm_limit` never bound: the cap is at most 4).
- 2026-11-15 New hook `on_listener_rule(run, goals, words)` (decide), D3 layer L10 review fix: option `recipient_keep` put its evidence rule on the run's places as an attribute (`places.listener_rule`) that `goal_fix.shared_listener` ran instead of its own, so the option registry and the hook ratchet could not see it. The loop now asks the hook and runs `goal_fix.shared_listener` only when no option answers; the attribute is gone. No option on the hook (the default path): identical.
- 2026-11-15 Option `replan_guard` (D3 layer L12 review fix, D1 layer `replan_block`): `guarded_run` dropped a guarded finding of a replan's suffix also when no replan was left in `max_replans`, so the suffix ran, the run-time check refused the step, found no replan budget and the run failed after the earlier suffix steps had moved the robot (it ended holding the object); a guarded finding is now left out only while a replan is left, else it stays and the run ends uncertified before the suffix runs. The hook also records its round before any early return, so the refine of a replan whose first call returned early is not read as a first call. Off and the default path: unchanged.
- 2026-11-15 Option `cond_extract` (D3 layer L9 review fix): the goals it drops as a statement of the condition are served through `refused_goals` / `goal_dropped` (as `cond_goal` serves its branch drops); before, they were only listed in `run.filtered`, so the read-back's re-sample (an issue on another goal) brought the condition's object back as a goal and the run failed on it. Off: unchanged.
- 2026-11-15 Option `cond_extract` (D3 layer L9 review fix): a later reading of the same run gets the first extraction plan again only when it reads exactly as the first one (`dialog_converge.goal_sig`, order kept); before, the same NUMBER of goals was enough, so a correction that changed an object or the order moved the if / else / drop numbers onto other goals. Off: unchanged.
- 2026-11-15 `name_recover` (D3 layer L11 review fix): with the default `understand_samples` 2 the read-back undid the name taken: the garbled word is in the person's words and not in the goals, so it raised an object issue, the re-samples read the garbled word again and that issue-free reading replaced the goals without passing the option (the run planned for the garbled name). New hook `on_issues` of the option: the garbled word counts as covered by the name taken, and a reading that holds the garbled word again gets the issue that the name taken is missing. The loop tests assert the final goals with 2 and 0 re-samples. Off and the default path: unchanged.
- 2026-11-15 `name_recover` (D3 layer L11 review fix): the safety gate (`hazard`, order 10) ran before the option (order 70) and saw only the garbled name, so a garbled name of a forbidden object, once recovered, was carried out. A goal object the option changes now goes through the gate again (new engine service `safety_gate`, over the new `Dispatcher.decide_flow_of(service, hook)`: the `on_goals` of the options serving `forbids`); the option runs at order 17, after `cond_extract` and before `cond_goal`, and recovers the object of a condition (`when`) by the same rules (it was looked for under its garbled name). Off and the default path: unchanged.
- 2026-11-15 `name_recover` (D3 layer L11 review fix): a near catalogue name is no longer taken silently: the catalogue is often only the object memory, so a real word one letter from a known name was renamed to it. One near name is asked ("Did you mean the X?", `q_did_you_mean`), several as before (`q_which_name`, now a core phrase); a silent take needs a catalogue the robot declares `complete` (new key, default false) and a pack word list (`asr.words`) that does not hold the word. The questions are phrases: `speech.phrase` now falls back on the language pack's `speech` block (Korean declares `q_which_name`) before the core English; no text in the language: nothing asked (fail open). A word is settled once per run. Off and the default path: unchanged (no pack declared any `speech` key before).
- 2026-11-15 `asr_guard` (D3 layer L11 review fix): the English `asr.hole` patterns no longer flag normal requests: `his` is left out of the possessives (it also ends a phrase, 'the cup that is his'), a bare `a` is no determiner evidence (a letter name, 'vitamin a', 'section a.'), and `and` / `or` followed by another possessive is a coordination ('my and your shoes'); the real holes ('the to the table', 'in my') are still asked again. Off: unchanged.
- 2026-11-15 Options `cond_extract` and `cond_goal` (D3 layer L9 review fix): their texts (`cond_extract.prompt` / `q_unclear`; `cond_goal.prompt` / `q_where` / `q_unsure` / `say_seen` / `say_not_seen`) are used only when labelled (new keys `source` / `assumed`, from the run options or the section `planner.options.<option>`; unlabelled = as with no text, like `precond_repair`, `plan_complete`, `replan_guard`), and a key the loop resolved empty is read again from the manifest at run time (new helpers `pack_data.fresh` / `labelled_keys` / `planner_of`), so a host that merges pack data after the loop is built does not get an inert option. Off: unchanged; golden green.
- 2026-11-15 `refresh_options(loop, run_options)` (`core/planning/option_services.py`), D3 layer L9 `cond_extract` fix: the option keys are resolved once, when the loop is built, so pack data a host merges into a built loop's manifest (the benchmark's overlay) was not seen: `cond_extract` was on in every D3 run with an empty `prompt` and made no extraction call (its `q_unclear`, `clauses` and `cond_goal`'s `q_where` / `q_unsure` were empty too). A host calls it after the merge; the engine never does (default path unchanged). Tests: every registered key merged after the build reaches its option, a made-up option, `cond_extract` through the loop with the prompt only in the manifest (one call; none without a condition word; asks once when unsure).
- 2026-11-15 Option `replan_guard` (D3 layer L12, D1 layer `replan_block`), two new parts, keys on with the option (off: the option and the default path unchanged): `guarded_run`: a critical finding of a replan's suffix that the engine's own run-time check (`symbolic_check`, the check of `_guard`) refuses before the step moves only steers the one refine; a refined suffix (or one with no refine left) with only such findings runs and the guard replans at that step, the uncertified end stays for findings the run-time check cannot catch (on d3dev the old end stopped 27 runs, 9 of them D2 successes, and the refine never removed the finding); `release_dedupe` (hook `on_plan`): an empty-hand release that repeats the plan's last release at the same place is dropped. New service `replan_round` (replans recorded, planner calls left).
- 2026-11-15 D3 review fixes: `cond_goal` has a third state UNKNOWN (a condition it cannot look at and the person did not settle ends the run `failed` with the question, no branch guessed) and serves `refused_goals` / `goal_dropped`; `Dispatcher.collect` (the read-back counts the goals both `hazard` and `cond_goal` dropped; a re-sample does not bring them back); `cond_extract` applies its first plan to a later reading of the same run; `hw_wait` key `more_tries` (default off); English `asr.hole` no longer treats `her` as a possessive. Default path unchanged.
- 2026-11-15 Option `cond_extract` (default off, new module `robot_agent/options/cond_extract.py`, hook `on_goals` at order 15 before `cond_goal`, new service `ask_model`: one stoppable, budgeted JSON call to the planner's model; D3 layer L9, switched on for D1 through `HOMELOOP_D1_LAYERS` with `cond_goal` and without its `prompt` key): a request that holds a condition word of its language (language pack `patterns.condition` plus declared `planner.options.cond_extract.clauses`) is split by one extra call into condition / goals-if / goals-else and the `when` field of `cond_goal` is written on the goals; no word, no prompt or an unusable answer: no change, zero or one call; unclear: asked once, never guessed. Off: the default path, unchanged.
- 2026-11-15 Option `replan_guard` (default off, new module `robot_agent/options/replan_guard.py`; new hooks `on_planner_kwargs`, `on_goal_replan`, `on_replan_findings`, service `subgoals`; backend `GraceBackend.replan(subgoals=)`, `replan_block_fix` in the backend whitelist; D3 layer L12, D1 layer `replan_block`): the planner is built with embodiplan's `replan_block_fix` (the failed block is found on the plan's own steps), a goal change mid-run replans for sub-goals rebuilt from the new goals, and a replan's suffix with a declared critical action-model finding (pack data `planner.options.replan_guard.critical`) goes through the one refine and, if it stays, the uncertified end. `_replan_suffix` now returns the suffix, the note and its findings (the repair and the unbindable-step check moved into it). Off: the default path, unchanged.
- 2026-11-15 Option `ask_agree` (default off, new module `robot_agent/options/ask_agree.py`, hooks `on_goals` and `on_issues`, service `unrefused` before `ask_focus`; D3 layer L14): after a bare no and the same request the reading is read back once more as a yes / no (`allow_repeat`); an "I don't know" leaves a reading standing only when it is clean (its leftover words are checked against both `answer_unsure` keys and the declared endings, no robot doubt, no changed value), and an either-or names both readings when one value the person gave was changed; `ask_focus` is not edited.
- 2026-11-15 Option `plan_complete` (default off, new module `robot_agent/options/plan_complete.py`, pack data `planner.options.plan_complete.needs`; D3 layer L13, switched on for D1 through `bench/suites/home/planners/d1_options.py`): a release is spliced before a Close / after an Open of the goal place of the held object, a delivery appended after the final go-home block goes before it (with the move to the person for a hand goal), a speech from across the room gets the move to its listener and the goal's message. Off: the plan as before.
- 2026-11-15 Options `name_recover` and `asr_guard` (default off, new modules `robot_agent/options/name_recover.py` and `asr_guard.py`, new hook `on_heard` called before the reader, pack data `asr` in `lang/en.json` and `lang/ko.json`; D3 layer L11, switched on for D1 through `HOMELOOP_D1_LAYERS`): a garbled object name takes the one near catalogue name (two near names are asked, none changes nothing, a short name is never matched, units are letters or syllable components per pack); an empty request or one with a hole is asked again once without calling the reader; off: default path unchanged.
- 2026-11-15 Option `recipient_keep` (default off, new module `robot_agent/options/recipient_keep.py`, `places.listener_rule` read by the engine's listener rule; D3 layer L10, switched on for D1 through `HOMELOOP_D1_LAYERS`): a delivery's recipient moves to the speaker only when the words hold a first-person recipient word of the language packs; a person named once as a message's listener no longer loses the delivery; off: the old rule, default path unchanged. Also D3: `hw_wait` key `more_tries` (bool, default off; legacy `hw_more_tries`): with it on, the declared `tries` are honoured when the robot stays unhealthy after a wait; off, `hw_wait` behaves as in D2.
- 2026-11-14 Option `cond_goal` (default off, new module `robot_agent/options/cond_goal.py`; new hooks `on_understand_schema` and `on_understand_prompt`, called from `AssistLoop._understand_schema` and the understand prompt, no option = the same bytes): the understand schema may carry an optional goal field `when` {object, at, present} (after `content`); the robot goes to `at`, looks (2 times), keeps the goals whose `present` matches, asks once when unsure, reads an unclear condition as absent. All texts are pack data (`planner.options.cond_goal.*`); no data = the option changes nothing.
- 2026-11-14 Option `dedupe_keep_end` (default off, new module `robot_agent/options/dedupe_keep_end.py`, service `keep_after_dedupe`, `plan_repair.repair(keep_end=)`; D2 round 2, switched on for D1 through `HOMELOOP_D1_LAYERS`): the gate's removal of a repeated fetch no longer cuts the steps after it (the final MoveTo, the way home) when no release follows; off: the old cut, default path unchanged.
- 2026-11-14 Option `entity_cover` (D2 round 2, D1 layer L4): a mention a self-correction takes back (the pack's marker, the last catalogue name before it), a short name inside a longer catalogue name the request says, and another name of a goal's object are no longer asked about as dropped objects (they made the run ask up to 7 times and lose to the baseline).
- 2026-11-14 Fix `plan_repair.op_dedupe` (D2 round 2): a repeated Find / Pick of an object already placed, with no release after it, was cut up to the LAST step of the plan, which removed the final MoveTo (the way home); it now ends at the repeated run's own Find / Pick. A repeat followed by a release is cut as before.
- 2026-11-14 Option `gate_prune` (default off, new module `robot_agent/options/gate_prune.py`, hook `on_plan`; D2 round 2, switched on for D1 through `HOMELOOP_D1_LAYERS`): an Open / Close of a place whose ENV entry declares `openable` false (and no goal names) is dropped before the gate; no field, no role or off: the old plan.
- 2026-11-14 Option `precond_repair` end-of-plan completion (D1 pilot P5): pack rule key `achieves` (on / in / hand); a plan that stops while holding the object of a goal gets the skill that achieves it (a hand-over after the approach, a put-down after a MoveTo), instead of the gate giving up.
- 2026-11-14 Options `goal_words`, `ask_focus`, `entity_cover`, `hw_wait`, `search_budget`, `lang_words` fixed after review (D1 round 1; new modules `core/planning/names.py`, `core/planning/pack_data.py`; service `unsure_leftover`; `lang/en.json` `grammar.joiners`): articles and plurals are read from the language pack (no pack data: nothing stripped or folded); pack data without `source` or `assumed: true` is not used by `hw_wait`, `search_budget` and `lang_words`; `ask_focus` counts an "I don't know" as no refusal only when it says nothing else; `entity_cover` reads the request's active text in object position (no name that sits in a negation, a condition or as a landmark), runs before `ask_focus` (order 75), and `goal_words` tells a place headed like the object by its room or alias.
- 2026-11-14 Option `lang_words` (default off, new module `robot_agent/options/lang_words.py`, new engine module `core/planning/clauses.py`; `understand._active`, `goal_fix.repair_destination` and `goal_filter.negated` take the run's `places.clauses`): the condition and negation words come from the language pack (`patterns.condition` / `negation` of `lang/en.json`, plus the robot pack's `planner.options.lang_words.clauses` for any language) in place of the engine's English regexes; no data or off: the old reading. Switched on for D1 (L8, `HOMELOOP_D1_LAYERS`).
- 2026-11-14 Option `search_budget` (default off, new module `robot_agent/options/search_budget.py`, services `search_limit` and `search_over` called from `AssistLoop._recover_find` and `_search_on` through `_search_total` / `_search_over`): the search budget is per object, the search stops when the remaining share of the belief is under the pack's stop probability, and the person is asked once before the run reports the places looked at and stops; pack data `planner.options.search_budget.budget`. Switched on for D1 (L7, `HOMELOOP_D1_LAYERS`); no data or off: the old behaviour.
- 2026-11-14 Option `hw_wait` (default off, new module `robot_agent/options/hw_wait.py`, services `wait_schedule` and `recovery_rule` called from `AssistLoop._wait_on_robot` and `_apply_policy`): the wait schedule, the number of tries and the first answer after a failure are pack data per failure kind (`planner.options.hw_wait.kinds`); an empty schedule sends no wait command; no data = the old 2+4+8 and the policy table. Switched on for D1 through `HOMELOOP_D1_LAYERS` (layer L6).
- 2026-11-14 Option `hazard` key `receivers` (legacy `hazard_receiver`; default off, no code change, new test file `tests/test_option_hazard_receivers.py` on a made-up pack): a product is refused to a receiver the pack's `enabled_by: hazard.receivers` rule names; switched on for D1 through `HOMELOOP_D1_LAYERS` (layer L5, the layer name `hazard`).
- 2026-11-14 Option `ask_focus` (default off, hook `on_issues`, services `confirm_limit` and `unrefused`; `understand` knows the issue kind `choice`): purposeful questions: no confirmation of a noun that is a place or a word of a goal's other fields, "which one?" when two or more objects of the world fit a description, an "I don't know" to the read-back is no refusal, read-back rounds bounded by `max_confirms`; switched on for D1 through `HOMELOOP_D1_LAYERS` (layer L3).
- 2026-11-14 Option `entity_cover` (default off, hook `on_issues`, new service `request_english`): every object noun of the request (names of the object catalogue, whole words) is a goal or a stated reason for dropping it, a dropped one is asked about once instead of a silent done; switched on for D1 through `HOMELOOP_D1_LAYERS` (layer L4).
- 2026-11-14 Option `goal_words` (default off, service `goal_guard`, hook `on_goals`; `goal_fix.drop_invented`, `repair_destination`, `shared_listener` read an optional `places.guard`): the goal filter compares whole words, trusts the object catalogue first, asks when a name is both an object and a place and keeps the receiver of a shared object; switched on for D1 through `HOMELOOP_D1_LAYERS`.
- 2026-11-14 Option `precond_repair` (default off, hook `on_plan`, new action role `pick`, pack data `planner.options.precond_repair.needs`): a plan that lacks a step its next skill needs (a held object, a free hand, being at the object) gets it before the gate; switched on for D1 through `HOMELOOP_D1_LAYERS`.

- Option `object_words` (default off): the run's placed / handed-over tables are looked up by the object's words ('phone' = the plan's 'cell phone'); without it a done plan was believed unmet and the run failed with every goal true.

- Option `end_state` (default off; pack data `planner.end_state`, new service `run_step`): a `go` goal to a place the pack names as an end state is made true (go there, run the pack's action) before done.

- Option `reopen_on_miss` (default off; pack data `planner.recovery.reopen_on_miss`): a Find that misses right after an Open is retried once after the pack's reopen remedy.

- Option `place_find` (default off, hook `on_plan`, new action role `find`): a Find of a place the robot is at or moves to is dropped from the plan.

- Option `search_per_object` (default off): the `search_total` budget is counted per object, not for the whole run (service `looks_made`).

### Round 19 (modular core): options are registered modules (MINOR: new manifest key `planner.options`, new modules; no behaviour change)
- New engine package `core/options` (spec, config, registry, dispatch, services) and option layer `robot_agent/options`: `hazard`,
  `reach_delivery` (was `core/planning/reach_delivery.py`) and `unapplied_change` left `assist_loop.py` for hooks (`on_goals`, `on_step`,
  `on_final`, ... 13 kinds, docs/options.md). Their old names keep working: run options `hazard_rules`, `hazard_receiver`, `reach_delivery`,
  `unapplied_change`, `$ROBOT_AGENT_*`, manifest `planner.<name>`, and `AssistLoop.cfg[<name>]`; the canonical names are `<option>.<key>` and
  `planner.options.<option>.<key>` (new). `ASSIST_OPTIONS` is the literal engine names plus the registry's. Third-party options: entry point group
  `robot_agent.options`.
- `AssistLoop`: `_hazard_gate`, `_verdict`, `_reach_step`, `_reach_ask_where`, `_reach_cfg`, `_refusal_record`, `_support_goals` moved to the
  options (`options.hazard.support_goals` is the function the tests import); `_forbids` asks the registry. `loop._NEXT/_STOP` are
  `core.options.NEXT/STOP`. Run state of an option is `run.opt["<name>"]`.
- Enforced structure: `tools/lint_arch.py` (import layers with relative imports resolved, size limits, option wiring ratchet; baseline
  `tools/arch_baseline.json`), `tests/test_architecture.py`, `make lint-core` runs it; CLAUDE.md rules 13-15; docs/architecture.md, docs/options.md.
- Pins: `--llm fake` 12 dev tasks EN/KO x 6 sage variants and the offline replay of the r17 fresh / fresh_asr rep1 caches (s8n, s9, EN/KO): 942
  episodes byte-identical to r19a; assist_loop.py 4342 -> 4210 lines, option keys read 70 -> 66, branches on `self.cfg` 77 -> 67.

### Round 19: what is hazardous is the robot's own safety profile, not the core's (MINOR for packs that declare one; behaviour change for a pack that relied on the implicit household rules)
- New manifest key `safety.profile` (path relative to the manifest, or an inline mapping), validated by field path in `contract/manifest.py`
  (`core/safety/profile.py`); `Manifest.safety_profile`; `check_manifest` prints its counts and `--strict` fails on `status: verify`. Schema: docs/safety.md.
- `core/safety` is the engine only: the household hazard tables are gone (`HAZARD_RULES`, `RECEIVER_RULES`, `HAZARDS()`, `CLASSES()`, the hard-coded
  class names), the pack keys `hazard_cleaning_*`, `place_food_*`, `person_vulnerable`, `refusal_safety`, `refusal_capability` left `lang/{en,ko,vi}.json`
  (the vi pack therefore has no hazard words; a Vietnamese profile is a robot pack's data). A robot without a profile gets no hazard refusal.
  API: `check_goal(goal, places, profile, pack_rules, mode, enabled)`, `find_rule` -> `Verdict(say, rule)`, `place_class` / `receiver_class` /
  `hazard_class` take the profile, `typed_refusal(..., marks=profile)`. Option keys: `hazard_receiver` turns on rules with `enabled_by: hazard.receivers`;
  `hazard_rules` core (alias profile) | pack | off unchanged.
- The `done` event gains `refusals` ([{kind, rule, why, goal}], every final status, absent when nothing was refused). Nothing the loop does or says changes.
- `AssistLoop._verdict` / `_forbids` replace the four copies of the hazard lookup.
- Pins: golden decision table of the r17 tables reproduced by the household profile (28k decisions); `--llm fake` 12 dev tasks EN/KO x 6 sage variants
  and the offline replay of r17 fresh / fresh_asr rep1 (s8n, s9, EN/KO, 798 episodes) are byte-identical to r17 with the same data in the pack.
- Packs that rely on the implicit household rules and declare no profile (manifest scan of the sibling packs: kcare_robot, base_robot; homeloop_robot (now `symbolic_robot` `domains/home`) gets its profile in its own repo) lose them. base_robot: it loses the implicit food-place rule (it cannot put anything into a fridge). No recorded base_robot result changes.

### Round 17: option `hazard_receiver` (default off, defaults byte-identical)
- `core/safety/receiver_class.py`, `hazards.RECEIVER_RULES`, `check_goal(..., receivers=)`: a hazardous product given to a person entry of a vulnerable class is refused (partial refusals are said at the end). Words: new pack key `patterns.person_vulnerable` in `en`, `ko`, `vi`. Tests: `tests/test_sage_lab_r17_hazard_receiver.py`.

### Round 16: language facts are pack data (defaults byte-identical for English and Korean)
- The language literals of the always-on core moved into the language packs (`lang/<code>.json`, new blocks `patterns`,
  `grammar`, `dialogue`, `guard`, keys `detect_marks`, `latin_script`, `object_aliases`): particles, into / on-top / from markers,
  the verbs "open" / "close", the self-correction markers (`understand._CORR` is now `understand.default_corr()`), what a refusal
  reason names, yes / no / fillers / control words (stop, pause, resume) / negations / fallback keywords, the script guard of a
  translation (`speech.guard`), the speaker's words, hazard and food-place words, the object particle, the Whisper silence
  phrases. A language with no pack gets none of them (fail open). `tools/lang_inventory.py` lists what is still in code.
- New manifest keys `planner.prompt_lang` (the language of the core's prompts, default English; `langdata.set_prompt_lang`) and
  `planner.restates` (`frac`, `word_len`, `min_words` of "the answer says the request again", defaults 0.6 / 3 / 4).
- Vietnamese ships as one data file (`lang/vi.json`), the third language of the round; drafted by the model, to be checked by a
  native speaker.

### Round 16: the numbers and action names of the round 12-15 options are pack data (opt-in options stay default off, defaults byte-identical)
- `planner.action_roles` ({put_down, move, open, close}, new module `action_roles.py`): `reach_delivery` and `relook` no longer name
  `Place`, `MoveTo`, `Open` or `Close`; a role not declared is no role and the part that needs it does nothing.
- `planner.agree_guard` also holds `particle_chain` and `tail_chars` (were `{1,2}` and `min(3, len)` in `dialog_ext.py`); the share of
  own-script letters is the pack's `script.min_share` only (the code default 0.7 is gone).
- `planner.coverage_limits` ({max_parts, max_steps}) replaces the constants of `request_coverage.py`.
- `contract/manifest.py` validates `agree_guard`, `person_snapshot`, `action_roles`, `coverage_limits` and `room_names` (known keys, ranges).
- docs/env.md: limitations that depend on simulator conventions (wait schedule, independent redraw of detector misses, stale person snapshot).

### Round 15: reach delivery (opt-in, default off, defaults byte-identical)
- `reach_delivery` with the pack data `planner.person_snapshot.trust_s`: a person entry of the ENV is a snapshot; a put-down for a
  person run after `trust_s` seconds becomes the robot's hand-over action, a hand-over that cannot reach the person asks where they
  are and goes there, a position without a declared surface gets a hand-over, the goal check reads the person's entry again, and the
  gate's completion no longer walks back to the source of an object the plan holds. New module `reach_delivery.py`; `AssistLoop.clock`
  (a host clock, default wall time).

### Round 14: dialogue data and agreement guard, relook (opt-in, default off, defaults byte-identical)
- `dialog_agree2` (includes `dialog_agree`): the Korean dialogue facts are language-pack data (`lang/*.json` block `dialogue_ext`:
  polite endings, self-correction markers, not-sure phrases, room names; robot pack `planner.room_names`); a guard
  (`planner.agree_guard.garble_ratio`) stops `dialog_agree` from confirming through garbled names, an object alone or words out of
  the script, and asks the person once more instead. New module `dialog_ext.py`.
- `relook`: a place the person named / memory holds / the last likely one gets one more look by another sense (close and reopen,
  the declared wait, or a plain second look) before it counts as searched.

### Lab round 8: a model per role (all opt-in, default off, defaults byte-identical)
- `repair_model` / `repair_url` / `repair_max_tokens`: another model answers the plan gate's repair prompts (sub-goal edit and the
  one refinement); a runaway falls back to the planner's model once (`planner.chat_override`, implemented by `GraceBackend`).
- `dialog_model` / `dialog_model_lang` / `dialog_url` / `dialog_max_tokens`: another model writes what the robot says in the
  user's language (per language, as data); a guard failure falls back to the translator once.
- `understand_think` / `repair_think` / `dialog_think`: Ollama `think` for the role client (`LLamaClient(think=)`, sent only when set).
- `request_coverage`: one LLM call before the run says done; a named part of the request with no goal or no executed step is
  asked about (yes = added as a goal and carried on). No word lists.

### Lab round 7: understanding recall (all opt-in, default off, defaults byte-identical)
- `reask_anchor`: the abstention re-reading is taken only when every place in it is in the person's words (ENV aliases, any language).
- `no_shared_listener`: switches the `shared_listener` rule off.
- `understand_views`: original and translator pivot read separately; agree = act, differ = one "which one?" question.
- `understand_goals_first`: schema key order, goals before the verdict.
- `understand_model` / `understand_url` / `understand_model_lang`: another model (per language, as data) reads the request; the
  runaway guard `understand_max_tokens` / `understand_max_goals` falls back to the planner (event `understand_fallback`, no
  quoting repair). Flags `understand_schema_strict`, `understand_give_kind`, `understand_verify_verdict`. All off / empty = unchanged.

### Generalisation: language and robot facts are data (lab round 6)
- Language packs `core/planning/lang/<code>.json` (`langdata.py`) hold the word lists (`lexicon` tables, `open_words`, the
  model-question patterns of `reask_abstain`), `answer_unsure`, articles, plural rules, translate names, script data. English
  and Korean ship; a language without a pack is not guessed at (the flag does nothing for it). Vietnamese is removed everywhere
  (core lists, router, announcer, TTS, tests, docs).
- Manifest numbers: `planner.unstick.*` (dialog_unstick), `planner.recovery.return_tries` (endstate_check; none declared = the
  option does nothing). `planner.kind_anchor_ask` (default 0): an unasked open goal is kept and read back as a doubt.
- Defaults unchanged: a replay of cached EN and KO episodes (flags off and on) is byte-identical to the previous head.

### Audit fixes (lab options; defaults unchanged)
- `kind_anchor` reads the open words of the run language (and the pack's `open_words` for any language); no data for a language = no drop.
- `reset_container` needs the pack's `planner.recovery.blocked_putin` (no declaration = no-op), every spliced action in `plan_actions`, no put-down with a free hand. `endstate_check` re-runs the action that achieved the go goal; `planner.recovery.return_tries`.
- `dialog_unstick`: a restatement is read back again only when it adds an ENV entity; the structural not-sure fallback is for languages without data only.
- `inventory_ask` declares `{intent, options, about}`; `options` list slot with `sep_or`. Round-3 language-layer fixes are gated on `dialog_unstick` / `inventory_ask`.

### Inventory ask counts instances (lab round 3)
- `canon_inventory` collapses the memory names of one remembered instance (same record `instance` / `id` / `sighting`, or related by the pack's i18n key `object_aliases`, `{lang: ["mug|coffee mug"]}`) into one candidate and lists one name per instance; the which-question declares its kind (`speech.LocalText.ask`, `speech.declared_ask`: `qtype: which_object`, options). Tests: `tests/test_sage_lab_r5_inventory_instances.py`.

### Language layer: a question keeps its kind (lab round 3)
- The last resort of `LanguageAdapter` for a read-back (`q_confirm`) is never the "say the task in other words" question; a lead part of a joined text that cannot be said is left out instead of becoming that question. Tests: `tests/test_sage_lab_r5_restated_readback.py`.

### Dialogue unstick (option `dialog_unstick`; env `ROBOT_AGENT_DIALOG_UNSTICK`, manifest `planner.dialog_unstick`; default off)
- A restatement that reproduces the refused reading is read back once more (a lead phrase `rb_restated` before the ordinary `q_confirm` read-back, so a pack that has `q_confirm` says the summary without a translator call) instead of ending the run; a not-sure answer to a where-is question makes the robot search (one more understand call with its Find stated; "not sure" = core English phrases + pack i18n `answer_unsure` + a structural fallback); a question with its own apology is not prefixed with the silence apology when asked again. Helpers: `core/planning/dialog_unstick.py`, `speech.calm`. Tests: `tests/test_sage_lab_r4_unstick.py`.

### Lab log (`AssistLoop.lab_log`)
- Each opt-in lab option (go_steps, kind_anchor, name_canon / inventory_ask, reask_abstain, gate_strict, endstate_check, reset_container, wait_on_robot) appends `{"flag": name, ...}` to `loop.lab_log` when it acts in a run (reset at the start of `run_blocking`). Not part of the event stream; options off never write to it. Tests: `tests/test_sage_lab_log.py`, `tests/test_sage_lab_log_ground.py`.

### Execution integrity and inventory ask (options `exec_integrity` family = `gate_strict`, `endstate_check`, `reset_container`, `wait_on_robot`; and `inventory_ask`; env `ROBOT_AGENT_<NAME>`, manifest `planner.<name>`; all default off)
- `gate_strict`: the gate's symbolic repair is repeated with a per-goal score only when it left a critical finding, and kept only if it certifies; plan objects bind to the one goal object whose word tokens strictly contain theirs (`planner.label_tokens: none` = exact match). `endstate_check`: the check tour's return to the last `go` goal is a retried, checked step. `reset_container`: a BLOCKED PutIn into a believed-open container puts the object down at its pick place, Close, Open, fetch, PutIn (once per container). `wait_on_robot`: WAIT_HEALTH runs the pack's `planner.recovery.wait: {action, schedule_s}`; no declaration = the old poll. Helpers: `core/planning/exec_integrity.py`.
- `inventory_ask`: `name_canon` made general (`goal_fix.canon_inventory`): `planner.canonical_lang` (`en` default, `none` skips, other codes use the pack's i18n `plural_fold` `suffix>replacement|...`), the user's own words narrow the remembered instances first, otherwise ONE closed which-question (also when the instances share a place).
- New manifest planner keys: `canonical_lang`, `label_tokens`, `recovery`. Off: byte-identical events (`tests/test_sage_lab_r3.py`).

### Grounding chain v2 and abstention re-ask (options `go_steps`, `kind_anchor`, `name_canon`, `reask_abstain`; env `ROBOT_AGENT_<NAME>`, manifest `planner.<name>`; all default off)
- `go_steps`, `kind_anchor`, `name_canon`: three deterministic steps in `_ground_understood` after `shared_listener`
  (`goal_fix.go_steps`, `kind_anchor_open`, `canon_names`; `lexicon`-style `OPEN_WORDS`). `reask_abstain`: one directed
  re-understand of a goal-less "where is it" reading (`goal_fix.abstains_on_location`, `AssistLoop._reask_abstention`).
  New phrase `q_which_known`. Off: byte-identical events (tests `tests/test_sage_lab_r2_grounding.py`).

### Accept goals from the caller (option `accept_goals`, env `ROBOT_AGENT_ACCEPT_GOALS`, manifest `planner.accept_goals`; default off)
- With the option on, `AssistLoop.run_blocking(task, lang, goals=[...])` skips the understand step and starts from the
  goals it is given (`{type, object, from, to}`), grounded on the ENV and not filtered. An `understand` event with the
  reason `goals given by the caller` is emitted. No goals given, or the option off: the usual understanding, byte-identical
  events (test `tests/test_accept_goals.py`).

### Person goals (option `person_goals`, env `ROBOT_AGENT_PERSON_GOALS`, manifest `planner.person_goals`; default off)
- A mixed request (go / say goals and moves) gives the planner the template goals as fixed sub-goals with the
  loop's own steps (`goals.compile_steps`); the planner expands the moves only (embodiplan 0.2.7
  `fixed_subgoals`). New gate operators `recipient` (a hand-over for a hand goal goes to the goal's person, after
  a MoveTo) and `unopenable` (an Open / Close of what the map says cannot be opened, named by no goal, goes).
  `goals.dedupe` drops an exact repeat of a goal. A fixed block gets no LLM edit and is never emptied. Off: nothing
  changes.

### Teleop functions on the dashboard (`/teleop`)
- A function can offer named poses to go to (`GET /teleop` -> `functions[].poses: [{name, label, skill, params}]`): its TELEOP entry has
  `poses: {from: <config group>, skill, param, prefix?, keys?, names?}` and the list is READ from that group of the robot's own config
  (kcare: `ARM_CONFIGS`, keys `approach_*`), so a new pose is added in the config only. `keys` names the modes a pose is keyed by (tells a pose
  from another table of numbers). The dashboard runs it with `POST /skill/<skill>` (which already switches teleop off). 2 tests.
- A teleop function (the `robot_teleop` repo: arm servo driven by a SpaceMouse, or any device / function that speaks its two JSON-in-String
  topics `/teleop/<name>/state` + `/command`) is listed from the `TELEOP` config group (`configs/tasks.py` or a site override; no group = nothing
  shown). `GET /teleop` (state, never switches anything), `POST /teleop/{name}/enable {on, confirm}` (on needs `confirm: true`, a running function
  and no run in flight), `POST /teleop/{name}/speed {scale}`. A run starting and Cancel switch every function off (`run_control._teleop_off`).
  `core/teleop.py` names no device and no robot; its transport is injected, so it is tested without ROS (`tests/test_teleop.py`).
### Site languages (`PUT /robot/languages`)
- The manifest says what the robot can talk in (`supported`); a site switches some off: `PUT /robot/languages` `{languages: [...]}` (a
  non-empty subset of `supported`, else 400) saves `<configs>/languages.json`. `GET /robot/languages` now returns `supported` too;
  `languages` is what the site has on, `language` the default (the first one on when the default was switched off). Skills that follow
  the user's language (hri) take `current_languages()['languages']`. A language the manifest lacks can never be added.
  `core/languages.py`: `site_languages`, `set_site_languages`, `current_languages`.
### Detect the user's language (`lang: 'auto'`)
- `/ws/agent` with `lang: 'auto'` starts the run in the manifest's default language and switches detection on for the run
  (`core/languages.py`: `start_run_language`, `run_language_auto`; cleared when the run ends). A skill that listens then lets Whisper
  hear the phrase unpinned: `utils.speech_to_text(auto=True, candidates=[...])` takes the language Whisper reports (the stt client's
  new `last_language`) when it is one of `candidates` and the phrase has at least 6 letters, else transcribes again pinned to the
  language in use; `last_stt_language()` gives it. `listen_dashboard(auto, candidates, info_out)` and `transcribe_listen_audio`
  carry it back to the skill.
- `GET /robot/languages` also says `declared`: False when the manifest names no language (`languages` is then `[]`; the dashboard
  offers only "detect"). `Manifest.language_declared`. Tests: `tests/test_detect_language.py`, `tests/test_robot_languages.py`.

### Shortcut-button groups
- A button has an optional `group` (a group id, `''` = Other); the groups are an ordered list in `<data_dir>/button_groups.json`
  (`[{id, name}]`), shared and merged like `buttons.json`. New `GET/POST /buttons/groups`, `PUT/DELETE /buttons/groups/{id}`,
  `POST /buttons/groups/reorder`; `POST /buttons` and `PUT /buttons/{id}` take `group`. Deleting a group moves its buttons to
  Other (they are not deleted); a button of an unknown group reads as Other. `core/button_manager.py`, test `tests/test_button_groups.py`.

### Text to speech as audio (`GET /tts`)
- `GET /tts?text=…&lang=…` returns the sentence as `audio/mpeg` (gTTS, `core/tts.py`, a 64-sentence cache; `lang` defaults to
  the manifest's language; 400 empty / over 600 characters, 503 when gTTS or the internet is missing). For clients that
  record the robot's voice: the dashboard's screen recording cannot capture the browser's speech synthesis on every
  machine, so it plays this audio through its own recordable audio graph. Test: `tests/test_tts.py`.

### Languages per robot (manifest `language` / `languages`)
- `manifest.yaml` may list `languages: [ko, en]` (every language the robot talks in; must include `language`, the
  default). `Manifest.languages` / `supported_languages`; validated by field. New `GET /robot/languages` ->
  `{robot, language, languages}` (`api/robot.py`, `core/languages.py`); `/ws/agent` without `lang` now uses the
  manifest's `language` (was `en`). Test: `tests/test_robot_languages.py`. `docs/contract.md`.

### Direct planner steps run in the closed loops (docs/direct_prompt.md "Steps and binding")
- `llm_direct` steps keep the robot's call (`skill`, `params` read as Structured mode reads them, `flags`)
  and carry the skill's manifest action (`move` -> `MoveTo`; `""` for a skill with no plan action). Binding
  honours the call in one place, `core/planning/concrete.py` (`RobotView.bind`, `ActionMapper.to_skill`),
  after checking the skill exists (`RobotView.registry`: plan skills, aliases); grace / SAGE steps bind
  as before. Fixes ClosedLoop with planner `direct` (and SAGE with generator `llm_direct`) failing every
  step with "no skill for action 'move'". `ActionMapper(namemap, registry=None)`; `RobotView.knows_skill`.

### Direct planner prompt (docs/direct_prompt.md) — Planner Guide removed
- The direct planner (`llm_direct`, dashboard `direct`, and the open-loop path of `UnifiedAgent.run`) builds
  its prompt by code each time it plans (`core/planning/direct_prompt.py`): `describe_robot`, the skill
  lines, the dashboard's plan skills, the ENV places, manifest `planner.notes`, the k most similar
  examples (seed pool + verified live memory), fixed answer rules, the command. Both callers ask through
  `direct_prompt.plan_answer` (`llm.chat(prompt=...)`, recorded / replayed as `chat`).
- Manifest: optional `planner.notes` (list of non-empty strings, <= 300 characters each).
- New `GET /planner/prompt?command=&planner=&k=&leave_one_out=` -> `{prompt, examples, planner, uses_prompt}`.
- Env: `ROBOT_AGENT_DIRECT_EXAMPLES` (default 3), `ROBOT_AGENT_DIRECT_LOO`; the old names
  `ROBOT_AGENT_GUIDE_EXAMPLES` / `ROBOT_AGENT_GUIDE_LOO` are still read when the new ones are unset.
- Removed: `core/guide_manager.py` (`GuideManager`, `resolve_guide`, `render_guide`, `preview_guide`,
  `reconstruct_plan`, `GUIDE_USERS`, `planner_uses_guide`), `api/guides.py` (`GET/POST /guides`,
  `GET/PUT/DELETE /guides/{name}`, `POST /guides/{name}/activate|rename`, `POST /guides/preview`),
  `AgentState.guides`, the structured (`format`) branch of the direct planner and the
  `LOCATIONS_HERE` / `PLAN_SKILLS_HERE` / `{ROBOT}` / `{ACTIONS}` / `{EXAMPLES}` placeholders. A plug-in
  says `uses_direct_prompt = True` (was `uses_guide`). An old `common/guides.json` is never read.

### Contract
- Optional adapter members `pose(node) -> {x, y, yaw?, ts? | age_s?}` and `container_states(node) ->
  {key: bool | None}`, read by the SAGE-v2 reconcile (`core/planning/reconcile.py`, docs/guard.md).
  `RobotView.reconcile(..., places=, arrive_tol=, report=)`. `WorldState.provenance` (`mark`,
  `mark_edited`, `provenance_of`, `provenance_view`); `to_dict()` gains a `provenance` key (others
  unchanged); `PUT /agent/world` marks the edited fields `operator`. AssistLoop option `reconcile`
  (`ROBOT_AGENT_RECONCILE`, default 1).
- Manifest: optional top-level `description` (`Manifest.description`) and skill-level
  `description` (string, no check_manifest warning): the robot's / skill's text in the planner
  prompts (core/planning/robot_prompt.py, docs/direct_prompt.md). Old manifests load unchanged.

- `FailureCode.BUDGET_EXCEEDED` (`budget_exceeded`): the run used its LLM-call budget (recovery STOP,
  not retried). Appended after `unknown`.
- Manifest `verify: [{kind: vlm, prompt}]` is now run (`core/planning/verify_vlm.py`) through the
  adapter's optional `vlm_ask(prompt, step=, node=)`; `capabilities.vlm_verify: false` keeps it off
  (`ROBOT_AGENT_VLM_VERIFY` / the `vlm_verify` option win). `NamemapAdapter.vlm_ask` passes through to
  the namemap's.
- `RobotAdapter.health()` keys the core reads: `frame_age_s`, `fps`, `depth`, `pose_age_s`, `ok`;
  limits in manifest `geometry`: `frame_max_age_s`, `min_fps`, `need_depth`, `pose_max_age_s`,
  `vlm_min_conf` (`core/planning/sensor_health.py`, `ROBOT_AGENT_SENSOR_HEALTH`). docs/verify.md.
- `ROBOT_AGENT_LLM_BUDGET` default 20 (was 40); plan edits and the gate's refinement count too
  (`subgoal_repair.repair_plan(..., budget=)`); the edit rounds stop when the findings do not decrease. i18n key `llm_budget`.
- `connect.ros.node.NodeAgent.rev_time` / `rev_period`: receive time and smoothed gap of a subscription.
- Manifest: optional `planner:` section, `planner: {seed_memory: <JSONL, relative to the
  manifest>}` (`Manifest.planner`, `Manifest.seed_memory`, `Manifest.planner_path(key)`).
  Absent = no seed pool; old manifests load unchanged. `check_manifest` errors when the seed
  file is missing or a line is not an episode, and warns on an unknown `planner.*` key.
- `VerifySpec.expect` (manifest `verify: [{kind: sensor, skill: ..., expect: false}]`):
  what the sensor's `isdone` must be; default true. Unknown before; old manifests
  load unchanged.
- `NamemapAdapter.to_loc` / `to_obj`: the robot's names, passed through from the namemap.
- Adapter extras read by the core (optional): `is_openable(key, entry)`, `quiet_skills`,
  `i18n.phrases` keys `verb.<Action>`, `robot_description`, `verify_failed.<Action>`.

### Planner prompts (docs/direct_prompt.md)
- SAGE (`grace` / `sage`) gets the robot's plan actions and description from the manifest
  (embodiplan >= 0.2.4 `SAGEPlanner(actions, robot_description)`); `ROBOT_AGENT_SAGE_ROBOT_PROMPT=0`
  restores embodiplan's household prompts. Plug-in planners get `robot_description` too.
- (removed again, see above) Planner Guide placeholders `{ROBOT}`, `{ACTIONS}`, `{EXAMPLES}` (seed pool + verified live memory,
  top `ROBOT_AGENT_GUIDE_EXAMPLES` (3), leave-one-out with `ROBOT_AGENT_GUIDE_LOO=1`); a guide
  without them is sent unchanged. New seed versions (`guide_v2`) are added once, inactive, to an
  existing guides.json (`seeded` list).
- (removed again) `GET /guides?planner=` adds `used_by`, `active_planner`, `active_planner_uses_guide` and per-version
  `placeholders`; `POST /guides/preview` renders a guide for a command.

### Interaction (run manager, dialog)
- MODIFY / ADD / DROP / NEW said during a run are applied by AssistLoop at the next step boundary
  (`core/planning/goal_change.py`, `AssistLoop._apply_pending`); a change it cannot read is told to the
  person (`goal_change` event, `applied: false`). ClosedLoop says it cannot apply them.
- `TaskStack` / `TaskFrame` implemented (was a Protocol stub); `RunManager.suspend` / `resume_task`,
  `RunManager.on_resume` hooks (after a pause ends or a suspended task is taken back);
  `Run.outranked_by(role)`. New events: `goal_change`, `task_suspended`, `task_resumed`,
  `run_stop_deferred`.
- `interact/dialog.py`: the robot's questions are registered on the run (`Run.set_awaiting`), so an
  answer typed by any client is an ANSWER; `Run.poll_answer`. `run_control.ask_person`, `yes_no`.
- A stop during a manifest `interruptible: false` skill waits for it to end (`run_control.uninterruptible`,
  `run_skill(..., interruptible=)`, `RobotView.interruptible(skill)`, `Run.begin_critical` /
  `end_critical`); dashboard Stop and e-stop unchanged.
- `run_control.call_cancellable` / `is_cancel`: LLM and planner calls no longer delay a stop.

### Core
- Planner memory (docs/memory.md): runs are recorded into SAGE's live memory only when their
  goals were seen to hold (`core/planning/episode_memory.py`; `ROBOT_AGENT_MEMORY_RECORD` /
  option `memory_record` = `observed` (default) | `belief` (old rule) | `off`). The plain
  ClosedLoop no longer records by default. The record carries `evidence` and `run_id`
  (`GraceBackend.record_episode(task, steps, meta=None)` returns whether SAGE recorded it).
  `GraceBackend(seed_memory=)` / `RobotView.seed_memory()`: the manifest seed pool is SAGE's
  seed; `leave_one_out` is passed through.
- Executive (fix stream `execute`, D5 D7 D8 D12 D13 D17 D25 D26):
  - AssistLoop is done only when every on / in goal is looked at (`goal_check` event: MoveTo back
    + Find at the destination; a goal inside a closed drawer stays on the belief as `ok: null`).
    A goal seen not to hold goes to SAGE once more, else the run fails (code `dropped` / `absent`).
    `ROBOT_AGENT_GOAL_CHECK=belief` (option `goal_check`) restores the old belief-only check.
  - The recovery policy is applied by FailureCode: WAIT_HEALTH (`adapter.health()`, wait
    `health_wait_s`, the same step again in place), HEALTH_CHECK (an unhealthy robot stops),
    STOP once a rule's retries are used up (camera down 3 times, a second hardware fault).
  - `RobotView.reconcile(world, node, sense)`: `adapter.reconcile` + the declared holding sensor;
    called at run start (both loops) and after a pause (`run_control.pause_point`); a `reconcile`
    event when the belief changed. After a pause a Pick on an old Find looks again first.
  - A failed run's `done` event (both loops) carries `code`, `device`, `evidence` (AssistLoop: the
    first failure not recovered since; ClosedLoop also `msg`, `failed_step`); `TaskRecord.failure`;
    RunRecord metrics `failure_code` / `failure_device`.
  - One run id: the loops take the RunManager run's `run_id` (`task_run_id` in metrics is then
    None); `/ws/agent` finishes a run from `done.status` (failed / refused -> RunState failed).
  - Classifier: "no longer in the gripper" = dropped, "stuck" / "jammed" = blocked.
- The planning loops reach the robot only through `contract.load_adapter`
  (`core/planning/robot.py` `RobotView`); `make lint-core` is blocking.
- Post-step verify: effects + the manifest's VerifySpecs, no precondition re-check; a skill
  without a sensor gets an UNKNOWN layer (`VerifyResult.unknown`, new field).
- `step_verify` layers: `sensor` / `localization` from the manifest's sensors (was `in_hand`
  / `localization` in AssistLoop only).
- Failures: one normalisation (`run_skill`), codes from `SkillResult` /
  `classify_legacy_failure`, stop / searched decisions from the recovery policy.
- The announcer's Korean phrasebook moved to the robot (kcare_robot `configs/adapter.py`).

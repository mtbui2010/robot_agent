# `robot_agent`: sự kiện, vết và phát lại — ghi một lần chạy rồi chạy lại nó

# `robot_agent`: events, trace and replay — record one run, then run it again

Một lần chạy của robot kết thúc bằng "thất bại" thì câu hỏi đầu tiên là: *nó đã làm gì, theo thứ tự nào, và nếu chạy lại thì có ra như cũ không?* Trang này cho thấy robot_agent trả lời thế nào mà không cần robot thật, không cần máy chủ LLM.

<sub>*When a robot run ends in "failed", the first question is: what did it do, in which order, and would it do the same again? This page shows how robot_agent answers that without a real robot and without an LLM server.*</sub>

Ba từ cần biết:

<sub>*Three words to know:*</sub>

- **Sự kiện (event):** một tin nhắn JSON nhỏ, có tên (`step_start`, `done`...), do vòng lặp phát ra.<br><sub>*Event: a small named JSON message (`step_start`, `done` ...) that the loop emits.*</sub>
- **Bản ghi (record):** tệp `record.jsonl` của một lần chạy, mỗi dòng là một hàng (sự kiện, một lần gọi LLM, một lần gọi kỹ năng...).<br><sub>*Record: the `record.jsonl` file of one run; one row per event, LLM call, skill call ...*</sub>
- **Phát lại (replay):** chạy lại vòng lặp, nhưng LLM và robot được thay bằng câu trả lời lấy từ bản ghi.<br><sub>*Replay: run the loop again with the LLM and the robot replaced by answers taken from the record.*</sub>

Mọi con số trong bài là **kết quả chạy thật** của [`tools/events_and_trace_demo.py`](tools/events_and_trace_demo.py) (robot giả, LLM giả, planner giả của `tests/fakes.py`; một nhiệm vụ "đưa cái cốc từ bàn làm việc sang bàn ăn"). Không ROS, không máy chủ, không mạng. Điều bài **không** chạy nằm ở cuối.

<sub>*Every number here is a **real run** of [`tools/events_and_trace_demo.py`](tools/events_and_trace_demo.py) (the fake robot, fake LLM and scripted planner of `tests/fakes.py`; one task "bring the mug from the desk to the dining table"). No ROS, no server, no network. What was **not** run is listed at the end.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-một-lần-chạy-chỉ-có-một-chỗ-phát-sự-kiện--a-run-has-one-place-that-publishes-events) | Sự kiện đi đâu?<br><sub>*Where do events go?*</sub> |
| [2](#2-người-nghe-ngoài-chỉ-đọc--the-outside-listener-only-reads) | Ai đó ở ngoài xem trực tiếp được không?<br><sub>*Can someone outside watch live?*</sub> |
| [3](#3-bản-ghi-một-tệp-một-lần-chạy--the-record-one-file-per-run) | Bản ghi chứa gì?<br><sub>*What is in the record?*</sub> |
| [4](#4-phát-lại-chạy-lại-không-cần-robot--replay-run-again-without-a-robot) | Chạy lại thế nào?<br><sub>*How is it run again?*</sub> |
| [5](#5-vết-trace-một-tệp-để-đọc-vì-sao-thất-bại--the-trace-one-file-to-read-why-it-failed) | `trace` khác `record` ở đâu?<br><sub>*How is `trace` different from `record`?*</sub> |
| [6](#6-thực-tế-không-khớp-ý-tưởng--where-reality-does-not-match-the-idea) | Điều gì chưa đúng như ý tưởng?<br><sub>*What does not match the idea?*</sub> |
| [7](#7-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## 1. Một lần chạy chỉ có một chỗ phát sự kiện / A run has one place that publishes events

Vòng lặp (loop) làm việc và liên tục báo "tôi bắt đầu bước 2", "bước 2 xong". Nếu mỗi nơi cần biết (màn hình, bản ghi, vết) tự nghe vòng lặp theo cách riêng thì sẽ lệch nhau.

<sub>*The loop works and keeps saying "I start step 2", "step 2 is done". If every consumer (the screen, the record, the trace) listened to the loop in its own way, they would drift apart.*</sub>

Nên chỉ có **một** chỗ phát: `Run.publish`. Nó gắn `run_id` vào sự kiện, giữ lại trong danh sách của lần chạy, rồi chuyển cho mọi người đăng ký (`subscribe`). Người đăng ký không được chặn lại; lỗi của họ bị nuốt để không làm hỏng lần chạy.

<sub>*So there is **one** place that publishes: `Run.publish`. It stamps the event with `run_id`, keeps it in the run's list, and hands it to every subscriber. A subscriber must not block, and its errors are swallowed so they cannot break the run.*</sub>

![One event goes from Run.publish to its readers; a reader changes nothing in the run](img/en/15_event_readers.svg)

**Dự đoán / Prediction:** một người đăng ký vào *sau khi* lần chạy bắt đầu sẽ bỏ lỡ sự kiện đầu (`run_state: running`). **Kết quả / Result:** đúng. Cùng một lần chạy: người đăng ký muộn thấy **26** sự kiện, `follow()` (đăng ký từ trước khi chạy) thấy **27**, sự kiện đầu là `run_state running`; tất cả mang cùng một `run_id`.

<sub>*Prediction: a subscriber that joins after the run started misses the first event (`run_state: running`). Result: right. In the same run the late subscriber saw **26** events, `follow()` (registered before the start) saw **27**, and the first was `run_state running`; all carry the same `run_id`.*</sub>

🔗 **Mã nguồn / Code:** [`Run.subscribe` and `Run.publish`](../../robot_agent/interact/run_manager.py#L338-L359) · [`RunManager.start` publishes the first `run_state`](../../robot_agent/interact/run_manager.py#L407-L421)

## 2. Người nghe ngoài chỉ đọc / The outside listener only reads

Một ứng dụng bên ngoài (bảng điều khiển) muốn xem sự kiện trực tiếp. Nếu nó mở `/ws/agent` thì bản thân việc mở đã là một *yêu cầu* chạy việc. Vì vậy có đường riêng `WS /ws/events`, **chỉ đọc**.

<sub>*An outside app (a dashboard) wants to watch events live. Opening `/ws/agent` is itself a request to do work. So there is a separate `WS /ws/events` that is **read-only**.*</sub>

`follow(mgr, push)` đăng ký vào mọi lần chạy hiện tại và mọi lần chạy sau đó, và trả về một hàm để gỡ tất cả. Nếu client gửi gì lên, câu trả lời luôn là `{"event": "refused", "reason": "read_only"}`; đóng ổ cắm không dừng lần chạy nào.

<sub>*`follow(mgr, push)` registers on the active run and on every run that starts later, and returns one function that undoes it all. Anything the client sends is answered `{"event": "refused", "reason": "read_only"}`; closing the socket stops no run.*</sub>

Hình dạng của các sự kiện được mô tả ở `GET /schema/events` bằng các mô hình pydantic (phiên bản `1.1.0`, 28 sự kiện). Chúng chỉ **mô tả**, không lọc: mô hình cho phép trường thừa.

<sub>*The shape of the events is described at `GET /schema/events` by pydantic models (version `1.1.0`, 28 events). They only **describe**; they do not filter: the models allow extra fields.*</sub>

🔗 **Mã nguồn / Code:** [`follow`](../../robot_agent/api/event_stream.py#L18-L47) · [read-only socket](../../robot_agent/api/event_stream.py#L56-L81) · [event models and schema](../../robot_agent/api/events.py#L120-L161)

## 3. Bản ghi: một tệp một lần chạy / The record: one file per run

Mọi lần chạy qua RunManager đều có `record.jsonl`, đặt theo `run_id`. Chỉ cần đăng ký thêm `RunRecord.on_event` là mọi sự kiện thành một hàng; các chỗ đi qua một đường duy nhất (gọi LLM, gọi kỹ năng, gọi planner) tự ghi thêm hàng của mình.

<sub>*Every run started through the RunManager gets a `record.jsonl` keyed by `run_id`. One more subscriber, `RunRecord.on_event`, turns every event into a row; the single paths every run goes through (LLM call, skill call, planner call) add their own rows.*</sub>

Ghi là "cố hết sức": lỗi khi ghi không bao giờ vào lần chạy. Chuỗi dài (ảnh base64) bị thay bằng `{_omitted, len, sha1}`, nhưng prompt LLM được giữ nguyên tới 65536 ký tự vì phát lại cần nó.

<sub>*Recording is best-effort: a write error never reaches the run. Long strings (base64 images) become `{_omitted, len, sha1}`, but LLM prompts are kept whole up to 65536 characters because replay needs them.*</sub>

**Kết quả chạy thật / Real result** (nhiệm vụ trên, kết thúc `success`):

<sub>*Real result (the task above, outcome `success`):*</sub>

```text
record rows: 52 {'header': 1, 'health': 2, 'event': 27, 'context': 1, 'skill': 12,
                 'llm': 1, 'planner': 1, 'step': 5, 'end': 1, 'snapshot': 1}
skills: mobile_pose, move, mobile_pose, find, pick, grasp_succeed, move, mobile_pose,
        grasp_succeed, place, grasp_succeed(False), find
```

Hàng `grasp_succeed` cuối là `False` nhưng **không phải lỗi**: đó là lần đọc cảm biến "tay có trống không?" sau khi đặt xuống, và đáp án đúng là "trống". Khi tính số liệu, `metrics_of` chỉ đếm lỗi từ các sự kiện `step_done`, nên không bị lẫn.

<sub>*The last `grasp_succeed` row is `False` but **not a failure**: it is the sensor read "is the hand empty?" after the place, and "empty" is the right answer. `metrics_of` counts failures from `step_done` events, so it is not fooled.*</sub>

🔗 **Mã nguồn / Code:** [`shrink`](../../robot_agent/observe/record.py#L69-L90) · [`RunRecord` and `on_event`](../../robot_agent/observe/record.py#L111-L190) · [`on_run_start` / `close_record`](../../robot_agent/observe/record.py#L396-L430) · [`metrics_of`](../../robot_agent/observe/record.py#L291-L300) · [what each kind means: `docs/observe.md`](../observe.md)

## 4. Phát lại: chạy lại không cần robot / Replay: run again without a robot

Ý tưởng: vòng lặp là một hàm của *câu trả lời LLM* và *kết quả kỹ năng*. Nếu đưa lại đúng các câu trả lời đó, nó phải đi đúng đường cũ. Vậy ta thay LLM bằng `LLMStore` (tìm hàng `llm` có **cùng yêu cầu**), thay robot bằng `ReplaySkills` (trả lại kết quả của lần gọi cùng tên và tham số), rồi so các sự kiện.

<sub>*The idea: the loop is a function of the LLM answers and the skill results. Feed back the same answers and it must walk the same path. So we replace the LLM with `LLMStore` (finds the `llm` row with the **same request**) and the robot with `ReplaySkills` (returns the result of the call with the same name and params), then compare the events.*</sub>

![Record then replay: run, events, record.jsonl, replay with a fake robot and LLM, diff](img/en/15_record_replay.svg)

Hai chế độ: `plan` chạy lại hiểu lệnh, planner và bộ kiểm; `exec --fake` chạy cả vòng lặp trên robot giả. Mã thoát: `0` giống hệt, `1` khác, `2` không thể phát lại.

<sub>*Two modes: `plan` re-runs understanding, the planner and the checker; `exec --fake` re-runs the whole loop on a fake robot. Exit code: `0` identical, `1` differs, `2` cannot replay.*</sub>

**Dự đoán / Prediction:** cả hai chế độ giống hệt, không còn cuộc gọi LLM hay kỹ năng chưa dùng. Nếu xóa các hàng `llm` khỏi bản ghi thì phát lại phải báo lỗi chứ không đoán bừa. **Kết quả / Result:** đúng cả hai.

<sub>*Prediction: both modes identical, with no unused LLM or skill call; with the `llm` rows removed from the record, replay must report an error instead of guessing. Result: right on both.*</sub>

```text
replay plan 20261207-112837-af3150 (assist): IDENTICAL | unused llm 0 unused skills 0
replay exec 20261207-112837-af3150 (assist): IDENTICAL | unused llm 0 unused skills 0
without llm rows: ... ERROR | ReplayMismatch: robot_agent LLM call not in the record (the prompt differs)
```

Hai điều cần biết khi đọc "IDENTICAL". Một: so sánh bỏ qua các trường đổi theo từng lần chạy (`VOLATILE`: giờ, `run_id`, độ trễ...). Hai: chỉ 14 tên sự kiện được so (`LOOP_EVENTS`).

<sub>*Two things to know when you read "IDENTICAL". One: the comparison ignores fields that change on every run (`VOLATILE`: time, `run_id`, latency ...). Two: only 14 event names are compared (`LOOP_EVENTS`).*</sub>

Lệnh tương đương trên một tệp thật: `python -m robot_agent.observe.replay exec <thư mục lần chạy> --fake`. Chưa chạy bằng CLI trong bài này, chỉ qua hàm `replay()`.

<sub>*The equivalent command on a real file: `python -m robot_agent.observe.replay exec <run dir> --fake`. This page did not run the CLI, only the `replay()` function.*</sub>

🔗 **Mã nguồn / Code:** [`LLMStore.serve`](../../robot_agent/observe/replay.py#L113-L141) · [`ReplaySkills`](../../robot_agent/observe/replay.py#L194-L233) · [`replay()`](../../robot_agent/observe/replay.py#L363-L493) · [`observe.llm.call`: record or serve](../../robot_agent/observe/llm.py#L65-L118) · [golden test on a stored run](../../tests/test_replay_smoke.py#L1-L30)

## 5. Vết (trace): một tệp để đọc vì sao thất bại / The trace: one file to read why it failed

`record` để **phát lại**. `trace` là một *option* (mặc định tắt) để **con người đọc**: một tệp `trace.jsonl` nhỏ, trong đó mỗi lần gọi LLM có *mục đích* và *thời gian*, và mỗi bước thất bại có luật hồi phục nào đã chạy.

<sub>*`record` is for **replay**. `trace` is an option (off by default) for **a human to read**: one small `trace.jsonl` in which each LLM call has a *purpose* and a *duration*, and each failed step has the recovery rule that fired.*</sub>

Nó không gọi thêm LLM hay robot, chỉ nghe thứ có sẵn (`observe.llm.listen`). Mảng thành hình dạng (`{_shape, _dtype}`), chuỗi dài thành độ dài. Lỗi ghi: một cảnh báo rồi tắt vết cho lần chạy đó (fail open).

<sub>*It makes no extra LLM or robot call; it only listens to what exists (`observe.llm.listen`). Arrays become shapes (`{_shape, _dtype}`), long strings become lengths. On a write error: one warning, then the trace is off for that run (fail open).*</sub>

**Dự đoán / Prediction:** lần chạy có lần `pick` đầu thất bại sẽ có đúng một hàng `recovery`, và một hàng `llm`. **Kết quả / Result:** hàng `recovery` đúng; hàng `llm` **sai ở lần chạy đầu**: vết không có hàng `llm` nào, vì LLM giả của test không đi qua `observe.llm`. Bọc nó bằng `RecordingLLM` (đường mà `LLMobj` thật đã đi sẵn) thì có.

<sub>*Prediction: a run whose first `pick` fails has exactly one `recovery` row and one `llm` row. Result: the `recovery` row was right; the `llm` row was **wrong on the first run**: the trace had no `llm` row because the test's fake LLM does not go through `observe.llm`. Wrapped in `RecordingLLM` (the path a real `LLMobj` already takes) it appeared.*</sub>

```text
trace rows: 35 {'header': 1, 'event': 32, 'llm': 1, 'recovery': 1}
recovery row: {'step': 2, 'action': 'Pick', 'object': 'mug', 'code': 'grasp_failed', 'chose': 'recover:retry'}
llm trace row: {'purpose': 'understand', 'prompt_chars': 4853, 'reply_chars': 131}
```

Đọc hàng `recovery`: bước 2 (`Pick mug`) lỗi `grasp_failed`, và vòng lặp **chọn** `recover:retry`. Đây là thứ `record` không nói thẳng.

<sub>*Reading the `recovery` row: step 2 (`Pick mug`) failed with `grasp_failed`, and the loop **chose** `recover:retry`. This is what `record` does not say plainly.*</sub>

🔗 **Mã nguồn / Code:** [`summarise`, `event_record`, `llm_record`](../../robot_agent/options/trace.py#L29-L80) · [`failure_record`, `choice_of`](../../robot_agent/options/trace.py#L81-L103) · [`Writer`](../../robot_agent/options/trace.py#L105-L141) · [`Trace` option](../../robot_agent/options/trace.py#L143-L206) · [`docs/trace.md`](../trace.md)

## 6. Thực tế không khớp ý tưởng / Where reality does not match the idea

- **Lược đồ sự kiện thiếu sự kiện thật.** Lần chạy trên phát ra `reconcile` và `goal_check`, nhưng không có trong `EVENT_NAMES` của `api/events.py`; mô-đun tự nói nó mô tả "các sự kiện hiện có".<br><sub>*The event schema lacks real events. The run emitted `reconcile` and `goal_check`; neither is in `EVENT_NAMES` of `api/events.py`, although the module says it describes "the events that exist today".*</sub>
- **Phát lại không so mọi sự kiện.** `reconcile`, `goal_check` cũng không nằm trong `LOOP_EVENTS`, nên đổi chúng không làm "IDENTICAL" thành "DIFFERS".<br><sub>*Replay does not compare every event. `reconcile` and `goal_check` are not in `LOOP_EVENTS` either, so changing them does not turn "IDENTICAL" into "DIFFERS".*</sub>
- **Ảnh không được so.** `request_of` thay `rgb`, `rgb_path`, `crop_roi` bằng nhãn `<rgb>`: phát lại không phát hiện nếu ảnh vào LLM đổi.<br><sub>*Images are not compared. `request_of` replaces `rgb`, `rgb_path`, `crop_roi` by the label `<rgb>`, so replay would not notice a changed image going to the LLM.*</sub>
- **"Giống hệt" không chứng minh robot đúng.** Robot là bản giả trả lại kết quả cũ; phát lại chỉ chứng minh *vòng lặp* quyết định như cũ với cùng câu trả lời.<br><sub>*"Identical" does not prove the robot right. The robot is a fake returning old results; replay only proves that the *loop* decides as before given the same answers.*</sub>
- **Hai tệp, hai bản.** Cùng một lần chạy có `record.jsonl` (nghe qua `Run.subscribe`) và `trace.jsonl` (nghe trong vòng lặp), đóng gói chuỗi/mảng khác nhau (`shrink` so với `summarise`, giới hạn 4096 ký tự giống nhau nhưng stub khác nhau).<br><sub>*Two files, two versions. One run has `record.jsonl` (listening through `Run.subscribe`) and `trace.jsonl` (listening inside the loop), and they shrink values differently (`shrink` vs `summarise`: same 4096-character limit, different stubs).*</sub>
- **Nhiễu trong demo.** Demo in dòng `teleop stop_all: ... no attribute 'cm'` vì `FakeState` không có `cm`; vô hại ở đây nhưng cho thấy dọn dẹp cuối lần chạy dùng trạng thái mà bản giả không có.<br><sub>*Noise in the demo. It prints `teleop stop_all: ... no attribute 'cm'` because `FakeState` has no `cm`; harmless here, but it shows the end-of-run cleanup uses state the fake does not have.*</sub>

**Chưa kiểm tra / Not checked:**

- `WS /ws/events` qua ổ cắm thật (chỉ `follow()` được chạy); `GET /schema/events`.<br><sub>*`WS /ws/events` over a real socket (only `follow()` was run); `GET /schema/events`.*</sub>
- Phát lại một bản ghi của robot thật, chế độ `--planner live` với embodiplan, và lần chạy kiểu `direct`.<br><sub>*Replay of a record from a real robot, `--planner live` with embodiplan, and a `direct` run.*</sub>
- CLI `python -m robot_agent.observe.replay`, tệp `metrics.jsonl`, và việc tắt ghi bằng `ROBOT_AGENT_RECORD=0`.<br><sub>*The CLI `python -m robot_agent.observe.replay`, the `metrics.jsonl` file, and switching recording off with `ROBOT_AGENT_RECORD=0`.*</sub>
- Bài này **chưa** có người mới đọc thử (newcomer read not done).<br><sub>*No newcomer has read this page yet (newcomer read not done).*</sub>

🔗 **Mã nguồn / Code:** [`EVENT_NAMES`](../../robot_agent/api/events.py#L120-L139) · [`LOOP_EVENTS`, `VOLATILE`](../../robot_agent/observe/replay.py#L50-L58) · [`request_of`](../../robot_agent/observe/llm.py#L47-L57)

## 7. Nhìn lại / Looking back

- Một chỗ phát sự kiện (`Run.publish`), nhiều người đọc: bản ghi, `/ws/events`, vết. Người đọc không đổi lần chạy.<br><sub>*One place publishes events (`Run.publish`), many readers: the record, `/ws/events`, the trace. A reader never changes the run.*</sub>
- `record.jsonl` đủ để phát lại: LLM và kỹ năng được trả từ các hàng đã ghi, rồi so sự kiện.<br><sub>*`record.jsonl` is enough to replay: LLM and skills are answered from the recorded rows, then the events are compared.*</sub>
- `trace` là để đọc, không để phát lại; nó nói vòng lặp đã **chọn** gì sau mỗi lỗi.<br><sub>*`trace` is for reading, not for replay; it says what the loop **chose** after each failure.*</sub>
- "IDENTICAL" có giới hạn: 14 tên sự kiện, bỏ trường đổi theo lần chạy, ảnh không được so.<br><sub>*"IDENTICAL" has limits: 14 event names, run-dependent fields ignored, images not compared.*</sub>

**Tự hỏi / Ask yourself**

1. Vì sao `follow()` thấy nhiều hơn một người đăng ký muộn một sự kiện?<br><sub>*Why does `follow()` see one more event than a late subscriber?*</sub>
2. Xóa các hàng `llm` khỏi bản ghi thì phát lại cho kết quả gì, và vì sao đó là điều tốt?<br><sub>*What does replay give when the `llm` rows are removed from the record, and why is that good?*</sub>
3. Bạn cần biết vòng lặp đã chọn thử lại hay hỏi lại sau một lỗi: đọc `record` hay `trace`?<br><sub>*You want to know whether the loop chose retry or ask after a failure: do you read `record` or `trace`?*</sub>

<details><summary>Đáp án / Answers</summary>

1. Vì `follow()` đăng ký trước khi `RunManager.start` phát `run_state: running`; người đăng ký muộn vào sau sự kiện đó (27 so với 26).<br><sub>*Because `follow()` registers before `RunManager.start` publishes `run_state: running`; the late subscriber joins after it (27 against 26).*</sub>
2. `ReplayMismatch`: "LLM call not in the record (the prompt differs)", trạng thái ERROR. Tốt vì phát lại không đoán câu trả lời; nó dừng và chỉ chỗ khác biệt.<br><sub>*`ReplayMismatch`: "LLM call not in the record (the prompt differs)", status ERROR. Good because replay does not guess an answer; it stops and shows the difference.*</sub>
3. `trace`: hàng `recovery` có trường `chose` (ví dụ `recover:retry`). Trong `record` chỉ có chuỗi sự kiện, bạn phải tự suy ra.<br><sub>*`trace`: the `recovery` row has a `chose` field (for example `recover:retry`). In `record` there is only the event sequence and you must infer it.*</sub>

</details>

## Phụ lục: tra trong code / Appendix: find it in the code

| Việc / Task | Tệp / File | Dòng / Lines |
|---|---|---|
| Phát và đăng ký sự kiện<br><sub>*Publish and subscribe*</sub> | [`interact/run_manager.py`](../../robot_agent/interact/run_manager.py#L338-L359) | 338-359 |
| `WS /ws/events` chỉ đọc<br><sub>*Read-only `WS /ws/events`*</sub> | [`api/event_stream.py`](../../robot_agent/api/event_stream.py#L18-L81) | 18-81 |
| Lược đồ sự kiện<br><sub>*Event schema*</sub> | [`api/events.py`](../../robot_agent/api/events.py#L120-L161) | 120-161 |
| Bản ghi một lần chạy<br><sub>*The run record*</sub> | [`observe/record.py`](../../robot_agent/observe/record.py#L111-L190) | 111-190 |
| Một đường gọi LLM<br><sub>*The one LLM call path*</sub> | [`observe/llm.py`](../../robot_agent/observe/llm.py#L65-L118) | 65-118 |
| Phát lại<br><sub>*Replay*</sub> | [`observe/replay.py`](../../robot_agent/observe/replay.py#L363-L493) | 363-493 |
| Option `trace`<br><sub>*Option `trace`*</sub> | [`options/trace.py`](../../robot_agent/options/trace.py#L143-L206) | 143-206 |
| Chạy lại các ví dụ<br><sub>*Re-run the examples*</sub> | [`tools/events_and_trace_demo.py`](tools/events_and_trace_demo.py) | `python docs/explain/tools/events_and_trace_demo.py` |

# `robot_agent`, quản lý lượt chạy: mỗi việc có một số hiệu, tạm dừng và dừng hẳn

# `robot_agent`, the run manager: every job has an id, and can be paused or stopped

Đọc từ trên xuống. Mỗi mục chỉ thêm **một** ý mới. Tên trong code chỉ xuất hiện sau khi ý đã được giải thích.

<sub>*Read from top to bottom. Each section adds only **one** new idea. A name from the code appears only after the idea is explained.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/run_manager_demo.py`](tools/run_manager_demo.py). Demo không dùng ROS, máy chủ API, máy chủ LLM hay mạng; "bộ điều hành" trong demo chỉ là một luồng (thread) làm các bước giả. Không đụng robot thật.

<sub>*Every result in this page comes from a **real run** of [`tools/run_manager_demo.py`](tools/run_manager_demo.py). The demo uses no ROS, no API server, no LLM server and no network; the "executive" in the demo is only a thread doing fake steps. No real robot was touched.*</sub>

| Mục / Section | Câu hỏi / Question |
|---|---|
| [1](#1-vấn-đề-một-nút-stop-bị-xóa--the-problem-a-stop-that-wiped-itself) | Vì sao cần số hiệu cho mỗi lượt chạy?<br><sub>*Why does each run need an id?*</sub> |
| [2](#2-bắt-đầu-một-lượt-chạy-và-chỉ-một--start-a-run-and-only-one) | Bắt đầu một lượt chạy là gì?<br><sub>*What does starting a run do?*</sub> |
| [3](#3-trạng-thái-của-lượt-chạy--the-state-of-a-run) | Lượt chạy đi qua những trạng thái nào?<br><sub>*Which states does a run pass through?*</sub> |
| [4](#4-tạm-dừng-và-dừng-chỉ-có-hiệu-lực-giữa-hai-bước--pause-and-stop-act-between-two-steps) | Tạm dừng và dừng có hiệu lực khi nào?<br><sub>*When do pause and stop take effect?*</sub> |
| [5](#5-ai-được-bấm-vai-trò--who-may-press-roles) | Ai được phép bấm?<br><sub>*Who may press?*</sub> |
| [6](#6-nút-stop-của-bảng-điều-khiển--the-dashboards-stop-button) | Nút Stop khác lệnh dừng một lượt chạy thế nào?<br><sub>*How is the Stop button different from cancelling one run?*</sub> |
| [7](#7-đọc-lại-một-lượt-chạy-runrecord--reading-a-run-back-the-runrecord) | Đọc lại chuyện đã xảy ra bằng cách nào?<br><sub>*How do I read back what happened?*</sub> |
| [8](#8-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Lượt chạy (run):** một lần robot thực hiện một yêu cầu, từ lúc nhận đến lúc xong. Mỗi robot chỉ có tối đa một lượt chạy đang hoạt động.<br><sub>*Run: one time the robot carries out one request, from receiving it to finishing it. A robot has at most one active run.*</sub>
- **Điểm hợp tác (cooperative point):** chỗ giữa hai bước mà chương trình tự hỏi "có ai bảo tạm dừng hoặc dừng không?". Không ai ngắt giữa chừng một bước.<br><sub>*Cooperative point: a place between two steps where the program asks itself "did somebody ask me to pause or stop?". Nobody interrupts a step in the middle.*</sub>
- **Bản ghi (RunRecord):** một tệp ghi lại mọi thứ của một lượt chạy, tên theo số hiệu của nó.<br><sub>*RunRecord: one file that keeps everything one run did, named after its id.*</sub>

## 1. Vấn đề: một nút Stop bị xóa / The problem: a Stop that wiped itself

Hãy tưởng tượng bạn bấm Stop vì robot đang đưa tay về phía cái cốc. Ngay lúc đó một lệnh khác (một client thứ hai, hoặc một kỹ năng chạy từ dòng lệnh) bắt đầu và **xóa cờ Stop**. Robot cứ thế đi tiếp.

<sub>*Imagine you press Stop because the robot is reaching toward a cup. At that moment another command (a second client, or a skill started from the command line) begins and **clears the Stop flag**. The robot just carries on.*</sub>

Trước đây đúng là như vậy: cờ hủy là một biến chung cho cả tiến trình, và mỗi lần vào một lượt chạy mới thì cờ bị xóa. Cách sửa là cho **mỗi lượt chạy một số hiệu và một cờ hủy riêng**. Lượt chạy mới có cờ sạch của nó, không động tới cờ của lượt cũ.

<sub>*It really was like that: the cancel flag was one variable for the whole process, and every new entry cleared it. The fix is to give **each run its own id and its own cancel flag**. A new run starts with a clean flag of its own and cannot touch the flag of an older run.*</sub>

🔗 **Mã nguồn / Code:** [mô tả "What changed" / the "What changed" text](../run_manager.md#L8-L12) ·
[docstring đầu tệp / the module docstring](../../robot_agent/interact/run_manager.py#L1-L28)

## 2. Bắt đầu một lượt chạy, và chỉ một / Start a run, and only one

Gọi `RunManager.start()` tạo một `Run` mới. Nó nhận một **số hiệu (`run_id`)** dạng `năm-tháng-ngày-giờ-phút-giây` rồi sáu ký tự ngẫu nhiên. Phần thời gian giúp sắp xếp, phần ngẫu nhiên giúp không trùng.

<sub>*Calling `RunManager.start()` creates a new `Run`. It gets a **`run_id`** made of the date and time followed by six random characters. The time part sorts well, the random part avoids clashes.*</sub>

**Dự đoán:** id khớp mẫu `YYYYmmdd-HHMMSS-xxxxxx`, trạng thái là `running`. Gọi `start()` lần hai khi lượt đầu còn hoạt động **không** tạo lượt mới mà trả về chính lượt đầu với `decision='busy'`.

<sub>*Prediction: the id matches `YYYYmmdd-HHMMSS-xxxxxx` and the state is `running`. A second `start()` while the first run is active does **not** create a run; it returns the first run with `decision='busy'`.*</sub>

**Kết quả** (`run_manager_demo.py`, ca 1): `(True, 'running', 'busy', True)`, đúng như dự đoán. Người gọi thứ hai trở thành người quan sát và gửi chữ của mình vào lượt đang chạy bằng `inject()`.

<sub>*Result (`run_manager_demo.py`, case 1): `(True, 'running', 'busy', True)`, as predicted. The second caller becomes an observer and sends its text into the running run with `inject()`.*</sub>

🔗 **Mã nguồn / Code:** [`_new_run_id`](../../robot_agent/interact/run_manager.py#L186-L188) ·
[`RunManager.start`](../../robot_agent/interact/run_manager.py#L407-L422) ·
[bảng các trường / the field table](../run_manager.md#L14-L31)

## 3. Trạng thái của lượt chạy / The state of a run

Một lượt chạy luôn ở đúng một trong năm trạng thái: `running` (đang chạy), `paused` (tạm dừng), `cancelling` (đang hủy), `done` (xong), `failed` (hỏng). Ba trạng thái đầu gọi là **đang hoạt động (active)**: robot đó chưa nhận được lượt mới.

<sub>*A run is always in exactly one of five states: `running`, `paused`, `cancelling`, `done`, `failed`. The first three are called **active**: that robot cannot take a new run yet.*</sub>

![The states of a run: start, running, paused, cancelling, done or failed](img/en/11_run_states.svg)

Hình chỉ vẽ đường chính. Hủy được từ cả `running` lẫn `paused`; `resume` đưa `paused` về `running`. `done` cũng là trạng thái cuối của một lượt bị hủy, với `outcome='aborted'`; `failed` chỉ dành cho lượt tự lỗi.

<sub>*The figure draws the main road only. Cancel works from `running` and from `paused`; `resume` takes `paused` back to `running`. `done` is also the end state of a cancelled run, with `outcome='aborted'`; `failed` is only for a run that failed by itself.*</sub>

Mỗi lần trạng thái đổi, lượt chạy **phát một sự kiện** `run_state`. Bảng điều khiển và bản ghi (mục 7) chỉ việc nghe các sự kiện này.

<sub>*Each time the state changes the run **publishes an event** `run_state`. The dashboard and the record (section 7) simply listen to these events.*</sub>

🔗 **Mã nguồn / Code:** [`RunState`, `ACTIVE_STATES`](../../robot_agent/interact/run_manager.py#L48-L56) ·
[`Run`: trạng thái, cờ hủy / state and cancel flag](../../robot_agent/interact/run_manager.py#L191-L240) ·
[`finish`](../../robot_agent/interact/run_manager.py#L432-L453)

## 4. Tạm dừng và dừng chỉ có hiệu lực giữa hai bước / Pause and stop act between two steps

Một kỹ năng đang đưa tay robot ra không thể bị "đóng băng" giữa chừng một cách an toàn. Vì vậy `pause` chỉ **đặt một cờ**. Bộ điều hành (executive, vòng lặp chạy các bước) tự nhìn cờ ở **điểm hợp tác** giữa hai bước.

<sub>*A skill that is moving the robot's arm cannot safely be "frozen" in the middle. So `pause` only **sets a flag**. The executive (the loop that runs the steps) looks at the flag itself at a **cooperative point** between two steps.*</sub>

![What the executive does between two steps: pause_point, check_cancel, take_pending](img/en/11_step_boundary.svg)

- `pause_point()` chặn lại khi lượt chạy đang `paused`. Khi được `resume`, nó gọi một hàm của vòng lặp để **nhìn lại thế giới** (thế giới có thể đã đổi trong lúc dừng).<br><sub>*`pause_point()` blocks while the run is `paused`. When `resume` comes, it calls a hook of the loop to **look at the world again** (the world may have changed during the pause).*</sub>
- `check_cancel()` ném `RunCancelled` nếu đã có lệnh dừng.<br><sub>*`check_cancel()` raises `RunCancelled` when a stop was requested.*</sub>
- Riêng **dừng** còn làm thêm một việc ngay lập tức: hủy các mục tiêu ROS đang chạy, không đợi hết bước.<br><sub>*A **stop** also does one more thing at once: it cancels the ROS goals in flight, without waiting for the step to end.*</sub>

**Dự đoán** (bộ điều hành giả làm một bước mỗi 20 ms): sau `pause`, số bước ghi được không tăng nữa; sau `resume`, hàm "nhìn lại" được gọi đúng **một** lần và các bước chạy tiếp; `cancel` khi đang chạy làm bộ điều hành ném `RunCancelled`, lượt chạy kết thúc `done` với `outcome='aborted'`; `cancel` khi đang `paused` **đánh thức** bộ điều hành.

<sub>*Prediction (the fake executive does one step every 20 ms): after `pause` the number of recorded steps stops growing; after `resume` the "look again" hook is called exactly **once** and the steps go on; `cancel` while running makes the executive raise `RunCancelled` and the run ends `done` with `outcome='aborted'`; `cancel` while `paused` **wakes** the executive.*</sub>

**Kết quả** (ca 2a, 2b, 4, 5): cả bốn đúng như dự đoán, ví dụ ca 4 cho `('cancelled', 'RunCancelled', 'done', 'aborted')`. Lưu ý: lần chạy đầu của ca 7 (mục 7) thì **dự đoán sai**, xem ở đó.

<sub>*Result (cases 2a, 2b, 4, 5): all four as predicted, for example case 4 gives `('cancelled', 'RunCancelled', 'done', 'aborted')`. Note: the first run of case 7 (section 7) was **predicted wrong**, see there.*</sub>

🔗 **Mã nguồn / Code:** [`Run.check_cancel`, `wait_if_paused`](../../robot_agent/interact/run_manager.py#L243-L254) ·
[`_cancel_now`, `_pause_now`, `_resume_now`](../../robot_agent/interact/run_manager.py#L257-L282) ·
[`pause_point`, `check_cancel`](../../robot_agent/core/run_control.py#L194-L231) ·
[`_on_run_cancel`](../../robot_agent/core/run_control.py#L70-L76)

## 5. Ai được bấm: vai trò / Who may press: roles

Ba vai trò xếp theo bậc: `owner` > `member` > `guest`. Người có bậc **thấp hơn** người đã bắt đầu lượt chạy không được hủy, tạm dừng, tiếp tục hay trả lời thay. Họ nhận `action='refused'` kèm lý do, và một sự kiện `run_refused` được ghi vào lượt chạy để chủ thấy ai đã thử.

<sub>*Three roles are ranked: `owner` > `member` > `guest`. Someone ranked **lower** than whoever started the run cannot cancel, pause, resume or answer for it. They get `action='refused'` with a reason, and a `run_refused` event is written on the run so the owner can see who tried.*</sub>

**Dự đoán:** một `guest` hủy lượt của một `member` bị từ chối; lượt vẫn `running`; có đúng một sự kiện `run_refused`.

<sub>*Prediction: a `guest` cancelling a `member`'s run is refused; the run stays `running`; there is exactly one `run_refused` event.*</sub>

**Kết quả** (ca 3): `('refused', True, 1)`, đúng. Một yêu cầu **không ghi vai trò** được tính là `owner`, để các client cũ vẫn chạy như trước.

<sub>*Result (case 3): `('refused', True, 1)`, correct. A request **without a role** counts as `owner`, so old clients keep working as before.*</sub>

🔗 **Mã nguồn / Code:** [`Role`](../../robot_agent/interact/run_manager.py#L59-L78) ·
[`_outranks`](../../robot_agent/interact/run_manager.py#L374-L379) ·
[`_control`, `cancel`, `pause`, `resume`](../../robot_agent/interact/run_manager.py#L502-L545) ·
[phần "Roles" / the "Roles" part](../run_manager.md#L214-L220)

## 6. Nút Stop của bảng điều khiển / The dashboard's Stop button

Các hàm cũ trong `run_control` (`begin_run`, `request_cancel`, `cancel_requested`) **giữ nguyên tên**, nhưng giờ chúng tác động lên *lượt chạy hiện tại*. `request_cancel()` (nút Stop, `/agent/cancel`, một client biến mất) hủy lượt đang hoạt động **không kiểm vai trò** rồi dừng robot, và trả `{ok, cancelled, errors, ...}`.

<sub>*The old functions in `run_control` (`begin_run`, `request_cancel`, `cancel_requested`) **keep their names**, but now they act on the *current run*. `request_cancel()` (the Stop button, `/agent/cancel`, a client going away) cancels the active run **without a role check**, then stops the robot, and returns `{ok, cancelled, errors, ...}`.*</sub>

`begin_run()` là cổng vào của mọi lần thực thi. Nó **không còn xóa** cờ của một lượt đang bị hủy. Nếu việc đang chạy lúc bấm Stop chưa kết thúc, nó trả `False` và lệnh mới bị từ chối.

<sub>*`begin_run()` is the entry gate of every execution. It **no longer clears** the flag of a run that is being cancelled. If the work that was running when Stop was pressed has not ended, it returns `False` and the new command is refused.*</sub>

**Dự đoán:** gọi `request_cancel()` khi có một lượt và không có robot: `ok=True`, trả đúng `run_id`, lượt sang `cancelling`. Sau đó (không có việc nào còn chạy dở) `begin_run()` trả `True`.

<sub>*Prediction: calling `request_cancel()` with one run and no robot gives `ok=True`, returns the right `run_id`, and the run goes to `cancelling`. Afterwards (no work in flight) `begin_run()` returns `True`.*</sub>

**Kết quả** (ca 8, 8b): `(True, '<run_id>', 'cancelling')` và `True`, đúng. **Chưa chạy:** nhánh `begin_run()` trả `False` vì việc dở dang (`stopped_work`), vì cần robot hoặc kỹ năng thật.

<sub>*Result (cases 8, 8b): `(True, '<run_id>', 'cancelling')` and `True`, as predicted. **Not run:** the branch where `begin_run()` returns `False` because of unfinished work (`stopped_work`), since that needs a real robot or skill.*</sub>

🔗 **Mã nguồn / Code:** [`begin_run`](../../robot_agent/core/run_control.py#L245-L289) ·
[`request_cancel`](../../robot_agent/core/run_control.py#L310-L338) ·
[phần "After a Stop" / the "After a Stop" part](../run_manager.md#L69-L92)

## 7. Đọc lại một lượt chạy: RunRecord / Reading a run back: the RunRecord

Mỗi lượt chạy mở một **bản ghi**: tệp `record.jsonl`, mỗi dòng một JSON `{"seq", "t", "kind", ...}`, nằm trong thư mục tên theo `run_id`. Bản ghi được mở bởi móc `on_start` của người điều hành và đóng bởi `on_finish`, nên bộ điều hành không phải nhớ gì. Một bản ghi lỗi **không bao giờ** làm hỏng lượt chạy.

<sub>*Each run opens a **record**: a `record.jsonl` file, one JSON per line `{"seq", "t", "kind", ...}`, in a folder named after the `run_id`. The record is opened by the manager's `on_start` hook and closed by `on_finish`, so the executive remembers nothing. A broken record **never** breaks the run.*</sub>

**Dự đoán:** bản ghi của lượt ở mục 4 bắt đầu bằng `header`, có các dòng `event` (mỗi sự kiện `run_state` một dòng) và một dòng `user` (lần `guest` bị từ chối), rồi `end`.

<sub>*Prediction: the record of the run in section 4 starts with `header`, has `event` rows (one per `run_state` event) and one `user` row (the refused `guest`), then `end`.*</sub>

**Kết quả** (ca 7): thứ tự thật là

<sub>*Result (case 7): the real order is*</sub>

```text
header, event, event, event, event, user, event, event, health, end, snapshot
states: running, paused(pause), running(resume), cancelling(cancel), done
```

**Dự đoán sai một nửa:** tôi đã đoán dòng cuối là `end`, nhưng sau `end` còn một dòng `snapshot` (tiêu đề cộng số đo). Phần còn lại đúng. Ngoài ra, ban đầu có lần chạy **mất** `health`/`end`; nguyên nhân thật nằm ở mục "Chỗ thực tế khác ý tưởng" bên dưới.

<sub>*The prediction was half wrong: I guessed the last row is `end`, but after `end` comes one `snapshot` row (the header plus the metrics). The rest was right. Also, at first some runs **lost** the `health`/`end` rows; the real cause is in the section "Where reality does not match the idea" below.*</sub>

🔗 **Mã nguồn / Code:** [`RunRecord`, `on_event`](../../robot_agent/observe/record.py#L111-L192) ·
[`open_record`, `on_run_start`, `on_run_finish`, `close_record`](../../robot_agent/observe/record.py#L375-L434) ·
[`manager()` nối các móc / hooks the record in](../../robot_agent/core/run_control.py#L49-L67)

## Chỗ thực tế khác ý tưởng / Where reality does not match the idea

- **Mất dòng `end` khi `numpy` được nạp lần đầu trong luồng.** `_to_jsonable` đọc `sys.modules.get('numpy')`; nếu một luồng khác đang nạp `numpy` dở dang, nó thấy mô-đun "nửa vời" và ném `AttributeError`. Móc `on_finish` nuốt lỗi, nên bản ghi **âm thầm thiếu** `health` và `end` (và không có `metrics.jsonl`). Trong demo, trước khi thêm dòng `import numpy` ở đầu, khoảng 5 trong 6 lần chạy mất các dòng này (không đo chính xác). Với `import numpy` trước, 10/10 ca khớp trong hai lần chạy liền. Trong dịch vụ thật, `numpy` thường được nạp từ lúc khởi động, nên chỉ là rủi ro hẹp; tôi **không** sửa code.<br><sub>*The `end` row is lost when `numpy` is first imported inside a thread. `_to_jsonable` reads `sys.modules.get('numpy')`; if another thread is halfway through importing `numpy`, it sees a half-built module and raises `AttributeError`. The `on_finish` hook swallows the error, so the record **silently lacks** `health` and `end` (and no `metrics.jsonl` line). In the demo, before the `import numpy` line was added at the top, about 5 of 6 runs lost these rows (not measured exactly). With `import numpy` first, all 10 cases matched in two runs in a row. In the real service `numpy` is usually imported at start-up, so the risk is narrow; I did **not** change the code.*</sub>
- **Một lượt bị hủy mà bộ điều hành không gọi `finish()` thì kẹt ở `cancelling`.** Vì `cancelling` là trạng thái hoạt động, `start()` trả `busy` mãi. Đây là suy ra từ đọc code ([`start`](../../robot_agent/interact/run_manager.py#L407-L422)), **chưa chạy**.<br><sub>*A cancelled run whose executive never calls `finish()` stays in `cancelling`. Because `cancelling` is an active state, `start()` keeps answering `busy`. This is reasoned from reading the code, **not run**.*</sub>
- **Tạm dừng chậm bằng độ dài một bước.** Cờ chỉ được nhìn giữa hai bước, nên một kỹ năng dài vẫn chạy hết trước khi `pause` có hiệu lực. Đây là thiết kế đã ghi trong [docs](../run_manager.md#L47-L52), không phải lỗi, nhưng người dùng có thể ngạc nhiên.<br><sub>*Pause is as slow as one step is long. The flag is only looked at between two steps, so a long skill still runs to its end before `pause` takes effect. This is the documented design ([docs](../run_manager.md#L47-L52)), not a bug, but a user may be surprised.*</sub>
- **Tiếng ồn khi chạy demo:** dòng `teleop stop_all: No active AgentState ...` in ra nhiều lần vì không có `AgentState`. Đây là in tạm của đường dừng "cố gắng hết sức", không ảnh hưởng kết quả.<br><sub>*Noise when running the demo: the line `teleop stop_all: No active AgentState ...` is printed several times because there is no `AgentState`. It comes from the best-effort stop path and does not change any result.*</sub>

## Chưa kiểm tra / Not checked

- Chưa chạy với robot thật, ROS, `/ws/agent` hay `GET /runs`; demo gọi thẳng `RunManager` và `run_control`.<br><sub>*Not run with a real robot, ROS, `/ws/agent` or `GET /runs`; the demo calls `RunManager` and `run_control` directly.*</sub>
- Chưa chạy `IntentRouter` (nhận "dừng"/"tạm dừng" bằng chữ), `inject()` với `MODIFY/ADD/DROP/NEW`, ngăn xếp tác vụ (`suspend`/`resume_task`) và `stopped_work`.<br><sub>*Not run: `IntentRouter` (recognising "stop"/"pause" in words), `inject()` with `MODIFY/ADD/DROP/NEW`, the task stack (`suspend`/`resume_task`) and `stopped_work`.*</sub>
- Thời gian trong demo (20 ms mỗi bước, vài lần ngủ 0,1 s) là thời gian thật của máy này; không đo độ trễ của một lệnh dừng.<br><sub>*The timings in the demo (20 ms per step, a few 0.1 s sleeps) are real wall-clock on this machine; the latency of a stop was not measured.*</sub>
- Chưa có người mới đọc thử (newcomer read not done).<br><sub>*No newcomer read yet (newcomer read not done).*</sub>

## 8. Nhìn lại / Looking back

- Mỗi lượt chạy có **số hiệu và cờ hủy riêng**; lượt mới không xóa được Stop của lượt cũ.<br><sub>*Each run has its **own id and cancel flag**; a new run cannot wipe the Stop of an old one.*</sub>
- Mỗi robot chỉ một lượt hoạt động; `start()` lần hai trả `busy` và người gọi chuyển sang quan sát.<br><sub>*One active run per robot; a second `start()` answers `busy` and the caller becomes an observer.*</sub>
- Tạm dừng và dừng được **kiểm giữa hai bước**; dừng còn hủy ngay các mục tiêu ROS đang chạy.<br><sub>*Pause and stop are **checked between steps**; a stop also cancels the ROS goals in flight at once.*</sub>
- Bậc vai trò quyết định ai được động vào lượt của ai; nút Stop của bảng điều khiển thì không kiểm vai trò.<br><sub>*Role rank decides who may touch whose run; the dashboard's Stop button does not check roles.*</sub>
- Bản ghi `record.jsonl` đặt tên theo `run_id` kể lại cả lượt chạy.<br><sub>*The `record.jsonl` named after the `run_id` tells the whole run back.*</sub>

### Tự hỏi / Ask yourself

1. Bạn bấm Stop, rồi một client khác gọi `start()` ngay sau đó. Lượt mới có chạy không?<br><sub>*You press Stop, then another client calls `start()` right after. Does the new run start?*</sub>
2. Vì sao `pause` không dừng ngay một kỹ năng đang đưa tay robot?<br><sub>*Why does `pause` not stop a skill that is moving the robot's arm at once?*</sub>
3. Một `guest` gõ "stop" vào lượt chạy do `member` bắt đầu. Điều gì xảy ra, và ai biết?<br><sub>*A `guest` types "stop" into a run started by a `member`. What happens, and who knows?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Phụ thuộc: nếu lượt cũ chưa gọi `finish()` thì lượt cũ vẫn ở `cancelling` (trạng thái hoạt động), nên `start()` trả `busy`. Khi lượt cũ kết thúc thì lượt mới mới bắt đầu được. Ngoài ra `begin_run()` từ chối nếu việc đang chạy lúc bấm Stop chưa xong.<br><sub>*It depends: if the old run has not called `finish()` it is still `cancelling` (an active state), so `start()` answers `busy`. Only after the old run ends can a new one start. Also `begin_run()` refuses while the work that was running at the Stop has not ended.*</sub>
2. Cờ chỉ được nhìn ở điểm hợp tác giữa hai bước; đóng băng giữa chừng một chuyển động là không an toàn. Muốn dừng ngay phải dùng **hủy**, hủy cả các mục tiêu ROS đang chạy.<br><sub>*The flag is only looked at at the cooperative point between two steps; freezing in the middle of a motion is unsafe. To stop at once use **cancel**, which also cancels the ROS goals in flight.*</sub>
3. Lệnh bị từ chối (`action='refused'`, lý do ghi rõ người bắt đầu và vai trò), lượt vẫn `running`, và một sự kiện `run_refused` được ghi vào lượt (và vào bản ghi, dòng `user`), nên chủ biết ai đã thử. Nút Stop của bảng điều khiển thì khác: không kiểm vai trò.<br><sub>*The command is refused (`action='refused'`, with the starter and the role in the reason), the run stays `running`, and a `run_refused` event is written on the run (and as a `user` row in the record), so the owner knows who tried. The dashboard Stop button is different: it does not check roles.*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp và dòng / File and lines | Nội dung / What |
|---|---|
| [`interact/run_manager.py`](../../robot_agent/interact/run_manager.py#L191-L371) | `Run`: trạng thái, cờ, điểm hợp tác, sự kiện<br><sub>*`Run`: state, flags, cooperative points, events*</sub> |
| [`interact/run_manager.py`](../../robot_agent/interact/run_manager.py#L382-L545) | `RunManager`: `start`, `finish`, `cancel`, `pause`, `resume`<br><sub>*`RunManager`: `start`, `finish`, `cancel`, `pause`, `resume`*</sub> |
| [`core/run_control.py`](../../robot_agent/core/run_control.py#L157-L231) | `current_run`, `cancel_requested`, `pause_point`, `check_cancel`<br><sub>*`current_run`, `cancel_requested`, `pause_point`, `check_cancel`*</sub> |
| [`core/run_control.py`](../../robot_agent/core/run_control.py#L245-L361) | `begin_run`, `request_cancel`, `_stop_robot`<br><sub>*`begin_run`, `request_cancel`, `_stop_robot`*</sub> |
| [`observe/record.py`](../../robot_agent/observe/record.py#L375-L434) | Mở và đóng `RunRecord`<br><sub>*Opening and closing the `RunRecord`*</sub> |
| [`docs/run_manager.md`](../run_manager.md#L1-L240) | Tài liệu gốc của lõi<br><sub>*The core's own reference doc*</sub> |
| [`tools/run_manager_demo.py`](tools/run_manager_demo.py) | Demo đã chạy cho bài này<br><sub>*The demo run for this page*</sub> |
| [`tools/diagrams_run_manager.py`](tools/diagrams_run_manager.py) | Vẽ hai hình<br><sub>*Draws the two figures*</sub> |

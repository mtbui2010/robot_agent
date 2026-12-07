# Một câu lệnh đi từ đầu đến cuối: api, interact, core, robot giả

# One command end to end: api, interact, core, fake robot

Bạn gõ một câu: "Bring the apple from the desk to the dining table." Trang này đi theo **đúng câu đó** qua bốn tầng của `robot_agent`, và in ra từng bước. Mỗi bước chỉ thêm **một** ý mới.

<sub>*You type one sentence: "Bring the apple from the desk to the dining table." This page follows **that exact sentence** through the four layers of `robot_agent` and prints every step. Each step adds only **one** new idea.*</sub>

Mọi dòng in ra là **kết quả chạy thật** của [`tools/one_command_demo.py`](tools/one_command_demo.py). Demo không cần ROS, máy chủ FastAPI, máy chủ LLM hay mạng (luật 6 của repo). Đoạn cuối trang nói rõ phần nào **chưa** chạy.

<sub>*Every printed line is a **real run** of [`tools/one_command_demo.py`](tools/one_command_demo.py). The demo needs no ROS, no FastAPI server, no LLM server and no network (repo rule 6). The end of the page says what was **not** run.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Lượt chạy (run):** một lần robot thực hiện một yêu cầu, có một mã `run_id` riêng. Robot chỉ có **một** lượt chạy đang hoạt động cùng lúc.<br><sub>*Run: one time the robot carries out one request, with its own `run_id`. A robot has only **one** active run at a time.*</sub>
- **Sự kiện (event):** một dict nhỏ kể điều vừa xảy ra, ví dụ `step_start` hay `done`. Cả lượt chạy chỉ là một dòng sự kiện nối nhau.<br><sub>*Event: a small dict that says what just happened, for example `step_start` or `done`. The whole run is just a stream of events.*</sub>
- **Kỹ năng (skill):** một việc robot làm được, ví dụ `move`, `find`, `pick`, `place`. Mỗi bước của kế hoạch gọi đúng một kỹ năng.<br><sub>*Skill: one thing the robot can do, for example `move`, `find`, `pick`, `place`. Each plan step calls exactly one skill.*</sub>

## 1. Ý tưởng: năm chặng, mỗi chặng một việc / The idea: five stops, one job each

Vấn đề: nếu mọi thứ nằm trong một hàm to, không ai biết lệnh hỏng ở đâu. Vì vậy câu lệnh đi qua từng tầng, và mỗi tầng chỉ trả lời **một** câu hỏi.

<sub>*The problem: if everything sits in one big function, nobody knows where a command broke. So the command passes layer by layer, and each layer answers **one** question.*</sub>

![The five stops of one command: api, interact, core, skills, fake robot](img/en/02_one_command.svg)

Tầng `api` hỏi "đây có phải lượt chạy mới không?". Tầng `interact` giữ lượt chạy và mã của nó. Tầng `core` hiểu, lập kế hoạch, kiểm tra và thực hiện. Cuối cùng kỹ năng gọi robot. Hướng phụ thuộc chỉ đi một chiều: `contract` ← `model` ← `plan` / `execute` ← `interact` ← `api` (luật 2 của repo).

<sub>*The `api` layer asks "is this a new run?". The `interact` layer keeps the run and its id. The `core` layer understands, plans, checks and executes. At the end a skill calls the robot. Dependencies point one way only: `contract` <- `model` <- `plan` / `execute` <- `interact` <- `api` (repo rule 2).*</sub>

Robot giả có hai nửa. [`tests/fakebot/`](../../tests/fakebot/configs/adapter.py) là **gói robot** (manifest và tên kỹ năng): phần lõi đọc nó như đọc một robot thật. [`tests/fakes.py`](../../tests/fakes.py) có `FakeRobot`: ngôi nhà tượng trưng, ghi lại mọi lần gọi kỹ năng.

<sub>*The fake robot has two halves. [`tests/fakebot/`](../../tests/fakebot/configs/adapter.py) is the **robot package** (manifest and skill names): the core reads it as it would read a real robot. [`tests/fakes.py`](../../tests/fakes.py) holds `FakeRobot`: a symbolic house that records every skill call.*</sub>

🔗 **Mã nguồn / Code:** [`agent_ws`, the real socket handler](../../robot_agent/api/agent.py#L442-L527) ·
[`tests/fakes.py`, `FakeRobot`](../../tests/fakes.py#L91-L98) · [`fakebot` adapter](../../tests/fakebot/configs/adapter.py#L1-L34)

## 2. Chặng 1, api: đây có phải lượt chạy mới không? / Stop 1, api: is this a new run?

Tin nhắn đầu của `/ws/agent` chỉ có `{"prompt": ...}`. Hàm `decide` nhìn vào nó và vào các lượt chạy hiện có, rồi trả về một **loại (kind)**: `start`, `observe`, `attach`, `answer` hoặc `empty`.

<sub>*The first message of `/ws/agent` is just `{"prompt": ...}`. The function `decide` looks at it and at the runs that exist, and returns a **kind**: `start`, `observe`, `attach`, `answer` or `empty`.*</sub>

**Dự đoán trước khi chạy:** chưa có lượt chạy nào, nên `decide` trả `start`; khi lượt chạy đang hoạt động, một khách thứ hai gửi lời nhắc sẽ chỉ được **xem** (`observe`), và nếu họ gửi `busy: "refuse"` thì bị từ chối.

<sub>*Prediction before the run: no run exists, so `decide` returns `start`; while the run is active, a second client that sends a prompt is only allowed to **watch** (`observe`), and with `busy: "refuse"` it is refused.*</sub>

```text
[api     ] first message: {'prompt': 'Bring the apple from the desk to the dining table.'}
[api     ] with_goals -> prompt kept, options=None
[api     ] decide -> kind='start', message=None, started=True
[api     ] a second client sends a prompt while the run is active -> kind='observe' (it watches, its text goes in as an event)
[api     ] same with busy='refuse' -> kind='answer', message={'event': 'refused', 'reason': 'busy', 'run_id': '20261207-112441-c8719a'}
```

Dự đoán đúng. (Bốn dòng nhỏ của demo in theo thứ tự khác với thứ tự thật trong socket: ở đó `decide` chạy **một lần**, ở đây ta gọi thêm hai lần để xem hai nhánh phụ.)

<sub>*The prediction was right. (The demo prints in a different order than the real socket: there `decide` runs **once**; here we call it two more times to see the two side branches.)*</sub>

🔗 **Mã nguồn / Code:** [`with_goals`](../../robot_agent/api/run_start.py#L21-L33) · [`decide`](../../robot_agent/api/run_start.py#L64-L95) · [`begin`, called by the socket](../../robot_agent/api/agent.py#L473)

## 3. Chặng 2, interact: lượt chạy có mã và trạng thái / Stop 2, interact: the run gets an id and a state

`decide` gọi `RunManager.start`. Hàm này tạo một `Run` với `run_id` (dạng ngày-giờ cộng mã ngẫu nhiên), đặt nó là lượt chạy **đang hoạt động** của robot, rồi phát sự kiện `run_state`. Nếu đã có lượt chạy hoạt động, nó không tạo thêm mà trả `started=False`.

<sub>*`decide` calls `RunManager.start`. It creates a `Run` with a `run_id` (date-time plus a random suffix), makes it the robot's **active** run, and publishes a `run_state` event. If a run is already active it creates nothing and returns `started=False`.*</sub>

```text
[interact] RunManager.start -> run_id=20261207-..., state=running, goal='Bring the apple from the desk to the dining table.'
[interact] active run of the robot: True; a second start would answer busy
[interact] second start -> started=False, decision='busy'
```

Mọi sự kiện sau này đi qua `Run.publish`. Hàm này gắn `run_id` vào sự kiện, giữ lại (tối đa 1000), và chuyển cho những ai đang theo dõi. Nhờ vậy dashboard và `GET /runs/{id}` thấy cùng một dòng sự kiện với client.

<sub>*Every later event goes through `Run.publish`. It stamps the `run_id` on the event, keeps it (at most 1000), and hands it to whoever subscribed. That is why the dashboard and `GET /runs/{id}` see the same stream as the client.*</sub>

🔗 **Mã nguồn / Code:** [`RunManager.start`](../../robot_agent/interact/run_manager.py#L407-L430) · [`Run.publish`](../../robot_agent/interact/run_manager.py#L346-L359) · [docs/run_manager.md](../run_manager.md)

## 4. Chặng 3, core: hiểu, lập kế hoạch, kiểm tra, thực hiện / Stop 3, core: understand, plan, check, execute

Trong socket, `agent_ws` lấy `current().ua` rồi chạy `ua.run(...)`, và `UnifiedAgent.run` chọn vòng lặp `AssistLoop`. Demo bỏ hai lớp keo này và gọi thẳng `AssistLoop.run_blocking`, vì đó là nơi công việc thật nằm. Nó là một bộ sinh (generator): mỗi lần `yield` là một sự kiện.

<sub>*In the socket, `agent_ws` takes `current().ua` and runs `ua.run(...)`, and `UnifiedAgent.run` picks the `AssistLoop`. The demo skips these two glue layers and calls `AssistLoop.run_blocking` directly, because that is where the real work is. It is a generator: every `yield` is one event.*</sub>

Vòng lặp có bốn pha, theo đúng thứ tự trong `_run_blocking`: **hiểu** câu (một lời gọi LLM, ở đây là LLM giả trả sẵn mục tiêu), **lập kế hoạch** (bộ lập kế hoạch giả trả năm bước, rồi bộ kiểm tra đóng dấu), **thực hiện** từng bước, và **kiểm tra cuối** xem mục tiêu có thật sự đúng.

<sub>*The loop has four phases, in the order of `_run_blocking`: **understand** the sentence (one LLM call; here a fake LLM returns the goal), **plan** (a fake planner returns five steps, then the checker certifies them), **execute** each step, and a **final check** that the goal really holds.*</sub>

**Dự đoán:** năm bước kế hoạch thành năm sự kiện `step_start` và năm lần gọi robot.

<sub>*Prediction: five plan steps become five `step_start` events and five robot calls.*</sub>

```text
[core    ] robot package the loop loaded: RobotView(NamemapAdapter(fakebot.configs.sage_namemap, robot='fakebot')), manifest robot='fakebot'
[core    ] task_start carries run_id=20261207-..., same as the RunManager's: True
[core    ] task_start {}
[core    ] reconcile {}
[core    ] status {"msg": "Understanding the task..."}
[core    ] understand {"status": "clear"}
[core    ] status {"msg": "Generating task plan..."}
[core    ] gate {"problems": []}
[core    ] plan {}
```

Hai điều đáng nhìn. Gói robot mà vòng lặp nạp thật sự là `fakebot`. Và `task_start` mang **đúng** `run_id` của RunManager, vì `begin_run` đã gắn luồng này vào lượt chạy đang hoạt động trước khi vòng lặp mở sổ.

<sub>*Two things are worth a look. The robot package the loop loaded really is `fakebot`. And `task_start` carries the **same** `run_id` as the RunManager, because `begin_run` bound this thread to the active run before the loop opened its record.*</sub>

🔗 **Mã nguồn / Code:** [`AssistLoop._run_blocking`, the four phases](../../robot_agent/core/planning/assist_loop.py#L358-L399) · [`run_control.begin_run`](../../robot_agent/core/run_control.py#L245-L262) · [`_manager_run_id`](../../robot_agent/core/planning/loop.py#L186-L191)

## 5. Chặng 4 và 5: từng bước là một lần gọi kỹ năng / Stops 4 and 5: every step is one skill call

Pha thực hiện lấy từng bước, phát `step_start`, rồi gọi `run_skill`. Đó là **nơi duy nhất** chuẩn hóa kết quả của một kỹ năng thành `SkillResult` (luật 11). `run_skill` gọi `registry.execute`; trong demo registry này bọc `FakeRobot`, nên không có gì chạm tới phần cứng.

<sub>*The execute phase takes each step, publishes `step_start`, then calls `run_skill`. That is the **one place** that turns a skill's answer into a `SkillResult` (rule 11). `run_skill` calls `registry.execute`; in the demo this registry wraps `FakeRobot`, so nothing touches hardware.*</sub>

```text
[core    ] step_start {"skill": "move", "action": "MoveTo", "object": "desk@study room"}
[core    ] step_verify {}
[core    ] step_done {"status": "success"}
[robot   ] 1 skill call(s) so far, last: ('move', 'desk@study room')
[core    ] step_start {"skill": "find", "action": "Find", "object": "apple"}
[robot   ] 2 skill call(s) so far, last: ('find', 'apple')
[core    ] step_start {"skill": "pick", "action": "Pick", "object": "apple"}
[robot   ] 3 skill call(s) so far, last: ('pick', 'apple')
[core    ] step_start {"skill": "move", "action": "MoveTo", "object": "dining table@kitchen"}
[robot   ] 4 skill call(s) so far, last: ('move', 'dining table@kitchen')
[core    ] step_start {"skill": "place", "action": "Place", "object": "dining table@kitchen"}
[robot   ] 5 skill call(s) so far, last: ('place', 'dining table@kitchen')
[core    ] status {"msg": "Checking the goals..."}
[core    ] goal_check {"ok": true}
[core    ] done {"status": "success", "msg": ""}
[robot   ] trace (skill, argument): [('move', 'desk@study room'), ('find', 'apple'), ('pick', 'apple'), ('move', 'dining table@kitchen'), ('place', 'dining table@kitchen'), ('find', 'apple')]
[robot   ] apple is now at: 'dining table@kitchen'; holding: None
```

(Để ngắn, trang bỏ các dòng `step_verify` và `step_done` lặp lại của bốn bước sau; file đầy đủ ở phần chạy lại.)

<sub>*(To stay short, the page drops the repeated `step_verify` and `step_done` lines of the last four steps; the full output is in the re-run section.)*</sub>

**Dự đoán sai một chỗ:** tôi đoán năm lần gọi robot, nhưng nhật ký robot có **sáu** lần. Lần thứ sáu là `find apple` sau khi `place` xong. Đây là luật "chỉ xong khi quan sát thấy": vòng lặp nhìn lại quả táo ở bàn ăn trước khi nói `goal_check ok`. Sự kiện `step_done` chỉ có năm.

<sub>*The prediction was wrong in one place: I guessed five robot calls, but the robot's trace has **six**. The sixth is `find apple` after the `place` finished. This is the rule "done only when seen": the loop looks at the apple on the dining table before it says `goal_check ok`. There are only five `step_done` events.*</sub>

🔗 **Mã nguồn / Code:** [`_run_step` calls `run_skill`](../../robot_agent/core/planning/phases/execute.py#L262-L267) · [`run_skill`](../../robot_agent/core/planning/robot.py#L317-L340) · [`FakeRobot.execute`](../../tests/fakes.py#L145-L150) · [`FakeSkillRegistry`](../../tests/fakes.py#L249-L256)

## 6. Trong lúc chạy: có người nói thêm / While it runs: somebody says something

Giữa chừng, người thứ hai (`bob`, vai trò thành viên) hỏi "how is it going?". Lời này không đi vào bộ lập kế hoạch. `RunManager.inject` cho **bộ định tuyến ý định (intent router)** phân loại; từ khóa dừng hay tạm dừng được nhận **không qua LLM**. Ở đây câu được xếp là `status`, và trả về trạng thái của lượt chạy mà không đổi gì.

<sub>*In the middle, a second person (`bob`, role member) asks "how is it going?". The words do not go to the planner. `RunManager.inject` lets the **intent router** classify them; stop and pause keywords are recognised **without an LLM**. Here the sentence is classified as `status` and the run's state comes back, nothing changes.*</sub>

```text
[interact] inject 'how is it going?' -> action='status', intent='status'
```

🔗 **Mã nguồn / Code:** [`RunManager.inject`](../../robot_agent/interact/run_manager.py#L565-L605) · [`intent_router.py`](../../robot_agent/interact/intent_router.py#L1-L20)

## 7. Kết thúc: đóng lượt chạy / The end: closing the run

Khi `done` đến, socket gọi `RunManager.finish` trong khối `finally`. Lượt chạy sang `done`, robot không còn lượt chạy hoạt động, nên câu lệnh tiếp theo lại có thể `start`.

<sub>*When `done` arrives, the socket calls `RunManager.finish` in its `finally` block. The run becomes `done`, the robot has no active run, so the next command can `start` again.*</sub>

```text
[interact] finish -> state=done, outcome='success', active now: None
[interact] the run kept 28 events; every one carries run_id: True
```

28 sự kiện gồm: `run_state` lúc bắt đầu, `run_input` của câu hỏi chen ngang, 25 sự kiện của vòng lặp và `run_state` lúc kết thúc. (Đếm theo lần chạy này, một robot nhà giả, một mục tiêu, không có lỗi.)

<sub>*The 28 events are: the starting `run_state`, the `run_input` of the interrupting question, 25 events of the loop and the closing `run_state`. (Counted for this one run: a fake house, one goal, no failure.)*</sub>

🔗 **Mã nguồn / Code:** [`RunManager.finish`](../../robot_agent/interact/run_manager.py#L432-L455) · [the `finally` of `agent_ws`](../../robot_agent/api/agent.py#L519-L527)

## Chạy lại / Re-run

```text
PYTHONPATH=<repo root> python docs/explain/tools/one_command_demo.py
```

Chạy trong env `sym` của repo, mất vài giây, không in gì ra mạng. Số liệu trong trang: một lần chạy, nhà giả tượng trưng, LLM và bộ lập kế hoạch giả có kịch bản, ngày 2026-12-07.

<sub>*Runs in the repo's `sym` env, takes a few seconds, touches no network. The numbers on this page: one run, the made-up house, scripted fake LLM and planner, 2026-12-07.*</sub>

🔗 **Mã nguồn / Code:** [`tools/one_command_demo.py`](tools/one_command_demo.py) · [`tools/diagrams_one_command.py`](tools/diagrams_one_command.py)

## Chỗ thực tế không khớp với ý tưởng / Where reality does not match the idea

- **Demo bỏ hai lớp keo.** Socket thật chạy `agent_ws` rồi `UnifiedAgent.run` (dịch câu, chọn vòng lặp, hàng đợi sự kiện bất đồng bộ). Demo tự làm lại phần "publish rồi finish" như test `record_run` đã làm. Nếu hai nơi lệch nhau, demo sẽ không báo.<br><sub>*The demo skips two glue layers. The real socket runs `agent_ws` and then `UnifiedAgent.run` (translation, loop choice, an async event queue). The demo redoes the "publish, then finish" part as the test `record_run` does. If the two drift apart, the demo will not say so.*</sub>
- **Lỗi bị nuốt im lặng.** `RunManager._call_hooks` và `Run.publish` đều bắt mọi `Exception` rồi bỏ qua, và `_teleop_off` cũng vậy. Demo in một dòng `teleop stop_all: 'FakeState' object has no attribute 'cm'` ra stderr: robot giả không có `cm`, bước tắt teleop thất bại, và lượt chạy vẫn tiếp tục. Đó là ý định ("tốt nhất có thể"), nhưng một hook hỏng sẽ không để lại dấu nào trên lượt chạy.<br><sub>*Errors are swallowed quietly. `RunManager._call_hooks` and `Run.publish` catch every `Exception` and carry on, and so does `_teleop_off`. The demo prints one line `teleop stop_all: 'FakeState' object has no attribute 'cm'` on stderr: the fake state has no `cm`, the teleop-off step fails, and the run goes on. That is by design ("best effort"), but a broken hook leaves no trace on the run.*</sub>
- **`decide` trả một bộ ba, "loại" là chuỗi.** Người đọc phải biết năm giá trị `start`, `observe`, `attach`, `answer`, `empty`; không có kiểu liệt kê (enum) để máy kiểm tra.<br><sub>*`decide` returns a 3-tuple and the "kind" is a string. A reader has to know the five values `start`, `observe`, `attach`, `answer`, `empty`; there is no enum for a tool to check.*</sub>
- **`begin_run` chạy trước vòng lặp, nhưng trong demo nó chỉ "chạy nhờ".** Mã `run_id` giống nhau chỉ vì luồng đã được gắn vào lượt chạy; nếu ai gọi vòng lặp trên luồng khác, nó tự đặt một mã theo giờ (`loop.py` dòng 217) và hai mã sẽ khác nhau. Demo không thử trường hợp đó.<br><sub>*`begin_run` runs before the loop, but in the demo it only "lends" the thread. The `run_id` matches because the thread was bound to the run; if somebody calls the loop on another thread it makes its own time-based id (`loop.py` line 217) and the two ids differ. The demo does not try that case.*</sub>

## Chưa kiểm tra / Not checked

- Socket WebSocket thật, `UnifiedAgent.run`, FastAPI: **chưa chạy** (không có máy chủ).<br><sub>*The real WebSocket, `UnifiedAgent.run` and FastAPI: **not run** (no server).*</sub>
- LLM thật và bộ lập kế hoạch thật (`embodiplan`): **chưa chạy**; cả hai là bản có kịch bản.<br><sub>*A real LLM and the real planner (`embodiplan`): **not run**; both are scripted.*</sub>
- Robot thật, ROS, mô phỏng: **chưa chạy**. Chỉ có `FakeRobot` và gói `fakebot`.<br><sub>*A real robot, ROS, a simulator: **not run**. Only `FakeRobot` and the `fakebot` package.*</sub>
- Nhánh lỗi (kỹ năng thất bại, lập kế hoạch lại, dừng khẩn cấp, hỏi lại người dùng): **chưa chạy** trong demo này; các test `tests/test_assist_loop_fake_robot.py` có nhưng trang này chưa chạy chúng.<br><sub>*Failure branches (a failing skill, a replan, the emergency stop, asking the user back): **not run** in this demo; the tests in `tests/test_assist_loop_fake_robot.py` cover them, but this page did not run them.*</sub>
- Người mới đọc thử: **chưa làm** (newcomer read not done).<br><sub>*A newcomer read: **not done**.*</sub>

## Nhìn lại / Looking back

- Một câu lệnh đi qua năm chặng; mỗi chặng trả lời một câu hỏi.<br><sub>*One command passes five stops; each stop answers one question.*</sub>
- Lượt chạy là một dòng sự kiện, và mọi sự kiện mang `run_id` của `RunManager`.<br><sub>*A run is a stream of events, and every event carries the `RunManager`'s `run_id`.*</sub>
- Robot giả = gói `fakebot` (robot nhìn từ lõi) + `FakeRobot` (ngôi nhà ghi lại lời gọi).<br><sub>*Fake robot = the `fakebot` package (the robot as the core sees it) + `FakeRobot` (a house that records calls).*</sub>
- "Xong" nghĩa là quan sát thấy: có thêm một lần `find` sau `place`.<br><sub>*"Done" means seen: there is one more `find` after `place`.*</sub>

## Tự hỏi / Ask yourself

1. Một khách thứ hai gửi lời nhắc khi lượt chạy đang hoạt động. Điều gì xảy ra với lời nhắc đó, và với `busy: "refuse"`?<br><sub>*A second client sends a prompt while the run is active. What happens to that prompt, and with `busy: "refuse"`?*</sub>
2. Kế hoạch có năm bước, vì sao nhật ký robot có sáu lần gọi?<br><sub>*The plan has five steps, so why does the robot's trace have six calls?*</sub>
3. Vì sao `task_start` do vòng lặp tạo ra lại mang đúng `run_id` của `RunManager`, và khi nào hai mã sẽ khác nhau?<br><sub>*Why does the `task_start` made by the loop carry the `RunManager`'s own `run_id`, and when would the two differ?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Lời nhắc trở thành **sự kiện** đi vào lượt chạy đang hoạt động (`observe`), và khách đó chỉ xem. Với `busy: "refuse"`, `decide` trả `answer` kèm `{"event": "refused", "reason": "busy"}` rồi đóng socket.<br><sub>*The prompt becomes an **event** into the active run (`observe`) and that client only watches. With `busy: "refuse"`, `decide` returns `answer` with `{"event": "refused", "reason": "busy"}` and the socket closes.*</sub>
2. Lần gọi thứ sáu là `find apple` do pha kiểm tra cuối: vòng lặp chỉ nói xong khi nhìn thấy quả táo ở đích. Nó không phải một bước kế hoạch nên không có `step_done`.<br><sub>*The sixth call is `find apple` from the final check: the loop says done only when it sees the apple at the target. It is not a plan step, so there is no `step_done`.*</sub>
3. `begin_run` gắn luồng vào lượt chạy đang hoạt động, và `_manager_run_id` lấy mã đó. Nếu vòng lặp chạy trên luồng chưa được gắn, nó tự tạo mã theo giờ và hai mã khác nhau.<br><sub>*`begin_run` binds the thread to the active run and `_manager_run_id` takes that id. If the loop runs on a thread that is not bound, it makes its own time-based id and the two differ.*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Vai trò / Role |
|---|---|---|
| [`robot_agent/api/agent.py`](../../robot_agent/api/agent.py#L442-L527) | 442-527 | `agent_ws`: socket<br><sub>*`agent_ws`: the socket*</sub> |
| [`robot_agent/api/run_start.py`](../../robot_agent/api/run_start.py#L64-L95) | 64-95 | `decide`: start, observe, refuse<br><sub>*`decide`: start, observe, refuse*</sub> |
| [`robot_agent/interact/run_manager.py`](../../robot_agent/interact/run_manager.py#L407-L455) | 407-455 | `start`, `finish`<br><sub>*`start`, `finish`*</sub> |
| [`robot_agent/core/planning/assist_loop.py`](../../robot_agent/core/planning/assist_loop.py#L358-L399) | 358-399 | the four phases<br><sub>*the four phases*</sub> |
| [`robot_agent/core/planning/phases/execute.py`](../../robot_agent/core/planning/phases/execute.py#L235-L270) | 235-270 | one step, one skill call<br><sub>*one step, one skill call*</sub> |
| [`robot_agent/core/planning/robot.py`](../../robot_agent/core/planning/robot.py#L317-L340) | 317-340 | `run_skill`<br><sub>*`run_skill`*</sub> |
| [`tests/fakes.py`](../../tests/fakes.py#L91-L150) | 91-150 | `FakeRobot`<br><sub>*`FakeRobot`*</sub> |
| [`tests/fakebot/configs/adapter.py`](../../tests/fakebot/configs/adapter.py#L1-L34) | 1-34 | the `fakebot` adapter<br><sub>*the `fakebot` adapter*</sub> |

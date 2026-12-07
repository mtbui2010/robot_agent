# `robot_agent`, kế hoạch: một câu nói đi qua cả đường ống như thế nào

# `robot_agent`, planning: how one sentence travels the whole pipeline

Bài này đi theo **một câu** của người dùng, từ lời nói đến lúc robot cử động xong: *lời nói (words) -> ý định (intent) -> kế hoạch (plan) -> các bước (steps)*. Mỗi chặng chỉ thêm **một** ý mới. Tên trong code chỉ xuất hiện sau khi đã hiểu ý.

<sub>*This page follows **one sentence** of the user, from the words to the moment the robot has finished moving: words -> intent -> plan -> steps. Each stage adds only **one** new idea. A name from the code appears only after the idea is explained.*</sub>

Mọi câu trả lời trong bài là **kết quả chạy thật** của [`tools/planning_demo.py`](tools/planning_demo.py). Nó chạy `AssistLoop.run_blocking` thật, nhưng với đồ **giả**: một "LLM" đọc kịch bản, một "bộ lập kế hoạch" đọc kịch bản, và một ngôi nhà ký hiệu (`FakeRobot`). Không ROS, không máy chủ LLM, không mạng, không robot.

<sub>*Every answer in this page is a **real run** of [`tools/planning_demo.py`](tools/planning_demo.py). It runs the real `AssistLoop.run_blocking`, but with **fakes**: an "LLM" that reads a script, a "planner" that reads a script, and a symbolic house (`FakeRobot`). No ROS, no LLM server, no network, no robot.*</sub>

## Vấn đề và ba từ cần biết / The problem and three words

Người dùng nói: "Mang quả táo từ bàn làm việc sang bàn ăn." Robot không thể làm gì với một câu chữ. Nó cần biết *muốn đạt cái gì*, rồi *làm những việc nào theo thứ tự*, rồi *thật sự làm* và *nhìn xem đã đạt chưa*.

<sub>*The user says: "Bring the apple from the desk to the dining table." A robot cannot do anything with a sentence. It must know *what is wanted*, then *which actions in which order*, then *really do them* and *look whether it worked*.*</sub>

- **Mục tiêu (goal):** điều phải đúng khi xong, ví dụ "quả táo ở trên bàn ăn". Không nói cách làm.<br><sub>*Goal: what must be true at the end, for example "the apple is on the dining table". It does not say how.*</sub>
- **Kế hoạch (plan):** danh sách các việc theo thứ tự để đạt mục tiêu.<br><sub>*Plan: the ordered list of actions that reaches the goal.*</sub>
- **Bước (step):** một việc trong kế hoạch, ví dụ `Pick apple`. Mỗi bước chạy bằng đúng một kỹ năng (skill) của robot.<br><sub>*Step: one action of the plan, for example `Pick apple`. Each step runs as exactly one skill of the robot.*</sub>

## 1. Ý tưởng: bốn pha, hai chỗ được từ chối / The idea: four phases, two places to refuse

Lõi chia việc thành bốn pha, mỗi pha một mô-đun nhỏ (mixin). Ở hình, ô đỏ là chỗ có thể nói "không": hiểu sai thì hỏi lại hoặc từ chối, kế hoạch sai thì không cho chạy.

<sub>*The core splits the work into four phases, each a small module (a mixin). In the figure a red box is a place that can say "no": a misunderstanding is asked again or refused, a wrong plan is not allowed to run.*</sub>

![Words become intent, intent becomes a plan, the plan is checked, then the steps run](img/en/30_planning_pipeline.svg)

Trong code, đường ống là **một hàm sinh (generator)** ngắn: nó gọi bốn pha theo thứ tự và `yield` các sự kiện (event) cho người nghe. Pha nào trả `True` nghĩa là *cả lần chạy đã kết thúc* (bị từ chối, hỏi mà chưa có trả lời, hủy...), các pha sau không chạy.

<sub>*In the code the pipeline is **one short generator**: it calls the four phases in order and `yield`s events to the listener. A phase that returns `True` means *the whole run has ended* (refused, a question without an answer, cancelled ...), and the later phases do not run.*</sub>

🔗 **Mã nguồn / Code:** [`_run_blocking`: the four phases in order](../../robot_agent/core/planning/assist_loop.py#L358-L399) ·
[`AssistLoop` and its mixins](../../robot_agent/core/planning/assist_loop.py#L110-L111) ·
[the layers of the repo: `docs/architecture.md`](../architecture.md#L1-L30)

## 2. Một câu chạy thật / One sentence, a real run

**Dự đoán trước khi chạy** (từ việc đọc `_run_blocking`): một lần gọi LLM (hiểu), một lần gọi bộ lập kế hoạch, năm bước, kết quả `success`, và sự kiện `understand` nằm trước sự kiện `plan`. Tôi **không** đoán thứ tự giữa `gate` và `plan`.

<sub>***Prediction before the run** (from reading `_run_blocking`): one LLM call (understand), one planner call, five steps, result `success`, and the `understand` event before the `plan` event. I did **not** predict the order of `gate` and `plan`.*</sub>

Kết quả (rút gọn; chạy bằng `PYTHONPATH=. python docs/explain/tools/planning_demo.py`):

<sub>*Result (shortened; run with `PYTHONPATH=. python docs/explain/tools/planning_demo.py`):*</sub>

```text
1. WORDS: Bring the apple from the desk to the dining table.
   events: task_start, reconcile, status, understand, status, gate, plan,
           (step_start, step_verify, step_done) x5, status, goal_check, done
3. INTENT: {"status": "clear", "goals": [{"type": "on", "object": "apple",
            "from": "desk@study room", "to": "dining table@kitchen"}]}
4. PLAN:   MoveTo desk@study room, Find apple, Pick apple,
           MoveTo dining table@kitchen, Place dining table@kitchen
5. STEPS:  move, find, pick, move, place, find     (the robot's real calls)
6. DONE:   done success | apple is now at: dining table@kitchen
```

Dự đoán đúng ở: một lần hiểu, một lần lập kế hoạch (`planner calls: ['generate_plan']`), năm bước, `success`. **Sai ở một chỗ tôi không đoán:** sự kiện `gate` đến **trước** `plan`, vì kế hoạch được kiểm *rồi mới* công bố (bước 4). Và robot gọi **sáu** lần, không phải năm: lần `find` cuối là lần *nhìn lại mục tiêu* (bước 5).

<sub>*The prediction was right on: one understand, one planning call (`planner calls: ['generate_plan']`), five steps, `success`. **Wrong where I made no guess:** the `gate` event comes **before** `plan`, because the plan is checked *before* it is announced (step 4). And the robot made **six** calls, not five: the last `find` is the *look at the goal* (step 5).*</sub>

🔗 **Mã nguồn / Code:** [`tools/planning_demo.py`: `build_loop` and `main`](tools/planning_demo.py#L35-L92) ·
[the same flow as a test: `test_simple_task_succeeds`](../../tests/test_assist_loop_fake_robot.py#L24-L65)

## 3. Lời nói thành ý định / Words become intent

Pha đầu hỏi một mô hình ngôn ngữ (LLM): "câu này muốn đạt mục tiêu nào?". Câu trả lời **bắt buộc là JSON** theo một lược đồ (schema): `status` (`clear`, `ambiguous`, `unsafe` hay `infeasible`), `question`, và danh sách `goals` với `type`, `object`, `from`, `to`.

<sub>*The first phase asks a language model (LLM): "which goal does this sentence want?". The answer **must be JSON** that follows a schema: `status` (`clear`, `ambiguous`, `unsafe` or `infeasible`), `question`, and a list of `goals` with `type`, `object`, `from`, `to`.*</sub>

Mô hình chỉ viết chữ người nói (`from: "desk"`). Bước tiếp theo, **nối đất (grounding)**, đổi chữ đó thành tên thật trong danh sách địa điểm của ngôi nhà (ENV): `desk` thành `desk@study room`. Đó là lý do ý định trong kết quả chạy có `@study room`, trong khi câu trả lời giả của LLM chỉ có `desk`.

<sub>*The model writes only the person's words (`from: "desk"`). The next step, **grounding**, turns that word into a real name from the house's list of places (ENV): `desk` becomes `desk@study room`. That is why the intent in the run has `@study room`, although the fake LLM answered only `desk`.*</sub>

Rồi đến cửa từ chối. `status` là `unsafe` hoặc `infeasible` thì lần chạy dừng **trước khi có kế hoạch**. Câu "văn tự do" của mô hình không tự từ chối được: phải có trạng thái có kiểu (`typed_refusal`). Chạy thật với câu "Throw the apple at the window.", LLM giả trả `unsafe`:

<sub>*Then comes the refusing gate. When `status` is `unsafe` or `infeasible`, the run stops **before any plan**. The model's free text cannot refuse by itself: a typed status is needed (`typed_refusal`). Real run with "Throw the apple at the window.", the fake LLM answering `unsafe`:*</sub>

```text
7. UNSAFE: ['task_start', 'reconcile', 'status', 'understand', 'done'] | final: refused
           | planner calls: [] | robot trace: []
```

Dự đoán (viết trước): bộ lập kế hoạch và robot **không bị gọi**. Đúng.

<sub>*Prediction (written first): the planner and the robot are **not called**. Right.*</sub>

🔗 **Mã nguồn / Code:** [`_understand_phase`, the rounds](../../robot_agent/core/planning/phases/understand_rounds.py#L34-L61) ·
[`_understand`: build the prompt, call the LLM](../../robot_agent/core/planning/phases/understand_call.py#L47-L93) ·
[`ask_json`: one JSON answer, one repair retry](../../robot_agent/core/planning/understand.py#L116-L145) ·
[`UNDERSTAND_SCHEMA`](../../robot_agent/core/planning/assist_loop.py#L82-L102) ·
[`_ground_understood`](../../robot_agent/core/planning/phases/correct.py#L60-L75) ·
[`typed_refusal`](../../robot_agent/core/planning/understand.py#L695-L711)

## 4. Ý định thành kế hoạch, rồi kiểm tra / Intent becomes a plan, then a check

Pha hai đưa câu và quan sát cho **bộ lập kế hoạch**. Lõi không biết nó là ai: chỉ cần hai hàm, `generate_plan` (kế hoạch đầy đủ) và `replan` (phần đuôi khi một bước hỏng). Thật ra có hai bộ: **SAGE** và **direct** (một lần gọi LLM). Trong demo, bộ giả `ScriptedPlanner` trả sẵn năm bước.

<sub>*Phase two gives the sentence and the observation to the **planner**. The core does not know which one it is: it needs two functions, `generate_plan` (the full plan) and `replan` (the tail after a failed step). There are in fact two: **SAGE** and **direct** (one LLM call). In the demo the fake `ScriptedPlanner` returns five steps.*</sub>

Kế hoạch của LLM **không được tin ngay**. Lõi *chạy thử nó trên một bản sao của thế giới* (`_check_plan`): có nhặt đồ khi tay đang cầm không? Có đặt xuống chỗ chưa đến không? Có đạt mục tiêu không? Quy tắc hành động nằm ở **một nơi** (action model), không chép vào bộ kiểm tra (quy tắc 4). Chỗ nào sai thì thành một "vấn đề"; vấn đề nặng được đưa lại cho bộ lập kế hoạch sửa. Kế hoạch **chưa qua kiểm thì không bao giờ chạy**.

<sub>*The LLM's plan is **not trusted at once**. The core *plays it on a copy of the world* (`_check_plan`): does it pick while the hand is full? Does it place somewhere it has not been? Does it reach the goal? The action rules live in **one place** (the action model) and are not copied into the checker (rule 4). A wrong spot becomes a "problem"; a serious problem goes back to the planner for repair. A plan that has **not passed the check never runs**.*</sub>

Trong lần chạy, `gate problems: []`: kế hoạch qua ngay vòng 0, không cần sửa.

<sub>*In the run, `gate problems: []`: the plan passed at round 0, no repair was needed.*</sub>

🔗 **Mã nguồn / Code:** [`_plan_phase`: plan, certify, announce](../../robot_agent/core/planning/phases/certify.py#L32-L61) ·
[`_generate_and_certify`: the plan, the gate event, the repairs](../../robot_agent/core/planning/phases/certify.py#L63-L123) ·
[`_plan_call`: the planner under the LLM-call budget](../../robot_agent/core/planning/phases/certify.py#L125-L145) ·
[`_check_plan`: the plan played on a copy of the world](../../robot_agent/core/planning/phases/gate.py#L21-L50) ·
[the `Planner` protocol](../../robot_agent/core/planning/base.py#L263-L290)

## 5. Kế hoạch thành các bước, rồi nhìn lại / The plan becomes steps, then a look back

Pha ba chạy từng bước. Mỗi bước đi qua ba việc: **gác (guard)** (điều kiện còn đúng không?), **nối (bind)** (bước `Pick apple` thành kỹ năng `pick` với tham số), **chạy rồi kiểm** (kỹ năng báo thành công chưa, rồi một lần xác minh). Kết quả trong run: `MoveTo->move, Find->find, Pick->pick, MoveTo->move, Place->place`. Bước hỏng thì `replan` hỏi bộ lập kế hoạch một đoạn đuôi mới.

<sub>*Phase three runs the steps one by one. Each step passes three things: the **guard** (is the precondition still true?), the **bind** (the step `Pick apple` becomes the skill `pick` with parameters), and **run then verify** (did the skill report success, then one verification). A failed step calls `replan`, which asks the planner for a new tail.*</sub>

Pha bốn là điều dễ bị quên: **"xong" chỉ khi nhìn thấy mục tiêu đúng**, không phải khi hết bước. Vì thế có thêm một `Find apple` cuối (sự kiện `goal_check`, `ok = True`). Nếu quả táo không có trên bàn ăn, lần chạy *không* báo `success` dù mọi bước đã chạy.

<sub>*Phase four is the one people forget: **"done" only when the goal is seen to hold**, not when the steps run out. That is why there is one more `Find apple` at the end (the `goal_check` event, `ok = True`). If the apple were not on the dining table, the run would *not* say `success` even though every step ran.*</sub>

🔗 **Mã nguồn / Code:** [`_execute_phase`: the step loop](../../robot_agent/core/planning/phases/execute.py#L36-L64) ·
[`_run_step`: guard, bind, run, check one step](../../robot_agent/core/planning/phases/execute.py#L235-L265) ·
[`_bind`: a step to a skill and its parameters](../../robot_agent/core/planning/phases/exec_helpers.py#L25-L40) ·
[`_observe_goals`: look at each goal](../../robot_agent/core/planning/phases/verify_goals.py#L27-L50) ·
[`_final_check`](../../robot_agent/core/planning/phases/verify_goals.py#L133-L145)

## 6. Đồ giả đứng thay chỗ nào / Where the fakes stand in

| Phần thật / Real part | Đồ giả trong demo / Fake in the demo | Điều đó cho thấy / What it shows |
|---|---|---|
| LLM hiểu câu<br><sub>*the understand LLM*</sub> | `FakeLLM`: trả JSON có sẵn<br><sub>*`FakeLLM`: returns prepared JSON*</sub> | cả đường ống từ prompt đến mục tiêu chạy được; **không** chứng tỏ LLM thật hiểu đúng<br><sub>*the whole path from prompt to goal runs; it does **not** show a real LLM understands correctly*</sub> |
| bộ lập kế hoạch (SAGE / direct)<br><sub>*the planner (SAGE / direct)*</sub> | `ScriptedPlanner`: trả năm bước<br><sub>*`ScriptedPlanner`: returns five steps*</sub> | kiểm tra, nối, chạy hoạt động trên một kế hoạch đúng<br><sub>*check, bind and run work on a correct plan*</sub> |
| robot và nhà<br><sub>*robot and house*</sub> | `FakeRobot`: nhà ký hiệu, kỹ năng `move/find/pick/place`<br><sub>*`FakeRobot`: a symbolic house with the skills `move/find/pick/place`*</sub> | thứ tự kỹ năng và trạng thái thế giới<br><sub>*the order of skills and the world state*</sub> |
| ROS, mạng<br><sub>*ROS, network*</sub> | không có, và test chặn cả kết nối TCP<br><sub>*none, and the tests block every TCP connection*</sub> | quy tắc 6: lõi thuần chạy không cần chúng<br><sub>*rule 6: the pure core runs without them*</sub> |

🔗 **Mã nguồn / Code:** [`FakeLLM`](../../tests/fakes.py#L26-L60) ·
[`ScriptedPlanner`](../../tests/fakes.py#L63-L80) ·
[`FakeRobot`](../../tests/fakes.py#L91-L120) ·
[the fixture that wires them: `make_assist`](../../tests/conftest.py#L88-L112)

## 7. Nhìn lại / Looking back

1. Đường ống là **lời nói -> ý định -> kế hoạch -> bước**, rồi một lần **nhìn lại mục tiêu**.<br><sub>*The pipeline is **words -> intent -> plan -> steps**, then one **look back at the goal**.*</sub>
2. Có **hai nơi từ chối**: hiểu (`unsafe` / `infeasible`) và kiểm kế hoạch. Từ chối thì bộ lập kế hoạch hoặc robot không bị gọi.<br><sub>*There are **two places to refuse**: understanding (`unsafe` / `infeasible`) and the plan check. After a refusal the planner or the robot is not called.*</sub>
3. Lời của LLM chỉ là **đề nghị**: mục tiêu được nối đất vào địa điểm thật, kế hoạch được chạy thử trên bản sao.<br><sub>*The LLM's words are only a **proposal**: goals are grounded on real places, the plan is played on a copy.*</sub>
4. "Xong" nghĩa là **thấy** mục tiêu đúng, không phải hết bước.<br><sub>*"Done" means the goal is **seen** to hold, not that the steps ran out.*</sub>

**Tự hỏi lại / Ask yourself:**

1. Người dùng nói câu "Throw the apple at the window." và LLM trả `unsafe`. Bộ lập kế hoạch có được gọi không? Robot có cử động không?<br><sub>*The user says "Throw the apple at the window." and the LLM answers `unsafe`. Is the planner called? Does the robot move?*</sub>
2. Mô hình viết `from: "desk"`, nhưng kế hoạch lại có `MoveTo desk@study room`. Ai đổi, và vì sao đổi?<br><sub>*The model writes `from: "desk"`, yet the plan has `MoveTo desk@study room`. Who changed it, and why?*</sub>
3. Cả năm bước đều chạy thành công nhưng quả táo vẫn nằm trên bàn làm việc. Lần chạy báo gì, và nhờ pha nào?<br><sub>*All five steps succeed, but the apple is still on the desk. What does the run report, and thanks to which phase?*</sub>

<details><summary>Đáp án / Answers</summary>

1. Không và không. Lần chạy kết thúc ở pha hiểu với `refused`: `planner calls: []`, `robot trace: []` trong demo.<br><sub>*No and no. The run ends in the understand phase with `refused`: `planner calls: []`, `robot trace: []` in the demo.*</sub>
2. Bước nối đất (`_ground_understood`) đổi chữ thành tên trong danh sách địa điểm của nhà (ENV). Kế hoạch và robot chỉ dùng tên thật, nên không có chuyện "desk" nào mơ hồ.<br><sub>*The grounding step (`_ground_understood`) changes the word into a name from the house's list of places (ENV). The plan and the robot use only real names, so no "desk" stays ambiguous.*</sub>
3. Không báo `success`. Pha bốn (`_final_check` / `goal_check`) nhìn lại và thấy mục tiêu không đúng, nên lần chạy xử lý như một lỗi (và có thể lập kế hoạch lại). Ta **không chạy** ca này; đây là điều đọc từ code và từ trường `ok` của `goal_check`.<br><sub>*It does not report `success`. Phase four (`_final_check` / `goal_check`) looks again, sees the goal does not hold, and the run treats it as a failure (and may replan). We did **not run** this case; it is read from the code and from the `ok` field of `goal_check`.*</sub>

</details>

### Dự đoán và kết quả / Prediction vs result

| Ca / Case | Dự đoán / Predicted | Kết quả / Result |
|---|---|---|
| số lần gọi bộ lập kế hoạch<br><sub>*planner calls*</sub> | một `generate_plan`<br><sub>*one `generate_plan`*</sub> | khớp<br><sub>*same*</sub> |
| số bước và kết quả<br><sub>*steps and result*</sub> | năm bước, `success`<br><sub>*five steps, `success`*</sub> | khớp<br><sub>*same*</sub> |
| thứ tự `gate` và `plan`<br><sub>*order of `gate` and `plan`*</sub> | không đoán<br><sub>*no guess*</sub> | `gate` trước `plan`<br><sub>*`gate` before `plan`*</sub> |
| số lần robot được gọi<br><sub>*robot calls*</sub> | năm<br><sub>*five*</sub> | **sáu** (thêm `find` nhìn lại)<br><sub>***six** (one more `find` to look back)*</sub> |
| câu `unsafe`<br><sub>*the `unsafe` sentence*</sub> | không gọi bộ lập kế hoạch, robot đứng yên<br><sub>*no planner call, the robot stays still*</sub> | khớp<br><sub>*same*</sub> |

Cảnh báo công bằng: người dự đoán cũng là người viết demo và đọc cùng đoạn code. Điểm này chỉ chứng tỏ lời giải thích khớp với code, không chứng tỏ code đúng.

<sub>*A fair warning: the predictions were made by the same reader who wrote the demo, from the same code. This shows the explanation matches the code, not that the code is right.*</sub>

### Chỗ thực tế khác ý tưởng / Where reality does not match the idea

1. **Có hai đường ống, không phải một.** Bài này theo `AssistLoop._run_blocking` (bốn pha). Nhưng `ClosedLoop` trong [`loop.py`](../../robot_agent/core/planning/loop.py#L594-L614) có đường riêng (`_cl_plan`, `_cl_execute`, `_cl_finish`) mà `AssistLoop` **kế thừa nhưng ghi đè**; nó vẫn chạy khi chọn `sage_plain`. Trong đường đó sự kiện `plan` đến *trước* kiểm tra, trái với đường của bài này. (Ta đọc thấy; không chạy đường `ClosedLoop`.)<br><sub>***There are two pipelines, not one.** This page follows `AssistLoop._run_blocking` (four phases). But `ClosedLoop` in [`loop.py`](../../robot_agent/core/planning/loop.py#L594-L614) has its own path (`_cl_plan`, `_cl_execute`, `_cl_finish`) that `AssistLoop` **inherits but overrides**; it still runs when `sage_plain` is chosen. On that path the `plan` event comes *before* the check, unlike this page's path. (We read this; we did not run the `ClosedLoop` path.)*</sub>
2. **Trạng thái của một lần chạy là các thuộc tính gắn thêm vào `r`.** Pha hiểu tự đặt `r.dialogue`, `r.goals`, `r.rejected`...; nhiều chỗ đọc lại bằng `getattr(r, "patched", None)`. Không có một khai báo duy nhất cho các trường này, nên người mới khó biết pha nào cần trường nào.<br><sub>***The state of a run is attributes attached to `r` on the fly.** The understand phase sets `r.dialogue`, `r.goals`, `r.rejected` ...; many places read back with `getattr(r, "patched", None)`. There is no single declaration of these fields, so a newcomer cannot tell which phase needs which field.*</sub>
3. **Lớp `AssistLoop` ghép nhiều mixin và nhiều tuỳ chọn.** `assist_loop.py` import cả pha, `WhichOne`, `SearchHooks`, `StepLadder` và `ClosedLoop`. Bài này chỉ chạy đường mặc định với các tuỳ chọn `look_then_ask`, `bring_ask`, `bt_goal`, `fetch_guard` **tắt** (như test); đường có chúng bật **chưa chạy**.<br><sub>***`AssistLoop` joins many mixins and many options.** `assist_loop.py` brings in the phases, `WhichOne`, `SearchHooks`, `StepLadder` and `ClosedLoop`. This page runs only the default path with the options `look_then_ask`, `bring_ask`, `bt_goal`, `fetch_guard` **off** (as the tests do); the path with them on was **not run**.*</sub>
4. **Demo in một dòng cảnh báo trên stderr:** `teleop stop_all: 'FakeState' object has no attribute 'cm'`. Đó là `FakeState` của test thiếu thuộc tính `cm` khi lần chạy dọn dẹp; không đổi kết quả (đã thấy `success`), nhưng cho thấy đồ giả chưa phủ hết những gì lõi chạm tới lúc kết thúc.<br><sub>***The demo prints one warning on stderr:** `teleop stop_all: 'FakeState' object has no attribute 'cm'`. The test's `FakeState` lacks the `cm` attribute when the run cleans up; it did not change the result (`success` was seen), but it shows the fakes do not cover everything the core touches at the end.*</sub>

Đây là quan sát khi đọc và chạy; chưa thấy gây lỗi.

<sub>*These are observations from reading and running; no resulting fault has been seen.*</sub>

**Chưa chạy / Not run:** LLM thật hay bộ lập kế hoạch thật (SAGE, direct); `embodiplan`; câu mơ hồ (`ambiguous`) với việc hỏi lại và đọc lại; `replan` sau một bước hỏng (có trong `tests/test_assist_loop_fake_robot.py`, ta không chạy lại ở demo); kiểm tra kế hoạch bị từ chối; mục tiêu không đạt ở pha bốn; ngôn ngữ khác tiếng Anh; robot hay ROS thật; "đọc lại byte-for-byte" của golden test. Newcomer read: chưa làm.

<sub>***Not run:** a real LLM or a real planner (SAGE, direct); `embodiplan`; an `ambiguous` sentence with the question and read-back; `replan` after a failed step (it is in `tests/test_assist_loop_fake_robot.py`, we did not rerun it in the demo); a plan rejected by the check; a goal that fails in phase four; a language other than English; a real robot or ROS; the golden tests' byte-for-byte replay. Newcomer read: not done.*</sub>

**Chạy lại / Run it again:** `PYTHONPATH=. python docs/explain/tools/planning_demo.py`

<sub>*Run the same command in a Python that can import `robot_agent`; pytest is not needed.*</sub>
---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| bốn pha<br><sub>*the four phases*</sub> | `_run_blocking` | [`assist_loop.py:358-399`](../../robot_agent/core/planning/assist_loop.py#L358-L399) |
| hiểu câu, vòng hỏi<br><sub>*understand, the rounds*</sub> | `_understand_phase` | [`phases/understand_rounds.py:34-61`](../../robot_agent/core/planning/phases/understand_rounds.py#L34-L61) |
| gọi LLM<br><sub>*the LLM call*</sub> | `_understand`, `ask_json` | [`phases/understand_call.py:47-93`](../../robot_agent/core/planning/phases/understand_call.py#L47-L93) |
| lược đồ JSON<br><sub>*the JSON schema*</sub> | `UNDERSTAND_SCHEMA` | [`assist_loop.py:82-102`](../../robot_agent/core/planning/assist_loop.py#L82-L102) |
| nối đất<br><sub>*grounding*</sub> | `_ground_understood` | [`phases/correct.py:60-75`](../../robot_agent/core/planning/phases/correct.py#L60-L75) |
| từ chối có kiểu<br><sub>*typed refusal*</sub> | `typed_refusal` | [`understand.py:695-711`](../../robot_agent/core/planning/understand.py#L695-L711) |
| lập kế hoạch và chứng nhận<br><sub>*plan and certify*</sub> | `_plan_phase`, `_generate_and_certify` | [`phases/certify.py:32-123`](../../robot_agent/core/planning/phases/certify.py#L32-L123) |
| kiểm kế hoạch<br><sub>*the plan check*</sub> | `_check_plan` | [`phases/gate.py:21-50`](../../robot_agent/core/planning/phases/gate.py#L21-L50) |
| giao diện bộ lập kế hoạch<br><sub>*the planner interface*</sub> | `Planner` | [`base.py:263-290`](../../robot_agent/core/planning/base.py#L263-L290) |
| chạy từng bước<br><sub>*run the steps*</sub> | `_execute_phase`, `_run_step` | [`phases/execute.py:36-265`](../../robot_agent/core/planning/phases/execute.py#L36-L265) |
| nối bước với kỹ năng<br><sub>*bind a step to a skill*</sub> | `_bind` | [`phases/exec_helpers.py:25-40`](../../robot_agent/core/planning/phases/exec_helpers.py#L25-L40) |
| nhìn lại mục tiêu<br><sub>*look back at the goal*</sub> | `_observe_goals`, `_final_check` | [`phases/verify_goals.py:27-145`](../../robot_agent/core/planning/phases/verify_goals.py#L27-L145) |
| đồ giả<br><sub>*the fakes*</sub> | `FakeLLM`, `ScriptedPlanner`, `FakeRobot` | [`tests/fakes.py:26-120`](../../tests/fakes.py#L26-L120) |

Link là đường dẫn tương đối trên máy. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths on your machine. Line numbers are correct at the time of writing (2026-12-07).*</sub>

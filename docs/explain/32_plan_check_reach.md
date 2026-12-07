# Kiểm tra kế hoạch trước khi chạy: kế hoạch hỏng bị từ chối kèm lý do, và luật tầm với `reach_check`

# Check before running: a bad plan is refused with a reason, and the `reach_check` reach rule

Một kế hoạch viết sai chỉ lộ ra khi robot đã chạy tới bước hỏng, lúc đó thường là quá muộn. Trang này giải thích hai cách `robot_agent` bắt lỗi sớm. Cách thứ nhất đọc kế hoạch **trước khi chạy** và trả lời "được / không, vì sao". Cách thứ hai (`reach_check`) khác hẳn: nó **không từ chối**, mà chèn thêm một bước dịch thân robot khi vật ở quá xa tay.

<sub>*A plan with a mistake shows it only when the robot reaches the bad step, which is often too late. This page explains two ways `robot_agent` catches mistakes early. The first reads the plan **before it runs** and answers "yes / no, and why". The second (`reach_check`) is different: it does **not refuse**, it inserts an extra base shift when an object is too far for the arm.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/plan_check_reach_demo.py`](tools/plan_check_reach_demo.py) trên robot giả `fakebot` và một cánh tay tự đặt. Không đụng robot, ROS, máy chủ hay mạng. Chạy thêm: 74 test của ba tệp test liên quan (đều đạt).

<sub>*Every result on this page comes from a **real run** of [`tools/plan_check_reach_demo.py`](tools/plan_check_reach_demo.py) on the fake robot `fakebot` and a made-up arm. No robot, ROS, server or network was touched. Also run: the 74 tests of the three related test files (all passed).*</sub>

## Ba từ cần biết / Three words to know

- **Niềm tin (belief):** bản ghi trong đầu của kiểm tra: tay đang cầm gì, robot đang ở đâu, cái gì đang mở. Bắt đầu từ "tay trống, chưa ở đâu cả".<br><sub>*Belief: the check's own notes: what the hand holds, where the robot is, what is open. It starts at "empty hands, nowhere".*</sub>
- **Chưa kiểm (unchecked):** bước mà kiểm tra không có luật để xét. Nó được liệt kê rõ và **không đoán**.<br><sub>*Unchecked: a step the check has no rules for. It is listed openly and **never guessed**.*</sub>
- **Tầm với (reach):** khoảng cách ngang tối đa cánh tay với tới, do hồ sơ robot khai báo (`geometry.reach_m`).<br><sub>*Reach: the largest sideways distance the arm can stretch, declared by the robot's profile (`geometry.reach_m`).*</sub>

## 1. Vấn đề và ý tưởng / The problem and the idea

Kế hoạch `move::dining table`, `find::cup`, `pick::cup`, `place::shelf` thiếu một bước đi tới kệ. Chạy thật, robot sẽ hỏng ở bước cuối. Thay vì chờ, ta **chạy thử trong đầu**: đứng ở trạng thái "tay trống", làm từng bước theo luật và xem có bước nào không đủ điều kiện.

<sub>*The plan `move::dining table`, `find::cup`, `pick::cup`, `place::shelf` lacks a step that goes to the shelf. Run for real, the robot fails at the last step. Instead of waiting we **run it in our head**: start from "empty hands", do each step by the rules and see whether any step lacks its conditions.*</sub>

![The walk of the plan check: read lines, empty hands, judge a step, hands empty at the end, answer](img/en/32_plan_check_walk.svg)

Kiểm tra là **chỉ đọc** (read only): không động cơ, không LLM, không chạy, không đổi thế giới. Điểm vào là một đường POST `/plan/check`; kết quả là một bảng gồm `ok`, `problems`, `unchecked`.

<sub>*The check is **read only**: no motion, no LLM, no run, no world change. The entry is one POST route, `/plan/check`; the result is one table with `ok`, `problems` and `unchecked`.*</sub>

🔗 **Mã nguồn / Code:** [`PlanCheck.run`, the whole walk](../../robot_agent/core/planning/plan_check.py#L84-L92) ·
[the route](../../robot_agent/api/plan_check.py#L33-L35) ·
[design note `docs/plan_check.md`](../plan_check.md#L1-L6)

## 2. Đọc kế hoạch như lúc chạy thật / Reading the plan as a real run reads it

Trước khi xét, kiểm tra đọc từng dòng bằng **cùng bộ đọc** mà lệnh chạy thật dùng. Lý do: nếu hai bên đọc khác nhau, "kế hoạch đã qua kiểm" vẫn có thể làm việc khác với điều đã viết. Ví dụ `move::shelf  # note` thật ra truyền cả chữ `shelf  # note` cho kỹ năng, nên bị báo là lỗi `syntax`.

<sub>*Before judging, the check reads each line with the **same reader** that a real run uses. Reason: if the two read differently, a plan that "passed" could still do something else than what is written. For example `move::shelf  # note` really passes the text `shelf  # note` to the skill, so it is reported as a `syntax` problem.*</sub>

Kế hoạch rỗng cũng là lỗi `syntax` ("the plan has no steps"). Một dòng chú thích không có `::` thì được bỏ qua, như lúc chạy.

<sub>*An empty plan is a `syntax` problem too ("the plan has no steps"). A comment line without `::` is skipped, as in a run.*</sub>

🔗 **Mã nguồn / Code:** [the line loop in `run`](../../robot_agent/core/planning/plan_check.py#L84-L92) ·
[test: comments and `&&` read as a run reads them](../../tests/test_plan_check.py#L72-L99) ·
[reading rules `docs/plan_check.md`](../plan_check.md#L47-L58)

## 3. Xét từng bước bằng một bộ luật duy nhất / Judging each step with the one rule book

Mỗi bước được đưa cho **mô hình hành động (action model)** của lõi, cùng bộ luật robot dùng khi lập kế hoạch. Kiểm tra **không tự viết luật nào** (quy tắc 4 của repo). Nó chỉ cầm "niềm tin", hỏi mô hình "bước này có đủ điều kiện không", rồi áp bước đó để cập nhật niềm tin.

<sub>*Each step goes to the core's **action model**, the same rule book the robot uses when it plans. The check **writes no rule of its own** (repo rule 4). It only holds the belief, asks the model "does this step have its conditions?", then applies the step to update the belief.*</sub>

Dự đoán trước khi chạy: A (đủ bước) đạt; B (thiếu `move::shelf`) bị lỗi `precondition` ở dòng 4; C (nhặt xong dừng) báo cầm `cup` khi hết kế hoạch; D (`fly`) là `unknown_skill`; F (chỉ chú thích) là `syntax`. Kết quả thật:

<sub>*Prediction before the run: A (complete) passes; B (missing `move::shelf`) gets a `precondition` problem at line 4; C (stops after picking) reports holding `cup` at the end; D (`fly`) is `unknown_skill`; F (comment only) is `syntax`. The real result:*</sub>

```text
--- B: place without a move
  ok=False checked=True holding_at_end=[]
  PROBLEM line 4 [precondition] place::shelf: Place requires MoveTo 'shelf' first (currently at 'dining table')
--- C: ends holding
  ok=False checked=True holding_at_end=['cup']
  PROBLEM line 3 [holding_at_end] pick::cup: the plan ends holding 'cup'
--- D: unknown skill
  PROBLEM line 2 [unknown_skill] fly::shelf: the robot has no skill "fly"
--- F: no steps
  PROBLEM line 1 [syntax] : the plan has no steps
```

Dự đoán đúng cả năm trường hợp. Chú ý: lý do là **một câu có tên dòng và tên bước**, nên người viết sửa được ngay. Các bước cùng một dòng nối bằng `&&` phải đúng cả **trước dòng** lẫn **sau các bước anh em**, nên `find::cup && pick::cup` bị từ chối (cái nhặt không được dựa vào cái tìm cùng dòng).

<sub>*All five predictions were right. Note: the reason is **one sentence naming the line and the step**, so the author can fix it at once. Steps on one line joined by `&&` must hold both **before the line** and **after their siblings**, so `find::cup && pick::cup` is refused (the pick may not rely on the find of the same line).*</sub>

🔗 **Mã nguồn / Code:** [`judge`: findings become problems](../../robot_agent/core/planning/plan_check.py#L205-L219) ·
[`group`: steps of one line](../../robot_agent/core/planning/plan_check.py#L105-L115) ·
[`answer`: `ok` and `holding_at_end`](../../robot_agent/core/planning/plan_check.py#L94-L103) ·
[tests: precondition, ends holding, parallel](../../tests/test_plan_check.py#L51-L70)

## 4. Điều không biết thì nói không biết / What is not known is said, not guessed

Có bước kiểm tra không có luật để xét, ví dụ kỹ năng `llm::hello`, kỹ năng kế hoạch lồng, tham số lấy từ bước trước (`{value}`), hay `cup,can` (không phải một tên). Chúng vào danh sách `unchecked`. Dự đoán cho trường hợp E: bước `llm::hello` không có luật nên `ok=True` nhưng `checked=False`. Kết quả thật đúng thế:

<sub>*Some steps have no rules the check can use, for example the skill `llm::hello`, a nested plan skill, an argument taken from an earlier step (`{value}`), or `cup,can` (not one name). They go into `unchecked`. Prediction for case E: the step `llm::hello` has no rules, so `ok=True` but `checked=False`. The real result agrees:*</sub>

```text
--- E: a step the model cannot judge
  ok=True checked=False holding_at_end=[]
  unchecked line 4: no action rules for this skill
```

**`ok=True` với `checked=False` không phải là đạt**: một phần kế hoạch chưa được xét. Với bước có thể đã đổi thứ robot cầm (`Sim.lose`), mọi phát hiện sau đó cũng chuyển sang `unchecked` cho tới khi một `Pick` hoặc `Place` được xét xong, và `holding_at_end` bị bỏ trống thay vì đoán.

<sub>***`ok=True` with `checked=False` is not a pass**: part of the plan was not judged. After a step that may have changed what the robot holds (`Sim.lose`), every later finding also moves to `unchecked` until a judged `Pick` or `Place` settles the hand, and `holding_at_end` is left empty instead of guessed.*</sub>

🔗 **Mã nguồn / Code:** [`unjudgeable`: the list of reasons](../../robot_agent/core/planning/plan_check.py#L157-L179) ·
[`Sim.lose`](../../robot_agent/core/planning/plan_check.py#L38-L47) ·
[tests: nothing is guessed](../../tests/test_plan_check.py#L112-L140)

## 5. Cổng API: từ chối nghĩa là gì? / The API door: what does "refused" mean?

Đường `POST /plan/check` trả về `ok: false` kèm lý do. Nó **không chặn** chạy: chỉ báo cáo. Bên gọi (ví dụ bảng điều khiển đội robot trước khi lưu một kế hoạch mẫu) tự quyết bỏ kế hoạch hay không. Nội dung giới hạn 20000 ký tự, và lệnh qua lớp bảo vệ nguồn gốc (origin guard) như mọi lệnh khác. Kiểm tra cũng che mật khẩu gõ trong tham số khi lặp lại bước.

<sub>*`POST /plan/check` returns `ok: false` with the reasons. It does **not block** a run: it only reports. The caller (for example a fleet dashboard before it saves a preset plan) decides whether to drop the plan. The body is limited to 20000 characters, and the call passes the origin guard like every command. The check also masks secrets typed into arguments when it repeats a step.*</sub>

🔗 **Mã nguồn / Code:** [route and size limit](../../robot_agent/api/plan_check.py#L1-L35) ·
[`docs/plan_check.md`: who may call, request and answer](../plan_check.md#L8-L36)

## 6. Một thứ khác: `reach_check` chèn bước, không từ chối / A different thing: `reach_check` inserts a step, it does not refuse

Kế hoạch không biết hình học. Robot thấy cái bát cách thân 0,94 m về bên hông, tay chỉ với 0,80 m; nó chỉ biết "quá tầm" khi `Pick` đã hỏng, rồi nhờ người dịch bát. Luật của `reach_check` là một hàm thuần `decide`: nếu khoảng cách `d` lớn hơn tầm với `r`, dịch thân `d − r + margin` mét; nếu dịch đó vượt `max_shift` thì không làm gì.

<sub>*The plan does not know geometry. The robot sees the bowl 0.94 m to the side of its base while the arm reaches 0.80 m; it learns "too far" only when the `Pick` fails, and then asks a person to move the bowl. The `reach_check` rule is a pure function `decide`: if the distance `d` exceeds the reach `r`, shift the base by `d − r + margin` metres; if that shift exceeds `max_shift`, do nothing.*</sub>

![The reach rule: a Find saw it, beyond reach, shift fits, insert shift, Pick runs](img/en/32_reach_rule.svg)

Dự đoán với tầm 0,80, margin 0,05, max 0,30: 0,5 và 0,8 là `None`; 0,85 là 0,1; 0,94 là 0,19; 1,2 là `None` (phải dịch 0,45 > 0,30). Kết quả thật khớp. Với một vật thấy ở `y = -0,94`, hook `on_step` chèn bước `glide::metres=-0.19` ngay trước `Grab`; nhìn lại cùng một lần thấy thì không chèn thêm (còn đúng 2 bước):

<sub>*Prediction with reach 0.80, margin 0.05, max 0.30: 0.5 and 0.8 give `None`; 0.85 gives 0.1; 0.94 gives 0.19; 1.2 gives `None` (it needs 0.45 > 0.30). The real result matches. For an object seen at `y = -0.94`, the `on_step` hook inserts the step `glide::metres=-0.19` right before `Grab`; looking again at the same sighting inserts nothing more (still exactly 2 steps):*</sub>

```text
  dist 0.85 -> shift 0.1
  dist 0.94 -> shift 0.19
  dist 1.20 -> shift None
  steps now: [('glide', {'metres': -0.19}), ('Grab', None)]
  returned: glide::metres=-0.19 | event: recover reach_check | lab: [('reach_check', {'object': 'gizmo', 'dist_m': 0.94, 'reach_m': 0.8, 'shift_m': 0.19})]
  same sighting again, steps still: 2
```

Lưu ý rằng tùy chọn này **mặc định tắt**, và là **kiểm tra lúc chạy**, không phải kiểm tra kế hoạch. Thiếu một trong các dữ liệu (tầm với, khối `shift` có nhãn nguồn, kỹ năng dịch của robot, điểm đã thấy) thì nó không làm gì (fail open) và đường cũ vẫn như cũ: `Pick` hỏng rồi hỏi người.

<sub>*Note that this option is **off by default**, and it is a **run-time check**, not a plan check. If any data is missing (reach, a `shift` block labelled with its source, the robot's shift skill, the seen point) it does nothing (fail open) and the old path stays: the `Pick` fails and the robot asks the person.*</sub>

🔗 **Mã nguồn / Code:** [`decide`, the pure rule](../../robot_agent/options/reach_check.py#L23-L33) ·
[`_plan` and `on_step`, the hook](../../robot_agent/options/reach_check.py#L74-L103) ·
[`docs/reach_check.md`](../reach_check.md#L1-L26) ·
[tests: decide, once per sighting](../../tests/test_option_reach_check.py#L87-L103)

## Nhìn lại / Looking back

- Kiểm tra kế hoạch đọc như lúc chạy, chạy thử trong đầu bằng **một** bộ luật, rồi báo `problems` (có dòng, bước, lý do) và `unchecked` (điều chưa xét).<br><sub>*The plan check reads as a run reads, dry-runs with **one** rule book, then reports `problems` (line, step, reason) and `unchecked` (what was not judged).*</sub>
- `ok` chỉ đáng tin khi `checked` cũng đúng.<br><sub>*`ok` can be trusted only when `checked` is also true.*</sub>
- "Từ chối" ở đây là một báo cáo; việc có chặn chạy hay không là của bên gọi.<br><sub>*"Refused" here is a report; whether to block the run is the caller's job.*</sub>
- `reach_check` là chuyện khác: chèn bước dịch thân lúc chạy, mặc định tắt, không dữ liệu thì im.<br><sub>*`reach_check` is a different thing: it inserts a base shift at run time, off by default, silent without data.*</sub>

## Tự hỏi / Ask yourself

1. Kế hoạch trả về `ok: true, checked: false`. Có nên chạy luôn không?<br><sub>*A plan returns `ok: true, checked: false`. Should it just be run?*</sub>
2. Vì sao `find::cup && pick::cup` trên một dòng bị từ chối?<br><sub>*Why is `find::cup && pick::cup` on one line refused?*</sub>
3. Vật thấy cách 1,2 m về bên, tầm với 0,80 m, `max_shift` 0,30 m. `reach_check` làm gì?<br><sub>*An object is seen 1.2 m to the side, reach 0.80 m, `max_shift` 0.30 m. What does `reach_check` do?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Không nên tin: một phần kế hoạch chưa được xét, nên "đạt" chưa có nghĩa là chắc chắn. Xem danh sách `unchecked` trước.<br><sub>*Do not trust it: part of the plan was not judged, so "pass" is not certain. Read the `unchecked` list first.*</sub>
2. Mỗi bước cùng dòng phải đúng trước dòng và sau các bước anh em; `pick` không được dựa vào `find` cùng dòng, nên báo `precondition` ở dòng 1.<br><sub>*Each step of a line must hold before the line and after its siblings; the `pick` may not rely on the `find` of the same line, so line 1 gets a `precondition` problem.*</sub>
3. Không làm gì: cần dịch 1,2 − 0,8 + margin lớn hơn 0,30, nên `decide` trả `None` và `Pick` chạy (rồi hỏng) như cũ.<br><sub>*Nothing: the needed shift 1.2 − 0.8 + margin is above 0.30, so `decide` returns `None` and the `Pick` runs (and fails) as before.*</sub>

</details>

## Nơi thực tế không khớp với ý tưởng / Where reality does not match the idea

- **Không có gì trong repo chặn chạy theo kết quả kiểm tra.** Tìm trong `robot_agent`, chỉ đường API dùng `check_plan`; "từ chối" chỉ có hiệu lực khi bên gọi (đội robot) tự dùng nó.<br><sub>***Nothing in this repo blocks a run on the check's answer.** Searching `robot_agent`, only the API route uses `check_plan`; "refused" works only if the caller (the fleet) uses it.*</sub>
- **Kiểm tra không xét tầm với, tham số, hay vật có tồn tại không.** Kế hoạch "đạt" vẫn có thể hỏng ở `Pick` vì vật quá xa. `reach_check` không được nối vào kiểm tra kế hoạch; chúng là hai thứ riêng.<br><sub>***The check does not judge reach, parameters, or whether the object exists.** A "passed" plan can still fail at the `Pick` because the object is too far. `reach_check` is not wired into the plan check; they are separate.*</sub>
- **Hai bộ kiểm trước chạy.** Vòng lập kế hoạch có một cổng riêng `_check_plan` ([`phases/gate.py`](../../robot_agent/core/planning/phases/gate.py#L1-L21)); trang này chỉ nói về `POST /plan/check`, nên chưa so hai bên.<br><sub>***Two pre-run checks.** The planning loop has its own gate `_check_plan` ([`phases/gate.py`](../../robot_agent/core/planning/phases/gate.py#L1-L21)); this page covers only `POST /plan/check`, so the two were not compared.*</sub>
- **Dự đoán của tôi đúng hết** (6 kế hoạch, 5 giá trị `decide`, hook chèn một lần), nên không có chỗ sai để kể.<br><sub>*All my predictions were right (6 plans, 5 `decide` values, one insert by the hook), so there is no wrong prediction to report.*</sub>

## Chưa kiểm / Not checked

- Không gọi thật `POST /plan/check` qua máy chủ (chỉ gọi hàm `check_plan`); test API có trong `tests/test_plan_check_api.py` và đã đạt, nhưng demo không dùng nó.<br><sub>*The real `POST /plan/check` through a server was not called (only the `check_plan` function); the API test `tests/test_plan_check_api.py` exists and passed, but the demo does not use it.*</sub>
- `reach_check` chỉ chạy trên robot tự đặt (`glide`, `Grab`); không chạy trên robot thật hay mô phỏng, và không đo tỉ lệ `Pick` bị từ chối.<br><sub>*`reach_check` ran only on a made-up robot (`glide`, `Grab`); not on a real robot or a simulation, and the rate of refused picks was not measured.*</sub>
- Chưa có người mới đọc thử (newcomer read not done).<br><sub>*Newcomer read not done.*</sub>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Vai trò / Role |
|---|---|---|
| [`core/planning/plan_check.py`](../../robot_agent/core/planning/plan_check.py#L1-L250) | 250 | Kiểm tra kế hoạch<br><sub>*The plan check*</sub> |
| [`api/plan_check.py`](../../robot_agent/api/plan_check.py#L1-L35) | 35 | Đường `POST /plan/check`<br><sub>*The route*</sub> |
| [`options/reach_check.py`](../../robot_agent/options/reach_check.py#L1-L105) | 105 | Luật tầm với và hook<br><sub>*The reach rule and the hook*</sub> |
| [`tests/test_plan_check.py`](../../tests/test_plan_check.py#L1-L199) | 199 | Test kiểm tra kế hoạch<br><sub>*Plan check tests*</sub> |
| [`tests/test_option_reach_check.py`](../../tests/test_option_reach_check.py#L1-L175) | 175 | Test `reach_check`<br><sub>*`reach_check` tests*</sub> |
| [`tools/plan_check_reach_demo.py`](tools/plan_check_reach_demo.py#L1-L80) | 80 | Bản chạy thật của trang này<br><sub>*The real run of this page*</sub> |

Chạy lại lệnh sau để thấy kết quả.

<sub>*Re-run the command below to see the result.*</sub>

```text
PYTHONPATH=<worktree>:<worktree>/tests python docs/explain/tools/plan_check_reach_demo.py
```

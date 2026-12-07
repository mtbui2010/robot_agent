# Vòng lặp trợ lý (`assist_loop`): một nhiệm vụ, từng bước, với robot giả

# The assist loop (`assist_loop`): one task, step by step, with the fake robot

Bài này đi theo **một** câu lệnh, "Bring the apple from the desk to the dining table", từ lúc nghe đến lúc báo "xong". Mỗi mục chỉ thêm **một** ý. Tên trong code chỉ xuất hiện sau khi ý đã rõ.

<sub>*This page follows **one** sentence, "Bring the apple from the desk to the dining table", from the moment it is heard to the moment the robot says "done". Each section adds **one** idea. A name from the code appears only after the idea is clear.*</sub>

Mọi kết quả trong bài là **chạy thật** của [`tools/assist_loop_demo.py`](tools/assist_loop_demo.py) trên **robot giả** (`FakeRobot` của `tests/fakes.py`): LLM và bộ lập kế hoạch (planner) là kịch bản có sẵn. Không có ROS, máy chủ, LLM thật hay mạng. Chạy hai lần cho ra đúng cùng một kết quả.

<sub>*Every result in this page is a **real run** of [`tools/assist_loop_demo.py`](tools/assist_loop_demo.py) on the **fake robot** (`FakeRobot` of `tests/fakes.py`): the LLM and the planner are scripts. No ROS, no server, no real LLM, no network. Two runs gave exactly the same output.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Mục tiêu (goal):** điều phải đúng khi xong, ví dụ "táo nằm trên bàn ăn". Không phải việc phải làm.<br><sub>*Goal: what must be true at the end, e.g. "the apple is on the dining table". Not the work to do.*</sub>
- **Bước (step):** một lần gọi một kỹ năng (skill) của robot: `MoveTo`, `Find`, `Pick`, `Place`.<br><sub>*Step: one call of one robot skill: `MoveTo`, `Find`, `Pick`, `Place`.*</sub>
- **Cây hành vi (behaviour tree):** một danh sách lồng nhau, viết bằng **dữ liệu**, nói "làm gì, và nếu hỏng thì thử gì".<br><sub>*Behaviour tree: a nested list written as **data** that says "do this, and if it fails try that".*</sub>

| Mục / Section | Câu hỏi / Question |
|---|---|
| 1 | Vòng lặp gồm mấy giai đoạn?<br><sub>*How many phases has the loop?*</sub> |
| 2 | Câu nói thành mục tiêu thế nào, và khi chưa rõ thì sao?<br><sub>*How do words become goals, and what if they are unclear?*</sub> |
| 3 | Robot đọc câu trả lời "có / không" thế nào?<br><sub>*How does the robot read a "yes / no" answer?*</sub> |
| 4 | Ai lập kế hoạch, và ai kiểm kế hoạch?<br><sub>*Who makes the plan and who checks it?*</sub> |
| 5 | Chạy từng bước ra sao?<br><sub>*How are the steps run?*</sub> |
| 6 | Khi nào mới được nói "xong"?<br><sub>*When may the robot say "done"?*</sub> |
| 7 | Cây hành vi là gì?<br><sub>*What is a behaviour tree?*</sub> |
| 8 | Cây thay kế hoạch trong vòng lặp thế nào?<br><sub>*How does a tree replace the plan inside the loop?*</sub> |
| 9 | Cây gặp lỗi thì sao?<br><sub>*What happens when a tree meets a failure?*</sub> |

## 1. Ý tưởng: bốn giai đoạn nối tiếp / The idea: four phases in a row

Một câu nói của người không phải là lệnh cho động cơ. Nếu robot chạy ngay, nó có thể bắt nhầm bàn, hoặc báo "xong" khi chưa xong. Vì vậy câu nói đi qua **bốn giai đoạn (phase)**, mỗi giai đoạn trả lời một câu hỏi.

<sub>*A person's sentence is not a command for motors. If the robot ran it at once, it could pick the wrong table, or say "done" when it is not. So the sentence goes through **four phases**, each answering one question.*</sub>

![The four phases of one run: understand, plan, execute, final check](img/en/33_loop_phases.svg)

Hàm `_run_blocking` chỉ gọi bốn giai đoạn theo thứ tự. Giai đoạn nào kết thúc cả lần chạy (từ chối, hết câu hỏi, lỗi) thì dừng ngay, các giai đoạn sau không chạy.

<sub>*The function `_run_blocking` only calls the four phases in order. A phase that ends the whole run (a refusal, too many questions, an error) stops it at once and the later phases do not run.*</sub>

**Dự đoán / Prediction:** chuỗi sự kiện của lần chạy thường sẽ là `task_start`, `understand`, `plan`, một nhóm `step_*` cho mỗi bước, `goal_check`, `done`.

<sub>*The event order of a plain run should be `task_start`, `understand`, `plan`, a group of `step_*` per step, `goal_check`, `done`.*</sub>

**Kết quả / Result** (`assist_loop_demo.py plain`, robot giả, planner kịch bản, 1 lần gọi LLM):

<sub>*Result (`assist_loop_demo.py plain`, fake robot, scripted planner, 1 LLM call):*</sub>

```
events : task_start > reconcile > status > understand > status > gate > plan > step_start > step_verify > step_done (x5 steps) > status > goal_check > done
skills : move desk, find apple, pick apple, move dining table, place dining table, find apple
llm calls: 1 | planner calls: ['generate_plan'] | asked: []
done   : success | apple is at: dining table@kitchen
```

Đúng dự đoán, thêm hai sự kiện tôi chưa nhắc: `reconcile` (đọc vị trí robot lúc bắt đầu) và `gate` (kiểm kế hoạch, mục 4). Kỹ năng cuối cùng là một `find apple` nữa: đó là lần **nhìn lại** ở mục 6.

<sub>*As predicted, plus two events I had not named: `reconcile` (reads the robot's position at the start) and `gate` (the plan check, section 4). The last skill call is one more `find apple`: the **look back** of section 6.*</sub>

🔗 **Mã nguồn / Code:** [`_run_blocking`, the four phases](../../robot_agent/core/planning/assist_loop.py#L358-L399) ·
[`run_blocking`, the public entry](../../robot_agent/core/planning/assist_loop.py#L180-L185)

## 2. Hiểu câu nói và hỏi lại / Understanding the words and asking back

Câu "Put the mug on the table" có hai cái bàn trong nhà. Robot không đoán. Nó hỏi lại **một** câu, nghe trả lời, rồi hiểu lại.

<sub>*"Put the mug on the table" has two tables in the house. The robot does not guess. It asks **one** question, hears the answer, and understands again.*</sub>

Giai đoạn 1 gọi LLM (ở đây là kịch bản) để đổi câu nói thành danh sách **mục tiêu** `{type, object, from, to}`. Nếu mục tiêu còn mơ hồ (`to: "table"`), vòng lặp phát sự kiện `clarify`, hỏi qua kỹ năng `Ask` của robot, ghi câu trả lời vào hội thoại, rồi gọi lại bước hiểu.

<sub>*Phase 1 calls the LLM (a script here) to turn the sentence into a list of **goals** `{type, object, from, to}`. If a goal is vague (`to: "table"`), the loop emits a `clarify` event, asks through the robot's `Ask` skill, adds the answer to the dialogue, and runs the understanding again.*</sub>

**Dự đoán / Prediction:** 2 lần gọi LLM, robot hỏi 2 lần (câu hỏi, rồi câu đọc lại), rồi chạy như bình thường.

<sub>*2 LLM calls, the robot asks twice (the question, then the read-back), then the run goes on as usual.*</sub>

**Kết quả / Result** (`assist_loop_demo.py ask`, câu trả lời của người: "the dining table"):

<sub>*Result (`assist_loop_demo.py ask`, the person answers "the dining table"):*</sub>

```
events : task_start > reconcile > status > understand > clarify > status > understand > clarify > status > gate > plan > ...
asked  : ["Which table do you mean: side table in the living room or dining table in the kitchen?",
          "I will put the mug on the dining table in the kitchen. Is that right?"]
llm calls: 2 | planner calls: ['generate_plan'] | done: success
```

Đúng dự đoán. Điểm đáng chú ý: câu thứ hai **đọc lại** điều robot sẽ làm ("Is that right?"). Nghe nhầm một chữ có thể đưa cốc tới sai bàn, nên câu trả lời nghe qua micro được đọc lại. Câu gõ tay thì không cần (xem mục 3).

<sub>*As predicted. Worth noting: the second question **reads back** what the robot will do ("Is that right?"). One misheard word could take the mug to the wrong table, so an answer heard through a microphone is read back. A typed answer needs no read-back (see section 3).*</sub>

🔗 **Mã nguồn / Code:** [`_understand_round`](../../robot_agent/core/planning/phases/understand_rounds.py#L63-L72) ·
[`_ask_clarify`, the question and its limit](../../robot_agent/core/planning/phases/answer.py#L86-L101) ·
[doc: `docs/dialog.md`](../dialog.md#L1-L20)

## 3. Câu trả lời "có / không" được đọc thế nào / How a "yes / no" answer is read

Người nói "no, the sofa", "yet" (nghe nhầm "yes"), hoặc im lặng. Mỗi kiểu cần một cách xử lý khác nhau, nên robot không chỉ phân biệt "có" và "không có".

<sub>*A person says "no, the sofa", "yet" (a misheard "yes"), or nothing. Each needs a different reaction, so the robot does not only tell "yes" from "not yes".*</sub>

Hàm `read_yes_no` trả về một trong năm loại: `yes`, `no` (kèm phần sửa), `correction` (một câu mới, không có chữ "no"), `unclear` (tiếng ồn hoặc gần giống yes/no) và `silence`. Câu `unclear` được hỏi lại **một lần** ("yes or no?"). Chữ trong các danh sách yes/no nằm trong gói ngôn ngữ (language pack), không nằm trong code.

<sub>*`read_yes_no` returns one of five kinds: `yes`, `no` (with the correction), `correction` (a new sentence without "no"), `unclear` (noise or near yes/no) and `silence`. An `unclear` answer is asked again **once** ("yes or no?"). The yes/no words live in the language pack, not in the code.*</sub>

**Dự đoán / Prediction:** `yes`→yes; `no, the sofa`→no, phần sửa "the sofa"; `yet`→unclear; `the restroom one`→correction; rỗng→silence.

<sub>*`yes`→yes; `no, the sofa`→no with "the sofa"; `yet`→unclear; `the restroom one`→correction; empty→silence.*</sub>

**Kết quả / Result** (`assist_loop_demo.py yesno`, hàm thuần, không robot):

<sub>*Result (`assist_loop_demo.py yesno`, a pure function, no robot):*</sub>

```
'yes'              -> Reply(kind='yes', rest='')
'no, the sofa'     -> Reply(kind='no', rest='the sofa')
'yet'              -> Reply(kind='unclear', rest='yet')
'the restroom one' -> Reply(kind='correction', rest='the restroom one')
''                 -> Reply(kind='silence', rest='')
```

Đúng cả năm. Ngoài ra `dialog.ask` đặt cả lần chạy vào trạng thái "đang chờ câu trả lời": một câu **gõ** gửi vào lần chạy (`inject`) sẽ trả lời câu hỏi, thay vì thành một lệnh mới, và nó được ưu tiên hơn câu nghe qua micro. Phần này **chưa chạy** trong bài (mục "Chưa kiểm").

<sub>*All five correct. Also, `dialog.ask` puts the whole run in a "waiting for an answer" state: a **typed** answer injected into the run (`inject`) answers the question instead of becoming a new command, and it takes priority over the microphone. This part was **not run** in this page (see "Not checked").*</sub>

🔗 **Mã nguồn / Code:** [`read_yes_no`](../../robot_agent/interact/dialog.py#L187-L200) ·
[`ask_yes_no`, one re-ask](../../robot_agent/interact/dialog.py#L203-L215) ·
[`ask`, the run waits on the question](../../robot_agent/interact/dialog.py#L64-L100) ·
[the loop's `_ask_yes_no`](../../robot_agent/core/planning/phases/answer.py#L73-L84)

## 4. Lập kế hoạch và kiểm kế hoạch / Planning and checking the plan

Có mục tiêu rồi, ai nói robot phải đi đâu trước? Giai đoạn 2 nhờ một **planner** viết danh sách bước. Danh sách đó **chưa được tin**: nó phải qua các phép kiểm (`gate`) trước khi chạy.

<sub>*With the goal known, who says where the robot goes first? Phase 2 asks a **planner** to write the list of steps. That list is **not trusted yet**: it must pass the checks (`gate`) before it runs.*</sub>

Nếu kế hoạch không qua kiểm, nó **không bao giờ chạy**: lần chạy kết thúc với lý do là các phát hiện của phép kiểm. Trong bài này planner là kịch bản: nó luôn trả đúng năm bước (`MoveTo desk`, `Find`, `Pick`, `MoveTo dining table`, `Place`), nên ta chỉ xem được đường "qua kiểm", không xem đường "bị chặn".

<sub>*A plan that fails the checks **never runs**: the run ends with the findings of the checks as the reason. In this page the planner is a script that always returns the same five steps, so we see only the "passes" road, not the "blocked" road.*</sub>

🔗 **Mã nguồn / Code:** [`_plan_phase`](../../robot_agent/core/planning/phases/certify.py#L32-L68) ·
[the rule: one source of action rules, `CLAUDE.md`](../../CLAUDE.md#L10-L10)

## 5. Chạy từng bước và tự sửa / Running one step at a time and recovering

Một bước có thể hỏng: bàn bị ghế chặn, tay trượt. Giai đoạn 3 chạy **từng bước một** và sau mỗi bước nhìn kết quả, không chạy cả danh sách một mạch.

<sub>*A step can fail: a chair blocks the way, the hand slips. Phase 3 runs **one step at a time** and looks at the result after each, never the whole list in one go.*</sub>

Mỗi bước qua một nhóm sự kiện cố định: `step_start` (qua các cổng bảo vệ), `step_verify` (nhìn lại kết quả), `step_done`. Khi bước hỏng, một **bậc thang phục hồi (ladder)** lấy luật từ bảng khai báo: thử lại tại chỗ, đợi, tìm ở chỗ khác, hỏi người, hoặc nhờ planner lập lại. Mã lỗi nào không được thử lại (dừng khẩn cấp, bị hủy) thì dừng ngay.

<sub>*Each step goes through a fixed group of events: `step_start` (through the guards), `step_verify` (looks at the result), `step_done`. When a step fails, a **recovery ladder** takes its rules from a declared table: retry in place, wait, search elsewhere, ask a person, or ask the planner to replan. A failure code that must not be retried (emergency stop, cancelled) stops the run at once.*</sub>

**Dự đoán / Prediction:** nếu di chuyển tới bàn ăn hỏng một lần ("path blocked by a chair"), robot gọi `move` tới bàn ăn **hai lần**, không hỏi ai, không gọi planner.

<sub>*If the move to the dining table fails once ("path blocked by a chair"), the robot calls `move` to the dining table **twice**, asks nobody, calls no planner.*</sub>

Phần này chạy ở mục 9 cùng với cây hành vi, vì ở đó ta thấy luôn cách cây dùng lại bậc thang của vòng lặp.

<sub>*This is run in section 9 together with the behaviour tree, because there we also see how the tree reuses the loop's ladder.*</sub>

🔗 **Mã nguồn / Code:** [`_execute_phase`](../../robot_agent/core/planning/phases/execute.py#L36-L74) ·
[`_run_step`, guard, bind, run, verify](../../robot_agent/core/planning/phases/execute.py#L235-L262)

## 6. Khi nào mới được nói "xong" / When "done" may be said

Skill `Place` trả về "thành công", nhưng quả táo có thật sự nằm trên bàn? Robot không tin lời kỹ năng. Giai đoạn 4 hỏi: **mục tiêu có được nhìn thấy đúng không?**

<sub>*The `Place` skill returns "success", but is the apple really on the table? The robot does not trust the skill's word. Phase 4 asks: **are the goals seen to hold?***</sub>

Trong lần chạy ở mục 1, bước cuối là một `find apple` thừa: robot nhìn lại và sự kiện `goal_check` được phát. Chỉ khi các mục tiêu đúng, hàm `_final_check` mới kết thúc bằng `success`. Nếu không, kết quả là `failed` kèm danh sách mục tiêu chưa đúng.

<sub>*In the run of section 1 the last step is an extra `find apple`: the robot looks again and a `goal_check` event is emitted. Only when the goals hold does `_final_check` end with `success`. Otherwise the result is `failed` with the goals that do not hold.*</sub>

🔗 **Mã nguồn / Code:** [`_final_check`](../../robot_agent/core/planning/phases/verify_goals.py#L133-L148) ·
[test: done only by observation](../../tests/test_assist_loop_fake_robot.py#L33-L42)

## 7. Cây hành vi là gì / What a behaviour tree is

Mỗi lần có một mục tiêu quen ("đưa X từ A sang B"), nhờ LLM viết kế hoạch lại từ đầu thì chậm và có thể khác nhau mỗi lần. Ta muốn **một cách làm cố định cho từng loại mục tiêu**, và cả cách xử lý khi hỏng.

<sub>*For a familiar goal ("move X from A to B"), asking an LLM to write the plan from scratch each time is slow and may differ every time. We want **one fixed way per kind of goal**, including what to do when it fails.*</sub>

Cây là danh sách lồng nhau `[loại, *tham số]`. Ba nút ghép: `sequence` (làm lần lượt, dừng ở lỗi đầu tiên), `fallback` (thử cái tiếp theo sau một lỗi, dừng ở thành công đầu tiên), `retry n` (thử lại tối đa n lần). Lá là `cond` (chỉ **đọc**, không bao giờ hành động) và `act` / `ask` / `confirm` / `reply`. Cây của mục tiêu "on" đọc như một câu: *đã ở đó chưa? nếu chưa: lấy nó, đi, đặt xuống, kiểm tra*.

<sub>*A tree is a nested list `[type, *args]`. Three composite nodes: `sequence` (do in order, stop at the first failure), `fallback` (try the next after a failure, stop at the first success), `retry n` (try again up to n times). Leaves are `cond` (only **reads**, never acts) and `act` / `ask` / `confirm` / `reply`. The tree of an "on" goal reads like a sentence: *already there? if not: get it, go, put it down, check*.*</sub>

![The tree of an on goal: already there, get it, put it down, say it](img/en/33_tree_of_a_goal.svg)

Bộ chạy cây (`behavior_tree.tick`) thuần, không đồng hồ, không biết tên robot: nó chỉ gọi `host.cond`, `host.act`... và host quyết định các lá nghĩa là gì. Thử nó một mình, với host đơn giản trong đó `Pick` hỏng lần đầu:

<sub>*The tree runner (`behavior_tree.tick`) is pure: no clock, no robot names. It only calls `host.cond`, `host.act`... and the host decides what the leaves mean. Try it alone, with a tiny host where `Pick` fails the first time:*</sub>

```
tree = ["sequence", ["act", "Go"], ["retry", 2, ["act", "Pick"]], ["act", "Place"]]
```

**Dự đoán / Prediction:** các `act` được gọi theo thứ tự `Go, Pick, Pick, Place`; `retry` thành công ở lần thử thứ hai; cả cây `success`.

<sub>*The acts are called as `Go, Pick, Pick, Place`; `retry` succeeds on its second try; the whole tree is `success`.*</sub>

**Kết quả / Result** (`assist_loop_demo.py runner`):

<sub>*Result (`assist_loop_demo.py runner`):*</sub>

```
  0.0      act       success
  0.1.0    act       failure
  0.1.0    act       success
  0.1      retry     success
  0.2      act       success
  0        sequence  success
status: success | acts: ['Go', 'Pick', 'Pick', 'Place']
```

Đúng dự đoán. Cột đầu là **đường dẫn** (path) của nút trong cây: `0.1.0` là con thứ 0 của con thứ 1 của gốc. Cùng một đường dẫn `0.1.0` xuất hiện hai lần, vì `retry` chạy lại nút con đó.

<sub>*As predicted. The first column is the node's **path** in the tree: `0.1.0` is child 0 of child 1 of the root. The same path `0.1.0` appears twice because `retry` runs that child again.*</sub>

🔗 **Mã nguồn / Code:** [`tick` and `_tick`](../../robot_agent/core/planning/behavior_tree.py#L77-L107) ·
[`valid` and `fill`](../../robot_agent/core/planning/behavior_tree.py#L27-L75) ·
[doc: the runner](../bt_goal.md#L19-L22) ·
[unit tests of the runner](../../tests/test_option_bt_goal.py#L83-L106)

## 8. Cây thay kế hoạch trong vòng lặp thế nào / How a tree replaces the plan inside the loop

Cây chạy một mình thì chỉ là đồ chơi. Ta cần **cắm** nó vào đúng chỗ giữa giai đoạn 2 và 3, mà không viết lại vòng lặp.

<sub>*A tree on its own is a toy. We need to **plug** it in between phase 2 and phase 3 without rewriting the loop.*</sub>

Cách cắm là một **tùy chọn (option)** tên `bt_goal`, hai chỗ nối. Ở giai đoạn 2, `_plan_phase` hỏi dịch vụ `runs_goals`: "mọi mục tiêu đã có cây dùng được chưa?". Nếu có, planner **không được gọi**. Ở đầu giai đoạn 3, hook `on_run_goals` chạy cây của từng mục tiêu theo thứ tự. Cây là **dữ liệu của gói robot** (`planner.options.bt_goal.trees`), không nằm trong lõi (quy tắc 14 của repo). Robot không khai cây thì tùy chọn không làm gì.

<sub>*The plug is an **option** called `bt_goal` with two joints. In phase 2, `_plan_phase` asks the service `runs_goals`: "does every goal have a usable tree?". If so, the planner is **not called**. At the start of phase 3, the hook `on_run_goals` runs each goal's tree in order. The tree is **data of the robot package** (`planner.options.bt_goal.trees`), not in the core (repo rule 14). A robot with no declared trees makes the option do nothing.*</sub>

Mỗi lá `act` của cây gọi `try_step`: **chính đường đi của một bước** trong vòng lặp (`_run_step`), nên cổng bảo vệ, kiểm tra, ghi lại và sự kiện vẫn như cũ. Cây chỉ quyết định bước nào, theo thứ tự nào.

<sub>*Each `act` leaf of the tree calls `try_step`: the loop's **own step path** (`_run_step`), so guards, verification, records and events stay as they were. The tree only decides which step, in which order.*</sub>

**Dự đoán / Prediction:** cùng kỹ năng, cùng thứ tự, cùng kết quả như mục 1, nhưng `planner calls: []`, và nhật ký `bt_goal` ghi từng nút.

<sub>*Same skills, same order, same result as section 1, but `planner calls: []`, and the `bt_goal` log lists every node.*</sub>

**Kết quả / Result** (`assist_loop_demo.py tree`; cây "on" của mục 7 mở rộng, `bt_goal=1`):

<sub>*Result (`assist_loop_demo.py tree`; the "on" tree of section 7, extended, `bt_goal=1`):*</sub>

```
events : task_start > reconcile > status > understand > status > step_start > step_verify > step_done (x5) > status > goal_check > done
skills : move desk, find apple, pick apple, move dining table, place dining table, find apple
llm calls: 1 | planner calls: [] | asked: []        done: success
   0.0 cond placed apple dining table@kitchen -> failure
   0.1.0.0 cond holding apple -> failure
   0.1.0.1.0 cond hand_free -> success
   0.1.0.1.1 act MoveTo desk@study room -> success
   ... 0.1.0.1.3 act Pick apple -> success ... 0.1.2 act Place dining table@kitchen -> success
   0.1.3 cond placed apple dining table@kitchen -> success
   0 fallback -> success
```

Đúng dự đoán, và có một khác biệt tôi chưa dự đoán rõ: so với mục 1, dòng sự kiện **không còn `gate` và `plan`**. Cây không có "kế hoạch" để kiểm: các bước nó chạy không đi qua cổng chứng nhận kế hoạch (`_check`). Đó là điều tài liệu `docs/bt_goal.md` đã ghi ("Not covered"), nhưng thấy nó trong sự kiện thì rõ hơn. Mỗi bước vẫn qua các cổng bảo vệ từng bước.

<sub>*As predicted, with one difference I had not predicted clearly: compared with section 1, the event stream has **no `gate` and no `plan`**. A tree has no "plan" to check: the steps it runs do not pass the plan certification gate (`_check`). `docs/bt_goal.md` already says so ("Not covered"), but seeing it in the events makes it clear. Every step still passes the per-step guards.*</sub>

🔗 **Mã nguồn / Code:** [service `runs_goals`](../../robot_agent/options/bt_goal.py#L244-L252) ·
[`_plan_phase` asks it, no planner call](../../robot_agent/core/planning/phases/certify.py#L41-L43) ·
[hook `on_run_goals`](../../robot_agent/options/bt_goal.py#L281-L301) ·
[`_execute_phase` calls the hook](../../robot_agent/core/planning/phases/execute.py#L46-L47) ·
[the leaves of one goal's tree](../../robot_agent/options/bt_goal.py#L165-L222)

## 9. Cây gặp lỗi: bậc thang trong cây, rồi câu hỏi / A tree meets a failure: the ladder inside it, then a question

Ở mục 5 ta chờ thấy bậc thang phục hồi hoạt động. Trong cây có hai tầng: bậc thang của **vòng lặp** (bên trong mỗi `act`) và `retry` / `fallback` của **cây**. Ai làm trước?

<sub>*In section 5 we waited to see the recovery ladder work. Inside a tree there are two layers: the **loop's** ladder (inside each `act`) and the **tree's** `retry` / `fallback`. Which goes first?*</sub>

Mặc định bậc thang của vòng lặp đi trước: `act` gọi `try_step(..., ladder=True)`, các bước phục hồi (thử lại, tìm, hỏi) chạy xong trước khi `act` trả về. Chỉ **một** bậc bị giữ lại: bậc "nhờ planner lập lại" (dịch vụ `no_replan`), vì cây tự lo phần đó. Nếu cây hết cách, chính sách `exhausted` quyết định: mặc định `ask_or_stop` hỏi người **một lần** nếu người giúp được (mất vật, bị chặn...), còn lỗi phần cứng thì báo và dừng.

<sub>*By default the loop's ladder goes first: `act` calls `try_step(..., ladder=True)`, and the recovery steps (retry, search, ask) run before `act` returns. Only **one** rung is held back: "ask the planner to replan" (service `no_replan`), because the tree takes care of that itself. When the tree has no way left, the `exhausted` policy decides: the default `ask_or_stop` asks a person **once** when a person can help (lost object, blocked...), while a hardware fault is reported and the run stops.*</sub>

**Dự đoán A / Prediction A:** di chuyển tới bàn ăn hỏng một lần: `move` bàn ăn hai lần, một sự kiện `recover` kiểu `retry`, không hỏi, không planner.

<sub>*The move to the dining table fails once: `move` dining table twice, one `recover` event of kind `retry`, no question, no planner.*</sub>

**Kết quả A / Result A** (`assist_loop_demo.py blocked`):

<sub>*Result A (`assist_loop_demo.py blocked`):*</sub>

```
skills : move desk, find apple, pick apple, move dining table, move dining table, place dining table, find apple
llm calls: 1 | planner calls: [] | asked: []        done: success
recover events: [('retry', None)]
```

Đúng dự đoán A.

<sub>*Prediction A was right.*</sub>

**Dự đoán B / Prediction B:** quả táo nằm trên quầy bếp, không phải trên bàn làm việc. Tôi dự đoán robot sẽ hỏi câu trình đơn "Shall I look again here, look somewhere else, or stop?" và câu trả lời "stop" sẽ dừng lần chạy.

<sub>*The apple is on the kitchen counter, not on the desk. I predicted the robot would ask the menu question "Shall I look again here, look somewhere else, or stop?" and that the answer "stop" would end the run.*</sub>

**Kết quả B / Result B:** **sai**. Robot không hỏi câu trình đơn. Bậc thang của vòng lặp tìm ở sofa, bàn phụ, ngăn kéo (mở ngăn kéo!), rồi hỏi câu **riêng của vòng lặp**: "I couldn't find the apple. Where is it?". Câu trình đơn thuộc tùy chọn `ask_next`, mà demo không bật. Tôi đổi câu trả lời thành "the counter" và chạy lại (`assist_loop_demo.py stuck`):

<sub>***Wrong.** The robot did not ask the menu question. The loop's ladder searched the sofa, the side table and the drawer (it opened the drawer!), then asked the **loop's own** question: "I couldn't find the apple. Where is it?". The menu question belongs to option `ask_next`, which the demo does not turn on. I changed the answer to "the counter" and ran again (`assist_loop_demo.py stuck`):*</sub>

```
skills : move desk, find apple, move sofa, find apple, move side table, find apple, move drawer, open_drawer drawer, find apple,
         ask "I couldn't find the apple. Where is it?", move counter, find apple, pick apple, move dining table, place dining table, find apple
llm calls: 2 | planner calls: [] | asked: ["I couldn't find the apple. Where is it?"]     done: success
exhausted rows: [{'goal': 0, 'status': 'exhausted', 'action': 'memory', 'code': 'absent', 'rung': 'planner'}]
```

Nhật ký `exhausted` có `action: memory`: câu trả lời của người đã vào bộ nhớ vật, và cây được chạy **thêm một lần** với nơi mới ("counter") thay vì bỏ cuộc. Không gọi planner, và robot chỉ hỏi một lần.

<sub>*The `exhausted` row says `action: memory`: the person's answer went into the object memory, and the tree was run **once more** with the new place ("counter") instead of giving up. No planner call, and the robot asked only once.*</sub>

🔗 **Mã nguồn / Code:** [`try_step`, with or without the ladder](../../robot_agent/core/planning/option_services.py#L74-L97) ·
[`_exhausted`, the policy after a tree fails](../../robot_agent/options/bt_goal.py#L324-L348) ·
[`exhausted_action`, pure](../../robot_agent/options/bt_goal.py#L120-L128) ·
[doc: what happens when the tree has no way left](../bt_goal.md#L33-L42) ·
[test: blocked move, the ladder in the tree](../../tests/test_option_bt_goal.py#L297-L303)

## Chỗ thực tế khác với ý tưởng / Where reality does not match the idea

- **Cây bỏ qua cổng chứng nhận kế hoạch.** Với mục tiêu có cây, không có sự kiện `gate` và `plan` (mục 8). Chỉ các cổng từng bước còn lại. Tài liệu đã nói; nhưng điều này nghĩa là một cây khai sai (ví dụ đặt xuống mà chưa nhặt) **không bị kiểm như một kế hoạch**. Kiểm tra duy nhất còn lại là `_final_check`.<br><sub>*A tree skips the plan certification gate. A goal with a tree has no `gate` and no `plan` event (section 8). Only the per-step guards remain. The docs say so; but it means a wrongly declared tree (e.g. put down before pick up) is **not checked like a plan**. The only check left is `_final_check`.*</sub>
- **Dự đoán B sai** (mục 9): tôi nhớ nhầm câu hỏi trình đơn là mặc định. Nó thuộc `ask_next`, tùy chọn khác. Tài liệu `docs/bt_goal.md` nhắc "option `ask_next`'s menu when on", nhưng đọc nhanh dễ nghĩ là luôn có.<br><sub>*Prediction B was wrong (section 9): I remembered the menu question as the default. It belongs to `ask_next`, another option. `docs/bt_goal.md` mentions "option `ask_next`'s menu when on", but a quick read suggests it is always there.*</sub>
- **Bậc thang mở ngăn kéo để tìm táo** (mục 9, `open_drawer drawer@kitchen`) khi chỉ cần tìm. Đây là hành vi đã khai báo của robot giả; không biết trên robot thật có chấp nhận không (chưa kiểm).<br><sub>*The ladder opened a drawer to look for the apple (section 9, `open_drawer drawer@kitchen`) when only a search was needed. This is declared behaviour of the fake robot; whether a real robot accepts it was not checked.*</sub>
- **Nhiễu trong demo:** `FakeState` không có thuộc tính `cm`, nên mỗi lần chạy in vài dòng `teleop stop_all: 'FakeState' object has no attribute 'cm'` (cảnh báo log, không ảnh hưởng kết quả). Đây là chỗ test double chưa đầy đủ, không phải lỗi của lõi.<br><sub>*Noise in the demo: `FakeState` has no attribute `cm`, so each run prints a few `teleop stop_all: 'FakeState' object has no attribute 'cm'` lines (log warnings, no effect on the result). The test double is incomplete here; it is not a bug of the core.*</sub>
- **`assist_loop.py` còn lớn:** 561 dòng, và lớp `AssistLoop` kế thừa từ chuỗi mixin giai đoạn cộng bốn lớp khác. Bốn giai đoạn trong bài đọc được vì `_run_blocking` ngắn, nhưng để theo một bước đến cùng ta phải mở nhiều tệp (`phases/*`, `step_ladder`, `option_services`...).<br><sub>*`assist_loop.py` is still big: 561 lines, and `AssistLoop` inherits from the phase mixins plus four other classes. The four phases read well because `_run_blocking` is short, but to follow one step to the end you open several files (`phases/*`, `step_ladder`, `option_services`...).*</sub>

## Chưa kiểm / Not checked

- Đường `dialog.ask` có luồng và `inject` (câu gõ trả lời câu hỏi): demo không có `RunManager`, nên `current_run()` có lẽ là `None` và `ask` đi thẳng tới kỹ năng (chưa xác minh). Test của repo có phủ phần này; tôi không chạy chúng riêng.<br><sub>*The threaded `dialog.ask` road with `inject` (a typed answer answering the question): the demo has no `RunManager`, so `current_run()` is probably `None` and `ask` goes straight to the skill (not verified). Repo tests cover it; I did not run them separately.*</sub>
- Đường "kế hoạch bị chặn" (mục 4), chính sách `sage_once`, và nhánh `mixed` (một số mục tiêu có cây, số khác không): chưa chạy.<br><sub>*The "plan blocked" road (section 4), policy `sage_once`, and the `mixed` branch (some goals with a tree, some without): not run.*</sub>
- Một lần quan sát phụ: khi tôi để câu trả lời của người là "stop" cho câu "Where is it?", lần chạy vẫn `success` (có thể vì LLM kịch bản trả về cùng một đáp án cho mọi lời gọi). Tôi **chưa tìm nguyên nhân**, nên không kết luận gì về cách robot xử lý chữ "stop" ở câu đó.<br><sub>*One side observation: when I let the person's answer to "Where is it?" be "stop", the run still ended in `success` (possibly because the scripted LLM returns the same answer to every call). I did **not** look into the cause, so I conclude nothing about how the robot treats the word "stop" at that question.*</sub>
- Robot thật, LLM thật, planner thật (embodiplan): không dùng. Mọi kết quả chỉ đúng cho robot giả, kịch bản này, nhà `env_sim_house.json`.<br><sub>*Real robot, real LLM, real planner (embodiplan): not used. Every result holds only for the fake robot, this script, the `env_sim_house.json` house.*</sub>
- Đọc thử bởi người mới (newcomer read): chưa làm.<br><sub>*Newcomer read: not done.*</sub>

## Nhìn lại / Looking back

- Một lần chạy là **bốn giai đoạn**: hiểu, lập kế hoạch, chạy từng bước, nhìn lại. Giai đoạn nào cũng có thể kết thúc cả lần chạy.<br><sub>*One run is **four phases**: understand, plan, execute, look back. Any phase can end the whole run.*</sub>
- Chỉ khi **nhìn thấy** mục tiêu đúng thì mới báo "xong".<br><sub>*"Done" is said only when the goals are **seen** to hold.*</sub>
- Robot hỏi lại khi chưa rõ, và đọc lại câu trả lời nghe qua micro. Câu trả lời được phân thành năm loại, không chỉ "có / không".<br><sub>*The robot asks back when unclear and reads back an answer heard through the microphone. An answer is sorted into five kinds, not just "yes / no".*</sub>
- Cây hành vi là **dữ liệu** trong gói robot. Nó thay planner cho các mục tiêu có cây, nhưng vẫn đi qua đường bước và bậc thang phục hồi của vòng lặp.<br><sub>*A behaviour tree is **data** in the robot package. It replaces the planner for goals that have a tree, but still goes through the loop's step path and recovery ladder.*</sub>

## Tự hỏi / Ask yourself

1. Vì sao dòng sự kiện của lần chạy có cây không có `plan` và `gate`? Điều đó có nguy hiểm không?<br><sub>*Why does the event stream of a run with a tree have no `plan` and no `gate`? Is that dangerous?*</sub>

2. Bước `Place` trả về thành công, nhưng táo vẫn chưa nằm trên bàn. Robot nói gì, và ở giai đoạn nào?<br><sub>*The `Place` step returns success but the apple is not on the table. What does the robot say, and in which phase?*</sub>

3. Trong `["sequence", ["act","Go"], ["retry", 2, ["act","Pick"]], ["act","Place"]]`, `Pick` hỏng **cả hai** lần. Những `act` nào được gọi, và trạng thái của cả cây là gì?<br><sub>*In `["sequence", ["act","Go"], ["retry", 2, ["act","Pick"]], ["act","Place"]]`, `Pick` fails **both** times. Which acts are called, and what is the status of the whole tree?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Với mục tiêu có cây, vòng lặp không gọi planner, nên không có kế hoạch để kiểm hay hiển thị. Các bước vẫn qua cổng bảo vệ từng bước. Rủi ro là một cây khai sai không bị kiểm như một kế hoạch; chỉ `_final_check` bắt được hậu quả (mục 8).<br><sub>*With a goal that has a tree the loop does not call the planner, so there is no plan to check or show. The steps still pass the per-step guards. The risk is that a wrongly declared tree is not checked like a plan; only `_final_check` catches the consequence (section 8).*</sub>

2. Giai đoạn 4 (`_final_check`): robot nhìn lại, mục tiêu "táo trên bàn" không đúng, nên kết thúc `failed` với danh sách mục tiêu chưa đúng, không phải `success` (mục 6). Phần "nhìn lại" này tôi đọc từ code và từ lần nhìn thành công; **chưa chạy** trường hợp thất bại.<br><sub>*Phase 4 (`_final_check`): the robot looks again, the goal "apple on the table" does not hold, so the run ends `failed` with the goals that do not hold, not `success` (section 6). I read this from the code and from the successful look; I did **not run** the failing case.*</sub>

3. `Go`, `Pick`, `Pick`. `retry` hết 2 lần và trả `failure`, nên `sequence` dừng ngay: `Place` **không** được gọi, và cả cây là `failure` (mục 7). Khi đó `bt_goal` chuyển sang chính sách `exhausted` (mục 9).<br><sub>*`Go`, `Pick`, `Pick`. `retry` uses its 2 tries and returns `failure`, so the `sequence` stops: `Place` is **not** called and the whole tree is `failure` (section 7). Then `bt_goal` goes to the `exhausted` policy (section 9).*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Việc / What |
|---|---|---|
| [`assist_loop.py`](../../robot_agent/core/planning/assist_loop.py#L358-L399) | 358-399 | Bốn giai đoạn của một lần chạy<br><sub>*The four phases of one run*</sub> |
| [`understand_rounds.py`](../../robot_agent/core/planning/phases/understand_rounds.py#L63-L72) | 63-72 | Một vòng hiểu câu nói<br><sub>*One round of understanding*</sub> |
| [`answer.py`](../../robot_agent/core/planning/phases/answer.py#L57-L101) | 57-101 | Hỏi, hỏi lại, câu hỏi làm rõ<br><sub>*Ask, ask again, clarify question*</sub> |
| [`dialog.py`](../../robot_agent/interact/dialog.py#L64-L215) | 64-215 | Hỏi người, đọc "có / không"<br><sub>*Asking a person, reading "yes / no"*</sub> |
| [`certify.py`](../../robot_agent/core/planning/phases/certify.py#L32-L68) | 32-68 | Giai đoạn lập kế hoạch<br><sub>*The plan phase*</sub> |
| [`execute.py`](../../robot_agent/core/planning/phases/execute.py#L36-L74) | 36-74 | Giai đoạn chạy từng bước<br><sub>*The execute phase*</sub> |
| [`verify_goals.py`](../../robot_agent/core/planning/phases/verify_goals.py#L133-L148) | 133-151 | Nhìn lại cuối cùng<br><sub>*The final check*</sub> |
| [`behavior_tree.py`](../../robot_agent/core/planning/behavior_tree.py#L27-L107) | 27-107 | Bộ chạy cây thuần<br><sub>*The pure tree runner*</sub> |
| [`bt_goal.py`](../../robot_agent/options/bt_goal.py#L165-L348) | 165-348 | Tùy chọn cắm cây vào vòng lặp<br><sub>*The option that plugs trees into the loop*</sub> |
| [`option_services.py`](../../robot_agent/core/planning/option_services.py#L74-L97) | 74-97 | `try_step`: một bước cho tùy chọn<br><sub>*`try_step`: one step for an option*</sub> |
| [`assist_loop_demo.py`](tools/assist_loop_demo.py) | - | Lần chạy thật của bài<br><sub>*The real run of this page*</sub> |

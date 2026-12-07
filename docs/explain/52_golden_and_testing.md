# `robot_agent`: vết vàng (golden trace), `make ci`, và vì sao tái cấu trúc phải chạy lại giống hệt từng byte

# `robot_agent`: golden traces, `make ci`, and why a refactor must replay byte for byte

Bài này trả lời một câu hỏi: **sau khi sắp xếp lại code, làm sao biết robot vẫn làm đúng như trước?** Mỗi phần thêm đúng **một** ý. Tên trong code chỉ xuất hiện sau khi ý đã rõ.

<sub>*This page answers one question: **after we rearrange the code, how do we know the robot still does what it did before?** Each section adds exactly **one** idea. A name from the code appears only after the idea is clear.*</sub>

Các con số trong bài là **kết quả chạy thật** trong một **bản sao tạm** của repo, bằng [`tools/golden_testing_demo.py`](tools/golden_testing_demo.py) và `make ci`. Không có ROS, máy chủ mô hình, robot hay mạng. Repo thật không bị sửa.

<sub>*The numbers in this page are **real runs** in a **scratch copy** of the repo, made by [`tools/golden_testing_demo.py`](tools/golden_testing_demo.py) and by `make ci`. No ROS, no model server, no robot, no network. The real repo is not edited.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Băng ghi (cassette):** một tệp JSON ghi lại mọi việc một lần chạy của vòng lặp đã làm.<br><sub>*Cassette: one JSON file that records everything one run of the loop did.*</sub>
- **Vết vàng (golden trace):** băng ghi được coi là "đáp án đúng". Chạy lại mà khác nó thì test đỏ.<br><sub>*Golden trace: a cassette treated as "the right answer". A replay that differs from it turns the test red.*</sub>
- **Đột biến (mutation):** cố ý làm hỏng một hành vi trong một bản sao, rồi xem có test nào đỏ không.<br><sub>*Mutation: break one behaviour on purpose in a copy, then see whether any test turns red.*</sub>

## 1. Vấn đề: "tôi chỉ dời code thôi mà" / The problem: "I only moved some code"

Giả sử bạn tách một hàm dài thành ba hàm nhỏ. Bạn tin là robot vẫn hành xử y như cũ. Nhưng niềm tin không phải bằng chứng. Test mới viết cho code mới chỉ kiểm tra **những gì code mới đang làm**, nên nếu code mới lỡ đổi hành vi, test mới sẽ đổi theo và vẫn xanh.

<sub>*Say you split one long function into three small ones. You believe the robot still behaves as before. But a belief is not proof. A new test written for the new code only checks **what the new code does**, so if the new code changed the behaviour by accident, the new test would agree with it and stay green.*</sub>

Cần một nhân chứng **không phụ thuộc vào code mới**: một bản ghi được làm trên code **cũ**, trước khi sửa. Đó là vết vàng. Quy tắc của repo: một tái cấu trúc phải **chứng minh hành vi giống hệt** bằng cách chạy lại các vết vàng ([CLAUDE.md](../../CLAUDE.md#L27-L30)).

<sub>*We need a witness that does **not depend on the new code**: a recording made on the **old** code, before the change. That is the golden trace. The rule of the repo: a refactor must **prove identical behaviour** by replaying the golden traces ([CLAUDE.md](../../CLAUDE.md#L27-L30)).*</sub>

🔗 **Mã nguồn / Code:** [the rule and the commands before "done"](../../CLAUDE.md#L27-L30) ·
[golden traces in the testing guide](../../docs/testing.md#L13-L22)

## 2. Một băng ghi chứa gì / What a cassette holds

![Scenario, record once, cassette, replay, diff: how a golden trace works](img/en/52_golden_cassette.svg)

Một **kịch bản (scenario)** là dữ liệu thuần: một căn nhà giả, robot giả (`fakebot`), mô hình ngôn ngữ giả có kịch bản, bộ lập kế hoạch giả. Vòng lặp thật `AssistLoop` chạy trên đó và mọi thứ được ghi thành năm phần:

<sub>*A **scenario** is plain data: a made-up flat, a fake robot (`fakebot`), a scripted fake language model, a scripted planner. The real `AssistLoop` runs on it and everything is recorded in five sections:*</sub>

| Phần / Section | Ghi gì / What it records |
|---|---|
| `llm_calls` | mỗi lần gọi mô hình: mã băm (hash) của prompt và câu trả lời<br><sub>*each model call: hash of the prompt and the answer*</sub> |
| `planner_calls` | mỗi lần gọi bộ lập kế hoạch (`generate_plan`, `replan`)<br><sub>*each planner call (`generate_plan`, `replan`)*</sub> |
| `robot_calls` | mỗi lần gọi một kỹ năng của robot: tên, tham số, kết quả<br><sub>*each skill call of the robot: name, params, result*</sub> |
| `events` | mọi sự kiện `run_blocking` phát ra<br><sub>*every event `run_blocking` emits*</sub> |
| `final` | trạng thái cuối: robot, niềm tin về thế giới, nhật ký, bản ghi lần chạy<br><sub>*end state: robot, belief about the world, log, run record*</sub> |

Ví dụ thật, băng `fetch_success` (lấy quả táo): 1 lần gọi mô hình, 1 lần gọi bộ lập kế hoạch, 12 lần gọi kỹ năng, 25 sự kiện, tệp nặng 23 790 byte. Có **21** băng như vậy ở `tests/golden/cassettes/` và **67** băng ở `tests/golden/set_cassettes/` (mỗi bước tổng quát hóa thêm một nhóm). Cộng thêm `default_path.json` với 4 kịch bản gọn hơn.

<sub>*A real example, the cassette `fetch_success` (fetch an apple): 1 model call, 1 planner call, 12 skill calls, 25 events, a file of 23,790 bytes. There are **21** such cassettes in `tests/golden/cassettes/` and **67** in `tests/golden/set_cassettes/` (each generalization step adds a group). Plus `default_path.json` with 4 shorter scenarios.*</sub>

Vì sao tin được nhân chứng này? Vì ba lẽ: băng chỉ được **ghi một lần** và hàm ghi **từ chối ghi đè** (`FileExistsError`); lúc ghi, kịch bản chạy **hai lần** và hai lần phải bằng nhau (không thì kịch bản không xác định, bị loại); và mỗi băng mới mang theo **commit** nó được ghi trên đó.

<sub>*Why can we trust this witness? Three reasons: a cassette is **recorded once** and the record function **refuses to overwrite** (`FileExistsError`); at record time the scenario runs **twice** and both runs must agree (otherwise the scenario is not deterministic and is refused); and each new cassette carries the **commit** it was recorded on.*</sub>

🔗 **Mã nguồn / Code:** [the five sections and what a run captures](../../tests/golden/harness.py#L1-L18) ·
[`record`: two runs must agree, never overwrite](../../tests/golden/harness.py#L295-L309) ·
[scenarios as data](../../tests/golden/scenarios.py#L1-L8)

## 3. Chạy lại: mô hình trả lời từ băng, kết quả so từng phần / Replay: the model answers from the cassette, the result is compared section by section

Khi chạy lại, vòng lặp thật chạy lần nữa trên cùng kịch bản. Chỗ duy nhất đổi là **mô hình**: nó không chạy thật mà trả lời bằng câu đã ghi cho đúng prompt đó (tìm theo mã băm). Nếu prompt đổi dù một chữ, mã băm đổi, băng không có câu trả lời cho nó, và `llm_calls` sẽ lệch.

<sub>*On replay the real loop runs again on the same scenario. The only thing that changes is the **model**: it does not run for real but answers with the recorded text for that exact prompt (looked up by hash). If the prompt changes by one word, its hash changes, the cassette has no answer for it, and `llm_calls` will differ.*</sub>

Trước khi so sánh, dữ liệu được **chuẩn hóa (normalised)**: bỏ những khóa luôn đổi giữa hai lần chạy (đồng hồ, `run_id`, thời gian chạy), đổi số trông như giờ hệ thống thành `<epoch>`, đổi đường dẫn tạm thành `<tmp>`. Sau đó hai bên phải **bằng nhau tuyệt đối**. Nếu khác, test in một diff theo từng phần, kèm chỗ khác đầu tiên.

<sub>*Before comparing, the data is **normalised**: keys that always change between two runs are dropped (clocks, `run_id`, timings), numbers that look like wall-clock time become `<epoch>`, temp paths become `<tmp>`. After that the two sides must be **exactly equal**. If not, the test prints a diff per section, with the first difference.*</sub>

Chạy thật một bản sao không đổi: `pytest tests/golden tests/test_default_path_golden.py` cho **112 passed trong 2.6 s** (xem bước 4). Mỗi băng là một test: `test_the_cassette_replays_identically[tên_băng]`.

<sub>*A real run of an unchanged copy: `pytest tests/golden tests/test_default_path_golden.py` gives **112 passed in 2.6 s** (see step 4). Each cassette is one test: `test_the_cassette_replays_identically[name]`.*</sub>

🔗 **Mã nguồn / Code:** [`normal`: drop clocks and ids](../../tests/golden/harness.py#L57-L76) ·
[`CassetteLLM`: answer by prompt hash](../../tests/golden/harness.py#L79-L103) ·
[`run_scenario`](../../tests/golden/harness.py#L257-L275) ·
[`diff`: one section at a time](../../tests/golden/harness.py#L317-L330) ·
[the test of every cassette](../../tests/golden/test_golden_cassettes.py#L15-L17)

## 4. Thử thật: đổi một dòng, xem vết vàng đỏ / The real experiment: change one line and see the golden go red

Demo sao chép `robot_agent/`, `tests/`, `tools/` sang một thư mục tạm, đổi **đúng một dòng** trong bản sao, rồi chạy các test vàng. Mỗi lần dùng một bản sao mới.

<sub>*The demo copies `robot_agent/`, `tests/` and `tools/` to a temporary folder, changes **exactly one line** in the copy, then runs the golden tests. Each try uses a fresh copy.*</sub>

**Dự đoán trước khi chạy:** (a) không đổi: xanh. (b) viết `r.replans += 1` thành `r.replans = r.replans + 1`: xanh, vì hành vi như cũ. (c) đổi số lần lập kế hoạch lại tối đa từ 3 thành 0 trong `loop.py`: **đỏ**, nhiều băng có replan. (d) đổi 6 thành 5: tôi không chắc, đoán xanh. (e) đổi 6 thành 0 trong `loop_config.py`: đỏ.

<sub>**Prediction before the run:** *(a) no change: green. (b) write `r.replans += 1` as `r.replans = r.replans + 1`: green, the behaviour is the same. (c) change the maximum number of replans from 3 to 0 in `loop.py`: **red**, many cassettes have a replan. (d) change 6 to 5: not sure, I guess green. (e) change 6 to 0 in `loop_config.py`: red.*</sub>

**Kết quả thật** (python `sym`, 112 test mỗi lần, mỗi lần 2.5 đến 3.8 s):

<sub>***Real result** (python `sym`, 112 tests each time, 2.5 to 3.8 s each):*</sub>

```text
--- none: no change at all
    111 passed, 1 skipped in 2.52s
--- same behaviour: the same thing written another way
    111 passed, 1 skipped in 2.56s
--- shadowed default 3 -> 0: the plain loop's replan budget (AssistLoop sets its own)
    111 passed, 1 skipped in 2.59s
--- replan budget 6 -> 5: AssistLoop may replan one time fewer
    111 passed, 1 skipped in 2.62s
--- replan budget 6 -> 0: AssistLoop may never ask for a new plan
    13 failed, 98 passed, 1 skipped in 2.56s
    red: test_the_cassette_replays_identically[bt_goal_absent_sage_replan]
    red: test_the_cassette_replays_identically[find_miss_replan]
    red: test_the_cassette_replays_identically[pick_fails_twice_replan]
    ... (13 red in all: 4 + 8 cassettes, and test_the_default_path_is_unchanged)
```

Dự đoán (c) **sai**: đổi 3 thành 0 trong `loop.py` vẫn xanh. Lý do: `AssistLoop` đặt ngân sách riêng là **6** trong `loop_config.py`, đè lên số 3 của vòng lặp cơ sở. Tôi đã sửa nhầm dòng không chạy với `AssistLoop` (xem phần "Chỗ thực tế khác ý tưởng"). Dự đoán (d) **đúng** nhưng không đáng mừng: bớt một lần replan mà không băng nào đỏ, nghĩa là không băng nào cần lần replan thứ sáu.

<sub>Prediction (c) was **wrong**: changing 3 to 0 in `loop.py` stays green. The reason: `AssistLoop` sets its own budget of **6** in `loop_config.py`, which overrides the 3 of the base loop. I had changed a line `AssistLoop` does not use (see "Where reality does not match the idea"). Prediction (d) was **right** but not good news: one replan fewer and no cassette turns red, which means no cassette needs a sixth replan.</sub>

Dòng 6 thành 0 cho ra diff dễ đọc. Với băng `bt_goal_absent_sage_replan`, harness in ra:

<sub>*The change of 6 to 0 gives a readable diff. For the cassette `bt_goal_absent_sage_replan`, the harness prints:*</sub>

```text
== planner_calls: 1 recorded, 0 now; first difference at item 0
-{"call": "replan", "completed": ["MoveTo shelf@loft"], "failed": {"action": "Find", "object": "gizmo"}, ...
== robot_calls: 17 recorded, 6 now; first difference at item 6
```

Đọc: lẽ ra robot gọi bộ lập kế hoạch 1 lần để lập lại kế hoạch, giờ không gọi; 17 lần gọi kỹ năng còn 6. Diff nói đúng **ai** khác và **từ chỗ nào**.

<sub>*Read it: the robot should have called the planner once to replan, now it does not; 17 skill calls become 6. The diff says exactly **what** differs and **from where**.*</sub>

🔗 **Mã nguồn / Code:** [`golden_testing_demo.py`: the scratch copy and the one-line changes](tools/golden_testing_demo.py#L19-L32) ·
[the live budget, `AssistLoop`](../../robot_agent/core/planning/loop_config.py#L65) ·
[the shadowed default, base loop](../../robot_agent/core/planning/loop.py#L345)

## 5. `make ci`: cổng trước mỗi commit / `make ci`: the gate before each commit

![One small step, make ci, mutation check, budgets, commit](img/en/52_refactor_proof.svg)

`make ci` chạy hai thứ theo thứ tự: `make lint-core` rồi `make test`. Mỗi thứ **một lần**. `lint-core` chạy `tools/lint_arch.py` (lớp, cỡ, dây nối tùy chọn) và đếm tên robot cụ thể trong lõi (phải là 0). `make test` là toàn bộ pytest, trong đó có các vết vàng.

<sub>*`make ci` runs two things in order: `make lint-core` then `make test`, each **once**. `lint-core` runs `tools/lint_arch.py` (layers, size, option wiring) and counts robot-specific names in the core (must be 0). `make test` is the whole pytest, and the golden traces are part of it.*</sub>

Chạy thật trong worktree của bài này: `lint-core` báo `0 new finding(s)` và tổng tên robot `0`; `make test` cho **6249 passed, 7 skipped trong 119.37 s**; dòng cuối `ci passed: lint-core + test`.

<sub>*A real run in this page's worktree: `lint-core` reports `0 new finding(s)` and a robot-name total of `0`; `make test` gives **6249 passed, 7 skipped in 119.37 s**; the last line is `ci passed: lint-core + test`.*</sub>

Với một tái cấu trúc, `make ci` chưa đủ. [CLAUDE.md](../../CLAUDE.md#L27-L30) đòi thêm ba script của `dev-principles` (`layers.py`, `size_baseline.py --check`, `literal_scan.py ... --check`), và **các mức nền (baseline) không được tăng**. Ta không chạy ba script này trong bài (xem "Chưa chạy").

<sub>*For a refactor `make ci` is not enough. [CLAUDE.md](../../CLAUDE.md#L27-L30) asks for three more `dev-principles` scripts (`layers.py`, `size_baseline.py --check`, `literal_scan.py ... --check`), and the **baselines must not grow**. We did not run these three in this page (see "Not run").*</sub>

🔗 **Mã nguồn / Code:** [`ci`, `test`, `lint-core` in the Makefile](../../Makefile#L262-L294) ·
[testing guide: what `make ci` is](../../docs/testing.md#L3-L4) ·
[the test that checks `make ci` itself](../../tests/test_make_ci.py#L1-L10)

## 6. Kiểm tra đột biến: vết vàng có thật sự cắn không / The mutation check: do the goldens really bite

Một test xanh có thể xanh vì code đúng, hoặc vì test **không nhìn** chỗ đó. Bước 4 đã cho thấy ví dụ: bớt một lần replan mà không ai đỏ. Để đo có hệ thống, `tools/golden_mutation_check.py` làm hỏng **từng hành vi một** (bằng cách vá hàm trong một tiến trình con, không sửa tệp), rồi chạy lại mọi băng. Một đột biến được tính là **bị bắt** khi có ít nhất một băng khác đi hoặc lỗi. Công cụ thoát mã 0 chỉ khi bản không đột biến sạch **và** mọi đột biến đều bị bắt.

<sub>*A green test is green either because the code is right or because the test **does not look** at that place. Step 4 gave an example: one replan fewer and nobody turns red. To measure this systematically, `tools/golden_mutation_check.py` breaks **one behaviour at a time** (by patching a function in a child process, no file is edited), then replays every cassette. A mutation counts as **caught** when at least one cassette differs or raises. The tool exits 0 only when the unmutated run is clean **and** every mutation is caught.*</sub>

Ví dụ trong danh sách: "một câu trả lời *có* bị hiểu thành *không*", "bước kiểm tra kế hoạch không thấy lỗi nào", "dừng giữa các bước không được nhận ra", "ngân sách replan bằng 0".

<sub>*Examples from the list: "a spoken yes is read as no", "the plan checker finds no problem", "a stop between steps is not seen", "the replan budget is 0".*</sub>

Chạy thật: `python tools/golden_mutation_check.py` in dòng cuối `== 73 mutations, 0 not caught or failed`. Tức 10 đột biến gốc và 63 đột biến của các bước sau, **đều bị bắt**.

<sub>*A real run: `python tools/golden_mutation_check.py` prints the last line `== 73 mutations, 0 not caught or failed`. That is the 10 first mutations and 63 of the later steps, **all caught**.*</sub>

Hãy để ý một điều: "ngân sách replan còn **5** thay vì 6" **không có** trong danh sách đột biến (đột biến có sẵn là ngân sách bằng 0). Danh sách này chỉ chứng minh các hành vi nó **kể tên**, không phải mọi con số.

<sub>*Note one thing: "replan budget **5** instead of 6" is **not** in the mutation list (the existing mutation is a budget of 0). The list only proves the behaviours it **names**, not every number.*</sub>

🔗 **Mã nguồn / Code:** [`MUTATIONS`, the first ten](../../tools/golden_mutation_check.py#L98-L111) ·
[`run_one`: patch, replay every cassette](../../tools/golden_mutation_check.py#L132-L150) ·
[`report`: exit 0 only if all caught](../../tools/golden_mutation_check.py#L194-L208) ·
[the mutations of later steps](../../tools/golden_mutations/s14_recovery.py#L1-L10)

## 7. Vì sao "giống hệt từng byte", và nó thật sự nghĩa là gì / Why "byte for byte", and what it really means

Tái cấu trúc, theo định nghĩa, là **không đổi hành vi**. Nên tiêu chuẩn không phải "gần giống" mà là "như nhau": mọi lần gọi mô hình, lập kế hoạch, kỹ năng, mọi sự kiện, trạng thái cuối. Nếu cho phép "gần giống", một lỗi nhỏ lọt qua hôm nay sẽ thành nền cho lần sửa sau, và ta không còn biết hành vi gốc là gì.

<sub>*A refactor is, by definition, **no change of behaviour**. So the standard is not "close" but "the same": every model call, planner call, skill call, every event, the end state. If "close" were allowed, a small error that slips through today would become the base of the next change, and we would no longer know what the original behaviour was.*</sub>

Hai điều cần nói thật. Thứ nhất, so sánh là trên **JSON đã chuẩn hóa**, không phải byte thô: đồng hồ, `run_id`, đường dẫn tạm bị bỏ (xem bước 3). Thứ hai, một tái cấu trúc ở mức bước (`tests/golden/commits/*.json` loại `equivalence`) được kiểm bằng cách **so cây `robot_agent/` của commit ghi băng với `old_code`**, để chắc là băng được ghi trên code cũ thật.

<sub>*Two honest remarks. First, the comparison is on **normalised JSON**, not raw bytes: clocks, `run_id` and temp paths are dropped (see step 3). Second, a step-level refactor (`tests/golden/commits/*.json` of kind `equivalence`) is checked by **comparing the `robot_agent/` tree of the recording commit with `old_code`**, to be sure the cassette was recorded on the real old code.*</sub>

Khi hành vi **phải** đổi (một tính năng): băng cũ không bị ghi đè. Với `default_path.json` ta chạy `UPDATE_GOLDEN=1` rồi đọc diff; với băng mới, tác giả **xóa tay băng cũ trong một commit có người duyệt** rồi ghi lại. Đổi có chủ ý, thấy được trong diff, không bao giờ tự động.

<sub>*When the behaviour **must** change (a feature): an old cassette is never overwritten. For `default_path.json` we run `UPDATE_GOLDEN=1` and read the diff; for a cassette the author **deletes it by hand in a reviewed commit** and records again. A meant change, visible in the diff, never automatic.*</sub>

🔗 **Mã nguồn / Code:** [commits of a step and the `old_code` tree check](../../tests/golden/test_golden_order.py#L87-L98) ·
[the commits file of step S01](../../tests/golden/commits/s01.json#L1-L4) ·
[`UPDATE_GOLDEN` of the default path](../../tests/test_default_path_golden.py#L56-L64) ·
[how to change a golden on purpose](../../docs/testing.md#L11-L12)

## 8. Nhìn lại / Looking back

1. Test viết cho code mới chỉ kiểm tra code mới. Vết vàng là **bản ghi từ code cũ**, nên là nhân chứng độc lập.<br><sub>*A test written for new code only checks the new code. A golden trace is a **recording from the old code**, so it is an independent witness.*</sub>
2. Băng ghi **một lần**, không ghi đè; thay đổi có chủ ý phải thấy trong diff.<br><sub>*A cassette is recorded **once**, never overwritten; a meant change must be visible in a diff.*</sub>
3. Trong bản sao tạm: không đổi, hoặc đổi cách viết, thì xanh; đổi ngân sách replan về 0 thì **13 test đỏ**.<br><sub>*In the scratch copy: no change, or a rewrite of the same thing, stays green; the replan budget at 0 turns **13 tests red**.*</sub>
4. `make ci` = `lint-core` rồi `make test`: 6249 passed trong 119 s lần này. Tái cấu trúc còn phải qua ba script baseline.<br><sub>*`make ci` = `lint-core` then `make test`: 6249 passed in 119 s this time. A refactor also has to pass three baseline scripts.*</sub>
5. Xanh chỉ nghĩa là "các hành vi **đã được ghi** không đổi". Bớt ngân sách replan từ 6 xuống 5 vẫn xanh.<br><sub>*Green only means "the behaviours that **were recorded** did not change". Lowering the replan budget from 6 to 5 stays green.*</sub>

**Tự hỏi lại / Ask yourself:**

1. Tôi tách một hàm của `AssistLoop` thành hai và `pytest tests/golden` vẫn xanh. Vì sao đó là bằng chứng mạnh hơn việc tôi tự viết một test mới cho hai hàm?<br><sub>*I split a function of `AssistLoop` in two and `pytest tests/golden` stays green. Why is that stronger proof than writing a new test for the two functions myself?*</sub>
2. Tôi đổi một chữ trong prompt gửi tới mô hình. Phần nào của băng ghi sẽ lệch trước, và vì sao?<br><sub>*I change one word in the prompt sent to the model. Which section of the cassette differs first, and why?*</sub>
3. Vì sao đổi `"3"` thành `"0"` ở `loop.py:345` không làm test nào đỏ, còn đổi `"6"` thành `"0"` ở `loop_config.py:65` làm 13 test đỏ?<br><sub>*Why does changing `"3"` to `"0"` at `loop.py:345` turn no test red, while changing `"6"` to `"0"` at `loop_config.py:65` turns 13 red?*</sub>

<details><summary>Đáp án / Answers</summary>

1. Test tôi tự viết sẽ mô tả điều code mới đang làm, nên nếu code mới đổi hành vi nó vẫn xanh. Băng được ghi trên code cũ, trước khi tôi sửa, nên nó nói "cũ đã làm thế này".<br><sub>*A test I write describes what the new code does, so if the new code changed the behaviour it would still be green. The cassette was recorded on the old code, before my edit, so it says "the old code did this".*</sub>
2. `llm_calls`: mã băm của prompt đổi, băng không có câu trả lời cho mã mới, nên phần đó lệch trước (rồi các phần sau cũng có thể lệch theo).<br><sub>*`llm_calls`: the prompt's hash changes, the cassette has no answer for the new hash, so that section differs first (later sections may differ as a result).*</sub>
3. `AssistLoop` dùng ngân sách của `loop_config.py` (6), đè lên số 3 ở `loop.py`. Sửa số bị đè thì `AssistLoop` không đổi hành vi, nên mọi băng của nó vẫn khớp.<br><sub>*`AssistLoop` uses the budget of `loop_config.py` (6), which overrides the 3 of `loop.py`. Changing the overridden number does not change `AssistLoop`, so all its cassettes still match.*</sub>

</details>

### Chỗ thực tế khác ý tưởng / Where reality does not match the idea

Ý tưởng là "xanh nghĩa là hành vi không đổi". Thực tế có chỗ lệch:

<sub>*The idea is "green means the behaviour did not change". In practice there are gaps:*</sub>

1. **Xanh chỉ phủ phần băng đã chạy.** Ngân sách replan 6 thành 5 xanh (bước 4). Không băng nào dùng đến lần replan thứ sáu, và danh sách đột biến chỉ có ngân sách 0.<br><sub>***Green covers only what the cassettes ran.** Replan budget 6 to 5 stays green (step 4). No cassette reaches a sixth replan, and the mutation list has only a budget of 0.*</sub>
2. **Hai giá trị mặc định cho cùng một ngân sách.** `loop.py:345` đặt 3, `loop_config.py:65` đặt 6 cho `AssistLoop`. Với `AssistLoop`, số 3 bị đè, nên vết vàng không thấy nó. Ai còn dùng vòng lặp cơ sở thì ta **chưa tìm**.<br><sub>***Two defaults for the same budget.** `loop.py:345` says 3, `loop_config.py:65` says 6 for `AssistLoop`. For `AssistLoop` the 3 is overridden, so the goldens cannot see it. Who still uses the base loop we **did not look up**.*</sub>
3. **"Giống hệt từng byte" là JSON đã chuẩn hóa**, không phải byte thô (bước 3, 7). Một thay đổi nằm trong khóa bị bỏ (`latency_ms`, `trace`...) sẽ không bị thấy.<br><sub>***"Byte for byte" is normalised JSON**, not raw bytes (steps 3, 7). A change that lives in a dropped key (`latency_ms`, `trace`...) would not be seen.*</sub>
4. **Tài liệu lệch số.** `docs/testing.md` nói `make test` "dưới 30 s" và công cụ đột biến "bẻ mười hành vi". Lần chạy này: 119 s và 73 đột biến.<br><sub>***The docs are out of date.** `docs/testing.md` says `make test` takes "under 30 s" and the mutation tool "breaks ten behaviours". In this run: 119 s and 73 mutations.*</sub>
5. **Mô hình và robot là đồ giả.** Vết vàng chứng minh vòng lặp không đổi với mô hình và robot giả. Nó không nói gì về mô hình thật hay robot thật.<br><sub>***The model and the robot are fakes.** The goldens prove that the loop does not change with a fake model and a fake robot. They say nothing about a real model or a real robot.*</sub>

Đây là quan sát từ việc đọc code và chạy; chưa thấy gây hậu quả.

<sub>*These are observations from reading the code and running it; no resulting fault has been seen.*</sub>

**Chưa chạy / Not run:** ba script `dev-principles` (`layers.py`, `size_baseline.py`, `literal_scan.py`); một tái cấu trúc thật từ đầu đến cuối; việc tạo băng mới bằng `tools/golden_record.py --record`; nguyên nhân của **1 test bị bỏ qua (skipped)** trong bản sao tạm (không có `.git` trong bản sao, ta đoán là test thứ tự commit nhưng chưa kiểm); mô hình thật, robot thật.

<sub>***Not run:** the three `dev-principles` scripts (`layers.py`, `size_baseline.py`, `literal_scan.py`); a real refactor end to end; recording a new cassette with `tools/golden_record.py --record`; the cause of the **1 skipped test** in the scratch copy (there is no `.git` in the copy, we guess it is the commit-order test but did not check); a real model, a real robot.*</sub>

**Chạy lại / Run it again:** `python docs/explain/tools/golden_testing_demo.py PATH_TO_EMBODIPLAN` (python có `pytest`; thư mục `embodiplan` nằm cạnh repo thì có thể bỏ đối số). Hình: `python docs/explain/tools/diagrams_golden_testing.py PATH_TO/block-diagram/scripts`.

<sub>*Run it again: `python docs/explain/tools/golden_testing_demo.py PATH_TO_EMBODIPLAN` (a python with `pytest`; if `embodiplan` sits next to the repo the argument can be left out). Figures: `python docs/explain/tools/diagrams_golden_testing.py PATH_TO/block-diagram/scripts`.*</sub>

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| bỏ khóa đổi theo lần chạy<br><sub>*drop run-dependent keys*</sub> | `normal`, `VOLATILE` | [`tests/golden/harness.py:57-76`](../../tests/golden/harness.py#L57-L76) |
| mô hình trả lời từ băng<br><sub>*model answers from the cassette*</sub> | `CassetteLLM` | [`tests/golden/harness.py:79-103`](../../tests/golden/harness.py#L79-L103) |
| ghi một lần, không ghi đè<br><sub>*record once, never overwrite*</sub> | `record` | [`tests/golden/harness.py:295-309`](../../tests/golden/harness.py#L295-L309) |
| chạy lại và so<br><sub>*replay and compare*</sub> | `replay`, `diff`, `check` | [`tests/golden/harness.py:312-346`](../../tests/golden/harness.py#L312-L346) |
| một test mỗi băng<br><sub>*one test per cassette*</sub> | `test_the_cassette_replays_identically` | [`tests/golden/test_golden_cassettes.py:15-17`](../../tests/golden/test_golden_cassettes.py#L15-L17) |
| kịch bản<br><sub>*scenarios*</sub> | `SCENARIOS` | [`tests/golden/scenarios.py`](../../tests/golden/scenarios.py#L1-L8) |
| vết vàng của đường mặc định<br><sub>*golden of the default path*</sub> | `test_the_default_path_is_unchanged` | [`tests/test_default_path_golden.py:56-64`](../../tests/test_default_path_golden.py#L56-L64) |
| đột biến<br><sub>*mutations*</sub> | `MUTATIONS`, `run_one`, `report` | [`tools/golden_mutation_check.py:98-208`](../../tools/golden_mutation_check.py#L98-L208) |
| cổng trước commit<br><sub>*the gate before a commit*</sub> | `ci`, `lint-core`, `test` | [`Makefile:262-294`](../../Makefile#L262-L294) |
| ngân sách replan thật của `AssistLoop`<br><sub>*the live replan budget of `AssistLoop`*</sub> | `max_replans` | [`loop_config.py:65`](../../robot_agent/core/planning/loop_config.py#L65) |
| ngân sách bị đè<br><sub>*the overridden budget*</sub> | `max_replans` | [`loop.py:345`](../../robot_agent/core/planning/loop.py#L345) |

Link là đường dẫn tương đối trên máy. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths on your machine. Line numbers are correct at the time of writing (2026-12-07).*</sub>

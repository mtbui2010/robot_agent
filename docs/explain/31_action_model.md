# `robot_agent`, một nguồn luật hành động: bước nào được phép, và ai quyết định

# `robot_agent`, one source of action rules: which step is allowed, and who decides

Bài này trả lời một câu hỏi: khi kế hoạch có bước "nhặt cái cốc" mà tay robot đang trống và chưa tìm thấy cốc, **ai nói "không được"**? Và làm sao mọi nơi trong chương trình đều nói **cùng một câu**?

<sub>*This page answers one question: when a plan has the step "pick the cup" but the hand is empty and the cup was never found, **who says "not allowed"**? And how do all parts of the program say **the same thing**?*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/action_model_demo.py`](tools/action_model_demo.py): 16 ca, mỗi ca có dự đoán viết trước. Không robot, không ROS, không máy chủ LLM, không mạng. Các thứ "nháp" (một gói dữ liệu, một cây thư mục tạm, một hàm bị vá) nằm trong bộ nhớ hoặc thư mục tạm, **không sửa gì trong repo**.

<sub>*Every result on this page is a **real run** of [`tools/action_model_demo.py`](tools/action_model_demo.py): 16 cases, each with a prediction written first. No robot, no ROS, no LLM server, no network. The "scratch" things (a pack dict, a temporary source tree, a patched function) live in memory or in a temporary folder, so **nothing in the repo is changed**.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-ý-tưởng-một-cửa-chung--the-idea-one-shared-door) | Vì sao chỉ một nơi giữ luật?<br><sub>*Why keep the rules in one place?*</sub> |
| [2](#2-đổi-một-nơi-mọi-cửa-theo--change-one-place-every-door-follows) | Đổi luật một lần thì sao?<br><sub>*What if the rule changes once?*</sub> |
| [3](#3-ranh-giới-embodiplan--the-embodiplan-border) | Ai được import `embodiplan`?<br><sub>*Who may import `embodiplan`?*</sub> |
| [4](#4-thêm-một-hành-động-trong-bản-nháp--add-an-action-in-a-scratch-copy) | Thêm hành động mới cần sửa code không?<br><sub>*Does a new action need a code change?*</sub> |
| [5](#5-vai-của-hành-động--the-roles-of-actions) | Tùy chọn gọi hành động bằng tên nào?<br><sub>*By which name does an option call an action?*</sub> |
| [6](#6-luật-lỗi-test--rule-failure-test) | Test nào giữ luật nào?<br><sub>*Which test guards which rule?*</sub> |
| [7](#7-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Mô hình hành động (action model):** bộ luật nói một bước (`Pick`, `Place`, `Open` ...) có được phép trong một thế giới (tay đang cầm gì, robot đứng đâu) hay không, và nó làm thế giới đổi thế nào.<br><sub>*Action model: the set of rules that says whether a step (`Pick`, `Place`, `Open` ...) is allowed in a world (what the hand holds, where the robot stands) and how it changes that world.*</sub>
- **Luật khai báo (declared rule):** luật của một hành động riêng của một robot, viết thành **dữ liệu** trong gói (pack) của robot, không viết thành code.<br><sub>*Declared rule: the rule of one robot's own action, written as **data** in the robot's pack, not as code.*</sub>
- **Vai (role):** tên chung như "đặt xuống" hay "di chuyển". Mỗi robot nói hành động nào của nó đóng vai đó.<br><sub>*Role: a general name such as "put down" or "move". Each robot says which of its actions plays that role.*</sub>

## 1. Ý tưởng: một cửa chung / The idea: one shared door

Hình dung một toà nhà có nhiều phòng, và mỗi phòng tự giữ một bản nội quy riêng. Sớm muộn các bản sẽ khác nhau: phòng này cho phép, phòng kia cấm. Với robot, "phòng" là bộ kiểm kế hoạch, bộ canh từng bước, bộ cập nhật thế giới. Từng có **5 bản luật**; trong 32 ca thử, **23 ca** ba bộ kiểm cho ba câu trả lời khác nhau (số này lấy từ [`docs/action_model_divergence.md`](../action_model_divergence.md), ta **không chạy lại** bảng đó).

<sub>*Picture a building where every room keeps its own copy of the house rules. Sooner or later the copies differ: one room allows, another forbids. For a robot the "rooms" are the plan checker, the per-step guard and the code that updates the world. There used to be **5 copies of the rules**; in 32 test cases, **23 cases** got three different answers from the three checkers (the numbers come from [`docs/action_model_divergence.md`](../action_model_divergence.md); we did **not** re-run that table).*</sub>

Bây giờ chỉ có **một bản**, nằm trong thư viện `embodiplan`. `robot_agent` chỉ có **một cửa** tới nó: tệp `action_model.py`. Mọi nơi khác trong lõi hỏi cửa này.

<sub>*Now there is **one copy**, in the library `embodiplan`. `robot_agent` has exactly **one door** to it: the file `action_model.py`. Every other place in the core asks that door.*</sub>

![One door: 16 callers ask action_model.py, which loads embodiplan](img/en/31_action_one_source.svg)

Dự đoán: chỉ 3 tệp trong `robot_agent/` thật sự import `embodiplan` (cửa chung và hai backend của bộ lập kế hoạch). Chạy thật (ca 1): **đúng 3 tệp đó**. Có **16 tệp** khác gọi `action_model.check`, `.apply` hoặc `.simulate` (đếm bằng `grep`, không phải demo).

<sub>*Prediction: only 3 files in `robot_agent/` really import `embodiplan` (the shared door and two planner backends). Real run (case 1): **exactly those 3 files**. **16 other files** call `action_model.check`, `.apply` or `.simulate` (counted with `grep`, not by the demo).*</sub>

```text
robot_agent/core/planning/action_model.py
robot_agent/core/planning/backends/examples.py
robot_agent/core/planning/backends/pyplanner_sage.py
```

Cùng một bước `Pick cup` trên thế giới trống, hỏi ở **ba cửa**: mô hình, bộ canh từng bước (`symbolic_check`) và bộ kiểm kế hoạch (`check_plan`, trên robot giả `fakeline`). Dự đoán: cả ba từ chối. Chạy thật (ca 3):

<sub>*The same step `Pick cup` on an empty world, asked at **three doors**: the model, the per-step guard (`symbolic_check`) and the plan checker (`check_plan`, on the made-up robot `fakeline`). Prediction: all three refuse. Real run (case 3):*</sub>

```text
{'model': ['no_find_before_pick'], 'guard_ok': False, 'plan_ok': False}
```

🔗 **Mã nguồn / Code:** [the shared door `action_model.py`](../../robot_agent/core/planning/action_model.py#L1-L14) ·
[`check`, `apply`, `simulate`](../../robot_agent/core/planning/action_model.py#L36-L59) ·
[the guard `symbolic_check`](../../robot_agent/core/planning/verify.py#L32-L47) ·
[the plan checker `check_plan`](../../robot_agent/core/planning/plan_check.py#L245-L250) ·
[rule 4 in `docs/rules.md`](../rules.md#L37-L45)

## 2. Đổi một nơi, mọi cửa theo / Change one place, every door follows

Cách thử đơn giản nhất cho "chỉ một nguồn": **đổi nguồn một lần** và xem mọi cửa có đổi theo không. Ta vá hàm `check` của `embodiplan` trong bộ nhớ, thêm **một luật bịa**: "cấm `Find`". Dự đoán: mô hình, bộ canh và bộ kiểm kế hoạch đều từ chối `Find cup`, dù ta không sửa dòng nào trong chúng. Gỡ bản vá thì cả ba lại chấp nhận.

<sub>*The simplest test of "one source" is to **change the source once** and see whether every door follows. We patch `embodiplan`'s `check` in memory and add **one invented rule**: "`Find` is banned". Prediction: the model, the guard and the plan checker all refuse `Find cup`, although we edited no line in them. Remove the patch and all three accept again.*</sub>

Chạy thật (ca 4a, 4b, 4c):

<sub>*Real run (cases 4a, 4b, 4c):*</sub>

```text
unpatched:  {'model': [],                    'guard_ok': True,  'plan_ok': True}
patched:    {'model': ['demo_find_banned'],  'guard_ok': False, 'plan_ok': False}
unpatched:  {'model': [],                    'guard_ok': True,  'plan_ok': True}
```

Cửa chung **không sao chép** luật, nó chỉ gọi `embodiplan` mỗi lần (`_model().check(...)`). Nhờ vậy bản vá có hiệu lực ngay ở mọi nơi. Với `AssistLoop._check` và `ActionMapper.apply_effect`, ta chỉ **đọc** thấy chúng gọi cùng cửa; demo không chạy chúng (bài kiểm [`test_action_model_agreement.py`](../../tests/test_action_model_agreement.py) có chạy, xem bước 6).

<sub>*The shared door **does not copy** the rules, it only calls `embodiplan` each time (`_model().check(...)`). That is why the patch takes effect everywhere at once. For `AssistLoop._check` and `ActionMapper.apply_effect` we only **read** that they call the same door; the demo does not run them (the test [`test_action_model_agreement.py`](../../tests/test_action_model_agreement.py) does, see step 6).*</sub>

🔗 **Mã nguồn / Code:** [`_model()`: the lazy import, cached](../../robot_agent/core/planning/action_model.py#L22-L33) ·
[`check` calls the model](../../robot_agent/core/planning/action_model.py#L36-L43) ·
[the plan checker asks the door](../../robot_agent/core/planning/plan_check.py#L221-L234) ·
[the mapper applies effects through it](../../robot_agent/core/planning/mapper.py#L187-L195) ·
[`AssistLoop._check` and `_effect`](../../robot_agent/core/planning/assist_loop.py#L286-L340)

## 3. Ranh giới `embodiplan` / The `embodiplan` border

Luật 3 của repo: chỉ `core/planning/backends/` và `action_model.py` được import `embodiplan`, qua API công khai, phiên bản `>=0.2.1,<0.3`. Lý do: bộ lập kế hoạch là phần cắm vào (plug-in), phần còn lại của lõi không nên phụ thuộc một thư viện cụ thể.

<sub>*Repo rule 3: only `core/planning/backends/` and `action_model.py` may import `embodiplan`, through its public API, version `>=0.2.1,<0.3`. The reason: the planner is a plug-in, and the rest of the core should not depend on one library.*</sub>

Luật này **được máy kiểm**, không chỉ là lời dặn: `tools/arch_rules.json` có mục `only_in`, và `tools/lint_arch.py` (chạy trong `make lint-core`) đọc mọi `import` bằng cây cú pháp. Ta thử trên một **cây thư mục nháp** có tệp `core/deep/x.py` chứa `import embodiplan`. Dự đoán: bộ kiểm báo đúng một lỗi `only_in`. Chạy thật (ca 2):

<sub>*The rule is **checked by a machine**, not only a request: `tools/arch_rules.json` has an `only_in` entry, and `tools/lint_arch.py` (run by `make lint-core`) reads every `import` through the syntax tree. We try it on a **scratch source tree** whose `core/deep/x.py` contains `import embodiplan`. Prediction: the linter reports exactly one `only_in` finding. Real run (case 2):*</sub>

```text
only_in: robot_agent/core/deep/x.py -> embodiplan
```

Còn một điều nhỏ làm `embodiplan` được nạp **muộn**: `_model()` chỉ import ở lần gọi đầu, để `import robot_agent.core.planning` không kéo theo mọi bộ lập kế hoạch và `requests`. Nếu thiếu thư viện, lỗi nói rõ phải cài `embodiplan>=0.2.1,<0.3`.

<sub>*One more small point: `embodiplan` is loaded **late**. `_model()` imports it on the first call, so `import robot_agent.core.planning` does not pull in every planner and `requests`. If the library is missing, the error says to install `embodiplan>=0.2.1,<0.3`.*</sub>

🔗 **Mã nguồn / Code:** [rule 3](../rules.md#L28-L36) ·
[`only_in` in the rules file](../../tools/arch_rules.json#L27) ·
[the linter reads the imports](../../tools/lint_arch.py#L112-L137) ·
[the same check on a scratch tree, in a test](../../tests/test_architecture.py#L110-L146) ·
[the version pin](../../pyproject.toml#L26)

## 4. Thêm một hành động trong bản nháp / Add an action in a scratch copy

Một robot dây chuyền có hành động riêng: `Inspect` (kiểm tra chi tiết) và `Fasten` (siết chặt). Luật của nó: **chỉ siết sau khi đã kiểm tra**. Mô hình chuẩn của `embodiplan` không biết hai hành động này. Có phải sửa code không?

<sub>*A factory-line robot has its own actions: `Inspect` (check a part) and `Fasten` (tighten it). Its rule: **fasten only after the part was inspected**. The standard model in `embodiplan` knows neither action. Is a code change needed?*</sub>

Không. Gói (pack) của robot **khai báo** luật bằng dữ liệu: `Inspect` có hiệu ứng `inspected(?part)`, `Fasten` có điều kiện `inspected(?part)`, cả hai ghi `rules: declared`. Ta dùng gói nháp `LINE_PACK` của bộ test vàng S26 (một dict trong bộ nhớ) trên robot giả `fakeline`, và chạy cùng bộ kiểm kế hoạch trước và sau khi nạp gói.

<sub>*No. The robot's pack **declares** the rule as data: `Inspect` has the effect `inspected(?part)`, `Fasten` has the precondition `inspected(?part)`, both marked `rules: declared`. We use the scratch pack `LINE_PACK` of the S26 golden tests (a dict in memory) on the made-up robot `fakeline`, and run the same plan checker before and after loading the pack.*</sub>

![The pack declares Fasten; action_rules.py reads it; action_model.py adds pre_ findings; the plan checker refuses](img/en/31_action_declared.svg)

Dự đoán: trước khi nạp gói, bộ kiểm **không đánh giá được** `fasten::bracket` (không có luật). Sau khi nạp: từ chối với lý do thiếu `inspected`. Thêm `inspect::bracket` ở trước: được qua. Chạy thật (ca 5a đến 5d):

<sub>*Prediction: before the pack is loaded, the checker **cannot judge** `fasten::bracket` (no rules). After: it refuses, saying `inspected` is missing. With `inspect::bracket` first: it passes. Real run (cases 5a to 5d):*</sub>

```text
before the pack:  ok=True  checked=False  "no action rules for this skill; what the robot holds afterwards is unknown"
after the pack:   ok=False checked=True   "the precondition inspected(bracket) does not hold"
inspect, fasten:  ok=True  checked=True   problems=[]
action_model.check(Fasten, empty world, rules)  ->  ['pre_inspected']
```

Cách nó chạy: `action_model.check` **trước tiên** hỏi `embodiplan`, **rồi** nối thêm các điều kiện `pre` mà gói khai báo và chưa đúng (mã `pre_<tên>`). `apply` thì **thêm** hoặc **bỏ** các sự kiện trong `effects`. Luật của run nằm trong `action_rules`, và `loop.py` đặt luật của robot hiện tại ở đầu mỗi run, trả lại luật cũ ở cuối.

<sub>*How it works: `action_model.check` asks `embodiplan` **first**, **then** appends the declared `pre` conditions that do not hold (code `pre_<name>`). `apply` **adds** or **removes** the facts in `effects`. The rules of a run live in `action_rules`, and `loop.py` makes the current robot's rules active at the start of a run and puts the old ones back at the end.*</sub>

Hai điều bất ngờ khi chạy (xem cả "Chỗ thực tế khác ý tưởng" ở dưới): ta **dự đoán sai** ca 5e, vì `apply` không sửa thế giới truyền vào mà **trả về một bản sao** (trừ khi có `inplace=True`). Thế giới gốc vẫn `{}`; bản sao có `{'inspected': {('bracket',)}}` (ca 5e2). Và khi gói không khai báo gì, bộ luật là `EMPTY`, tức hành vi cũ nguyên vẹn (ca 5f).

<sub>*Two surprises when running (see also "Where reality does not match the idea" below): we **predicted wrongly** in case 5e, because `apply` does not change the world you pass in, it **returns a copy** (unless `inplace=True`). The original world stays `{}`; the copy holds `{'inspected': {('bracket',)}}` (case 5e2). And when the pack declares nothing, the rule set is `EMPTY`, meaning the old behaviour is untouched (case 5f).*</sub>

Chú ý: kỹ năng `inspect` và `fasten` **đã có sẵn** trong bản kê (manifest) của `fakeline`. Cái ta thêm là **luật** của chúng. Ta **không** thử thêm một hành động chưa có kỹ năng nào.

<sub>*Note: the skills `inspect` and `fasten` **already exist** in the manifest of `fakeline`. What we added is their **rules**. We did **not** try an action that no skill backs.*</sub>

🔗 **Mã nguồn / Code:** [`Rules`, `EMPTY`](../../robot_agent/core/pack/action_rules.py#L28-L39) ·
[`of_pack`, `use`, `active`](../../robot_agent/core/pack/action_rules.py#L42-L68) ·
[`violations`: the unmet `pre`](../../robot_agent/core/pack/action_rules.py#L130-L142) ·
[`apply_effects`](../../robot_agent/core/pack/action_rules.py#L145-L164) ·
[the facade adds them](../../robot_agent/core/planning/action_model.py#L36-L54) ·
[the run makes its rules active](../../robot_agent/core/planning/loop.py#L210) ·
[the scratch pack in the S26 golden set](../../tests/golden/scenario_sets/s26_action_rules.py#L12-L21)

## 5. Vai của hành động / The roles of actions

Một số tùy chọn (`reach_delivery`, `relook`) cần chèn hoặc nhận ra vài bước: đặt vật xuống, di chuyển, mở, đóng. Trước đây lõi viết sẵn tên hành động trong code. Nay tên đó là **dữ liệu**: bản kê của robot khai `planner.action_roles`, ví dụ `{put_down: Place, move: MoveTo}`.

<sub>*Some options (`reach_delivery`, `relook`) must insert or recognise a few steps: put down, move, open, close. The core used to write action names in its code. Now the names are **data**: the robot's manifest declares `planner.action_roles`, for example `{put_down: Place, move: MoveTo}`.*</sub>

Hai hàm thuần trong `action_roles.py` đọc nó. Dự đoán: `declared` giữ vai đã biết có giá trị là chuỗi không rỗng, bỏ vai lạ (`colour`) và giá trị không phải chuỗi (`open: 7`); `action_for` trả `None` khi robot **không có** hành động đó. Chạy thật (ca 6a, 6b):

<sub>*Two pure functions in `action_roles.py` read it. Prediction: `declared` keeps known roles with a non-empty string value, drops an unknown role (`colour`) and a non-string value (`open: 7`); `action_for` returns `None` when the robot **does not have** that action. Real run (cases 6a, 6b):*</sub>

```text
declared(...)                          -> {'put_down': 'Place', 'move': 'MoveTo', 'say': 'Chant'}
action_for(put_down / say / close)     -> ('Place', None, None)    # say: 'Chant' is not an action of fakeline
```

Quy tắc ở đây là **"mở thì không làm gì"** (fail open): vai không khai báo hoặc không có hành động thì phần tùy chọn cần nó đứng yên. Lõi không bao giờ tự đoán một tên.

<sub>*The rule here is **"fail open: do nothing"**: a role that is not declared, or has no action, makes the part of the option that needs it do nothing. The core never guesses a name.*</sub>

🔗 **Mã nguồn / Code:** [`ROLES`, `KEY`](../../robot_agent/core/planning/action_roles.py#L23-L24) ·
[`declared`](../../robot_agent/core/planning/action_roles.py#L27-L32) ·
[`action_for`](../../robot_agent/core/planning/action_roles.py#L35-L42) ·
[who asks for a role: the loop](../../robot_agent/core/planning/assist_loop.py#L146-L153) ·
[`reach_delivery`](../../robot_agent/options/reach_delivery.py#L50-L53)

## 6. Luật, lỗi, test / Rule, failure, test

| Luật / Rule | Lỗi nó ngăn / Failure it prevents | Test ở đâu / Where tested |
|---|---|---|
| mọi đường cho cùng quyết định<br><sub>*every path gives the same decision*</sub> | bản luật thứ hai lệch với bản thứ nhất<br><sub>*a second copy of the rules drifting from the first*</sub> | [`tests/test_action_model_agreement.py`](../../tests/test_action_model_agreement.py#L1-L20) |
| không khai báo thì giống hệt `embodiplan`<br><sub>*nothing declared = exactly `embodiplan`*</sub> | gói rỗng làm đổi luật chuẩn<br><sub>*an empty pack changing the standard rules*</sub> | [`test_check_and_apply_are_the_models_for_every_action_the_pack_does_not_declare`](../../tests/test_pack_action_rules.py#L80) |
| `pre` chưa đúng là một vi phạm<br><sub>*an unmet `pre` is a violation*</sub> | bước `Fasten` lọt khi chưa `Inspect`<br><sub>*Fasten passing before Inspect*</sub> | [`test_an_unmet_fact_precondition_is_a_pre_violation_and_a_met_one_is_none`](../../tests/test_pack_action_rules.py#L102) |
| không biết thì không phạt<br><sub>*cannot tell = no violation*</sub> | từ chối vì thiếu dữ kiện<br><sub>*a refusal made of missing data*</sub> | [`test_a_precondition_that_cannot_be_told_is_no_violation`](../../tests/test_pack_action_rules.py#L113) |
| bộ canh báo luật khai báo<br><sub>*the guard reports declared rules*</sub> | hành động riêng không được canh<br><sub>*a custom action never guarded*</sub> | [`test_the_symbolic_guard_reports_a_declared_precondition_of_an_action_the_model_does_not_know`](../../tests/test_pack_action_rules.py#L135) |
| chỉ nơi được phép import `embodiplan`<br><sub>*only the allowed place imports `embodiplan`*</sub> | lõi phụ thuộc một thư viện lập kế hoạch<br><sub>*the core depending on one planner library*</sub> | [`tests/test_architecture.py`](../../tests/test_architecture.py#L110-L146) |
| bộ kiểm kế hoạch dùng mô hình<br><sub>*the plan checker uses the model*</sub> | luật viết lại trong bộ kiểm<br><sub>*rules rewritten inside the checker*</sub> | [`test_a_precondition_that_does_not_hold_names_its_line_and_step`](../../tests/test_plan_check.py#L54) |

Chạy thật bốn tệp test: `test_action_model_agreement.py`, `test_pack_action_rules.py`, `test_architecture.py`, `test_plan_check.py` cho **263 passed trong 4.40 s** (môi trường `sym`, `PYTHONPATH` là bản làm việc này). Điều đó cho thấy test qua trên code hiện tại. Nó **không** chứng tỏ test sẽ đỏ khi bỏ từng luật: ta không bỏ luật nào để thử.

<sub>*Real run of four test files: `test_action_model_agreement.py`, `test_pack_action_rules.py`, `test_architecture.py`, `test_plan_check.py` gave **263 passed in 4.40 s** (env `sym`, `PYTHONPATH` is this worktree). This shows the tests pass on the current code. It does **not** show they would turn red without each rule: we removed no rule to check.*</sub>

🔗 **Mã nguồn / Code:** [`tests/test_pack_action_rules.py`](../../tests/test_pack_action_rules.py#L1-L9) ·
[`tests/test_plan_check.py`](../../tests/test_plan_check.py#L1-L12)

### Dự đoán và kết quả / Prediction vs result

Dự đoán viết từ việc đọc code, trong chính demo (đối số thứ hai của `show`). **14 trên 16 khớp.** Hai ca lệch: ca 5e (`apply` trả bản sao, xem bước 4) và ca 7 (phiên bản `embodiplan` cài đặt là `0.2.7`, ta dự đoán `0.2.8` theo `pyproject.toml` của thư mục anh em; xem "Chỗ thực tế khác ý tưởng").

<sub>*Predictions were written from reading the code, inside the demo (the second argument of `show`). **14 of 16 matched.** Two cases differed: case 5e (`apply` returns a copy, see step 4) and case 7 (the installed `embodiplan` is `0.2.7`; we predicted `0.2.8` from the `pyproject.toml` of the sibling folder; see "Where reality does not match the idea").*</sub>

Cảnh báo công bằng: người dự đoán cũng là người viết demo, đọc cùng code. Điểm số cho thấy lời giải thích khớp code, không cho thấy code đúng.

<sub>*A fair warning: the same reader made the predictions and wrote the demo, from the same code. The score shows the explanation matches the code, not that the code is right.*</sub>

## 7. Nhìn lại / Looking back

1. Luật hành động có **một bản**, trong `embodiplan`; `robot_agent` có **một cửa** tới nó, `action_model.py`.<br><sub>*The action rules have **one copy**, in `embodiplan`; `robot_agent` has **one door** to it, `action_model.py`.*</sub>
2. Đổi bản đó một lần thì bộ kiểm kế hoạch, bộ canh từng bước và các nơi khác **cùng đổi**.<br><sub>*Change that copy once and the plan checker, the step guard and the others **all change**.*</sub>
3. Chỉ cửa chung và hai backend được import `embodiplan`, và `make lint-core` **kiểm bằng máy**.<br><sub>*Only the shared door and two backends import `embodiplan`, and `make lint-core` **checks it by machine**.*</sub>
4. Hành động riêng của robot thêm luật bằng **dữ liệu khai báo** (`rules: declared`), không bằng code; không khai báo thì hành vi cũ.<br><sub>*A robot's own action adds rules through **declared data** (`rules: declared`), not code; nothing declared means the old behaviour.*</sub>
5. Tên hành động mà tùy chọn dùng đến từ **vai** (`action_roles`); thiếu thì không làm gì.<br><sub>*The action names that options use come from **roles** (`action_roles`); missing means do nothing.*</sub>

**Tự hỏi lại / Ask yourself:**

1. Bạn muốn cấm `Find` trong mọi bộ kiểm cùng lúc. Sửa ở đâu, và có phải sửa bộ kiểm kế hoạch không?<br><sub>*You want to ban `Find` in every checker at once. Where do you change it, and must you edit the plan checker?*</sub>
2. Gói của robot khai `Fasten` cần `inspected(?part)`. Kế hoạch chỉ có `fasten::bracket`. Bộ kiểm kế hoạch nói gì, và nói gì nếu gói **không** khai `rules: declared`?<br><sub>*A robot's pack declares that `Fasten` needs `inspected(?part)`. The plan has only `fasten::bracket`. What does the plan checker say, and what does it say if the pack does **not** declare `rules: declared`?*</sub>
3. Một lập trình viên thêm `import embodiplan` vào `core/deep/x.py`. Cái gì phát hiện, và ở lệnh nào?<br><sub>*A developer adds `import embodiplan` to `core/deep/x.py`. What detects it, and in which command?*</sub>

<details><summary>Đáp án / Answers</summary>

1. Ở luật trong `embodiplan.action_model` (nguồn duy nhất). Không phải sửa bộ kiểm kế hoạch: nó gọi `action_model.check` mỗi lần. Trong lần chạy bước 2, bản vá làm cả ba cửa từ chối.<br><sub>*In the rules of `embodiplan.action_model` (the single source). The plan checker needs no edit: it calls `action_model.check` every time. In the run of step 2, the patch made all three doors refuse.*</sub>
2. Với `rules: declared`: không qua, lý do "the precondition inspected(bracket) does not hold". Không khai: kế hoạch vẫn "ok" nhưng `checked=False`, nghĩa là bước **không được đánh giá**, không phải "đã được duyệt".<br><sub>*With `rules: declared`: it fails, with "the precondition inspected(bracket) does not hold". Without it: the plan is "ok" but `checked=False`, meaning the step was **not judged**, not "approved".*</sub>
3. `tools/lint_arch.py`, chạy trong `make lint-core` (và `make ci`), báo `only_in: ... -> embodiplan` vì luật `only_in` trong `tools/arch_rules.json`.<br><sub>*`tools/lint_arch.py`, run by `make lint-core` (and `make ci`), reports `only_in: ... -> embodiplan` because of the `only_in` rule in `tools/arch_rules.json`.*</sub>

</details>

### Chỗ thực tế khác ý tưởng / Where reality does not match the idea

Ý tưởng là "một nguồn, một cửa, mọi nơi giống nhau". Đọc và chạy thấy vài chỗ lệch:

<sub>*The idea is "one source, one door, the same everywhere". Reading and running show a few gaps:*</sub>

1. **`apply` trả bản sao, và `check` / `apply` không nhận cùng đối số.** `check` nhận `actions=`, còn `apply` thì không: gọi `apply(..., actions=[...])` báo `TypeError` (ta gặp khi chạy). Cửa chung chuyển nguyên `**kw` nên chữ ký phụ thuộc `embodiplan`, và quên `inplace=True` làm mất hiệu ứng mà không báo gì (ca 5e).<br><sub>***`apply` returns a copy, and `check` / `apply` do not take the same arguments.** `check` takes `actions=`, `apply` does not: `apply(..., actions=[...])` raises `TypeError` (we hit it while running). The door forwards `**kw` as it is, so the signature depends on `embodiplan`, and forgetting `inplace=True` silently drops the effect (case 5e).*</sub>
2. **Phiên bản cài đặt lệch với bản nguồn.** `importlib.metadata` báo `embodiplan 0.2.7`, còn `pyproject.toml` của thư mục `embodiplan` anh em ghi `0.2.8`. Ghim của repo (`>=0.2.1,<0.3`) vẫn thỏa, nhưng "đang chạy bản nào" không rõ chỉ qua số phiên bản (ca 7). Ta không tìm nguyên nhân (có thể là metadata cũ của bản cài editable).<br><sub>***The installed version differs from the source version.** `importlib.metadata` says `embodiplan 0.2.7`, while the `pyproject.toml` of the sibling `embodiplan` folder says `0.2.8`. The repo pin (`>=0.2.1,<0.3`) is still satisfied, but "which one runs" is unclear from the number alone (case 7). We did not find the cause (possibly stale metadata of an editable install).*</sub>
3. **Luật đang dùng nằm trong một biến toàn cục.** `_ACTIVE` trong `action_rules.py` là một danh sách cấp module; `loop.py` đặt và trả lại nó quanh mỗi run. Hai run chạy **đồng thời** trong một tiến trình sẽ dùng chung nó. Ta **đọc** thấy điều này; chưa chạy hai run song song.<br><sub>***The active rules sit in a global.** `_ACTIVE` in `action_rules.py` is a module-level list; `loop.py` sets and restores it around each run. Two runs **at the same time** in one process would share it. We **read** this; we did not run two runs in parallel.*</sub>
4. **"Một nguồn" chưa nói hết mọi hành động.** Cửa chung chỉ biết các hành động của `embodiplan` cộng các hành động khai báo. Một hành động của robot không có luật (như ca 5a trước khi nạp gói) chỉ được ghi là "không đánh giá" và **không bị từ chối**. Đó là cách làm cố ý ("không đoán"), nhưng nghĩa là kế hoạch `ok=True` vẫn có thể chứa bước chưa ai kiểm; phải đọc cả `checked`.<br><sub>***"One source" does not cover every action.** The door knows only `embodiplan`'s actions plus the declared ones. A robot action with no rules (like case 5a before the pack) is only listed as "not judged" and is **not refused**. This is on purpose ("do not guess"), but it means a plan with `ok=True` can still hold a step nobody checked; you must read `checked` as well.*</sub>
5. **Bảng "trước" của `action_model_divergence.md` là lịch sử.** Nó dùng tên và commit cũ (`04f08a5`) và cả `kcare_robot` ngoài repo. Ta chỉ dựa vào bảng "sau" qua test đồng thuận (đã chạy, qua), không dựng lại bảng "trước".<br><sub>***The "before" table of `action_model_divergence.md` is history.** It uses old names and commits (`04f08a5`) and the out-of-repo `kcare_robot`. We rely only on the "after" table through the agreement test (run, passed); we did not rebuild the "before" table.*</sub>
6. **"Chỉ API công khai" không được máy kiểm.** `only_in` kiểm **nơi** import, không kiểm **tên** import: hai backend import `embodiplan.memory_retriever` và `embodiplan.sage` (`flatten`). Ta không kiểm các tên đó có thuộc API công khai của `embodiplan` hay không.<br><sub>***"Public API only" is not machine-checked.** `only_in` checks **where** an import is, not **which name**: the two backends import `embodiplan.memory_retriever` and `embodiplan.sage` (`flatten`). We did not check whether those names belong to `embodiplan`'s public API.*</sub>

Đây là quan sát khi đọc và chạy, chưa thấy gây hậu quả trong các ca đã thử.

<sub>*These are observations from reading and running; no resulting fault was seen in the cases we tried.*</sub>

**Chưa chạy / Not run:** `make ci` và `make lint-core` đầy đủ (ta chỉ chạy `check_layers` trên cây nháp và bốn tệp test ở trên); `AssistLoop._check` và `ActionMapper.apply_effect` trực tiếp (chỉ qua `test_action_model_agreement.py`); một hành động chưa có kỹ năng nào; hai run song song; chính `embodiplan` (bản vá chỉ là một hàm giả trong bộ nhớ); robot thật, ROS, máy chủ LLM.

<sub>***Not run:** the full `make ci` and `make lint-core` (we ran only `check_layers` on a scratch tree and the four test files above); `AssistLoop._check` and `ActionMapper.apply_effect` directly (only through `test_action_model_agreement.py`); an action that no skill backs; two parallel runs; `embodiplan` itself (the patch was a fake function in memory); a real robot, ROS, an LLM server.*</sub>

**Chạy lại / Run it again:** `PYTHONPATH=.:tests python docs/explain/tools/action_model_demo.py` (từ gốc repo, env `sym`)

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| cửa chung tới luật<br><sub>*the shared door to the rules*</sub> | `check`, `apply`, `simulate` | [`core/planning/action_model.py:36-59`](../../robot_agent/core/planning/action_model.py#L36-L59) |
| import muộn `embodiplan`<br><sub>*the lazy `embodiplan` import*</sub> | `_model` | [`core/planning/action_model.py:24-33`](../../robot_agent/core/planning/action_model.py#L24-L33) |
| mã cần ngữ cảnh robot<br><sub>*codes that need robot context*</sub> | `CONTEXT_CODES` | [`core/planning/action_model.py:75`](../../robot_agent/core/planning/action_model.py#L75) |
| bộ canh từng bước<br><sub>*the per-step guard*</sub> | `symbolic_check` | [`core/planning/verify.py:32-47`](../../robot_agent/core/planning/verify.py#L32-L47) |
| bộ kiểm kế hoạch<br><sub>*the plan checker*</sub> | `PlanCheck.findings`, `check_plan` | [`core/planning/plan_check.py:221-250`](../../robot_agent/core/planning/plan_check.py#L221-L250) |
| luật khai báo trong gói<br><sub>*declared rules of a pack*</sub> | `Rules`, `of_pack`, `use` | [`core/pack/action_rules.py:28-64`](../../robot_agent/core/pack/action_rules.py#L28-L64) |
| điều kiện chưa đúng<br><sub>*unmet preconditions*</sub> | `violations` | [`core/pack/action_rules.py:130-142`](../../robot_agent/core/pack/action_rules.py#L130-L142) |
| hiệu ứng khai báo<br><sub>*declared effects*</sub> | `apply_effects` | [`core/pack/action_rules.py:145-164`](../../robot_agent/core/pack/action_rules.py#L145-L164) |
| luật của run hiện tại<br><sub>*the rules of the current run*</sub> | `action_rules.use(...)` | [`core/planning/loop.py:210`](../../robot_agent/core/planning/loop.py#L210) |
| vai của hành động<br><sub>*action roles*</sub> | `ROLES`, `declared`, `action_for` | [`core/planning/action_roles.py:23-42`](../../robot_agent/core/planning/action_roles.py#L23-L42) |
| ranh giới `embodiplan`<br><sub>*the `embodiplan` border*</sub> | `only_in` | [`tools/arch_rules.json:27`](../../tools/arch_rules.json#L27) |
| bộ kiểm import<br><sub>*the import linter*</sub> | `check_layers` | [`tools/lint_arch.py:112-137`](../../tools/lint_arch.py#L112-L137) |
| lịch sử năm bản luật<br><sub>*history of the five copies*</sub> | bảng chênh lệch<br><sub>*the divergence tables*</sub> | [`docs/action_model_divergence.md`](../action_model_divergence.md) |

Link là đường dẫn tương đối trong repo. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths in the repo. Line numbers are correct at the time of writing (2026-12-07).*</sub>

# Lint kiến trúc: cách repo tự giữ các tầng không bị trộn lẫn

# Architecture lint: how the repo keeps its layers from mixing

Bài này trả lời một câu hỏi: ai đó vô tình viết `import` sai tầng, thì **cái gì** làm `make ci` đỏ, và vì sao các lỗi cũ không làm nó đỏ mãi?

<sub>*This page answers one question: somebody writes an `import` across the wrong layer by accident. **What** turns `make ci` red, and why do the old mistakes not keep it red forever?*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/architecture_lint_demo.py`](tools/architecture_lint_demo.py). Demo chỉ sửa trên **bản sao tạm** của gói `robot_agent`; repo thật không bị đụng. Không dùng ROS, máy chủ hay mạng. Chạy bằng Python thuần.

<sub>*Every result in this page is a **real run** of [`tools/architecture_lint_demo.py`](tools/architecture_lint_demo.py). The demo edits only a **scratch copy** of the `robot_agent` package; the real repo is never touched. No ROS, server or network. Plain Python.*</sub>

## Ba từ cần biết / Three words to know

- **Tầng (layer):** một nhóm thư mục có quyền `import` riêng. Ví dụ `contract` không được `import` gì; `core` (engine) chỉ được `import` `contract`.<br><sub>*Layer: a group of folders with its own import rights. For example `contract` may import nothing; `core` (the engine) may import only `contract`.*</sub>
- **Phát hiện (finding):** một dòng lỗi, có **khóa** (key) dạng `layer: file -> module` để gọi tên chính xác lỗi đó.<br><sub>*Finding: one error line with a **key** like `layer: file -> module`, so the exact mistake can be named.*</sub>
- **Đường cơ sở (baseline) / bánh cóc (ratchet):** danh sách lỗi cũ được ghi lại. Lỗi cũ được phép tồn tại, nhưng danh sách **chỉ được ngắn đi**, như bánh cóc chỉ quay một chiều.<br><sub>*Baseline / ratchet: a recorded list of old mistakes. Old ones are tolerated, but the list may **only get shorter**, like a ratchet that turns one way.*</sub>

| Phần / Part | Câu hỏi / Question |
|---|---|
| [1](#1-ý-tưởng-người-gác-cổng-một-chiều--the-idea-a-one-way-gatekeeper) | Lint làm gì?<br><sub>*What does the lint do?*</sub> |
| [2](#2-luật-nằm-trong-một-tệp-json--the-rules-live-in-a-json-file) | Luật nằm ở đâu?<br><sub>*Where are the rules?*</sub> |
| [3](#3-thêm-một-import-sai-và-xem-đỏ--add-a-bad-import-and-watch-it-go-red) | Thêm import sai thì sao?<br><sub>*What if I add a bad import?*</sub> |
| [4](#4-bánh-cóc-lỗi-cũ-được-nhớ-lỗi-mới-bị-chặn--the-ratchet-old-errors-are-remembered-new-ones-are-blocked) | Lỗi cũ thì sao?<br><sub>*And the old errors?*</sub> |
| [5](#5-kích-thước-và-cách-đếm-cfg--size-and-the-cfg-count) | Còn kích thước hàm?<br><sub>*What about function size?*</sub> |
| [6](#nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should I remember?*</sub> |

## 1. Ý tưởng: người gác cổng một chiều / The idea: a one-way gatekeeper

Repo có quy tắc: `contract` <- `core` <- `options`, và lõi không bao giờ `import` một tùy chọn (option). Quy tắc viết trong tài liệu thì ai cũng có thể quên. Vậy nên một chương trình nhỏ **đọc mọi tệp `.py`** và tự kiểm.

<sub>*The repo has a rule: `contract` <- `core` <- `options`, and the engine never imports an option. A rule written in a document is easy to forget, so a small program **reads every `.py` file** and checks it.*</sub>

Chương trình không chạy code. Nó chỉ **phân tích cú pháp** (parse) từng tệp, lấy danh sách `import`, rồi đối chiếu với luật. Có năm khối như hình dưới.

<sub>*The program does not run any code. It only **parses** each file, collects the imports, and compares them with the rules. There are five blocks, as in the figure.*</sub>

![Lint pipeline: read files, apply rules, findings, compare with baseline, exit code](img/en/51_lint_pipeline.svg)

Kết quả cuối là **mã thoát** (exit code): 1 nếu có lỗi mới **hoặc** lỗi cũ đã được sửa mà chưa xóa khỏi danh sách; 0 nếu mọi thứ khớp. `make lint-core` và `make test` đều chạy cùng bộ kiểm này.

<sub>*The end result is an **exit code**: 1 if there is a new finding **or** an old one that is fixed but still listed; 0 if everything matches. `make lint-core` and `make test` run the same checks.*</sub>

🔗 **Mã nguồn / Code:** [`run`, the whole pipeline](../../tools/lint_arch.py#L302-L322) ·
[`main`, the exit code](../../tools/lint_arch.py#L325-L345) ·
[`make lint-core`](../../Makefile#L277-L278) ·
[`tests/test_architecture.py`, same checks in pytest](../../tests/test_architecture.py#L1-L21)

## 2. Luật nằm trong một tệp JSON / The rules live in a JSON file

Luật **không** nằm trong code của lint. Chúng nằm trong [`tools/arch_rules.json`](../../tools/arch_rules.json): ai muốn đổi luật chỉ sửa tệp này, và người duyệt thấy ngay trong diff.

<sub>*The rules are **not** in the lint code. They are in [`tools/arch_rules.json`](../../tools/arch_rules.json): whoever changes a rule edits this file, and the reviewer sees it in the diff.*</sub>

Tệp có ba nhóm chính:

<sub>*The file has three main groups:*</sub>

| Khóa / Key | Ý nghĩa / Meaning |
|---|---|
| `layers` + `may_import` | Thư mục nào thuộc tầng nào, và tầng nào được `import` tầng nào.<br><sub>*Which folder belongs to which layer, and which layer may import which.*</sub> |
| `no_cross`, `forbidden_modules`, `only_in`, `ros_*` | Tùy chọn không `import` nhau; cấm `tests`, `bench`; `embodiplan` chỉ ở hai chỗ; ROS chỉ trong `connect/`.<br><sub>*Options may not import each other; `tests` and `bench` are banned; `embodiplan` in two places only; ROS only under `connect/`.*</sub> |
| `size` | Giới hạn dòng cho hàm và tệp, theo thư mục (lõi 80/1200, tùy chọn 60/400).<br><sub>*Line limits for functions and files per folder (engine 80/1200, options 60/400).*</sub> |

Để biết một `import` đi từ tầng nào sang tầng nào, lint chọn tiền tố **dài nhất** khớp với tên module. Phần khó nhất là bản thân việc đọc `import`: nó phải xử lý `import` tương đối (`from ..options import x`) và `import` nằm **bên trong hàm**, vì hai chỗ đó hay bị dùng để lách luật.

<sub>*To know which layer an import goes from and to, the lint picks the **longest** prefix that matches the module name. The harder part is reading the import itself: it must handle relative imports (`from ..options import x`) and imports **inside a function**, the two places most often used to dodge a rule.*</sub>

🔗 **Mã nguồn / Code:** [`arch_rules.json`](../../tools/arch_rules.json#L1-L36) ·
[`layer_of`, longest prefix wins](../../tools/lint_arch.py#L96-L103) ·
[`_resolve` and `imports_of`, relative imports and imports in functions](../../tools/lint_arch.py#L65-L93) ·
[`check_layers`, one rule after another](../../tools/lint_arch.py#L107-L137) ·
[`docs/architecture.md`, the rules in prose](../architecture.md#L30-L48)

## 3. Thêm một import sai và xem đỏ / Add a bad import and watch it go red

**Dự đoán trước khi chạy:** bản sao sạch cho 0 lỗi (vì repo thật xanh). Một tệp mới trong `core/` viết `from robot_agent.options import ask_next` sẽ cho đúng **1** lỗi mới. Viết lại bằng `import` tương đối trong hàm cũng phải bị bắt. Tùy chọn `import` tùy chọn khác, và `import rclpy` ngoài `connect/`, mỗi cái một lỗi.

<sub>***Prediction before the run:** the clean copy gives 0 findings (the real repo is green). A new file in `core/` with `from robot_agent.options import ask_next` gives exactly **1** new finding. Rewriting it as a relative import inside a function must also be caught. An option importing another option, and `import rclpy` outside `connect/`, one finding each.*</sub>

Đã chạy ([`architecture_lint_demo.py`](tools/architecture_lint_demo.py), bước 1 đến 4):

<sub>*Run ([`architecture_lint_demo.py`](tools/architecture_lint_demo.py), steps 1 to 4):*</sub>

```text
--- 1. the clean copy, real baseline
  => 0 new, 0 stale, exit code 0
--- 2. engine imports an option
  VIOLATION layer engine imports layer options (robot_agent.options.ask_next)
  => 1 new, 0 stale, exit code 1
--- 3. relative import hidden inside a function
  VIOLATION layer engine imports layer options (robot_agent.options.ask_focus)
  => 1 new, 0 stale, exit code 1
--- 4. option imports an option; ROS outside connect/
  VIOLATION option robot_agent.options.bad_option imports another option robot_agent.options.ask_next
  VIOLATION rclpy is a ROS module: only robot_agent/connect/ may import it (use robot_agent.contract.bus)
  => 2 new, 0 stale, exit code 1
```

Dự đoán **đúng** cả bốn bước. Lưu ý: bản sao sạch xanh chỉ vì lỗi cũ nằm trong baseline (39 mục thật).

<sub>*The prediction was **right** in all four steps. Note: the clean copy is green only because the old mistakes are in the baseline (39 real entries).*</sub>

🔗 **Mã nguồn / Code:** [`architecture_lint_demo.py`, the scratch copy and the edits](tools/architecture_lint_demo.py#L22-L62) ·
[`check_layers`, the `layer:`, `cross:`, `ros:` branches](../../tools/lint_arch.py#L119-L137)

## 4. Bánh cóc: lỗi cũ được nhớ, lỗi mới bị chặn / The ratchet: old errors are remembered, new ones are blocked

Repo thật **đã có** 39 lỗi import cũ (35 là `import` tên riêng `_xxx` của module khác, 4 là sai tầng), ghi trong [`tools/arch_baseline.json`](../../tools/arch_baseline.json). Sửa hết một lần thì quá lớn, nên lint chia ba luật:

<sub>*The real repo **already has** 39 old import mistakes (35 import another module's private `_xxx` name, 4 cross a layer), recorded in [`tools/arch_baseline.json`](../../tools/arch_baseline.json). Fixing all at once is too big, so the lint uses three rules:*</sub>

- Khóa **không có** trong baseline là lỗi **mới**: đỏ.<br><sub>*A key that is **not** in the baseline is a **new** finding: red.*</sub>
- Khóa có trong baseline mà **đã được sửa** là mục **cũ kỹ (stale)**: cũng đỏ, đến khi bạn xóa nó. Nhờ vậy danh sách không bao giờ phình bằng mục chết.<br><sub>*A key in the baseline that is **fixed** is **stale**: also red until you delete it. So the list never fills up with dead entries.*</sub>
- Hàm dài đã biết **không được dài thêm**: baseline ghi số dòng, tăng là đỏ.<br><sub>*A known long function **may not grow**: the baseline stores its line count, and more lines is red.*</sub>

**Dự đoán:** thêm một mục giả vào baseline cho "stale"; hạ số dòng của `run_plan_skill` đi 5 cho "grew"; một hàm mới 90 dòng trong lõi cho "new offender". Cả ba đỏ.

<sub>***Prediction:** a fake baseline entry gives "stale"; lowering `run_plan_skill` by 5 lines in the baseline gives "grew"; a new 90-line function in the engine gives "new offender". All three red.*</sub>

```text
--- 5. baseline lists a fixed finding (stale)
  STALE     layers: layer: robot_agent/api/old.py -> robot_agent.options.x
  => 0 new, 1 stale, exit code 1
--- 6. a known long function grew
  VIOLATION fn: robot_agent/core/plan_skill.py::run_plan_skill#0 grew: 85 -> 90
  => 1 new, 0 stale, exit code 1
--- 7. a new function of 90 lines in the engine
  VIOLATION new offender fn: robot_agent/core/long_one.py::long_one#0: 90 lines
  => 1 new, 0 stale, exit code 1
```

Dự đoán **đúng**. Có một cái cửa thoát cố ý: `python tools/lint_arch.py --update` ghi lại **trạng thái hiện tại** làm baseline. Bước 8 trong demo cho thấy: thêm lại import sai, chạy `--update`, baseline thành 40 mục và lint **xanh**. Cái bánh cóc vì vậy dựa vào việc người duyệt đọc diff của `arch_baseline.json`; chính lint không chặn được.

<sub>*The prediction was **right**. There is one deliberate escape hatch: `python tools/lint_arch.py --update` records the **current state** as the baseline. Step 8 of the demo shows it: add the bad import again, run `--update`, the baseline becomes 40 entries and the lint is **green**. So the ratchet relies on a reviewer reading the diff of `arch_baseline.json`; the lint itself cannot stop it.*</sub>

```text
--- 8. --update on the scratch copy: layer entries 39 -> 40
--- 8. same bad import, baseline rewritten by --update
  => 0 new, 0 stale, exit code 0
```

🔗 **Mã nguồn / Code:** [`check_size`, new or grew](../../tools/lint_arch.py#L228-L236) ·
[`run`, the `stale` lists](../../tools/lint_arch.py#L309-L322) ·
[`--update` in `main`](../../tools/lint_arch.py#L333-L338) ·
[`arch_baseline.json`](../../tools/arch_baseline.json#L1-L61)

## 5. Kích thước và cách đếm cfg / Size and the cfg count

Hai kiểm tra nữa dùng cùng ý bánh cóc. **Kích thước:** `measure` đo từng hàm và từng tệp bằng `ast`, `over_limit` giữ lại cái nào vượt giới hạn trong `arch_rules.json`. Hiện baseline ghi 7 mục (như `UnifiedAgent.run` 138 dòng, `assist_loop.py` 562 dòng).

<sub>*Two more checks use the same ratchet idea. **Size:** `measure` counts every function and file with `ast`, and `over_limit` keeps those above the limit in `arch_rules.json`. The baseline now records 7 entries (such as `UnifiedAgent.run` at 138 lines and `assist_loop.py` at 562 lines).*</sub>

**Nối dây (wiring):** với các tệp của vòng lặp chính, lint đếm bằng biểu thức chính quy số khóa cấu hình khác nhau được đọc từ `self.cfg` (74) và số nhánh `if` trên `self.cfg` (58). Hai số này không được tăng, và vòng lặp không được nhắc tên khóa của một tùy chọn đã đăng ký. Mục đích: tính năng mới phải thành một module tùy chọn, không thành thêm một nhánh `if`.

<sub>***Wiring:** for the files of the main loop, the lint counts with a regular expression the distinct config keys read from `self.cfg` (74) and the `if` branches on `self.cfg` (58). Neither may grow, and the loop may not name the key of a registered option. The goal: a new feature becomes an option module, not one more `if` branch.*</sub>

Chưa chạy riêng bước này trong demo: các số 74 và 58 lấy từ lần chạy `python tools/lint_arch.py` trên nhánh này (đầu ra: `wiring {'cfg_keys': 74, 'cfg_branches': 58}`).

<sub>*This step is not run separately in the demo: the numbers 74 and 58 come from running `python tools/lint_arch.py` on this branch (output: `wiring {'cfg_keys': 74, 'cfg_branches': 58}`).*</sub>

🔗 **Mã nguồn / Code:** [`measure`, `over_limit`](../../tools/lint_arch.py#L187-L225) ·
[`wiring`, `check_wiring`](../../tools/lint_arch.py#L240-L277) ·
[`docs/options.md`, how an option is registered](../options.md#L1-L40)

## Chỗ thực tế không khớp với ý tưởng / Where reality does not match the idea

- **Một thư mục không thuộc tầng nào thì không bị kiểm.** `layer_of` trả về `None` cho `robot_agent/connect/`, `skills/`, `observe/`. Bước 9 của demo: lõi `import robot_agent.connect` cho **0 lỗi**, xanh. Dự đoán của tôi (đọc code) là xanh, và đúng. Luật "ROS chỉ trong connect/" có kiểm riêng, nhưng "lõi không `import` connect" thì không.<br><sub>*A folder in no layer is not checked. `layer_of` returns `None` for `robot_agent/connect/`, `skills/`, `observe/`. Demo step 9: the engine importing `robot_agent.connect` gives **0 findings**, green. My prediction (from reading the code) was green, and it was right. The rule "ROS only in connect/" has its own check, but "the engine does not import connect" has none.*</sub>
- **`--update` có thể "hợp thức hóa" lỗi mới** (bước 8). Chỉ diff của baseline trong review mới chặn được.<br><sub>*`--update` can "legalise" a new finding (step 8). Only the baseline diff in review can stop it.*</sub>
- **Baseline có lỗi lớn thật:** 4 mục là `contract` hoặc `core` `import` ngược lên tầng trên (ví dụ `contract/manifest.py` `import` `core.safety.profile`, `core/run_control.py` `import` `interact`). Tức là sơ đồ một chiều trong tài liệu **chưa đúng hoàn toàn** trong code; lint chỉ đảm bảo nó không tệ thêm.<br><sub>*The baseline holds real violations: 4 entries where `contract` or `core` imports upward (for example `contract/manifest.py` imports `core.safety.profile`, `core/run_control.py` imports `interact`). So the one-way picture in the docs is **not fully true** in the code; the lint only guarantees it does not get worse.*</sub>
- **Đếm `cfg` bằng biểu thức chính quy**, không bằng cây cú pháp: một cách viết khác (ví dụ gán `cfg = self.cfg` rồi dùng `cfg["x"]`) sẽ không bị đếm. Chưa thử.<br><sub>*The `cfg` count uses a regular expression, not the syntax tree: another spelling (for example `cfg = self.cfg` then `cfg["x"]`) would not be counted. Not tried.*</sub>

🔗 **Mã nguồn / Code:** [`layer_of`](../../tools/lint_arch.py#L96-L103) ·
[`_CFG_KEY`, `_CFG_IF`](../../tools/lint_arch.py#L240-L241) ·
[baseline of 4 `layer:` entries](../../tools/arch_baseline.json#L2-L6)

## Chưa kiểm tra / Not checked

- Chưa chạy `make ci` đầy đủ (~100 giây) và `tools/lint_loop.py` (phần `loop`, ngôn ngữ và từ vựng): chỉ chạy `lint_arch.py` và demo.<br><sub>*The full `make ci` (~100 s) and `tools/lint_loop.py` (the `loop` part: language and vocabulary) were not run; only `lint_arch.py` and the demo.*</sub>
- Chưa thử danh sách cho phép ROS (`ros_import_allowlist.txt`, tối đa 3 mục).<br><sub>*The ROS allowlist (`ros_import_allowlist.txt`, at most 3 entries) was not tried.*</sub>
- Chưa có người mới đọc thử bài này (newcomer read not done).<br><sub>*No newcomer has read this page yet (newcomer read not done).*</sub>

## Nhìn lại / Looking back

- Lint đọc `import` bằng `ast`, đối chiếu `arch_rules.json`, rồi so với `arch_baseline.json`.<br><sub>*The lint reads imports with `ast`, checks them against `arch_rules.json`, then compares with `arch_baseline.json`.*</sub>
- Lỗi mới đỏ; lỗi cũ được tha nhưng **chỉ được ít đi**; lỗi đã sửa mà còn trong danh sách cũng đỏ.<br><sub>*New mistakes are red; old ones are tolerated but **may only shrink**; a fixed one still listed is also red.*</sub>
- Hai lỗ hổng: thư mục không thuộc tầng nào, và `--update`.<br><sub>*Two holes: a folder in no layer, and `--update`.*</sub>

### Tự hỏi / Ask yourself

1. Bạn thêm `from robot_agent.options import ask_next` vào `robot_agent/core/x.py`. `make lint-core` ra gì, và mã thoát là bao nhiêu?<br><sub>*You add `from robot_agent.options import ask_next` to `robot_agent/core/x.py`. What does `make lint-core` print, and what is the exit code?*</sub>
2. Bạn sửa xong một lỗi import cũ nhưng quên xóa nó khỏi baseline. Lint xanh hay đỏ? Vì sao thiết kế như vậy?<br><sub>*You fix an old import mistake but forget to remove it from the baseline. Is the lint green or red? Why is it designed so?*</sub>
3. Lõi `import robot_agent.connect`. Lint có bắt không? Vì sao?<br><sub>*The engine imports `robot_agent.connect`. Does the lint catch it? Why?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Một dòng `VIOLATION layer engine imports layer options (robot_agent.options.ask_next)`, mã thoát 1, vì `engine` chỉ được `import` `contract`.<br><sub>*One line `VIOLATION layer engine imports layer options (robot_agent.options.ask_next)`, exit code 1, because `engine` may import only `contract`.*</sub>
2. Đỏ (mục `STALE`, mã thoát 1). Mục đích: baseline là bánh cóc, nó phải ngắn đi cùng lúc với lỗi được sửa, không giữ mục chết.<br><sub>*Red (a `STALE` line, exit code 1). The reason: the baseline is a ratchet, so it must shrink together with the fixes and never keep dead entries.*</sub>
3. Không (demo bước 9): `connect/` không nằm trong tầng nào của `arch_rules.json`, nên không có luật để vi phạm.<br><sub>*No (demo step 9): `connect/` is in no layer of `arch_rules.json`, so there is no rule to break.*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Nội dung / Content |
|---|---|---|
| [`tools/lint_arch.py`](../../tools/lint_arch.py) | 54-137 | Đọc `import`, tầng, kiểm tầng<br><sub>*Read imports, layers, layer check*</sub> |
| [`tools/lint_arch.py`](../../tools/lint_arch.py) | 178-236 | Đo kích thước, bánh cóc kích thước<br><sub>*Size measure and its ratchet*</sub> |
| [`tools/lint_arch.py`](../../tools/lint_arch.py) | 240-277 | Đếm nối dây<br><sub>*Wiring count*</sub> |
| [`tools/lint_arch.py`](../../tools/lint_arch.py) | 302-345 | `run` và `main`<br><sub>*`run` and `main`*</sub> |
| [`tools/arch_rules.json`](../../tools/arch_rules.json) | 1-36 | Luật<br><sub>*The rules*</sub> |
| [`tools/arch_baseline.json`](../../tools/arch_baseline.json) | 1-61 | Danh sách lỗi cũ<br><sub>*The old-mistake list*</sub> |
| [`tools/architecture_lint_demo.py`](tools/architecture_lint_demo.py) | toàn bộ / all | Demo chín bước trên bản sao tạm<br><sub>*Nine-step demo on a scratch copy*</sub> |

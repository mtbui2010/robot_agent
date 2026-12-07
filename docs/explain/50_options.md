# `robot_agent`, đi qua code: một hành vi cắm thêm vào vòng lặp thế nào (option)

# `robot_agent`, code walk: how one behaviour plugs into the loop (options)

Vòng lặp lập kế hoạch của `robot_agent` phải làm được nhiều việc nhỏ tùy từng robot: từ chối lệnh nguy hiểm, hỏi lại khi không tìm thấy đồ, chờ khi phần cứng lỗi. Nếu mỗi việc là một khối `if` trong vòng lặp, vòng lặp sẽ phình ra và không ai dám sửa. Bài này cho thấy cách repo giải quyết: mỗi việc là một **option** (một module nhỏ), và vòng lặp chỉ "gọi móc" (hook) tại vài điểm cố định.

<sub>*The planning loop of `robot_agent` has to do many small things that differ per robot: refuse a dangerous command, ask again when an object is not found, wait after a hardware fault. If each is an `if` block in the loop, the loop grows and nobody dares to touch it. This page shows the repo's answer: each thing is an **option** (a small module), and the loop only calls "hooks" at a few fixed points.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/options_demo.py`](tools/options_demo.py) (Python 3 trong env `sym`, không ROS, không máy chủ, không mạng). Option giả được đăng ký trong một **registry riêng** của demo; không file nào của repo bị sửa.

<sub>*Every result on this page is a **real run** of [`tools/options_demo.py`](tools/options_demo.py) (Python 3 in the `sym` env, no ROS, no server, no network). The fake option is registered in a **private registry** inside the demo; no file of the repo was changed.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Option:** một hành vi bật/tắt được, nằm trong một file `robot_agent/options/<tên>.py`.<br><sub>*Option: one behaviour that can be switched on or off, in one file `robot_agent/options/<name>.py`.*</sub>
- **Hook (móc):** một điểm cố định trong vòng lặp, có tên như `on_plan`, nơi vòng lặp hỏi "có option nào muốn xen vào không?".<br><sub>*Hook: a fixed point in the loop with a name like `on_plan`, where the loop asks "does any option want to step in?".*</sub>
- **Dispatcher (bộ phân phát):** vật giữ danh sách option đang bật của một vòng lặp và gọi hook của chúng theo thứ tự.<br><sub>*Dispatcher: the object that holds the enabled options of one loop and calls their hooks in order.*</sub>

## 1. Vấn đề: vì sao không viết `if self.cfg` / The problem: why no `if self.cfg`

Cách dễ nhất để thêm một hành vi là `if self.cfg.get("ten_hanh_vi"):` ngay trong vòng lặp. Với 45 hành vi, vòng lặp có 45 chỗ rẽ nhánh, mỗi chỗ nhớ một cờ riêng, và không thể đọc một hành vi mà không đọc cả vòng lặp. Luật 15 trong [CLAUDE.md](../../CLAUDE.md) cấm điều này: một option là module đã đăng ký, không phải nhánh `if`, và mã cũ không được phình thêm.

<sub>*The easiest way to add a behaviour is `if self.cfg.get("behaviour_name"):` inside the loop. With 45 behaviours the loop has 45 branches, each remembering its own flag, and you cannot read one behaviour without reading the whole loop. Rule 15 in [CLAUDE.md](../../CLAUDE.md) forbids this: an option is a registered module, not an `if` branch, and old code may not grow.*</sub>

🔗 **Mã nguồn / Code:** [rule 15 in CLAUDE.md](../../CLAUDE.md#L22) · [the plug-in interface, in prose: `docs/options.md`](../options.md#L1-L8)

## 2. Một option đi qua năm chặng / One option passes five stations

![One option: write, register, resolve keys, build, call hooks](img/en/50_option_life.svg)

Một option sống qua năm chặng. Chặng 1-2 xảy ra khi nạp module, chặng 3-4 khi dựng một vòng lặp, chặng 5 mỗi lần vòng lặp chạy đến một hook. Các phần sau đi qua từng chặng, mỗi phần một ý.

<sub>*An option lives through five stations. Stations 1-2 happen when the module is imported, 3-4 when a loop is built, 5 each time the loop reaches a hook. The next sections walk through them, one idea each.*</sub>

🔗 **Mã nguồn / Code:** [`core/options/` is 506 lines in 6 files](../../robot_agent/core/options/__init__.py#L1-L13)

## 3. Chặng 1: khai báo (`OptionSpec`) / Station 1: the declaration (`OptionSpec`)

Option tự mô tả mình bằng một bản khai: tên, các **khóa (key)** cấu hình, các hook nó cài, thứ tự chạy `order`, và khóa nào là công tắc bật. Bản khai là dữ liệu thuần, không có hành vi. Hành vi nằm ở một lớp riêng kế thừa `Option`, trong đó mỗi hook là một phương thức trùng tên.

<sub>*An option describes itself with a declaration: a name, its configuration **keys**, the hooks it implements, a run `order`, and which key is the on-switch. The declaration is plain data with no behaviour. The behaviour is in a separate class that extends `Option`, where each hook is a method with the same name.*</sub>

Bản khai tự kiểm khi tạo: tên hook lạ, khóa trùng tên, hay công tắc không phải một khóa đều làm `OptionSpec(...)` báo lỗi ngay.

<sub>*The declaration checks itself when built: an unknown hook name, a duplicate key name, or an on-switch that is not a key makes `OptionSpec(...)` fail at once.*</sub>

🔗 **Mã nguồn / Code:** [`Key`](../../robot_agent/core/options/spec.py#L59-L76) · [`OptionSpec`](../../robot_agent/core/options/spec.py#L78-L104) · [`Option` base class](../../robot_agent/core/options/spec.py#L106-L113)

## 4. Chặng 2: đăng ký / Station 2: registering

`register(spec, factory)` cất bản khai và lớp vào registry, và từ chối ngay ba lỗi: đăng ký hai lần cùng tên, hai option dùng chung một tên khóa, và khai một hook mà lớp không có phương thức tương ứng. Option built-in được liệt kê tường minh trong [`robot_agent/options/__init__.py`](../../robot_agent/options/__init__.py#L1-L20); bên thứ ba dùng entry point `robot_agent.options`. Engine **không import** option; nó chỉ nạp theo tên qua registry.

<sub>*`register(spec, factory)` stores the declaration and the class in the registry, and refuses three mistakes at once: registering one name twice, two options sharing a key name, and declaring a hook the class has no method for. Built-in options are listed explicitly in [`robot_agent/options/__init__.py`](../../robot_agent/options/__init__.py#L1-L20); third parties use the entry point group `robot_agent.options`. The engine **does not import** options; it loads them by name through the registry.*</sub>

**Dự đoán trước khi chạy:** ba khai báo sai (hook không tồn tại, thiếu phương thức, trùng tên khóa) đều bị `ValueError` lúc đăng ký. **Kết quả (đúng cả ba):**

<sub>***Prediction before the run:** three wrong declarations (unknown hook, missing method, duplicate key name) all raise `ValueError` at registration. **Result (all three right):***</sub>

```text
7a unknown hook name                           -> ValueError: option x: unknown hook ['on_typo'] (known: ['on_ask_help', 'on_event',
7b hook declared, method missing               -> ValueError: option 'y': declares hook / service 'on_final' but <class 'robot_agent
7c two options with one key name               -> ValueError: option 'shout2': key name 'shout' is already used by option 'shout'
```

🔗 **Mã nguồn / Code:** [`Registry.register`](../../robot_agent/core/options/registry.py#L27-L38) · [`discover`](../../robot_agent/core/options/registry.py#L40-L59)

## 5. Chặng 3: khóa lấy từ đâu / Station 3: where a key's value comes from

Một khóa có thể đến từ ba nơi: **tùy chọn của lần chạy (run)**, **biến môi trường (env)** hay **manifest** của robot. Thứ tự mặc định là run > env > manifest, và nguồn đầu tiên có giá trị thì thắng, **tính riêng từng khóa**. Có khóa cố ý bỏ bớt nguồn (ví dụ luật an toàn không cho manifest tắt).

<sub>*A key can come from three places: the **run options**, the **environment**, or the robot's **manifest**. The default order is run > env > manifest, and the first source that has a value wins, **per key**. Some keys leave a source out on purpose (for example a safety rule that the manifest may not switch off).*</sub>

**Dự đoán:** manifest nói `True`, env nói `0`, run nói `1`; kết quả lần lượt `True`, `False`, `True`. **Kết quả (đúng):**

<sub>***Prediction:** manifest says `True`, env says `0`, run says `1`; the results are `True`, `False`, `True` in turn. **Result (right):***</sub>

```text
5a manifest only                               -> True
5b env 0 beats manifest true                   -> False
5c run 1 beats env 0                           -> True
```

🔗 **Mã nguồn / Code:** [`resolve_key`](../../robot_agent/core/options/config.py#L48-L61) · [`OptionConfig`](../../robot_agent/core/options/config.py#L64-L76)

## 6. Chặng 4: dựng bộ phân phát / Station 4: building the dispatcher

Khi `AssistLoop` được dựng, nó tạo một `Dispatcher`. Bộ này đi qua các option đã đăng ký theo `order`, tính khóa của từng cái, và **chỉ tạo đối tượng cho option đang bật**. Option tắt không tồn tại trong vòng lặp: không có gì để rẽ nhánh. Giá trị khóa cũng được sao ngược vào `loop.cfg` theo tên cũ để mã đọc `cfg` cũ vẫn chạy.

<sub>*When `AssistLoop` is built it creates a `Dispatcher`. The dispatcher walks the registered options in `order`, resolves each one's keys, and **creates an object only for options that are on**. An option that is off does not exist in the loop: there is nothing to branch on. The key values are also mirrored into `loop.cfg` under the old names so code that reads `cfg` keeps working.*</sub>

🔗 **Mã nguồn / Code:** [`Dispatcher.__init__`](../../robot_agent/core/options/dispatch.py#L16-L34) · [`mirror`](../../robot_agent/core/options/dispatch.py#L37-L39) · [where the loop builds it](../../robot_agent/core/planning/loop_config.py#L125-L131)

## 7. Chặng 5: ba loại hook / Station 5: three kinds of hook

![The three kinds of hook: observe, transform, decide](img/en/50_hook_kinds.svg)

Mỗi hook thuộc một trong ba loại, khai trong bảng `HOOKS` (31 hook). **observe:** mọi option chạy, kết quả bỏ. **transform:** option nối nhau, mỗi cái nhận giá trị hiện có và trả giá trị mới (`None` là không đổi). **decide:** option đầu tiên trả khác `None` thì thắng và chuỗi dừng. Một số hook là generator (`yield from`) để được phát sự kiện của lần chạy.

<sub>*Each hook is one of three kinds, declared in the `HOOKS` table (31 hooks). **observe:** every option runs, results dropped. **transform:** options are chained, each gets the value so far and returns a new one (`None` means unchanged). **decide:** the first option that returns something other than `None` wins and the chain stops. Some hooks are generators (`yield from`) so they may emit run events.*</sub>

Điểm quan trọng nhất: khi **không có option nào bật**, mỗi lệnh gọi trả về đúng giá trị trung tính (giá trị đưa vào, hoặc `None`). Vòng lặp chạy như thể bộ phân phát không có mặt.

<sub>*The most important point: when **no option is on**, every call returns its neutral value (the value passed in, or `None`). The loop behaves as if the dispatcher were not there.*</sub>

🔗 **Mã nguồn / Code:** [`HOOKS` table](../../robot_agent/core/options/spec.py#L22-L57) · [`observe`, `transform`, `decide`](../../robot_agent/core/options/dispatch.py#L49-L65) · [`NULL`, the dispatcher with no option](../../robot_agent/core/options/dispatch.py#L129-L130)

## 8. Thử thật: thêm một option giả / Try it: add a fake option

Demo viết hai option giả trong một registry riêng. `Shout` có `order=10`, in hoa các bước của kế hoạch (hook `on_plan`, loại transform) và có thể phủ quyết (hook `on_final`, loại decide). `Tag` có `order=20`, thêm một bước `<tag>`.

<sub>*The demo writes two fake options in a private registry. `Shout` has `order=10`, upper-cases the plan steps (hook `on_plan`, a transform) and can veto (hook `on_final`, a decide). `Tag` has `order=20` and adds a `<tag>` step.*</sub>

**Dự đoán:** cả hai tắt: kế hoạch không đổi. Chỉ `Shout`: kế hoạch in hoa. Cả hai bật: in hoa rồi mới thêm `<tag>` (không in hoa, vì `Tag` chạy sau). Có phủ quyết: `on_final` trả giá trị của `Shout`. **Kết quả (đúng hết):**

<sub>***Prediction:** both off: plan unchanged. Only `Shout`: plan in capitals. Both on: capitals first, then `<tag>` (not in capitals, because `Tag` runs after). With the veto: `on_final` returns `Shout`'s value. **Result (all right):***</sub>

```text
1 both off: transform on_plan                  -> ['go kitchen', 'pick cup']
1 both off: decide on_final                    -> None
2 run option shout=1                           -> ['GO KITCHEN', 'PICK CUP']
3 both on, order 10 then 20                    -> ['GO KITCHEN', 'PICK CUP', '<tag>']
4 decide on_final with veto                    -> {'done': 'shout says stop'}
6 mirror() of the loop cfg                     -> {'shout': True, 'shout.veto': False, 'tag': False}
```

Để thêm một option **thật** vào repo, [`docs/options.md`](../options.md#L22-L49) nêu bước: viết `OptionSpec` + lớp, thêm tên vào `robot_agent/options/__init__.py`, ghi vào `docs/options.md`, và viết một test chạy nó qua `AssistLoop` lúc bật và lúc tắt. Điều này **chưa chạy** trong bài (chúng tôi không sửa code của repo).

<sub>*To add a **real** option to the repo, [`docs/options.md`](../options.md#L22-L49) lists the steps: write the `OptionSpec` + class, add the name to `robot_agent/options/__init__.py`, document it in `docs/options.md`, and write a test that runs it through `AssistLoop` on and off. This is **not run** here (we did not change the repo's code).*</sub>

🔗 **Mã nguồn / Code:** [`tools/options_demo.py`](tools/options_demo.py#L19-L45) · [the real recipe](../options.md#L22-L49)

## 9. Ai canh luật? / Who guards the rule?

Luật 15 được máy kiểm. [`tools/lint_arch.py`](../../tools/lint_arch.py#L257-L280) (chạy trong `make lint-core`) đếm các nhánh `if self.cfg` trong các file của vòng lặp: số này không được tăng, và khóa của option đã đăng ký phải xuất hiện **0 lần** ở đó. Số cũ nằm trong một baseline chỉ được giảm.

<sub>*Rule 15 is checked by a machine. [`tools/lint_arch.py`](../../tools/lint_arch.py#L257-L280) (run by `make lint-core`) counts the `if self.cfg` branches in the loop's files: the number may not grow, and the keys of a registered option must appear there **0 times**. The old number sits in a baseline that may only shrink.*</sub>

🔗 **Mã nguồn / Code:** [`check_wiring`](../../tools/lint_arch.py#L266-L278) · [the architecture rules](../architecture.md)

## 10. Chỗ thực tế chưa khớp ý tưởng / Where reality does not match the idea

- **Vòng lặp vẫn còn nhánh `self.cfg`.** Ví dụ `self.cfg.get("dialog_agree")` trong [`answer.py`](../../robot_agent/core/planning/phases/answer.py#L110) và `self.cfg.get("request_coverage")` trong [`execute.py`](../../robot_agent/core/planning/phases/execute.py#L85). Đó là cờ cũ chưa chuyển thành option; baseline cho phép chúng, chỉ cấm tăng thêm.<br><sub>*The loop still has `self.cfg` branches. Examples: `dialog_agree` in `answer.py` and `request_coverage` in `execute.py`. These are old flags not yet moved into options; the baseline allows them and only forbids more.*</sub>
- **Danh sách trong docs lệch registry.** Chạy thật thấy 45 option đã đăng ký (xem bên dưới), còn câu "so far" trong [`docs/options.md`](../options.md#L17) liệt kê ít hơn (khoảng 35 tên; `trace`, `goals_only`, `bt_goal`, `drop_search` và vài cái nữa không có trong câu đó).<br><sub>*The docs list lags the registry. The real run shows 45 registered options (below), while the "so far" sentence in `docs/options.md` names fewer (about 35; `trace`, `goals_only`, `bt_goal`, `drop_search` and a few more are not in it).*</sub>
- **`__init__.py` không phải là thứ tự chạy.** Comment nói "thứ tự có thể xem lại", nhưng thứ tự chạy là số `order` trong từng bản khai, còn dòng import chỉ là thứ tự nạp (và có nhiều dòng "một option một dòng" để tránh xung đột merge).<br><sub>*`__init__.py` is not the run order. Its docstring says the order is reviewable, but the run order is the `order` number in each declaration; the import lines only set the load order (and many "one option per line" lines exist to avoid merge conflicts).*</sub>
- **Hai option luôn bật.** `user_commands` và `hazard` không có khóa `enabled`, nên không có công tắc để tắt.<br><sub>*Two options are always on. `user_commands` and `hazard` have no `enabled` key, so there is no switch to turn them off.*</sub>

```text
8 real registry: options registered            -> 45
8 first three (order, name)                    -> [(0, 'trace'), (1, 'goals_only'), (5, 'bt_goal')]
8 options without an enabled key (always on)   -> ['user_commands', 'hazard']
```

🔗 **Mã nguồn / Code:** [`options/__init__.py`](../../robot_agent/options/__init__.py#L1-L20) · [the always-on `hazard` spec](../../robot_agent/options/hazard.py#L1-L10)

## 11. Nhìn lại / Looking back

- Mỗi hành vi là một option: một bản khai (`OptionSpec`) + một lớp. Vòng lặp không biết tên option nào.<br><sub>*Each behaviour is an option: a declaration (`OptionSpec`) plus a class. The loop knows no option by name.*</sub>
- Đăng ký bắt lỗi khai báo sớm; khóa lấy theo run > env > manifest, từng khóa một.<br><sub>*Registering catches declaration mistakes early; keys are read run > env > manifest, one key at a time.*</sub>
- Ba loại hook: observe, transform, decide. Không option nào bật thì vòng lặp chạy như không có bộ phân phát.<br><sub>*Three hook kinds: observe, transform, decide. With no option on, the loop runs as if there were no dispatcher.*</sub>

### Tự hỏi / Ask yourself

1. Vì sao một option tắt "không tồn tại" trong vòng lặp, thay vì tồn tại nhưng không làm gì?<br><sub>*Why does an option that is off "not exist" in the loop, instead of existing and doing nothing?*</sub>
2. Hai option cùng cài `on_plan`, `order` 10 và 20. Option 20 thấy gì? Nếu cùng cài hook loại decide thì sao?<br><sub>*Two options implement `on_plan`, orders 10 and 20. What does option 20 see? What if both implement a decide hook?*</sub>
3. Env nói `0`, manifest nói `True`, run không nói gì. Khóa bằng gì, và vì sao?<br><sub>*Env says `0`, the manifest says `True`, the run says nothing. What is the key, and why?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Vì `Dispatcher` chỉ tạo đối tượng cho option đang bật, nên mã của vòng lặp không cần `if` và không có hành vi ẩn nào chạy nhầm.<br><sub>*Because the `Dispatcher` creates objects only for options that are on, the loop needs no `if` and no hidden behaviour can run by mistake.*</sub>
2. Option 20 thấy giá trị **đã qua** option 10 (transform nối nhau). Với decide, option đầu tiên trả khác `None` thắng và option sau không chạy.<br><sub>*Option 20 sees the value **after** option 10 (transforms are chained). With decide, the first option that returns non-`None` wins and the later one does not run.*</sub>
3. `False`: env đứng trước manifest (demo 5b).<br><sub>*`False`: env comes before the manifest (demo 5b).*</sub>

</details>

## Chưa kiểm tra / Not checked

- Chưa chạy một option **thật** qua `AssistLoop` hay `make ci`; demo chỉ dùng `core/options`.<br><sub>*Not run: a **real** option through `AssistLoop` or `make ci`; the demo uses only `core/options`.*</sub>
- Chưa chạy `tools/lint_arch.py` để xem baseline; chỉ đọc mã của nó.<br><sub>*Not run: `tools/lint_arch.py` and its baseline; its code was only read.*</sub>
- Chưa chạy entry point của bên thứ ba (`robot_agent.options`); chỉ đọc mã.<br><sub>*Not run: a third-party entry point; the code was only read.*</sub>
- Chưa có người mới đọc thử bài này.<br><sub>*Newcomer read not done.*</sub>

## Phụ lục: file và dòng / Appendix: files and lines

| Việc / Job | File | Dòng / Lines |
|---|---|---|
| Khai báo và loại hook<br><sub>*Declaration and hook kinds*</sub> | [`core/options/spec.py`](../../robot_agent/core/options/spec.py#L22-L113) | 22-113 |
| Đăng ký, nạp<br><sub>*Register, discover*</sub> | [`core/options/registry.py`](../../robot_agent/core/options/registry.py#L27-L66) | 27-66 |
| Khóa: run > env > manifest<br><sub>*Keys: run > env > manifest*</sub> | [`core/options/config.py`](../../robot_agent/core/options/config.py#L48-L82) | 48-82 |
| Bộ phân phát<br><sub>*Dispatcher*</sub> | [`core/options/dispatch.py`](../../robot_agent/core/options/dispatch.py#L16-L130) | 16-130 |
| Nơi vòng lặp dựng bộ phân phát<br><sub>*Where the loop builds it*</sub> | [`core/planning/loop_config.py`](../../robot_agent/core/planning/loop_config.py#L125-L131) | 125-131 |
| Danh sách option built-in<br><sub>*The built-in option list*</sub> | [`options/__init__.py`](../../robot_agent/options/__init__.py#L1-L20) | 1-20 |
| Luật 15 được máy kiểm<br><sub>*Rule 15 checked by machine*</sub> | [`tools/lint_arch.py`](../../tools/lint_arch.py#L257-L280) | 257-280 |
| Demo thật<br><sub>*The real run*</sub> | [`tools/options_demo.py`](tools/options_demo.py#L1-L84) | 1-84 |

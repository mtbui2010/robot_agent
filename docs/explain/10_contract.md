# `robot_agent`, hợp đồng (contract): lõi nói chuyện với mọi robot bằng cùng một ngôn ngữ

# `robot_agent`, the contract: how the core talks to every robot in one language

Một kỹ năng (skill) của robot nào cũng có thể thất bại, và mỗi robot hay viết lỗi theo kiểu riêng. Bài này cho thấy lõi (core) hiểu chúng thế nào mà không cần biết tên robot nào.

<sub>*A skill of any robot can fail, and every robot tends to write its errors in its own way. This page shows how the core understands them without knowing any robot's name.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/contract_demo.py`](tools/contract_demo.py) với robot giả `fakebot` và bus giả. Không dùng ROS, máy chủ, mạng hay robot thật. Chạy lại: `python docs/explain/tools/contract_demo.py` ở thư mục gốc của repo.

<sub>*Every result in this page is a **real run** of [`tools/contract_demo.py`](tools/contract_demo.py) with the fake robot `fakebot` and a fake bus. No ROS, no server, no network, no real robot. Re-run it with `python docs/explain/tools/contract_demo.py` from the repo root.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Kết quả kỹ năng (SkillResult):** thứ một kỹ năng trả về: xong hay chưa, vì sao hỏng, kèm bằng chứng.<br><sub>*SkillResult: what a skill returns: done or not, why it failed, with some evidence.*</sub>
- **Mã lỗi (FailureCode):** một trong 15 từ cố định nói "vì sao hỏng", giống nhau cho mọi robot.<br><sub>*FailureCode: one of 15 fixed words that say "why it failed", the same for every robot.*</sub>
- **Bản kê khai (manifest):** tệp YAML mỗi robot tự viết: nó có những kỹ năng nào và mỗi kỹ năng có thể trả mã lỗi nào.<br><sub>*Manifest: a YAML file each robot writes: which skills it has and which failure codes each skill may return.*</sub>

## 1. Ý tưởng: một biên giới / The idea: one border

Lõi lập kế hoạch cho nhiều robot khác nhau. Nếu lõi chứa tên robot hay chữ lỗi riêng của từng robot, mỗi robot mới sẽ làm hỏng lõi. Vì vậy mọi thứ đi qua **một biên giới** gọi là hợp đồng, và lõi chỉ nhìn thấy những kiểu dữ liệu ở đó.

<sub>*The core plans for many different robots. If it held robot names or each robot's own error text, every new robot would break the core. So everything crosses **one border**, the contract, and the core sees only the data types that live there.*</sub>

![The contract path: manifest, skill, SkillResult, FailureCode, recovery](img/en/10_contract_flow.svg)

Năm khối đọc từ trái sang phải: robot khai báo kỹ năng, kỹ năng chạy, trả `SkillResult`, lỗi có một `FailureCode`, và lõi chọn cách hồi phục theo mã đó. Gói `contract` chỉ dùng thư viện chuẩn, nên import nó không khởi động gì cả.

<sub>*Read the five blocks from left to right: the robot declares skills, a skill runs and returns a `SkillResult`, a failure carries one `FailureCode`, and the core picks a recovery from that code. The `contract` package uses only the standard library, so importing it boots nothing.*</sub>

🔗 **Mã nguồn / Code:** [`contract/__init__.py`, what is exported](../../robot_agent/contract/__init__.py#L1-L29) · [`docs/contract.md`](../contract.md#L1-L10)

## 2. Bản kê khai: robot nói mình làm được gì / The manifest: what the robot says it can do

Mỗi kỹ năng trong bản kê khai là một `SkillSpec`: tên, hành động trừu tượng (`Pick`), điều kiện trước (`pre`), hiệu quả sau (`effects`), có ngắt được không, và danh sách mã lỗi có thể trả (`errors`).

<sub>*Each skill in the manifest is a `SkillSpec`: a name, an abstract action (`Pick`), what must hold before (`pre`), what holds after (`effects`), whether it can be interrupted, and the list of failure codes it may return (`errors`).*</sub>

**Dự đoán trước khi chạy:** kỹ năng `pick` của `fakebot` không ngắt được (tay đang nắm), và `errors` có `grasp_failed`.

<sub>***Prediction before the run:** the `pick` skill of `fakebot` is not interruptible (the hand is in the grasp), and its `errors` contain `grasp_failed`.*</sub>

```
action: Pick | interruptible: False
pre: ['found(?inputs)', 'hand_empty()'] | effects: ['holding(?inputs)', 'not found(?inputs)', 'not hand_empty()']
errors it may return: ['absent', 'unreachable', 'grasp_failed', 'perception_unavailable', 'hw_fault', 'cancelled', 'software']
```

Dự đoán đúng. `load_manifest` đọc tệp và báo **mọi** trường sai cùng lúc, kèm đường dẫn của trường (ví dụ `skills[2].errors[1]`), không dừng ở lỗi đầu tiên.

<sub>*The prediction was right. `load_manifest` reads the file and reports **every** bad field at once, with the path of the field (for example `skills[2].errors[1]`), instead of stopping at the first one.*</sub>

🔗 **Mã nguồn / Code:** [`SkillSpec`](../../robot_agent/contract/types.py#L195-L225) · [`load_manifest`](../../robot_agent/contract/manifest.py#L366-L388) · [`_skill`, the checks of one skill](../../robot_agent/contract/manifest.py#L695-L728) · [the `pick` entry of `fakebot`](../../tests/fakebot/configs/manifest.yaml#L74-L90)

## 3. Một kỹ năng giả chạy thành công / A fake skill that works

Kỹ năng giả `fake_pick` trong demo trả về `SkillResult.success(...)`. Dữ liệu thêm (độ tin cậy `conf`) đi vào `data` như bằng chứng. Một `SkillResult` thành công còn **đúng** khi dùng trong `if`.

<sub>*The fake skill `fake_pick` in the demo returns `SkillResult.success(...)`. Extra data (the confidence `conf`) goes into `data` as evidence. A successful `SkillResult` is also **true** inside an `if`.*</sub>

```
SkillResult(ok=True, code=None, msg='holding cup', device=None, data={'conf': 0.93}) | bool: True | legacy dict: {'conf': 0.93, 'isdone': True, 'msg': 'holding cup'}
```

Đoạn cuối là `to_legacy()`: cùng kết quả viết lại thành dict cũ `{isdone, msg}`, vì một số vòng lặp cũ vẫn đọc dict đó.

<sub>*The last part is `to_legacy()`: the same result written back as the old `{isdone, msg}` dict, because some older loops still read that dict.*</sub>

🔗 **Mã nguồn / Code:** [`SkillResult` and `success` / `failure`](../../robot_agent/contract/types.py#L68-L96) · [`to_legacy`](../../robot_agent/contract/types.py#L145-L156) · [`fake_pick` in the demo](tools/contract_demo.py#L20-L24)

## 4. Một kỹ năng giả thất bại: mã lỗi / A fake skill that fails: the failure code

Khi tay đóng lại mà không có gì, `fake_pick` trả `SkillResult.failure(FailureCode.GRASP_FAILED, ...)`. Mã lỗi là một `Enum` kế thừa `str`, nên in ra, ghi JSON hay so với chữ đều được. Hai thứ nữa: kỹ năng có thể ghi tên thiết bị (`device`), và một kết quả không thành công mà quên mã sẽ tự được xếp mã.

<sub>*When the hand closes on nothing, `fake_pick` returns `SkillResult.failure(FailureCode.GRASP_FAILED, ...)`. The code is an `Enum` that also inherits `str`, so it prints, goes into JSON and compares with text. Two more things: a skill may name its device (`device`), and an unsuccessful result that forgot its code is given one automatically.*</sub>

**Dự đoán:** mã `grasp_failed` nằm trong danh sách `errors` của `pick` ở bước 2, nên kiểm tra trả `True`.

<sub>***Prediction:** `grasp_failed` is in the `errors` list of `pick` from step 2, so the check gives `True`.*</sub>

```
SkillResult(ok=False, code=<FailureCode.GRASP_FAILED: 'grasp_failed'>, msg='gripper is empty after closing', device='right_hand', data={})
legacy dict: {'isdone': False, 'msg': 'gripper is empty after closing', 'code': 'grasp_failed', 'device': 'right_hand'}
code allowed by the manifest? True
```

Đúng như dự đoán. Có thể thấy mã lỗi đi kèm `isdone: False` trong dict cũ, nên vòng lặp cũ cũng nhận được mã mới.

<sub>*As predicted. The code rides next to `isdone: False` in the old dict, so the old loops also receive the new code.*</sub>

🔗 **Mã nguồn / Code:** [`FailureCode`, the 15 words](../../robot_agent/contract/types.py#L15-L33) · [`parse` / `try_parse`](../../robot_agent/contract/types.py#L35-L56) · [the failure branch of `fake_pick`](tools/contract_demo.py#L22-L24)

## 5. Kỹ năng cũ chỉ có chữ: đoán mã từ câu lỗi / An old skill with only text: guessing the code from the message

Nhiều kỹ năng cũ vẫn trả `{"isdone": False, "msg": "gripper is empty after closing"}`, không có mã. Lõi đọc mã từ câu chữ **ở đúng một nơi**: danh sách quy tắc trong `failures.py`. Quy tắc đứng trước thắng, nên lỗi nặng (bug của kỹ năng) đứng trên lỗi thường.

<sub>*Many old skills still return `{"isdone": False, "msg": "gripper is empty after closing"}` with no code. The core reads the code from the text in **exactly one place**: the rule list in `failures.py`. The first matching rule wins, so severe causes (a bug in the skill) sit above ordinary ones.*</sub>

**Dự đoán:** cùng câu lỗi cho ra `GRASP_FAILED`, câu lạ "the arm is blue" cho `UNKNOWN`, và `TypeError: x` cho `SOFTWARE`.

<sub>***Prediction:** the same message gives `GRASP_FAILED`, the strange text "the arm is blue" gives `UNKNOWN`, and `TypeError: x` gives `SOFTWARE`.*</sub>

```
FailureCode.GRASP_FAILED | same as typed: True
text 'the arm is blue' -> FailureCode.UNKNOWN
text 'TypeError: x' -> FailureCode.SOFTWARE
code from a string: FailureCode.GRASP_FAILED | bad string: None
```

Cả ba dự đoán đúng. Chú ý `parse("GRASP_FAILED")` chấp nhận chữ hoa, còn `try_parse("oops")` trả `None` thay vì ném lỗi.

<sub>*All three predictions were right. Note that `parse("GRASP_FAILED")` accepts upper case, and `try_parse("oops")` returns `None` instead of raising.*</sub>

🔗 **Mã nguồn / Code:** [`from_legacy`](../../robot_agent/contract/types.py#L97-L143) · [the rule list `_RULES`](../../robot_agent/contract/failures.py#L24-L56) · [`classify_legacy_failure`](../../robot_agent/contract/failures.py#L60-L68)

## 6. Lõi làm gì với mã lỗi / What the core does with the code

Lõi không đọc câu lỗi nữa. Nó hỏi bảng hồi phục (`RecoveryPolicy`): với mã này, lần thất bại thứ mấy, làm gì? Mỗi robot có thể ghi đè từng dòng.

<sub>*The core no longer reads the text. It asks the recovery table (`RecoveryPolicy`): for this code, on the how-many-th failure, what to do? Each robot can override single rows.*</sub>

**Dự đoán:** `grasp_failed` lần 1 thì thử lại (`retry`), lần 2 thì lập kế hoạch lại (`replan`); `estop` thì dừng và không bao giờ thử lại.

<sub>***Prediction:** `grasp_failed` is retried on the first failure and replanned on the second; `estop` stops and is never retried.*</sub>

```
grasp_failed, failure #1 -> retry
grasp_failed, failure #2 -> replan
estop, failure #1 -> stop | retry allowed: False
```

Đúng. Đây là lý do mã lỗi quan trọng: "tay nắm hụt" được thử lại, còn "nút dừng khẩn" thì không, dù cả hai đều là `ok=False`.

<sub>*Right. This is why the code matters: "the grasp missed" is retried, "the emergency stop" is not, although both are `ok=False`.*</sub>

🔗 **Mã nguồn / Code:** [`DEFAULT_RECOVERY`](../../robot_agent/contract/recovery.py#L66-L96) · [`RecoveryPolicy.decide`](../../robot_agent/contract/recovery.py#L126-L132)

## 7. Bus: robot không thấy ROS / The bus: the core never sees ROS

Chạm tới robot (camera, khớp, dịch vụ) đi qua `RobotBus`, một giao diện (Protocol) trung lập. Kỹ năng và lõi dùng nó thay cho `rclpy`; kiểu ROS chỉ được nằm dưới `connect/`. Lỗi của bus đều là `BusError`, nên một chỗ `except` bắt được tất cả.

<sub>*Touching the robot (cameras, joints, services) goes through `RobotBus`, a neutral interface (Protocol). Skills and the core use it instead of `rclpy`; ROS types may live only under `connect/`. Every bus error is a `BusError`, so a single `except` catches them all.*</sub>

**Dự đoán:** dịch vụ có khai báo trả dữ liệu; dịch vụ không có ném `BusUnavailable`, và nó cũng là `BusError`; mỗi lệnh gọi để lại một dòng nhật ký.

<sub>***Prediction:** a declared service returns data; a missing service raises `BusUnavailable`, which is also a `BusError`; every call leaves one log row.*</sub>

```
bus: fake api 1.0
service answer: {'closed': True}
missing service -> BusUnavailable | service /camera/restart not available | is BusError: True
  log 1: service.call /gripper/state error=None
  log 2: service.call /camera/restart error=BusUnavailable: service /camera/restart not available
  log 3: bus.open neck error=None
  log 4: command.publish neck error=None
```

Đúng. Nhật ký này cũng là "vết vàng" (golden trace): `dump_log` ghi ra, `from_log` phát lại đúng như đã ghi. Lệnh `publish` ở bus giả không gửi gì đi đâu cả. Bus thật (`Ros2Bus`) **chưa chạy** trong bài này.

<sub>*Right. This log is also a golden trace: `dump_log` writes it, `from_log` replays it as recorded. `publish` on the fake bus sends nothing anywhere. The real bus (`Ros2Bus`) was **not run** in this page.*</sub>

🔗 **Mã nguồn / Code:** [bus errors](../../robot_agent/contract/bus.py#L21-L46) · [`RobotBus`](../../robot_agent/contract/bus.py#L175-L204) · [`FakeBus`](../../robot_agent/connect/fake.py#L171-L190) · [`FakeBus.call_service`](../../robot_agent/connect/fake.py#L296-L312) · [`docs/bus.md`](../bus.md#L1-L10)

## 8. Nhìn lại / Looking back

- Lõi chỉ biết `SkillSpec`, `SkillResult`, `FailureCode`, manifest và bus. Tên robot nằm ngoài.<br><sub>*The core knows only `SkillSpec`, `SkillResult`, `FailureCode`, the manifest and the bus. Robot names stay outside.*</sub>
- Mã lỗi quyết định hồi phục, câu chữ thì không: cùng `ok=False` mà `grasp_failed` thử lại còn `estop` thì dừng.<br><sub>*The code decides the recovery, the text does not: both are `ok=False`, yet `grasp_failed` is retried and `estop` stops.*</sub>
- Kỹ năng cũ chỉ có chữ vẫn chạy, nhờ một bảng quy tắc duy nhất đoán mã từ câu lỗi.<br><sub>*Old text-only skills still work, thanks to one rule table that guesses the code from the message.*</sub>

### Ba câu tự hỏi / Three ask-yourself questions

<details>
<summary>1. Vì sao `FailureCode` có `UNKNOWN`, và lõi làm gì khi gặp nó? / Why does `FailureCode` have `UNKNOWN`, and what does the core do with it?</summary>

Vì kỹ năng cũ có thể trả câu lỗi không khớp quy tắc nào. Bảng hồi phục xử lý `UNKNOWN` bằng cách quan sát trước (`verify`) rồi lập kế hoạch lại.

<sub>*Because an old skill may return text that matches no rule. The recovery table answers `UNKNOWN` by observing first (`verify`) and then replanning.*</sub>
</details>

<details>
<summary>2. Một kỹ năng trả mã không có trong `errors` của manifest thì sao? / What if a skill returns a code that is not in the manifest `errors`?</summary>

Mặc định chỉ có cảnh báo trong log; chế độ `strict` đổi nó thành lỗi `software`. Mã nền tảng (`estop`, `busy`, `unsupported`, `cancelled`) không cần khai báo. Phần này đọc từ code, **chưa chạy**.

<sub>*By default only a log warning; `strict` mode turns it into a `software` failure. Platform codes (`estop`, `busy`, `unsupported`, `cancelled`) need no declaring. This part was read from the code and **not run**.*</sub>
</details>

<details>
<summary>3. Vì sao bus ném `BusUnavailable` mà không trả `None`? / Why does the bus raise `BusUnavailable` instead of returning `None`?</summary>

Chỉ hai trường hợp không phải lỗi mới trả giá trị rỗng: `latest()` trả `None` (chưa nhận gì) và `wait_ready()` trả `False` (hết giờ). Còn "dịch vụ không có" là lỗi thật, nên nó là ngoại lệ thuộc `BusError`.

<sub>*Only two non-failures return an empty value: `latest()` gives `None` (nothing received yet) and `wait_ready()` gives `False` (timeout). A missing service is a real error, so it is an exception under `BusError`.*</sub>
</details>

## 9. Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

- Mã lỗi nằm ở hai chỗ: kiểu `FailureCode` có chú thích từng dòng, còn quy tắc đoán mã từ chữ là 13 biểu thức chính quy tiếng Anh. Một kỹ năng viết câu lỗi bằng ngôn ngữ khác sẽ nhận `UNKNOWN` mà không báo gì.<br><sub>*The failure codes live in two places: the `FailureCode` type with a comment per line, and the guess-from-text rules, which are 13 English regular expressions. A skill that writes its error in another language gets `UNKNOWN` silently.*</sub>
- Kiểm tra "mã có nằm trong `errors` không" mặc định chỉ cảnh báo, nên manifest khai sai vẫn chạy được ở chế độ mặc định.<br><sub>*The check "is the code in `errors`" only warns by default, so a wrong manifest still runs in the default mode.*</sub>
- `SkillResult.from_legacy` coi `None` hoặc dict không có cờ nào là **thành công** (đường trực tiếp), trừ khi `strict=True`. Một kỹ năng quên trả giá trị sẽ được xem là xong.<br><sub>*`SkillResult.from_legacy` treats `None` or a dict with no flag as **success** (the direct path), unless `strict=True`. A skill that forgets to return a value counts as done.*</sub>
- Trong demo, `FakeBus` chỉ trả câu trả lời đã viết sẵn; nó không chứng minh bus ROS thật hành xử giống vậy.<br><sub>*In the demo, `FakeBus` only returns scripted answers; it does not prove that the real ROS bus behaves the same.*</sub>

🔗 **Mã nguồn / Code:** [`skill_errors.py`, the declared-codes check](../../robot_agent/core/skill_errors.py#L1-L8) · [`from_legacy`](../../robot_agent/contract/types.py#L97-L143)

## 10. Chưa kiểm tra / Not checked

- Bus ROS thật `Ros2Bus` và robot thật.<br><sub>*The real ROS bus `Ros2Bus` and a real robot.*</sub>
- `skill_errors.checked` (cảnh báo/`strict`) chỉ đọc code, chưa chạy.<br><sub>*`skill_errors.checked` (warn / `strict`) was only read, not run.*</sub>
- Các nhánh khác của manifest (`planner`, `safety`, `pack`) và `RobotAdapter`.<br><sub>*The other manifest branches (`planner`, `safety`, `pack`) and `RobotAdapter`.*</sub>
- Số lượng quy tắc "13" đếm bằng mắt trong `_RULES`, không bằng test.<br><sub>*The count "13" rules was counted by eye in `_RULES`, not by a test.*</sub>
- Chạy `tests/test_contract_types.py`, `test_contract_failures.py`, `test_bus_contract.py`, `test_contract_manifest.py`: 106 test qua (một lần, Python của env `sym`).<br><sub>*Ran `tests/test_contract_types.py`, `test_contract_failures.py`, `test_bus_contract.py`, `test_contract_manifest.py`: 106 tests passed (once, Python of the `sym` env).*</sub>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Nội dung / What |
|---|---|---|
| [`contract/types.py`](../../robot_agent/contract/types.py) | 15-56, 68-156, 195-225 | `FailureCode`, `SkillResult`, `SkillSpec` |
| [`contract/failures.py`](../../robot_agent/contract/failures.py) | 24-68 | Đoán mã từ chữ<br><sub>*Guess the code from text*</sub> |
| [`contract/recovery.py`](../../robot_agent/contract/recovery.py) | 66-132 | Bảng hồi phục<br><sub>*Recovery table*</sub> |
| [`contract/manifest.py`](../../robot_agent/contract/manifest.py) | 366-388, 695-728 | Đọc và kiểm manifest<br><sub>*Load and check the manifest*</sub> |
| [`contract/bus.py`](../../robot_agent/contract/bus.py) | 21-46, 175-204 | Lỗi và giao diện bus<br><sub>*Bus errors and interface*</sub> |
| [`connect/fake.py`](../../robot_agent/connect/fake.py) | 171-312 | Bus giả<br><sub>*Fake bus*</sub> |
| [`tools/contract_demo.py`](tools/contract_demo.py) | 1-82 | Lần chạy thật<br><sub>*The real run*</sub> |

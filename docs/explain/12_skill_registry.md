# Sổ kỹ năng (skill registry): đăng ký một kỹ năng, gọi nó, xem sổ

# The skill registry: register a skill, call it, see the registry

Robot làm được nhiều việc: đi tới, nhặt, vẫy tay. Mỗi việc là một **kỹ năng (skill)**. Bài này trả lời ba câu: đăng ký một kỹ năng thế nào, gọi nó thế nào, và xem danh sách thế nào. Mỗi bước chỉ thêm **một** ý mới. Tên trong code chỉ xuất hiện sau khi đã hiểu ý.

<sub>*A robot can do many things: drive to a place, pick, wave. Each is a **skill**. This page answers three questions: how to register a skill, how to call it, and how to see the list. Each step adds only **one** new idea. A name from the code appears only after the idea is explained.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/skill_registry_demo.py`](tools/skill_registry_demo.py). Nó không dùng ROS, máy chủ, mạng hay robot. Lệnh gọi HTTP là một hàm giả trong cùng tiến trình, không có ổ cắm (socket) nào được mở.

<sub>*Every result in this page is a **real run** of [`tools/skill_registry_demo.py`](tools/skill_registry_demo.py). It uses no ROS, no server, no network and no robot. The HTTP call is a fake function in the same process; no socket is opened.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-ý-tưởng-một-cánh-cửa-cho-mọi-kỹ-năng--the-idea-one-door-for-every-skill) | Vì sao cần một sổ chung?<br><sub>*Why one shared registry?*</sub> |
| [2](#2-đăng-ký-ba-loại-kỹ-năng--register-three-kinds-of-skill) | Đăng ký một kỹ năng thế nào?<br><sub>*How do I register a skill?*</sub> |
| [3](#3-gọi-một-kỹ-năng-trong-mã--call-an-internal-skill) | Gọi kỹ năng trong mã thế nào?<br><sub>*How is an internal skill called?*</sub> |
| [4](#4-kỹ-năng-http--the-http-skill) | Còn kỹ năng ở máy khác?<br><sub>*What about a skill on another machine?*</sub> |
| [5](#5-kỹ-năng-kế-hoạch--the-plan-skill) | Một kỹ năng gồm nhiều kỹ năng?<br><sub>*A skill made of skills?*</sub> |
| [6](#6-tên-và-biệt-danh--names-and-aliases) | Một kỹ năng có nhiều tên được không?<br><sub>*May one skill have several names?*</sub> |
| [7](#7-xem-sổ-và-tệp-skillsjson--see-the-registry-and-the-file-skillsjson) | Xem sổ và lưu nó ở đâu?<br><sub>*Where do I see it, where is it saved?*</sub> |
| [8](#8-tạo-và-sao-chép-một-kỹ-năng-bằng-dòng-lệnh--make-and-copy-a-skill-from-the-command-line) | Tạo kỹ năng mới, sao sang robot khác?<br><sub>*Make a new skill, copy it to another robot?*</sub> |
| [9](#9-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Kỹ năng (skill):** một việc có tên, nhận tham số, trả về một câu trả lời.<br><sub>*Skill: a named job that takes parameters and returns an answer.*</sub>
- **Sổ (registry):** danh sách các kỹ năng. Lớp trong code là `SkillRegistry`.<br><sub>*Registry: the list of skills. The class in the code is `SkillRegistry`.*</sub>
- **Câu trả lời (answer):** một từ điển (dictionary) có `isdone` (xong hay không) và `msg` (lời nhắn). Lỗi cũng là một câu trả lời, không phải ngoại lệ (exception).<br><sub>*Answer: a dictionary with `isdone` (finished or not) and `msg` (a message). A failure is also an answer, not an exception.*</sub>

## 1. Ý tưởng: một cánh cửa cho mọi kỹ năng / The idea: one door for every skill

Bảng điều khiển, lệnh `POST /skill/<tên>`, dòng lệnh, bộ lập kế hoạch và các kỹ năng khác đều muốn gọi kỹ năng. Nếu mỗi nơi tự tìm hàm để gọi thì sẽ có năm cách gọi, năm cách báo lỗi.

<sub>*The panel, `POST /skill/<name>`, the command line, the planners and other skills all want to call skills. If each looked up the function itself there would be five ways to call and five ways to report errors.*</sub>

Vì vậy mọi người đi qua **một cánh cửa**: sổ. Sổ tìm kỹ năng theo tên, thấy nó thuộc loại nào, chạy nó, rồi trả về **một dạng câu trả lời**.

<sub>*So everybody goes through **one door**: the registry. It finds the skill by name, sees which kind it is, runs it, and returns **one shape of answer**.*</sub>

![The registry as one door: a caller, find the skill, which kind, run it, one answer](img/en/12_skill_one_door.svg)

🔗 **Mã nguồn / Code:** [`SkillRegistry` and `execute`](../../robot_agent/core/skill_registry.py#L53-L63) ·
[the HTTP door, `POST /skill/{name}`](../../robot_agent/api/skills.py#L229-L240)

## 2. Đăng ký ba loại kỹ năng / Register three kinds of skill

Có ba loại, mỗi loại là một dòng trong sổ (`SkillDef`):

<sub>*There are three kinds, each one a line of the registry (`SkillDef`):*</sub>

- **internal:** một hàm Python trong gói của robot (`module_path` và `func_name`).<br><sub>*internal: a Python function in the robot's package (`module_path` and `func_name`).*</sub>
- **external:** một máy chủ HTTP ở nơi khác (`url`, `timeout`, `method`).<br><sub>*external: an HTTP server somewhere else (`url`, `timeout`, `method`).*</sub>
- **plan:** một đoạn kế hoạch gồm các kỹ năng khác (`plan`).<br><sub>*plan: a short plan made of other skills (`plan`).*</sub>

Dự đoán trước khi chạy: sau ba lần đăng ký, danh sách có ba kỹ năng của mình **và** một kỹ năng thứ tư là `warmup_servers`, vì mọi robot đều có kỹ năng lõi này mà không cần khai báo. Đúng, như dưới đây.

<sub>*Prediction before the run: after three registrations the list holds my three skills **and** a fourth, `warmup_servers`, because every robot has this core skill without declaring it. Correct, as below.*</sub>

```text
[ok] kinds in registration order
      predicted: ['wave:internal', 'hello:external', 'greet:plan', 'warmup_servers:internal']
      actual:    ['wave:internal', 'hello:external', 'greet:plan', 'warmup_servers:internal']
[ok] func_name defaults to the skill name -> wave
```

Ba hàm `register_internal`, `register_external`, `register_plan` chỉ **ghi vào bộ nhớ**; chúng không kiểm tra và không lưu ra tệp (xem bước 7 và phần "Chỗ thực tế khác ý tưởng").

<sub>*The three functions `register_internal`, `register_external`, `register_plan` only **write to memory**; they neither validate nor save to a file (see step 7 and the section "Where reality does not match the idea").*</sub>

🔗 **Mã nguồn / Code:** [`SkillDef`](../../robot_agent/core/skill_registry.py#L12-L27) ·
[the three `register_*`](../../robot_agent/core/skill_registry.py#L68-L89) ·
[the core fallback `warmup_servers`](../../robot_agent/core/skill_registry.py#L34-L39) ·
[the API that validates then registers: `add_skill`](../../robot_agent/api/skills.py#L106-L142)

## 3. Gọi một kỹ năng trong mã / Call an internal skill

`execute(tên, tham số)` làm bốn việc theo thứ tự: nếu nút dừng khẩn (estop) đang khóa thì từ chối; tìm kỹ năng theo tên hoặc biệt danh; chạy theo loại; rồi kiểm câu trả lời so với danh sách lỗi của hồ sơ robot. Kỹ năng loại internal được gọi bằng `func(node=node, **tham_số)`.

<sub>*`execute(name, params)` does four things in order: refuse if the emergency stop (estop) is latched; find the skill by name or alias; run it by kind; then check the answer against the errors declared by the robot's manifest. An internal skill is called as `func(node=node, **params)`.*</sub>

Dự đoán: gọi `wave` với `speed=2` thì hàm nhận đúng `speed=2`; tên lạ cho câu trả lời `isdone: False`, không ném lỗi. Đúng.

<sub>*Prediction: calling `wave` with `speed=2` gives the function exactly `speed=2`; an unknown name gives `isdone: False`, not a raised error. Correct.*</sub>

```text
[ok] internal skill gets params as keywords   -> {'isdone': True, 'msg': 'waved'}
[ok] the function really received speed=2      -> ('wave', {'speed': 2})
[ok] unknown name -> {'isdone': False, 'msg': 'Skill "nope" not registered'}
```

Hàm của kỹ năng ném lỗi thì sao? Sổ bắt lại, ghi log, và trả `{'isdone': False, 'msg': ...}` để người gọi không bao giờ chỉ nhận được một chữ "không". Demo chạy một kỹ năng chia cho không:

<sub>*What if the skill's function raises? The registry catches it, logs it, and returns `{'isdone': False, 'msg': ...}` so the caller never gets a bare "no". The demo runs a skill that divides by zero:*</sub>

```text
[ok] a skill that raises -> {'isdone': False, 'msg': 'division by zero'}
```

🔗 **Mã nguồn / Code:** [`execute`](../../robot_agent/core/skill_registry.py#L205-L211) ·
[`_execute`, step by step](../../robot_agent/core/skill_registry.py#L213-L256) ·
[`_run_code`: import the module, call the function, catch the error](../../robot_agent/core/skill_registry.py#L258-L288)

## 4. Kỹ năng HTTP / The HTTP skill

Kỹ năng loại external không có hàm Python; sổ gửi tham số tới `url`. Với `POST`, `PUT`, `PATCH` tham số đi trong thân JSON; với `GET` chúng đi trong chuỗi truy vấn. Thân trả về là câu trả lời.

<sub>*An external skill has no Python function; the registry sends the params to its `url`. For `POST`, `PUT`, `PATCH` the params go in a JSON body; for `GET` they go in the query string. The reply body is the answer.*</sub>

Đường đi lỗi cũng là một câu trả lời: mã `500`, hết giờ hay thân không phải JSON đều thành `isdone: False`. Nếu URL hay header mang mật khẩu, lời nhắn lỗi được lọc để mật khẩu không lọt ra, và đường chuyển hướng (redirect) chỉ đi trong cùng một máy chủ.

<sub>*The failure path is also an answer: a `500`, a timeout or a body that is not JSON all become `isdone: False`. If the URL or a header carries a password, the error message is scrubbed so the password does not leak, and redirects stay on the same server.*</sub>

```text
[ok] external skill: POST with JSON body -> ('POST', {'who': 'Ann'})
[ok] an HTTP 500                          -> {'isdone': False, 'msg': 'HTTP 500'}
```

Trong demo, "máy chủ" là hàm giả trả `500` cho một địa chỉ có chữ `bad`. Việc lọc mật khẩu và chuyển hướng **chưa chạy** ở đây (có test riêng như `tests/test_secret_redirects.py`, ta chưa chạy lại chúng cho bài này).

<sub>*In the demo the "server" is a fake function that answers `500` for an address containing `bad`. The password scrubbing and the redirect rule were **not run** here (separate tests such as `tests/test_secret_redirects.py` exist; we did not re-run them for this page).*</sub>

🔗 **Mã nguồn / Code:** [`_send`](../../robot_agent/core/http_skill.py#L19-L29) ·
[`_failure`](../../robot_agent/core/http_skill.py#L32-L43) ·
[`call_http_skill`](../../robot_agent/core/http_skill.py#L46-L56)

## 5. Kỹ năng kế hoạch / The plan skill

Kỹ năng loại plan là một đoạn văn bản, mỗi dòng một bước `kỹ_năng::đối_số`. Nó chạy qua **đúng cánh cửa đó**, nên bảng điều khiển, `POST /skill/<tên>` và cả kỹ năng kế hoạch khác đều gọi nó như mọi kỹ năng.

<sub>*A plan skill is a piece of text, one step per line, `skill::args`. It runs through **the same door**, so the panel, `POST /skill/<name>` and other plan skills call it like any skill.*</sub>

Ba điều cần nhớ về cách nó chạy:

<sub>*Three things to remember about how it runs:*</sub>

1. `$tên$` là tham số, `$tên=mặc định$` là tham số có giá trị mặc định; thiếu tham số không có mặc định thì báo lỗi ngay.<br><sub>*`$name$` is a parameter, `$name=default$` has a default; a missing parameter with no default fails at once.*</sub>
2. Kết quả của mỗi bước được chuyển cho các bước sau.<br><sub>*The result of each step is passed on to the steps after it.*</sub>
3. Bước nào lỗi thì **dừng ngay tại đó**, không dọn dẹp gì, vì co tay về nhà từ một tư thế không rõ có thể đụng đồ đạc. Câu trả lời ghi `failed_step`.<br><sub>*A failed step **stops the plan right there**, with no clean-up, because folding the arm home from an unknown pose may hit the furniture. The answer carries `failed_step`.*</sub>

Dự đoán: kế hoạch `wave / crash / wave` dừng ở bước 2 và bước 3 không chạy. Đúng.

<sub>*Prediction: the plan `wave / crash / wave` stops at step 2 and step 3 never runs. Correct.*</sub>

```text
[ok] a plan stops at the failed step: (failed_step, step 1 ran, step 3 ran) -> (2, 1, 0)
```

Ba số là: bước lỗi (2), số lần bước 1 `wave::a` chạy (1), số lần bước 3 `wave::c` chạy (0).

<sub>*The three numbers are: the failed step (2), how many times step 1 `wave::a` ran (1), how many times step 3 `wave::c` ran (0).*</sub>

Một kỹ năng kế hoạch chỉ được lưu khi `validate_plan` nói được: tên hợp lệ, mọi bước gọi kỹ năng có thật, và không có vòng gọi lẫn nhau. Lồng quá `MAX_DEPTH = 5` tầng thì bị từ chối lúc chạy.

<sub>*A plan skill is saved only when `validate_plan` agrees: a valid name, every step names a real skill, and no loop of skills calling each other. Nesting deeper than `MAX_DEPTH = 5` is refused at run time.*</sub>

🔗 **Mã nguồn / Code:** [`plan_lines`, `plan_params`](../../robot_agent/core/plan_skill.py#L73-L101) ·
[`validate_plan`](../../robot_agent/core/plan_skill.py#L114-L153) ·
[`run_plan_skill`](../../robot_agent/core/plan_skill.py#L268-L361) ·
[`MAX_DEPTH`](../../robot_agent/core/plan_skill.py#L48-L48)

## 6. Tên và biệt danh / Names and aliases

Một kỹ năng có thể có **biệt danh (alias)**, ví dụ tên tiếng Hàn của nó. Mọi người gọi đều đi qua `resolve`, nên biệt danh hoạt động ở bảng điều khiển, trong kế hoạch và trong CLI. `resolve` bỏ qua chữ hoa/thường và khoảng trắng thừa.

<sub>*A skill may have **aliases**, for example its Korean name. Every caller goes through `resolve`, so an alias works in the panel, in plans and on the CLI. `resolve` ignores letter case and extra spaces.*</sub>

Dự đoán đầu của mình: `"wavehand"` sẽ khớp biệt danh `"Wave Hand"`. **Sai.** Phép chuẩn hóa chỉ gộp khoảng trắng thành một dấu cách, không xóa chúng; `"wave hand"` mới khớp. Mình đã sửa dự đoán và chạy lại.

<sub>*My first prediction: `"wavehand"` would match the alias `"Wave Hand"`. **Wrong.** The normalisation only squeezes spaces into one, it does not remove them; `"wave hand"` matches. I fixed the prediction and ran again.*</sub>

```text
[ok] alias resolves to the name: ('wave', 'wave')    # 'hi' and '  WAVE   hand '
[ok] an alias that is another skill name -> alias "hello" is the name of skill "hello"
[ok] an alias with a parser character    -> alias "a::b" contains ':'
```

`check_aliases` từ chối biệt danh rỗng, trùng nhau, trùng tên hay biệt danh của kỹ năng khác, hoặc chứa ký tự mà bộ đọc kế hoạch hiểu theo nghĩa riêng (như `:` `&` `!`).

<sub>*`check_aliases` refuses an empty alias, a repeated one, one equal to another skill's name or alias, or one that holds a character the plan reader gives a meaning to (like `:` `&` `!`).*</sub>

🔗 **Mã nguồn / Code:** [`resolve` and `registered_name`](../../robot_agent/core/skill_registry.py#L104-L126) ·
[`check_aliases`](../../robot_agent/core/skill_registry.py#L132-L159) ·
[the forbidden characters](../../robot_agent/core/skill_registry.py#L30-L31)

## 7. Xem sổ và tệp skills.json / See the registry and the file skills.json

`all()` trả danh sách các từ điển (một từ điển cho mỗi kỹ năng, cộng kỹ năng lõi nào chưa bị kỹ năng cùng tên thay). Đó chính là thứ `GET /skills` và bảng điều khiển hiển thị.

<sub>*`all()` returns a list of dictionaries (one per skill, plus every core skill that no registered skill replaces). That is what `GET /skills` and the panel show.*</sub>

Danh sách được lưu trong `skills.json` cạnh thư mục cấu hình. Tệp này **dùng chung** cho nhiều máy, nên khi lưu, sổ trộn thay đổi của mình vào tệp thay vì ghi đè. Khi tệp đổi do máy khác, `all()` tự nạp lại.

<sub>*The list is saved in `skills.json` next to the config folder. The file is **shared** by several machines, so a save merges my changes into the file instead of overwriting it. When another machine changes the file, `all()` reloads it by itself.*</sub>

Ở đây dự đoán của mình sai hai lần, và sửa lại cho đúng sau khi chạy:

<sub>*Here my predictions were wrong twice, and I corrected them after the run:*</sub>

- Mình đoán `update('wave', ...)` chỉ lưu `wave`. Thực tế nó lưu **mọi** kỹ năng đang có trong bộ nhớ (6 kỹ năng).<br><sub>*I guessed `update('wave', ...)` would save only `wave`. In fact it saves **every** skill held in memory (6 skills).*</sub>
- Mình đoán một sổ mới phải gọi `load_saved()` mới thấy gì. Thực tế `all()` gọi `refresh()` và đã thấy đủ.<br><sub>*I guessed a fresh registry would need `load_saved()` to see anything. In fact `all()` calls `refresh()` and already sees everything.*</sub>

```text
[ok] update() saved the file, and with it EVERY skill in memory
      actual: ['wave', 'hello', 'greet', 'crash', 'down', 'two']
[ok] a fresh registry lists them at once: all() calls refresh(), which reads the changed file
[ok] load_saved() says True when the file existed
```

Ngoài ra `load_from_skill_configs` đăng ký hàng loạt từ `SKILL_CONFIGS` của gói robot: mỗi mục `{tên: (module, hàm)}` thành một kỹ năng internal. Đó là con đường các kỹ năng của robot vào sổ lúc khởi động; ta chưa chạy nó trong demo.

<sub>*Also, `load_from_skill_configs` registers in bulk from the robot package's `SKILL_CONFIGS`: each `{name: (module, function)}` entry becomes an internal skill. This is how a robot's skills enter the registry at start-up; the demo did not run it.*</sub>

🔗 **Mã nguồn / Code:** [`all`](../../robot_agent/core/skill_registry.py#L181-L200) ·
[`_save`, `refresh`, `load_saved`](../../robot_agent/core/skill_registry.py#L300-L343) ·
[`load_from_skill_configs`](../../robot_agent/core/skill_registry.py#L348-L359) ·
[`GET /skills`](../../robot_agent/api/skills.py#L46-L50)

## 8. Tạo và sao chép một kỹ năng bằng dòng lệnh / Make and copy a skill from the command line

Hai công cụ giúp một kỹ năng của robot vào sổ mà không phải sửa tay:

<sub>*Two tools put a robot skill into the registry without editing by hand:*</sub>

- `python -m robot_agent.new_skill <gói> <tên>` tạo tệp `skills/<tên>.py` có hàm mẫu và thêm **một dòng** vào `configs/skills_config.py`.<br><sub>*`python -m robot_agent.new_skill <pkg> <name>` creates `skills/<name>.py` with a stub function and adds **one line** to `configs/skills_config.py`.*</sub>
- `python -m robot_agent.copy_skill <tên> --from A --to B` **sao** tệp (và các module cùng gói mà nó import) sang robot B, đổi tên gói, rồi đăng ký ở B. Kỹ năng là bản sao, không dùng chung: mỗi robot tự sửa bản của mình.<br><sub>*`python -m robot_agent.copy_skill <name> --from A --to B` **copies** the file (and the same-package modules it imports) to robot B, rewrites the package name, then registers it in B. A skill is a copy, not shared: each robot edits its own.*</sub>

Demo chạy cả hai trên hai gói tạm `botA` và `botB` (thư mục tạm, không đụng gói thật). Dự đoán và kết quả khớp:

<sub>*The demo runs both on two temporary packages `botA` and `botB` (temp folders, no real package touched). Predictions and results match:*</sub>

```text
[ok] new_skill: exit code, file, one config line      -> (0, True, 1)
[ok] new_skill again: nothing to do, one config line  -> (0, 1)
[ok] new_skill with a bad name is refused             -> 2
[ok] copy_skill: file written in botB, registered     -> (0, True, True)
botB skills_config.py: SKILL_CONFIGS = { 'wave': (f'{_PKG}.wave', 'wave'), }
```

Chạy lần hai thì không làm gì: công cụ thấy tên đã có và dừng, nên chạy lại không sinh dòng thứ hai. Sau khi tạo hay sao chép, **phải khởi động lại agent** để sổ nạp kỹ năng mới (theo hướng dẫn in ra của `new_skill`; ta chưa thử khởi động agent).

<sub>*A second run does nothing: the tool sees the name already exists and stops, so re-running never adds a second line. After making or copying, the agent **must be restarted** for the registry to load the new skill (as the `new_skill` banner says; we did not start an agent).*</sub>

🔗 **Mã nguồn / Code:** [`new_skill.main`](../../robot_agent/new_skill.py#L386-L489) ·
[`_register_in_skills_config`](../../robot_agent/new_skill.py#L331-L384) ·
[`copy_skill.main`](../../robot_agent/copy_skill.py#L152-L215) ·
[`copy_skill._register`](../../robot_agent/copy_skill.py#L121-L149)

## 9. Nhìn lại / Looking back

- Mọi lời gọi đi qua **một cánh cửa**, `SkillRegistry.execute`, và ra **một dạng câu trả lời** `{isdone, msg}`.<br><sub>*Every call goes through **one door**, `SkillRegistry.execute`, and comes out as **one shape of answer** `{isdone, msg}`.*</sub>
- Có ba loại: internal (hàm), external (HTTP), plan (các bước). Lỗi thành câu trả lời, không phải ngoại lệ.<br><sub>*Three kinds: internal (function), external (HTTP), plan (steps). A failure becomes an answer, not an exception.*</sub>
- Đăng ký chỉ ghi vào bộ nhớ; lưu ra `skills.json` là việc riêng, và việc kiểm hợp lệ nằm ở API chứ không ở sổ.<br><sub>*Registering writes only to memory; saving to `skills.json` is a separate act, and validation lives in the API, not in the registry.*</sub>

### Tự hỏi / Ask yourself

1. Bạn gọi `register_plan` trực tiếp với một kế hoạch gọi kỹ năng không tồn tại. Có lỗi ngay không?<br><sub>*You call `register_plan` directly with a plan that names a skill that does not exist. Is there an error at once?*</sub>
2. Vì sao một kế hoạch dừng tại bước lỗi mà không tự "dọn dẹp"?<br><sub>*Why does a plan stop at the failed step instead of cleaning up?*</sub>
3. Bạn chạy `new_skill` rồi `copy_skill` sang robot khác, sau đó sửa lỗi ở bản gốc. Robot kia có được sửa không?<br><sub>*You run `new_skill` then `copy_skill` to another robot, then fix a bug in the original. Is the other robot fixed?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Không. `register_plan` chỉ ghi vào bộ nhớ. Việc kiểm (`validate_plan`) nằm ở `POST /skills` (`add_skill`). Lỗi chỉ hiện khi chạy: bước đó trả `Skill "..." not registered`. Đây là suy ra từ đọc code; demo không chạy riêng trường hợp này.<br><sub>*No. `register_plan` only writes to memory. The check (`validate_plan`) lives in `POST /skills` (`add_skill`). The error shows only at run time: that step answers `Skill "..." not registered`. This is read from the code; the demo did not run this exact case.*</sub>
2. Co tay về nhà từ một tư thế không rõ có thể đụng đồ đạc, nên robot được để nguyên và câu trả lời nói bước nào lỗi (`failed_step`).<br><sub>*Folding the arm home from an unknown pose may hit the furniture, so the robot is left as it stopped and the answer says which step failed (`failed_step`).*</sub>
3. Không. Kỹ năng được sao, không dùng chung; mỗi robot tự sửa bản của mình, nên phải sửa lại ở từng robot.<br><sub>*No. A skill is copied, not shared; each robot edits its own, so the fix must be re-applied per robot.*</sub>

</details>

## Chỗ thực tế khác ý tưởng / Where reality does not match the idea

1. **Đăng ký không kiểm và không lưu.** `register_*` không gọi `validate_plan` hay `check_aliases`; hai hàm đó chỉ được gọi trong `add_skill` của API. Ai dùng sổ trực tiếp có thể lưu một kế hoạch gọi kỹ năng không có.<br><sub>***Registering neither validates nor saves.** `register_*` does not call `validate_plan` or `check_aliases`; those run only inside the API's `add_skill`. Whoever uses the registry directly can store a plan that names a missing skill.*</sub>
2. **`update` không xóa được một trường.** Nó bỏ qua giá trị `None`, nên không thể đặt lại một trường về "không có" bằng cách này.<br><sub>***`update` cannot clear a field.** It skips `None` values, so a field cannot be reset to "nothing" this way.*</sub>
3. **`update` lưu cả sổ**, không chỉ kỹ năng vừa sửa (demo: 6 kỹ năng, dự đoán của mình là 1).<br><sub>***`update` saves the whole registry**, not only the skill just changed (demo: 6 skills, my prediction was 1).*</sub>
4. **Hướng dẫn nhắc một lệnh không có.** Mẫu tệp của `new_skill` ghi "Generated by `make skill-generic`", nhưng `Makefile` không có mục tiêu `skill-generic` (tìm `skill-` trong `Makefile` không thấy gì).<br><sub>***A comment names a command that does not exist.** The `new_skill` file template says "Generated by `make skill-generic`", but the `Makefile` has no `skill-generic` target (a search for `skill-` in the `Makefile` finds nothing).*</sub>
5. **Hai bản sao gần giống nhau.** `new_skill._register_in_skills_config` và `copy_skill._register` đều tự đi tìm dấu `}` của `SKILL_CONFIGS` bằng cách đếm ngoặc. Sửa lỗi ở một nơi sẽ bỏ sót nơi kia.<br><sub>***Two near-identical copies.** `new_skill._register_in_skills_config` and `copy_skill._register` both find the closing `}` of `SKILL_CONFIGS` by counting braces. A fix in one place misses the other.*</sub>
6. **Cả hai công cụ giả định có biến `_PKG`** trong `skills_config.py` (dòng ghi ra là `f'{_PKG}.tên'`). Tệp cấu hình không có `_PKG` sẽ nạp lỗi; ta không thử trường hợp này.<br><sub>***Both tools assume a `_PKG` variable** in `skills_config.py` (the written line is `f'{_PKG}.name'`). A config file without `_PKG` would fail to load; we did not try this case.*</sub>

Đây là quan sát khi đọc code và chạy demo, chưa thấy gây hậu quả.

<sub>*These are observations from reading the code and running the demo; no resulting fault has been seen.*</sub>

**Chưa chạy / Not run:** `POST /skill/<tên>` qua FastAPI; ổ cắm HTTP thật, lọc mật khẩu và chuyển hướng; gộp `skills.json` giữa hai máy thật; kỹ năng kế hoạch chạy song song (`&&`) và lồng nhau tới `MAX_DEPTH`; `load_from_skill_configs`; khởi động lại agent sau `new_skill`; mẫu `--template detect` và `external`.

<sub>***Not run:** `POST /skill/<name>` through FastAPI; a real HTTP socket, the password scrubbing and the redirect rule; merging `skills.json` between two real machines; plan skills with parallel steps (`&&`) and nesting up to `MAX_DEPTH`; `load_from_skill_configs`; restarting the agent after `new_skill`; the `--template detect` and `external` templates.*</sub>

**Chạy lại / Run it again:** `python -I docs/explain/tools/skill_registry_demo.py` (từ thư mục gốc của repo / from the repo root). Kết quả lần chạy này: 20 trong 20 dự đoán (đã sửa) khớp. Lần chạy đầu có 6 chỗ lệch: 3 là dự đoán sai thật (bước 6 và 7), 3 là lỗi viết script của mình (một ca HTTP viết sai, hai chỗ đếm dòng cấu hình sai); đã sửa script rồi chạy lại.

<sub>*Result of this run: 20 of 20 (corrected) predictions matched. The first run had 6 mismatches: 3 were truly wrong predictions (steps 6 and 7), 3 were slips in my own script (one HTTP case written wrongly, two wrong counts of config lines); I fixed the script and ran again.*</sub>

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| một dòng của sổ<br><sub>*one line of the registry*</sub> | `SkillDef` | [`core/skill_registry.py:12-27`](../../robot_agent/core/skill_registry.py#L12-L27) |
| kỹ năng lõi<br><sub>*core skill*</sub> | `CORE_SKILLS` | [`core/skill_registry.py:34-39`](../../robot_agent/core/skill_registry.py#L34-L39) |
| đăng ký<br><sub>*register*</sub> | `register_internal`, `register_external`, `register_plan` | [`core/skill_registry.py:68-89`](../../robot_agent/core/skill_registry.py#L68-L89) |
| tìm theo tên hay biệt danh<br><sub>*find by name or alias*</sub> | `resolve`, `registered_name`, `get` | [`core/skill_registry.py:104-130`](../../robot_agent/core/skill_registry.py#L104-L130) |
| kiểm biệt danh<br><sub>*check aliases*</sub> | `check_aliases` | [`core/skill_registry.py:132-159`](../../robot_agent/core/skill_registry.py#L132-L159) |
| xem sổ<br><sub>*see the registry*</sub> | `all` | [`core/skill_registry.py:181-200`](../../robot_agent/core/skill_registry.py#L181-L200) |
| gọi<br><sub>*call*</sub> | `execute`, `_execute`, `_run_code` | [`core/skill_registry.py:205-288`](../../robot_agent/core/skill_registry.py#L205-L288) |
| lưu, nạp lại<br><sub>*save, reload*</sub> | `_save`, `refresh`, `load_saved` | [`core/skill_registry.py:300-343`](../../robot_agent/core/skill_registry.py#L300-L343) |
| kỹ năng HTTP<br><sub>*HTTP skill*</sub> | `call_http_skill` | [`core/http_skill.py:19-56`](../../robot_agent/core/http_skill.py#L19-L56) |
| đọc kế hoạch<br><sub>*read a plan*</sub> | `plan_lines`, `plan_params` | [`core/plan_skill.py:73-101`](../../robot_agent/core/plan_skill.py#L73-L101) |
| kiểm kế hoạch<br><sub>*validate a plan*</sub> | `validate_plan` | [`core/plan_skill.py:114-153`](../../robot_agent/core/plan_skill.py#L114-L153) |
| chạy kế hoạch<br><sub>*run a plan*</sub> | `run_plan_skill` | [`core/plan_skill.py:268-361`](../../robot_agent/core/plan_skill.py#L268-L361) |
| API thêm, gọi kỹ năng<br><sub>*API to add and call*</sub> | `add_skill`, `execute_skill` | [`api/skills.py:106-142`](../../robot_agent/api/skills.py#L106-L142) |
| tạo kỹ năng mới<br><sub>*make a new skill*</sub> | `new_skill.main` | [`new_skill.py:386-489`](../../robot_agent/new_skill.py#L386-L489) |
| sao sang robot khác<br><sub>*copy to another robot*</sub> | `copy_skill.main` | [`copy_skill.py:152-215`](../../robot_agent/copy_skill.py#L152-L215) |

Link là đường dẫn tương đối trong repo. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths in the repo. Line numbers are correct at the time of writing (2026-12-07).*</sub>

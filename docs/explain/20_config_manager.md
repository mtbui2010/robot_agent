# `robot_agent`, cấu hình: đọc, ghi và ghi đè các con số của robot

# `robot_agent`, configuration: how the numbers of a robot are read, written and overridden

Một kỹ năng (skill) cần con số như lực kẹp hay tầm với. Con số đó phải khác nhau theo từng địa điểm, sửa được từ bảng điều khiển mà không khởi động lại, và không được mất khi hai máy cùng sửa. Trang này đi qua code làm việc đó, theo đúng thứ tự một con số đi qua. Mỗi bước thêm **một** ý mới.

<sub>*A skill needs numbers such as the grip force or the reach. They must differ per site, be editable from the dashboard without a restart, and not get lost when two machines edit at once. This page walks through the code that does it, in the order a number travels. Each step adds **one** new idea.*</sub>

Mọi câu trả lời trong bài là **kết quả chạy thật** của [`tools/config_manager_demo.py`](tools/config_manager_demo.py): 24 ca, mỗi ca có dự đoán viết trước khi chạy. Demo chạy trong thư mục tạm, một gói robot giả nhỏ, không ROS, không máy chủ, không mạng, không robot.

<sub>*Every answer in this page comes from a **real run** of [`tools/config_manager_demo.py`](tools/config_manager_demo.py): 24 cases, each with a prediction written before the run. The demo uses a temporary folder and a tiny fake robot package: no ROS, no server, no network, no robot.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| 1 | Con số nằm ở đâu, và ai thắng?<br><sub>*Where does a number live, and who wins?*</sub> |
| 2 | Ghi một con số thì chuyện gì xảy ra?<br><sub>*What happens when a number is written?*</sub> |
| 3 | Hai máy cùng ghi thì sao?<br><sub>*What if two machines write at once?*</sub> |
| 4 | Đổi địa điểm thì sao?<br><sub>*What happens on a site switch?*</sub> |
| 5 | Một lớp chung cho mọi địa điểm?<br><sub>*One common layer for all sites?*</sub> |
| 6 | Kỹ năng đọc bằng cách nào?<br><sub>*How does a skill read?*</sub> |
| 7 | Khóa API trong `.env` đi đâu?<br><sub>*Where do API keys in `.env` go?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Nhóm cấu hình (config group):** một từ điển có tên, ví dụ `GRIP_CONFIGS`. Nhóm được đọc và ghi **nguyên cả nhóm**.<br><sub>*Config group: a named dictionary such as `GRIP_CONFIGS`. A group is read and written as a **whole**.*</sub>
- **Địa điểm (site):** một thư mục riêng của một nơi robot làm việc. Nó giữ tệp ghi đè và tệp `.env` của nơi đó.<br><sub>*Site: the folder of one place where the robot works. It holds that place's override file and its `.env` file.*</sub>
- **Ghi đè (override):** giá trị một địa điểm đã lưu, thắng giá trị mặc định của gói robot.<br><sub>*Override: a value a site saved; it beats the default that comes with the robot package.*</sub>

## 1. Con số nằm ở đâu, và ai thắng / Where a number lives, and who wins

Câu hỏi đơn giản: `get('GRIP_CONFIGS')` trả về gì? Code hỏi lần lượt từng nơi và dừng ở nơi đầu tiên có giá trị. Bên ngoài còn một nơi thứ tư, giá trị trung tính, chỉ dùng khi không có tác nhân nào chạy.

<sub>*A simple question: what does `get('GRIP_CONFIGS')` return? The code asks each place in turn and stops at the first one that has a value. Outside the manager there is a fourth place, a neutral value, used only when no agent is running.*</sub>

![Read order: site file, common file when the switch is on, robot tasks.py, neutral default](img/en/20_config_read.svg)

**Dự đoán / Prediction:** chưa lưu gì thì `get` trả về `{'open_mm': 80, 'force': 5}` từ `tasks.py` của gói robot; nhóm không tồn tại trả về `None`; kết quả là **bản sao**, nên sửa nó không đổi gì bên trong.

<sub>*Prediction: with nothing saved, `get` returns `{'open_mm': 80, 'force': 5}` from the robot package's `tasks.py`; an unknown group returns `None`; the answer is a **copy**, so editing it changes nothing inside.*</sub>

**Kết quả / Result:** đúng cả ba (ca 1, 1b, 3). Tệp ghi đè luôn thắng; `tasks.py` chỉ là chỗ rơi về.

<sub>*Result: all three right (cases 1, 1b, 3). The override file always wins; `tasks.py` is only the fallback.*</sub>

🔗 **Mã nguồn / Code:** [`ConfigManager.get`](../../robot_agent/core/config_manager.py#L70-L83) · [`_tasks`: import `<pkg>.configs.tasks`](../../robot_agent/core/config_manager.py#L48-L54) · [`KNOWN_CONFIGS`](../../robot_agent/core/config_manager.py#L9-L12)

## 2. Ghi một con số / Writing a number

`update(name, value)` thay **cả nhóm** bằng giá trị mới. Nó không trộn vào `tasks.py` của robot: một chú thích trong code giải thích vì sao, vì nếu trộn thì địa điểm kế tiếp sẽ thừa hưởng chỉnh sửa của địa điểm trước. Kỹ năng đang chạy thấy giá trị mới ở lần đọc kế tiếp, không cần khởi động lại.

<sub>*`update(name, value)` replaces the **whole group**. It does not merge into the robot's `tasks.py`: a comment in the code explains why, because the next site would inherit the previous site's edits. A running skill sees the new value on its next read, no restart.*</sub>

![Write path: update, re-read the file, overrides, three-way merge, atomic write](img/en/20_config_write.svg)

**Dự đoán / Prediction:** sau `update('GRIP_CONFIGS', {'open_mm': 120})`, `get` trả về đúng `{'open_mm': 120}` (không còn `force`), và tệp `skill_configs_override.json` chỉ có nhóm đó.

<sub>*Prediction: after `update('GRIP_CONFIGS', {'open_mm': 120})`, `get` returns exactly `{'open_mm': 120}` (no `force` any more), and `skill_configs_override.json` holds only that group.*</sub>

**Kết quả / Result:** đúng (ca 2, 2b). Một lưu ý cho người dùng: ghi đè là **thay cả nhóm**, nên muốn giữ `force` thì phải gửi lại `force`. Muốn sửa từng khóa thì cần lớp chung (bước 5).

<sub>*Result: right (cases 2, 2b). A note for users: an override is a **whole-group replace**, so to keep `force` you must send `force` again. Per-key edits need the common layer (step 5).*</sub>

🔗 **Mã nguồn / Code:** [`update`](../../robot_agent/core/config_manager.py#L124-L145) · [`_save`](../../robot_agent/core/config_manager.py#L147-L154) · [`ENV` được kiểm tên trước khi lưu / `ENV` is validated first](../../robot_agent/env_names.py)

## 3. Hai máy cùng ghi / Two machines write at once

Nhiều máy dùng chung thư mục cấu hình qua sshfs. Nếu mỗi máy ghi lại **cả tệp**, lần lưu sau xóa lần lưu trước. Code chống bằng hai lớp: `refresh` nạp lại tệp khi máy khác đã đổi nó, và `SharedJson.save` đọc lại tệp ngay trước khi ghi rồi trộn theo ba bên (base, mine, theirs) từng nhóm cấp cao nhất. Tệp được ghi nguyên tử: tệp tạm, sao `.bak`, rồi đổi tên.

<sub>*Several machines share the config folder over sshfs. If each one writes back the **whole file**, the later save erases the earlier one. The code defends in two layers: `refresh` reloads the file when another machine changed it, and `SharedJson.save` re-reads the file right before writing and merges three ways (base, mine, theirs) per top-level group. The write is atomic: a temp file, a `.bak` copy, then a rename.*</sub>

**Dự đoán / Prediction:** máy B lưu `HEAD_CONFIGS`, rồi máy A (chưa đọc lại) lưu `ARM_CONFIGS`: tệp cuối có đủ ba nhóm. Sau đó B thêm vị trí `garden` vào `ENV` trong khi A sửa `kitchen` từ ảnh chụp cũ bằng `merge_update`: kết quả giữ **cả hai**.

<sub>*Prediction: machine B saves `HEAD_CONFIGS`, then machine A (which has not re-read) saves `ARM_CONFIGS`: the final file has all three groups. Then B adds a `garden` location to `ENV` while A edits `kitchen` from an old snapshot with `merge_update`: the result keeps **both**.*</sub>

**Kết quả / Result:** đúng (ca 4, 5). Nhưng log in ra `changed on disk: reloaded`: ở ca 4 chính `refresh` đã cứu ca này, chưa phải phép trộn. Phép trộn thật chỉ chạy khi A có sửa chưa lưu trong lúc B lưu. Demo này **chưa** ép ra tình huống đó (xem phần "chưa kiểm").

<sub>*Result: right (cases 4, 5). But the log printed `changed on disk: reloaded`: in case 4 it was `refresh` that saved the day, not the merge. The real merge runs only when A has an unsaved edit while B saves. This demo did **not** force that situation (see "not checked").*</sub>

🔗 **Mã nguồn / Code:** [`refresh`](../../robot_agent/core/config_manager.py#L156-L170) · [`merge_update`](../../robot_agent/core/config_manager.py#L107-L122) · [`SharedJson.save`](../../robot_agent/core/shared_json.py#L200-L213) · [`merge_map`](../../robot_agent/core/shared_json.py#L78-L110)

## 4. Đổi địa điểm / Switching site

Khi người dùng đổi địa điểm, `reload_from` vứt hết ghi đè đang giữ và nạp tệp của địa điểm mới. Nhờ `update` không bao giờ ghi vào `tasks.py`, không còn gì của địa điểm cũ sót lại.

<sub>*When the user switches site, `reload_from` drops all overrides in memory and loads the new site's file. Because `update` never writes into `tasks.py`, nothing of the old site survives.*</sub>

**Dự đoán / Prediction:** sau `reload_from(site_b)` (địa điểm B chưa có tệp), `GRIP_CONFIGS` quay về `{'open_mm': 80, 'force': 5}`. **Kết quả:** đúng (ca 6).

<sub>*Prediction: after `reload_from(site_b)` (site B has no file), `GRIP_CONFIGS` goes back to `{'open_mm': 80, 'force': 5}`. Result: right (case 6).*</sub>

🔗 **Mã nguồn / Code:** [`reload_from`, `set_data_dir`](../../robot_agent/core/config_manager.py#L24-L46) · [`load_saved`](../../robot_agent/core/config_manager.py#L172-L185) · [`switch_location` gọi cả cấu hình lẫn `.env` / calls both config and `.env`](../../robot_agent/state.py#L282-L308)

## 5. Lớp chung cho mọi địa điểm / One common layer for all sites

Mặc định tắt. Gói robot bật nó bằng `CONFIG_LAYERS` trong `tasks.py`. Khi bật: nhóm lấy từ **tệp chung** (hoặc `tasks.py`), rồi từng khóa của địa điểm đè lên; giá trị `None` xóa khóa. Nhóm trong danh sách `required` (như `ENV`) chỉ thuộc địa điểm, không có giá trị chung.

<sub>*Off by default. The robot package turns it on with `CONFIG_LAYERS` in `tasks.py`. When on: a group comes from the **common file** (or `tasks.py`), then each key of the site is laid on top; the value `None` deletes the key. Groups listed in `required` (such as `ENV`) belong to the site only and have no common value.*</sub>

**Dự đoán / Prediction:** chung = `{open_mm:100, force:6, speed:2}`; địa điểm lưu `{force:9, speed:None}` → kỹ năng thấy `{open_mm:100, force:9}`; ghi giá trị chung cho `ENV` bị từ chối. **Kết quả:** đúng cả (ca 7 đến 10).

<sub>*Prediction: common = `{open_mm:100, force:6, speed:2}`; the site saves `{force:9, speed:None}` → the skill sees `{open_mm:100, force:9}`; writing a common value for `ENV` is refused. Result: all right (cases 7 to 10).*</sub>

🔗 **Mã nguồn / Code:** [`resolve`](../../robot_agent/core/config_layers.py#L36-L45) · [`merge_keys`](../../robot_agent/core/config_layers.py#L25-L33) · [`read_switch`](../../robot_agent/core/config_layers.py#L15-L22) · [`put_common`](../../robot_agent/core/config_manager.py#L235-L242) · [`docs/common_config.md`](../../docs/common_config.md)

## 6. Kỹ năng đọc bằng cách nào / How a skill reads

Kỹ năng không gọi `ConfigManager`. Nó nhập một **proxy** như `GRIP_CONFIGS` từ `skill_configs.py`. Proxy trông như từ điển nhưng mỗi lần đọc lại hỏi `ConfigManager` (qua `state.current().cm`). Nếu không có tác nhân đang chạy (test, `diagnose`), nó hỏi `tasks.py` của gói robot trong `ROBOT_SKILLS_PKG`, rồi mới dùng giá trị trung tính trong `skill_config_defaults.py`.

<sub>*A skill does not call `ConfigManager`. It imports a **proxy** such as `GRIP_CONFIGS` from `skill_configs.py`. The proxy looks like a dictionary but asks `ConfigManager` on every read (through `state.current().cm`). With no agent running (tests, `diagnose`) it asks the robot package's `tasks.py` named in `ROBOT_SKILLS_PKG`, and only then uses the neutral value in `skill_config_defaults.py`.*</sub>

**Dự đoán / Prediction:** không có gói robot, proxy trả về giá trị trung tính; đặt `ROBOT_SKILLS_PKG=demobot` thì trả về `tasks.py`; ghi `GRIP_CONFIGS['open_mm'] = 1` rồi đọc lại thấy `1`. **Kết quả:** đúng cả (ca 18 đến 20). Ca 18 là kiểm yếu: tôi so giá trị trung tính với chính nó, nó chỉ chứng minh là không có lỗi ném ra (giá trị là `{'range': [0.0, 0.1]}`).

<sub>*Prediction: with no robot package the proxy returns the neutral value; with `ROBOT_SKILLS_PKG=demobot` it returns `tasks.py`; writing `GRIP_CONFIGS['open_mm'] = 1` and reading back gives `1`. Result: all right (cases 18 to 20). Case 18 is a weak check: I compared the neutral value with itself, so it only proves nothing was thrown (the value is `{'range': [0.0, 0.1]}`).*</sub>

🔗 **Mã nguồn / Code:** [`_ConfigProxy`](../../robot_agent/skill_configs.py#L51-L90) · [`_tasks_value`](../../robot_agent/skill_configs.py#L23-L36) · [`config_value`](../../robot_agent/skill_configs.py#L39-L48) · [các proxy / the proxies](../../robot_agent/skill_configs.py#L100-L113)

## 7. Khóa API trong `.env` / API keys in `.env`

Mỗi địa điểm có tệp `.env` giữ khóa API. `set_variable` ghi **một** biến vào tệp **và** vào `os.environ` cùng lúc; tệp được thay trong một bước, quyền không rộng hơn trước (tệp mới: chỉ chủ sở hữu). Mỗi tên chỉ còn một dòng, ở chỗ dòng đầu tiên, giữ `export` và chú thích. Biến nạp từ địa điểm được nhớ giá trị trước đó; `forget_site` trả lại để địa điểm kế tiếp không dùng nhầm khóa.

<sub>*Each site has a `.env` file with API keys. `set_variable` writes **one** variable to the file **and** to `os.environ` at once; the file is replaced in one step, never more readable than before (a new file: owner only). A name keeps one line, at the place of its first line, with `export` and comments kept. A variable taken from a site remembers what the process held before; `forget_site` gives it back so the next site cannot use the wrong key.*</sub>

Có một lớp bảo vệ nữa, `machine_only`: các biến nói yêu cầu **đi đâu** và **tin ai** (`HTTPS_PROXY`, `SSL_CERT_FILE`, `OPENAI_BASE_URL`...) chỉ môi trường của máy mới được đặt. Nếu không, một `.env` xấu có thể chuyển khóa API sang máy chủ lạ.

<sub>*One more guard, `machine_only`: variables that say **where** a request goes and **whom** it trusts (`HTTPS_PROXY`, `SSL_CERT_FILE`, `OPENAI_BASE_URL`...) may be set by the machine's own environment only. Otherwise a bad `.env` could send an API key to a strange server.*</sub>

**Dự đoán / Prediction:** `https_proxy`, `OPENAI_BASE_URL`, `ANTHROPIC_API_URL` là machine-only, `OPENAI_API_KEY` thì không; `set_variable` tên machine-only ném `ValueError`; `use_variable` (đường nạp) chỉ cảnh báo và bỏ qua; tệp mới có quyền `0o600`; giá trị có ngoặc kép riêng vẫn đọc lại đúng. **Kết quả:** đúng cả (ca 11 đến 17). Log in ra `site .env: HTTPS_PROXY ignored (...)` mà không ghi giá trị.

<sub>*Prediction: `https_proxy`, `OPENAI_BASE_URL`, `ANTHROPIC_API_URL` are machine-only, `OPENAI_API_KEY` is not; `set_variable` with a machine-only name raises `ValueError`; `use_variable` (the load path) only warns and skips; a new file gets mode `0o600`; a value with its own quotes reads back correctly. Result: all right (cases 11 to 17). The log printed `site .env: HTTPS_PROXY ignored (...)` without the value.*</sub>

🔗 **Mã nguồn / Code:** [`set_variable`](../../robot_agent/core/env_file.py#L95-L103) · [`_with_variable`](../../robot_agent/core/env_file.py#L45-L53) · [`_replace`](../../robot_agent/core/env_file.py#L77-L92) · [`use_variable`, `forget_site`](../../robot_agent/core/env_file.py#L56-L74) · [`machine_only`](../../robot_agent/core/machine_env.py#L17-L20) · [`docs/secrets.md`](../../docs/secrets.md)

## Chỗ thực tế không khớp với ý tưởng / Where reality does not match the idea

- **Lưu hỏng mà vẫn báo thành công.** `_save` bắt mọi lỗi và chỉ `print`; `update` vẫn trả `''` (không lỗi). Nếu đĩa đầy hoặc mount chỉ đọc, bảng điều khiển báo đã lưu nhưng tệp không đổi. Đọc từ code, **chưa chạy**.<br><sub>*A failed save still reports success. `_save` catches every error and only prints; `update` still returns `''` (no error). With a full disk or a read-only mount the dashboard says saved while the file is unchanged. Read from the code, **not run**.*</sub> ([`_save`](../../robot_agent/core/config_manager.py#L147-L154))
- **Ghi qua proxy sửa tại chỗ.** Ca 20: `GRIP_CONFIGS['open_mm'] = 1` đổi giá trị mà lần đọc sau thấy, và với đường rơi về `tasks.py` thì từ điển trả về chính là của module robot (không phải bản sao), điều mà comment ở `update` nói là cố tránh. Tôi chưa kiểm cùng một đối tượng; chỉ thấy lần đọc sau trả `1`.<br><sub>*A write through the proxy edits in place. Case 20: `GRIP_CONFIGS['open_mm'] = 1` changes a value the next read sees, and on the `tasks.py` fallback the dictionary returned looks like the robot module's own (not a copy), the thing the comment at `update` says it avoids. I did not check object identity; I only saw the next read return `1`.*</sub> ([`_data`](../../robot_agent/skill_configs.py#L58-L73))
- **Ba nơi cùng biết thứ tự rơi về.** `ConfigManager.get`, proxy `_data` và `api/configs._resolve` mỗi nơi tự lặp lại chuỗi override, `tasks.py`, mặc định; proxy còn nuốt mọi lỗi bằng `except Exception: pass`. Sửa luật một nơi mà quên nơi kia sẽ lệch.<br><sub>*Three places know the fallback order. `ConfigManager.get`, the proxy's `_data` and `api/configs._resolve` each repeat the chain override, `tasks.py`, default; the proxy also swallows every error with `except Exception: pass`. Change the rule in one and forget another and they drift.*</sub> ([`_resolve`](../../robot_agent/api/configs.py#L25-L34))
- **Log bằng `print`.** `ConfigManager` và `SharedJson` in ra stdout, trong khi `env_file` dùng `logging`. Khó lọc khi chạy trên robot.<br><sub>*Logging by `print`. `ConfigManager` and `SharedJson` print to stdout while `env_file` uses `logging`. Hard to filter on the robot.*</sub>
- **Dự đoán đều đúng, vì tôi viết sau khi đọc code.** 24/24 khớp nghĩa là demo xác nhận tôi đọc đúng, không phải tôi tìm ra điều bất ngờ. Chỗ bất ngờ duy nhất là ca 4 (xem bước 3).<br><sub>*All predictions were right, because I wrote them after reading the code. 24/24 only means the demo confirms I read correctly, not that I found surprises. The one surprise is case 4 (see step 3).*</sub>

## Chưa kiểm / Not checked

- Hai tiến trình hoặc hai máy thật trên sshfs; demo chỉ dùng hai đối tượng `ConfigManager` trong một tiến trình. Khóa `flock` và độ trễ thuộc tính sshfs **chưa chạy**.<br><sub>*Two real processes or machines on sshfs; the demo uses two `ConfigManager` objects in one process. The `flock` lock and the sshfs attribute delay were **not run**.*</sub>
- Nhánh trộn ba bên khi có sửa chưa lưu ([`merge_update`](../../robot_agent/core/config_manager.py#L107-L122) có thử, nhưng `refresh` chạy trước nên chưa chứng minh riêng phép trộn). Test của repo: `tests/test_common_config.py`, `tests/test_env_file_lines.py`, `tests/test_site_env_machine_only.py` **chưa chạy** ở đây.<br><sub>*The three-way merge branch with an unsaved edit (`merge_update` was tried, but `refresh` ran first, so the merge alone is not proven). The repo's tests `tests/test_common_config.py`, `tests/test_env_file_lines.py`, `tests/test_site_env_machine_only.py` were **not run** here.*</sub>
- Các đường HTTP (`/skill-configs/...`), che bí mật (`secret_keep`) và đường khóa của thẻ AI (`ai_cards/keys.py`).<br><sub>*The HTTP routes (`/skill-configs/...`), secret hiding (`secret_keep`) and the AI-card key path (`ai_cards/keys.py`).*</sub>
- Đọc cho người mới (newcomer read) chưa làm.<br><sub>*Newcomer read not done.*</sub>

## Nhìn lại / Looking back

- Con số được đọc theo thứ tự: tệp địa điểm, (tệp chung), `tasks.py`, giá trị trung tính; ghi đè thay **cả nhóm**.<br><sub>*Numbers are read in order: site file, (common file), `tasks.py`, neutral value; an override replaces the **whole group**.*</sub>
- Nhiều máy ghi được nhờ nạp lại tệp rồi trộn từng nhóm; lưu hỏng thì chỉ có một dòng `print`.<br><sub>*Many machines can write thanks to reload plus a per-group merge; a failed save leaves only a `print` line.*</sub>
- `.env` đi cùng địa điểm và bị trả lại khi rời; biến chọn đích đến chỉ máy mới được đặt.<br><sub>*`.env` follows the site and is given back on leaving; variables that choose a destination may be set by the machine only.*</sub>

## Tự hỏi / Ask yourself

<details>
<summary>1. Tệp địa điểm có <code>{'open_mm': 120}</code>, <code>tasks.py</code> có <code>{'open_mm': 80, 'force': 5}</code>. Kỹ năng thấy gì khi lớp chung tắt? / Site file has <code>{'open_mm': 120}</code>, <code>tasks.py</code> has <code>{'open_mm': 80, 'force': 5}</code>. What does the skill see with layers off?</summary>

Chỉ `{'open_mm': 120}`: ghi đè thay cả nhóm, `force` mất (ca 2).

<sub>*Only `{'open_mm': 120}`: an override replaces the whole group, `force` is gone (case 2).*</sub>
</details>

<details>
<summary>2. Một <code>.env</code> có dòng <code>OPENAI_BASE_URL=...</code>. Chuyện gì xảy ra khi nạp, và khi gọi <code>set_variable</code>? / A <code>.env</code> holds <code>OPENAI_BASE_URL=...</code>. What happens on load, and on <code>set_variable</code>?</summary>

Khi nạp, `use_variable` cảnh báo và bỏ qua (không ghi giá trị vào log). `set_variable` ném `ValueError`. Chỉ môi trường của máy được đặt biến này (ca 15, 16).

<sub>*On load, `use_variable` warns and skips (the value is not logged). `set_variable` raises `ValueError`. Only the machine's own environment may set it (cases 15, 16).*</sub>
</details>

<details>
<summary>3. Hai máy sửa hai nhóm khác nhau cùng lúc. Vì sao cả hai còn? / Two machines edit two different groups at once. Why do both survive?</summary>

`refresh` nạp lại tệp khi máy kia đã lưu, và `SharedJson.save` đọc lại tệp trước khi ghi rồi trộn theo từng nhóm cấp cao nhất: nhóm tôi chạm vào lấy của tôi, nhóm khác lấy của họ (ca 4).

<sub>*`refresh` reloads the file when the other machine saved, and `SharedJson.save` re-reads the file before writing and merges per top-level group: a group I touched takes mine, any other takes theirs (case 4).*</sub>
</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Việc / Job |
|---|---|---|
| [`core/config_manager.py`](../../robot_agent/core/config_manager.py#L15-L242) | 242 | đọc, ghi, làm tươi, lớp chung<br><sub>*read, write, refresh, common layer*</sub> |
| [`core/config_layers.py`](../../robot_agent/core/config_layers.py#L1-L126) | 126 | luật trộn thuần, tệp chung<br><sub>*pure merge rules, the common file*</sub> |
| [`core/shared_json.py`](../../robot_agent/core/shared_json.py#L78-L110) | `merge_map` | trộn ba bên<br><sub>*three-way merge*</sub> |
| [`skill_configs.py`](../../robot_agent/skill_configs.py#L1-L128) | 128 | proxy cho kỹ năng<br><sub>*proxies for skills*</sub> |
| [`core/env_file.py`](../../robot_agent/core/env_file.py#L1-L104) | 104 | đọc, ghi `.env`, trả lại biến<br><sub>*read, write `.env`, give variables back*</sub> |
| [`core/machine_env.py`](../../robot_agent/core/machine_env.py#L1-L20) | 20 | tên biến chỉ máy được đặt<br><sub>*variable names only the machine may set*</sub> |
| [`tools/config_manager_demo.py`](tools/config_manager_demo.py) | 24 ca / cases | lần chạy thật của trang này<br><sub>*the real run of this page*</sub> |

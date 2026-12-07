# `robot_agent`, bắt đầu từ đây: bản đồ các tầng

# `robot_agent`, start here: the map of the layers

Đọc từ trên xuống. Mỗi bước chỉ thêm **một** ý mới. Tên trong code chỉ xuất hiện sau khi bạn đã hiểu ý đằng sau nó.
Trang này là bản đồ: nó cho biết có gì, ai gọi ai, và trang nào giải thích kỹ. Nó không giải thích hết từng phần.

<sub>*Read from top to bottom. Each step adds only **one** new idea. A name from the code appears only after you understand the idea behind it.
This page is a map: it tells you what exists, who calls whom, and which page explains it in depth. It does not explain every part.*</sub>

Hình vẽ bằng tiếng Anh. Mỗi đoạn viết hai lần: tiếng Việt trước (chữ lớn hơn), rồi tiếng Anh (chữ nhỏ, nghiêng) ngay dưới.
Trang ghi "planned" (dự kiến) là chưa có, nên chưa có link.

<sub>*Figures are in English. Every paragraph is written twice: Vietnamese first (larger text), then English (smaller, italic) right below.
A page marked "planned" does not exist yet, so it has no link.*</sub>

Số trong bài là **kết quả chạy thật** của [`tools/start_demo.py`](tools/start_demo.py): nó chỉ đọc file nguồn, không bật ROS, máy chủ, mạng hay robot.

<sub>*The numbers in this page are a **real run** of [`tools/start_demo.py`](tools/start_demo.py): it only reads the source files. No ROS, server, network or robot is touched.*</sub>

| Bước<br><sub>*Step*</sub> | Câu hỏi<br><sub>*Question*</sub> |
|---|---|
| [1](#1-repo-này-để-làm-gì--what-is-this-repo-for) | Repo này để làm gì?<br><sub>*What is this repo for?*</sub> |
| [2](#2-các-tầng-và-ai-gọi-ai--the-layers-and-who-calls-whom) | Có những tầng nào, ai gọi ai?<br><sub>*Which layers are there, who calls whom?*</sub> |
| [3](#3-mười-sáu-luật-bằng-lời-thường--the-sixteen-rules-in-plain-words) | Mười sáu luật nói gì?<br><sub>*What do the sixteen rules say?*</sub> |
| [4](#4-chạy-thật-đếm-import-theo-tầng--real-run-count-imports-per-layer) | Code có đúng như sơ đồ không?<br><sub>*Does the code match the picture?*</sub> |
| [5](#5-các-trang-khác-của-loạt-bài--the-other-pages-of-this-series) | Đọc tiếp trang nào?<br><sub>*Which page next?*</sub> |
| [6](#6-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Lõi (core / engine):** phần lập kế hoạch, chạy, an toàn, dùng chung cho mọi robot. Thư mục `robot_agent/core`.<br><sub>*Core (engine): the part that plans, executes and keeps safe, shared by every robot. The folder `robot_agent/core`.*</sub>
- **Tùy chọn (option):** một tính năng bật/tắt được, nằm trong module riêng, lõi chỉ gọi nó qua một sổ đăng ký.<br><sub>*Option: a feature that can be switched on or off, in its own module; the core only reaches it through a registry.*</sub>
- **Gói robot (robot pack):** dữ liệu của **một** robot (tên kỹ năng, giới hạn, từ ngữ). Nó nằm ngoài lõi.<br><sub>*Robot pack: the data of **one** robot (skill names, limits, words). It lives outside the core.*</sub>

## 1. Repo này để làm gì / What is this repo for

Hãy tưởng tượng hai robot khác nhau, một robot gia đình và một robot nhà máy. Cả hai đều cần: hiểu lời người nói, lập kế hoạch, chạy từng bước, hỏi lại khi không chắc, và dừng khi nguy hiểm. Nếu mỗi robot tự viết lại tất cả, ta sửa một lỗi hai lần.

<sub>*Imagine two different robots, a home robot and a factory robot. Both must understand what a person says, make a plan, run it step by step, ask back when unsure, and stop when something is dangerous. If each robot writes all of this again, one bug is fixed twice.*</sub>

`robot_agent` là phần **dùng chung** đó. Mỗi robot chỉ cắm vào một "gói" nhỏ chứa dữ liệu của nó. Từ đó ra luật quan trọng nhất của repo: **lõi không được biết tên robot nào**.

<sub>*`robot_agent` is that **shared** part. Each robot only plugs in a small "pack" with its own data. From this comes the most important rule of the repo: **the core must not know any robot's name**.*</sub>

🔗 **Mã nguồn / Code:** [`CLAUDE.md`, the rules in one line each](../../CLAUDE.md#L8-L26) ·
[`docs/README.md`, the docs index](../README.md#L1-L5) · [`docs/contract.md`, how a robot plugs in](../contract.md#L1-L5)

## 2. Các tầng và ai gọi ai / The layers and who calls whom

Code được xếp thành tầng. Quy tắc duy nhất: **tầng dưới không được import tầng trên**. Giống tòa nhà: tầng hai dựa vào tầng một, nhưng nền móng không cần biết tầng hai có gì.

<sub>*The code is stacked in layers. The one rule: **a lower layer never imports a higher one**. Like a building: floor two stands on floor one, but the foundation does not need to know what is on floor two.*</sub>

![The layers: contract, core, options and interact above the core, api above interact](img/en/00_layers.svg)

Mũi tên đọc là "được dùng bởi". Năm tầng, theo thứ tự từ dưới lên:

<sub>*An arrow reads "is used by". Five layers, from the bottom up:*</sub>

1. **contract**: các kiểu dùng ở biên giữa lõi và robot (`SkillSpec`, `SkillResult`, `FailureCode`), tệp mô tả robot (manifest) và cổng bus trung tính.<br><sub>*contract: the types at the border between core and robot, the manifest file, and the neutral bus port.*</sub>
2. **core** (lõi): lập kế hoạch, chạy, an toàn, điều khiển run. Chỉ được import `contract`.<br><sub>*core: planning, execution, safety, run control. It may import only `contract`.*</sub>
3. **options**: các tính năng bật/tắt. Được import `contract` và `core`; **không bao giờ** import nhau.<br><sub>*options: the switchable features. They may import `contract` and `core`; they **never** import each other.*</sub>
4. **interact**: hội thoại và quản lý run (`run_manager`). Nằm trên lõi, không import option.<br><sub>*interact: dialog and run management. It sits above the core and does not import an option.*</sub>
5. **api**: các đường HTTP của FastAPI. Được import `contract`, `core`, `interact`.<br><sub>*api: the FastAPI HTTP routes. It may import `contract`, `core`, `interact`.*</sub>

Lúc chạy thì sao? `app_factory` dựng ứng dụng và gắn các router của `api`. Một yêu cầu đi từ `api` xuống `interact` (mở một run) rồi xuống lõi (lập kế hoạch, chạy). Lõi **không** import option; nó nạp chúng theo tên qua sổ đăng ký (`importlib`, một chỗ duy nhất) và gọi từng hook của option qua bộ phân phối. Nối với robot thật chỉ qua `contract.bus`; ROS chỉ nằm trong `connect/`.

<sub>*And at run time? `app_factory` builds the app and mounts the routers of `api`. A request goes from `api` down to `interact` (open a run) and then down to the core (plan, execute). The core does **not** import an option; it loads them by name through a registry (`importlib`, one place) and calls each option hook through a dispatcher. The real robot is reached only through `contract.bus`; ROS lives only in `connect/`.*</sub>

🔗 **Mã nguồn / Code:** [the layer table, `arch_rules.json`](../../tools/arch_rules.json#L2-L18) ·
[`docs/architecture.md`, layers](../architecture.md#L5-L30) ·
[the registry loads options by name](../../robot_agent/core/options/registry.py#L40-L50) ·
[`app_factory`, routers mounted](../../robot_agent/app_factory.py#L139-L142)

## 3. Mười sáu luật bằng lời thường / The sixteen rules in plain words

Mười sáu luật nằm trong `CLAUDE.md` (một dòng mỗi luật) và `docs/rules.md` (đủ chữ, kèm lý do). Đây là nghĩa thường của chúng, nhóm theo mục đích:

<sub>*The sixteen rules are in `CLAUDE.md` (one line each) and `docs/rules.md` (full text with the reason). Here they are in plain words, grouped by purpose:*</sub>

| Luật<br><sub>*Rule*</sub> | Nói gì, bằng lời thường<br><sub>*Plain meaning*</sub> |
|---|---|
| 1, 14 | Lõi không biết tên robot, tên vật, từ của một ngôn ngữ, hay ngưỡng đã chỉnh cho một bộ test. Mọi thứ đó là **dữ liệu** của gói robot / gói ngôn ngữ. Thiếu dữ liệu thì tính năng không làm gì.<br><sub>*The core knows no robot, object, word of a language or tuned threshold. All of it is **data** of the robot / language pack. Missing data means the feature does nothing.*</sub> |
| 2, 13 | Phụ thuộc đi một chiều (bảng ở bước 2). Không import tên `_riêng_tư` của module khác.<br><sub>*Dependencies go one way (the table in step 2). No import of another module's `_private` name.*</sub> |
| 3, 4 | Chỉ nơi cắm planner được import `embodiplan`. Luật hành động (điều kiện trước, hiệu ứng) chỉ có **một** bản; không chép vào checker hay mapper.<br><sub>*Only the planner plug-in point imports `embodiplan`. The action rules (preconditions, effects) have **one** copy; never copied into a checker or mapper.*</sub> |
| 5 | Mỗi lần chạy có `run_id` và một RunRecord; hủy / tạm dừng tác động lên run, không lên cả tiến trình.<br><sub>*Every run has a `run_id` and a RunRecord; cancel / pause act on the run, not on the whole process.*</sub> |
| 6 | Logic thuần phải test được không cần ROS, FastAPI, máy chủ LLM hay mạng. Đổi hành vi thì cập nhật golden test có chủ ý.<br><sub>*Pure logic is testable with no ROS, FastAPI, LLM server or network. A behaviour change updates the golden tests on purpose.*</sub> |
| 7 | Không bao giờ `eval` / `exec` thứ LLM hoặc người dùng đưa vào; dùng `safe_parse` và codec có tên.<br><sub>*Never `eval` / `exec` what an LLM or a user supplies; use `safe_parse` and named codecs.*</sub> |
| 8, 9, 12 | Không commit `__pycache__`; commit nói làm gì và vì sao; tài liệu lõi nằm ở `docs/` của repo này; `CLAUDE.md` giữ ngắn.<br><sub>*No committed `__pycache__`; commits say what and why; core docs live in this repo's `docs/`; `CLAUDE.md` stays short.*</sub> |
| 10 | Hàm trong `core/planning` dài tối đa 80 dòng.<br><sub>*Functions in `core/planning` are at most 80 lines.*</sub> |
| 11 | Ở biên lõi / robot dùng kiểu của `contract`, không dùng dict tạm.<br><sub>*At the core / robot border use the `contract` types, not ad-hoc dicts.*</sub> |
| 15 | Một tính năng bật/tắt là một option đăng ký (`OptionSpec`), không phải thêm nhánh `if self.cfg` vào vòng lặp. Số khóa và số nhánh ở vòng lặp không được tăng.<br><sub>*A switchable feature is a registered option (`OptionSpec`), not one more `if self.cfg` branch in the loop. The number of keys and branches in the loop may not grow.*</sub> |
| 16 | Kiểu ROS chỉ ở `connect/`; kỹ năng và lõi dùng cổng `contract.bus`.<br><sub>*ROS types only under `connect/`; skills and the core use the `contract.bus` port.*</sub> |

🔗 **Mã nguồn / Code:** [`CLAUDE.md`, rules 1-16](../../CLAUDE.md#L8-L26) ·
[`docs/rules.md`, full text and reasons](../rules.md#L1-L10) ·
[`docs/rules.md`, rules 13-16](../rules.md#L113-L154)

## 4. Chạy thật: đếm import theo tầng / Real run: count imports per layer

Sơ đồ nói "tầng dưới không import tầng trên". Ta kiểm bằng cách dùng **chính các hàm** của `tools/lint_arch.py` (cùng bảng `arch_rules.json`, cùng cách giải quyết import tương đối) để đếm mọi dòng `import` giữa các tầng. Demo chỉ **đọc**, không sửa gì.

<sub>*The picture says "a lower layer does not import a higher one". We check it by using the **very functions** of `tools/lint_arch.py` (same `arch_rules.json` table, same way of resolving relative imports) to count every `import` line between layers. The demo only **reads**; it changes nothing.*</sub>

**Dự đoán trước khi chạy:** `core -> options` bằng 0 (lõi nạp option theo tên, không import); `contract -> core` và `core -> interact` mỗi cái khoảng 2, vì `docs/architecture.md` nói "2 + 2 lỗi cũ"; mọi ô khác dưới đường chéo là 0.

<sub>***Prediction before the run:** `core -> options` is 0 (the core loads options by name, no import); `contract -> core` and `core -> interact` are about 2 each, because `docs/architecture.md` says "2 + 2 old violations"; every other cell below the diagonal is 0.*</sub>

```text
modules per layer: {'contract': 12, 'engine': 161, 'options': 46, 'packs': 9, 'interact': 4, 'api': 32}
from \ imports contract   engine  options    packs interact      api  outside
contract         79        2        0        0        0        0       70
engine           80      714        0        0        8        0      872
options           7      315       45        0        0        0       71
packs             1        9        0        2        0        0        7
interact          0        2        0        0       22        0       25
api               2       72        0        0        0       36      189

rule check (an import to a layer that is not in may_import):
  contract -> engine: 2
  engine -> interact: 8
  total outside the rules: 10
option -> option import lines: 45 (all inside one family, e.g. the package __init__; lint allows a family)
lint_arch check_layers findings by kind: {'private': 35, 'layer': 4} | in the baseline file: 39
```

Điều tôi đoán **đúng**: `engine -> options` = 0, `contract -> engine` = 2, và `api` không import tầng nào ngoài `contract`, `core` (và chính nó). Điều tôi đoán **sai**: `engine -> interact` là **8 dòng import**, không phải 2. Con số 2 là số *phát hiện* (cặp tệp → module) trong baseline: cả 8 dòng đều nằm trong `core/run_control.py` và trỏ tới hai module `interact.dialog`, `interact.run_manager`. Cột "outside" là thư viện chuẩn và gói ngoài, không thuộc tầng nào.

<sub>*What I predicted **right**: `engine -> options` = 0, `contract -> engine` = 2, and `api` imports no layer except `contract`, `core` (and itself). What I predicted **wrong**: `engine -> interact` is **8 import lines**, not 2. The 2 is the number of *findings* (file → module pairs) in the baseline: all 8 lines sit in `core/run_control.py` and point at two modules, `interact.dialog` and `interact.run_manager`. The "outside" column is the standard library and outside packages, which belong to no layer.*</sub>

Kết luận: sơ đồ đúng **trừ 4 chỗ cũ** đã được ghi nhận (baseline) và chỉ được phép giảm. `python tools/lint_arch.py` báo "0 new finding" nghĩa là không thêm chỗ mới.

<sub>*Conclusion: the picture is true **except for 4 old places** recorded in the baseline, which may only shrink. `python tools/lint_arch.py` printing "0 new finding" means no new place was added.*</sub>

🔗 **Mã nguồn / Code:** [`start_demo.py`, the demo](tools/start_demo.py#L1-L48) ·
[`layer_of`, which layer a module is in](../../tools/lint_arch.py#L96-L104) ·
[`check_layers`, the rule check](../../tools/lint_arch.py#L107-L141) ·
[`arch_baseline.json`, the 4 old layer findings](../../tools/arch_baseline.json#L1-L9)

## 5. Các trang khác của loạt bài / The other pages of this series

Mỗi trang giải thích một phần, theo cùng kiểu: vấn đề trước, chạy thật, rồi mới đến code. Tất cả các trang dưới đây đã có file; cột "Mở đầu" lấy từ chính dòng đầu của trang.

<sub>*Each page explains one part in the same style: the problem first, a real run, then the code. Every page below exists as a file; the "Opening" column is taken from the page's own first lines.*</sub>

| Trang<br><sub>*Page*</sub> | Mở đầu của trang<br><sub>*Opening of the page*</sub> |
|---|---|
| [01_why_a_core.md](01_why_a_core.md) | Vì sao lõi không được chứa tên robot, tên đồ vật hay luật nguy hiểm, và kiểm chứng điều đó thế nào.<br><sub>*Why the core must not hold robot names, object names or hazard rules, and how that is checked.*</sub> |
| [02_one_command_end_to_end.md](02_one_command_end_to_end.md) | Một câu lệnh đi qua bốn tầng (api, interact, core, robot giả), in từng bước.<br><sub>*One sentence travels through four layers (api, interact, core, fake robot), printed step by step.*</sub> |
| [10_contract.md](10_contract.md) | Lõi hiểu thất bại của kỹ năng thế nào mà không cần biết tên robot (`SkillSpec`, `SkillResult`, `FailureCode`).<br><sub>*How the core understands a skill failure without knowing any robot name.*</sub> |
| [11_run_manager.md](11_run_manager.md) | Quản lý lượt chạy: mỗi việc có một số hiệu (`run_id`), tạm dừng và dừng hẳn.<br><sub>*Run management: each job has a number (`run_id`), can be paused and stopped.*</sub> |
| [12_skill_registry.md](12_skill_registry.md) | Sổ kỹ năng: đăng ký một kỹ năng thế nào, gọi nó thế nào, xem danh sách thế nào.<br><sub>*The skill registry: how to register a skill, call it, and list them.*</sub> |
| [13_connect_and_bus.md](13_connect_and_bus.md) | `connect/` và cổng bus: vì sao ROS chỉ nằm một chỗ.<br><sub>*`connect/` and the bus port: why ROS lives in one place only.*</sub> |
| [14_api_and_dashboard.md](14_api_and_dashboard.md) | API và bảng điều khiển: lời nào đi qua, lời nào bị chặn, và vì sao.<br><sub>*API and dashboard: which requests pass, which are blocked, and why.*</sub> |
| [15_events_and_trace.md](15_events_and_trace.md) | Sự kiện, vết và phát lại: ghi một lần chạy rồi chạy lại nó.<br><sub>*Events, trace and replay: record a run, then run it again.*</sub> |
| [20_config_manager.md](20_config_manager.md) | Cấu hình: đọc, ghi và ghi đè các con số của robot.<br><sub>*Config: reading, writing and overriding the robot's numbers.*</sub> |
| [21_config_layers.md](21_config_layers.md) | Cấu hình hai lớp: một file chung, mỗi site chỉ sửa vài khóa.<br><sub>*Two config layers: one shared file, each site overrides a few keys.*</sub> |
| [22_ai_cards.md](22_ai_cards.md) | Thẻ AI: một tên, hai dòng máy chủ, một thẻ bắt buộc.<br><sub>*AI cards: one name, two server lines, one required card.*</sub> |
| [23_warmup.md](23_warmup.md) | Khởi động trước các máy chủ AI (`warmup_servers`) để câu hỏi đầu không phải chờ.<br><sub>*Warming up the AI servers (`warmup_servers`) so the first question does not wait.*</sub> |
| [24_secrets_and_devices.md](24_secrets_and_devices.md) | Bí mật và thiết bị: vì sao khóa (key) không bao giờ lọt ra log.<br><sub>*Secrets and devices: why a key never leaks into a log.*</sub> |
| [30_planning_overview.md](30_planning_overview.md) | Một câu nói đi qua cả đường ống: lời nói, ý định, kế hoạch, các bước.<br><sub>*One sentence through the whole pipeline: words, intent, plan, steps.*</sub> |
| [31_action_model.md](31_action_model.md) | Một nguồn luật hành động: bước nào được phép, và ai quyết định.<br><sub>*One source of action rules: which step is allowed, and who decides.*</sub> |
| [32_plan_check_reach.md](32_plan_check_reach.md) | Kiểm tra kế hoạch trước khi chạy, và luật tầm với `reach_check`.<br><sub>*Checking a plan before it runs, and the `reach_check` rule.*</sub> |
| [33_assist_loop.md](33_assist_loop.md) | Vòng lặp trợ lý (`assist_loop`): một nhiệm vụ, từng bước, với robot giả.<br><sub>*The assistant loop (`assist_loop`): one task, step by step, with a fake robot.*</sub> |
| [34_language_and_speech.md](34_language_and_speech.md) | Ngôn ngữ và giọng nói: nghe tiếng Hàn, nghĩ bằng tiếng Anh, trả lời tiếng Hàn.<br><sub>*Language and speech: hear Korean, think in English, answer in Korean.*</sub> |
| [40_safety_profile.md](40_safety_profile.md) | Hồ sơ an toàn: cùng một lệnh, hai robot, hai kết quả.<br><sub>*The safety profile: the same command, two robots, two results.*</sub> |
| [41_estop.md](41_estop.md) | Nút dừng khẩn mềm: khóa lại, từ chối lệnh, rồi mở khóa.<br><sub>*The soft emergency stop: lock, refuse commands, then unlock.*</sub> |
| [42_heat_and_guards.md](42_heat_and_guards.md) | Từ chối có lý do và hỏi lại khi nghe không khớp (`heat_safety`, `heard_check`).<br><sub>*Refusing with a reason and asking back when what was heard does not match.*</sub> |
| [50_options.md](50_options.md) | Một hành vi cắm thêm vào vòng lặp thế nào (option).<br><sub>*How a behaviour plugs into the loop (option).*</sub> |
| [51_architecture_lint.md](51_architecture_lint.md) | Lint kiến trúc: cái gì làm `make ci` đỏ khi import sai tầng.<br><sub>*Architecture lint: what turns `make ci` red on a wrong-layer import.*</sub> |
| [52_golden_and_testing.md](52_golden_and_testing.md) | Vết vàng (golden trace), `make ci`, và vì sao tái cấu trúc phải chạy lại giống hệt từng byte.<br><sub>*Golden traces, `make ci`, and why a refactor must replay byte for byte.*</sub> |

## Lộ trình đọc / Reading paths

Chọn dòng giống bạn nhất. Số trong cột "Thứ tự" là thứ tự nên đọc; trang đứng sau giả định bạn đã đọc trang đứng trước.

<sub>*Pick the row that looks most like you. The "Order" column is the order to read; a later page assumes the earlier ones.*</sub>

| Người đọc<br><sub>*Reader*</sub> | Thứ tự<br><sub>*Order*</sub> |
|---|---|
| Lập trình viên mới của lõi (đọc hết)<br><sub>*New core developer (read all)*</sub> | 00, 01, 02, 10, 11, 12, 13, 14, 15, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 40, 41, 42, 50, 51, 52 |
| Người viết kỹ năng<br><sub>*Skill author*</sub> | 00, 10, 12, 22 |
| Người rà soát an toàn<br><sub>*Safety reviewer*</sub> | 00, 40, 41, 42 |
| Người vận hành cấu hình và thẻ AI<br><sub>*Operator of config and AI cards*</sub> | 00, 20, 21, 22, 23 |

Các loạt bài anh em nằm cạnh repo này (viết dạng chữ thường, không link, vì nằm ngoài repo): `robot_body/docs/explain/00_start_here.md` và `robot_body/docs/explain/92_reading_paths.md` (robot, toán, vật lý); `aiworker_robot/docs/explain/00_start_here.md`, `aiworker_robot/docs/explain/10_anatomy_of_a_skill.md`, `aiworker_robot/docs/explain/20_config_and_cards.md` (viết kỹ năng, cấu hình, mô phỏng).

<sub>*The sibling series sit next to this repo (plain text, no link, because they are outside the repo): `robot_body/docs/explain/00_start_here.md` and `robot_body/docs/explain/92_reading_paths.md` (robot, maths, physics); `aiworker_robot/docs/explain/00_start_here.md`, `aiworker_robot/docs/explain/10_anatomy_of_a_skill.md`, `aiworker_robot/docs/explain/20_config_and_cards.md` (writing skills, config, simulation).*</sub>

Bài viết kỹ thuật ngắn hơn là các file `docs/*.md` (chỉ mục ở [docs/README.md](../README.md)).

<sub>*The shorter technical write-ups are the `docs/*.md` files (index in [docs/README.md](../README.md)).*</sub>

🔗 **Mã nguồn / Code:** [`docs/README.md`, the index of all docs](../README.md#L1-L30) ·
[`docs/testing.md`, `make ci`](../testing.md#L1-L5)

## 6. Nhìn lại / Looking back

- Lõi chỉ dùng chung; robot, ngôn ngữ, benchmark là **dữ liệu** bên ngoài.<br><sub>*The core is only the shared part; robots, languages and benchmarks are **data** outside.*</sub>
- Năm tầng, một chiều: `contract` <- `core` <- `options`; `interact` và `api` nằm trên lõi.<br><sub>*Five layers, one direction: `contract` <- `core` <- `options`; `interact` and `api` sit above the core.*</sub>
- Một công cụ (`tools/lint_arch.py`) giữ sơ đồ đúng; chỗ sai cũ nằm trong baseline và chỉ được giảm.<br><sub>*One tool (`tools/lint_arch.py`) keeps the picture true; old breaks sit in the baseline and may only shrink.*</sub>

### Tự hỏi / Ask yourself

1. Option A cần một hàm mà option B đã có. Làm sao cho đúng luật?<br><sub>*Option A needs a function that option B already has. How do you do it within the rules?*</sub>
2. Vì sao `core` import được `contract` mà ngược lại thì bị báo?<br><sub>*Why may `core` import `contract` but the reverse is reported?*</sub>
3. Demo đếm `engine -> interact` = 8 còn baseline ghi 2. Hai con số đo cái gì?<br><sub>*The demo counts `engine -> interact` = 8 while the baseline says 2. What does each number measure?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Đưa hàm đó **xuống lõi** thành hàm công khai, rồi cả hai option import từ lõi. Option không import nhau.<br><sub>*Move the function **down into the core** as a public function; both options import it from there. Options never import each other.*</sub>
2. Tầng dưới phải thay được và test được mà không cần tầng trên; `contract` là hợp đồng với robot nên không được phụ thuộc vào lõi. Hai trường hợp ngược hiện còn trong baseline.<br><sub>*A lower layer must be replaceable and testable without the one above; `contract` is the agreement with the robot, so it must not depend on the core. Two such reverse cases still sit in the baseline.*</sub>
3. Demo đếm **dòng import**; baseline đếm **cặp (tệp → module)**. 8 dòng trong một tệp trỏ tới 2 module nên thành 2 phát hiện.<br><sub>*The demo counts **import lines**; the baseline counts **(file → module) pairs**. 8 lines in one file pointing at 2 modules make 2 findings.*</sub>

</details>

## Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

- `docs/rules.md` luật 2 vẫn ghi chuỗi cũ `contract <- model <- plan / execute <- interact <- api`, trong khi `arch_rules.json` và luật 13 dùng `core` (engine) và `options`. Chuỗi cũ không còn thật.<br><sub>*`docs/rules.md` rule 2 still shows the old chain `contract <- model <- plan / execute <- interact <- api`, while `arch_rules.json` and rule 13 use `core` (engine) and `options`. The old chain is no longer true.*</sub>
- `docs/rules.md` luật 6 nói test chạy dưới 30 giây; `CLAUDE.md` và `Makefile` nói `make ci` mất khoảng 100 giây (hai thứ khác nhau, nhưng dễ nhầm).<br><sub>*`docs/rules.md` rule 6 says tests run in under 30 s; `CLAUDE.md` and the `Makefile` say `make ci` takes about 100 s (two different things, but easy to confuse).*</sub>
- Sơ đồ nói lõi không biết tầng trên, nhưng `core/run_control.py` vẫn import `interact` (8 dòng) và `contract` vẫn import hai module của lõi. Chúng được ghi trong baseline, chưa được sửa.<br><sub>*The picture says the core knows nothing of the layers above, but `core/run_control.py` still imports `interact` (8 lines) and `contract` still imports two core modules. They are in the baseline, not yet fixed.*</sub>
- Sơ đồ vẽ `api` nằm trên `interact`, nhưng demo đếm `api -> interact` = 0 dòng import: `api` chạm tới run qua `core/run_control.py` (chính nơi lõi import `interact`), không trực tiếp.<br><sub>*The picture puts `api` above `interact`, but the demo counts `api -> interact` = 0 import lines: `api` reaches runs through `core/run_control.py` (the very place where the core imports `interact`), not directly.*</sub>
- Baseline còn 35 chỗ import tên `_riêng_tư` giữa các module: luật 2 vẫn bị vi phạm ở đó.<br><sub>*The baseline still holds 35 imports of `_private` names across modules: rule 2 is still broken there.*</sub>

## Chưa kiểm tra / Not checked

- Chưa chạy `make ci` và `make test` (trang chỉ đọc file nguồn); chưa chạy `layers.py`, `size_baseline.py`, `literal_scan.py` của skill `dev-principles`.<br><sub>*Not run: `make ci` and `make test` (the page only reads sources); the `dev-principles` scripts `layers.py`, `size_baseline.py`, `literal_scan.py`.*</sub>
- Chưa kiểm: các luật 1, 3, 4, 5, 7, 10, 14 (chỉ giải thích bằng lời, chưa chạy kiểm tra riêng cho từng luật); ROS thật; robot thật.<br><sub>*Not checked: rules 1, 3, 4, 5, 7, 10, 14 (only explained in words, no separate check run per rule); real ROS; a real robot.*</sub>
- Chưa có người mới đọc thử (newcomer read not done). Các lộ trình đọc ở bước 5 chưa được người đọc thật thử.<br><sub>*No newcomer read yet (newcomer read not done). The reading paths in step 5 have not been tried by a real reader.*</sub>

## Phụ lục: file và dòng / Appendix: files and lines

| File | Dòng / Lines | Làm gì<br><sub>*What it does*</sub> |
|---|---|---|
| [`tools/lint_arch.py`](../../tools/lint_arch.py#L96-L141) | 96-141 | tầng của module, kiểm import<br><sub>*layer of a module, import check*</sub> |
| [`tools/arch_rules.json`](../../tools/arch_rules.json#L2-L18) | 2-18 | bảng tầng và `may_import`<br><sub>*layer table and `may_import`*</sub> |
| [`tools/arch_baseline.json`](../../tools/arch_baseline.json#L1-L9) | 1-9 | lỗi cũ được phép<br><sub>*allowed old findings*</sub> |
| [`robot_agent/core/options/registry.py`](../../robot_agent/core/options/registry.py#L40-L50) | 40-50 | nạp option theo tên<br><sub>*loads options by name*</sub> |
| [`robot_agent/app_factory.py`](../../robot_agent/app_factory.py#L139-L142) | 139-142 | gắn router api<br><sub>*mounts the api routers*</sub> |
| [`docs/rules.md`](../rules.md#L1-L10) | 1-155 | đủ chữ mười sáu luật<br><sub>*full text of the sixteen rules*</sub> |
| [`tools/start_demo.py`](tools/start_demo.py#L1-L48) | 1-48 | demo đếm import<br><sub>*the import-count demo*</sub> |

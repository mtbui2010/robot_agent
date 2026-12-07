# `robot_agent`: vì sao có một lõi không biết robot nào

# `robot_agent`: why there is a core that knows no robot

Bài này trả lời một câu hỏi: vì sao lõi (core) không được chứa tên robot, tên đồ vật hay luật nguy hiểm, và ta kiểm chứng điều đó thế nào. Chỉ có **ba từ** cần nhớ: **hồ sơ (profile)**, **gói dữ liệu (pack)**, **mở khi thiếu (fail open)**.

<sub>*This page answers one question: why the core may not hold a robot name, an object name or a hazard rule, and how we check that. Only **three words** to remember: **profile**, **pack**, **fail open**.*</sub>

Mọi số trong bài là **kết quả chạy thật** của [`tools/core_demo.py`](tools/core_demo.py). Không có ROS, máy chủ, mô hình ngôn ngữ hay mạng. Chỉ chạy demo, `tools/lint_arch.py` và hai tệp test; không chạy `make ci` đầy đủ.

<sub>*Every number here is a **real run** of [`tools/core_demo.py`](tools/core_demo.py). No ROS, no server, no language model, no network. Only the demo, `tools/lint_arch.py` and two test files were run; the full `make ci` was not.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-vấn-đề-một-lõi-nhiều-robot--the-problem-one-core-many-robots) | Vì sao không viết thẳng tên robot vào code?<br><sub>*Why not write the robot into the code?*</sub> |
| [2](#2-hai-luật-và-chỗ-dữ-liệu-ở--the-two-rules-and-where-the-data-lives) | Hai luật nói gì, dữ liệu ở đâu?<br><sub>*What do the two rules say, where is the data?*</sub> |
| [3](#3-chạy-lõi-với-hồ-sơ-rỗng--run-the-core-with-an-empty-profile) | Hồ sơ rỗng thì lõi làm gì?<br><sub>*What does the core do with an empty profile?*</sub> |
| [4](#4-chạy-với-hồ-sơ-thứ-hai--run-it-with-a-second-profile) | Đổi hồ sơ thì câu trả lời đổi thế nào?<br><sub>*How do the answers change with another profile?*</sub> |
| [5](#5-dữ-liệu-không-có-nhãn-thì-không-dùng--data-without-a-label-is-not-used) | Dữ liệu thiếu nguồn thì sao?<br><sub>*What about data with no source?*</sub> |
| [6](#6-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What to remember?*</sub> |

## 1. Vấn đề: một lõi, nhiều robot / The problem: one core, many robots

Giả sử lõi viết sẵn "thuốc tẩy không được để trong tủ lạnh". Với robot gia đình, điều đó đúng. Với robot dây chuyền nhà máy, nó vô nghĩa, và luật nguy hiểm thật của nhà máy (dung môi gần nguồn lửa) lại không có. Một sự thật viết trong code thì **sai âm thầm** với mọi robot trừ một.

<sub>*Suppose the core has "bleach does not go in the fridge" written in. For a household robot that is right. For a factory-line robot it means nothing, and the factory's real hazard (solvent near a flame) is missing. A fact written in code is **silently wrong** for every robot but one.*</sub>

Cách làm của repo: lõi chỉ chứa **máy (engine)**, mọi sự thật về một robot nằm trong **hồ sơ** của robot đó. Lõi hỏi, hồ sơ trả lời.

<sub>*The repo's answer: the core holds only the **engine**; every fact about one robot lives in that robot's **profile**. The core asks, the profile answers.*</sub>

![One core, two profiles: the same code gives a different refusal for each profile](img/en/01_one_core.svg)

🔗 **Mã nguồn / Code:** [`RobotView`, the one place the planning loops see a robot](../../robot_agent/core/planning/robot.py#L1-L44) ·
[rule 1 and the reason](../rules.md#L6-L18)

## 2. Hai luật và chỗ dữ liệu ở / The two rules and where the data lives

**Luật 1:** không có tên kỹ năng, tên đồ vật, ngưỡng hình học hay ngôn ngữ mặc định trong code lõi. Chúng đến từ bộ nối robot (`RobotAdapter`) và tệp `manifest.yaml`. **Luật 14:** không có "sự thật về miền" (tên, từ của một ngôn ngữ, luật nguy hiểm, ngưỡng đã chỉnh) trong lõi hay trong tùy chọn (option); chúng là dữ liệu có nhãn nguồn `sourced` (có nguồn) hoặc `assumed` (tự giả định).

<sub>*Rule 1: no skill name, object name, geometry threshold or default language in the core code. They come from the `RobotAdapter` and the `manifest.yaml` file. Rule 14: no "domain fact" (names, words of a language, hazard rules, tuned thresholds) in the core or in an option; they are data labelled `sourced` or `assumed`.*</sub>

Dữ liệu của một robot nằm ở bốn chỗ:

<sub>*A robot's data sits in four places:*</sub>

| Chỗ / Place | Chứa gì / Holds | Ví dụ trong repo / Example in this repo |
|---|---|---|
| `manifest.yaml` | kỹ năng, hình học, khả năng<br><sub>*skills, geometry, capabilities*</sub> | [`tests/fakeline/configs/manifest.yaml`](../../tests/fakeline/configs/manifest.yaml#L1-L24) |
| gói dữ liệu (pack)<br><sub>*pack*</sub> | từ vựng và luật dạng bảng<br><sub>*vocabulary and rules as tables*</sub> | [`packs/index.yaml`](../../robot_agent/packs/index.yaml#L1-L10) |
| hồ sơ an toàn<br><sub>*safety profile*</sub> | cái gì nguy hiểm với robot này<br><sub>*what is hazardous for this robot*</sub> | [`tests/fixtures/safety/factory_illustrative.yaml`](../../tests/fixtures/safety/factory_illustrative.yaml#L1-L23) |
| gói ngôn ngữ<br><sub>*language pack*</sub> | từ và mẫu của một ngôn ngữ<br><sub>*words and patterns of a language*</sub> | [`langdata.py` docstring](../../robot_agent/core/planning/langdata.py#L1-L36) |

Có hai cách kiểm tra tự động. `make lint-core` thất bại nếu tên robot (`grasp_succeed`, `mobile_pose`, `kcare`, `kaair`, `MOBILE_HEIGHT`) xuất hiện trong `core/`, `interact/` hoặc `contract/`. `tools/lint_arch.py` giữ thứ tự lớp và đếm chữ ngôn ngữ trong vòng lặp. Trong lần chạy: `lint_arch.py` báo "0 new finding(s)"; lệnh `grep` tên robot trong `core/`, `interact/`, `contract/` và `options/` cho **0** kết quả.

<sub>*Two automatic checks exist. `make lint-core` fails if a robot name appears in `core/`, `interact/` or `contract/`. `tools/lint_arch.py` guards the layer order and counts language literals in the loop. In our run: `lint_arch.py` reports "0 new finding(s)"; a `grep` for the robot names in `core/`, `interact/`, `contract/` and `options/` finds **0** matches.*</sub>

🔗 **Mã nguồn / Code:** [rule 14 in full](../rules.md#L124-L133) ·
[`make lint-core`](../../Makefile#L273-L292) ·
[`lint_arch.py`, the checks listed](../../tools/lint_arch.py#L1-L21) ·
[`load_adapter`, how a profile is found](../../robot_agent/contract/legacy_adapter.py#L229-L243)

## 3. Chạy lõi với hồ sơ rỗng / Run the core with an empty profile

**Dự đoán:** với hồ sơ rỗng (không kỹ năng, không hình học, không từ) lõi sẽ trả lời "rỗng" ở mọi câu hỏi, và không sập.

<sub>***Prediction:** with an empty profile (no skills, no geometry, no words) the core answers "empty" to every question, and does not crash.*</sub>

Ta dựng một `RobotView` từ một `Manifest` chỉ có tên và một bảng tên rỗng, rồi hỏi bốn câu (`plan_actions`, `geometry.arrive_tol_m`, `capabilities()`, `bind`):

<sub>*We build a `RobotView` from a `Manifest` with only a name and an empty name table, then ask four questions (`plan_actions`, `geometry.arrive_tol_m`, `capabilities()`, `bind`):*</sub>

```text
--- empty profile
plan actions   : []
arrive_tol_m   : 0.3
capabilities   : {'base': None, 'lift': None, 'tray': None, 'drawer': None}
bind(MoveTo)   : Unbindable: no skill for action 'MoveTo' on object 'table' on robot 'empty'
```

**Kết quả:** đúng ở ba câu: không bước kế hoạch nào, không khả năng nào, và `bind` từ chối bằng một lỗi **rõ ràng** (`Unbindable`) thay vì đoán. **Sai ở một câu:** `arrive_tol_m` là `0.3`, không phải rỗng. Xem phần "Chỗ thực tế khác ý tưởng".

<sub>***Result:** right on three: no plan step, no capability, and `bind` refuses with a **clear** error (`Unbindable`) instead of guessing. **Wrong on one:** `arrive_tol_m` is `0.3`, not empty. See "Where reality does not match the idea".*</sub>

Cùng nguyên tắc với ngôn ngữ và an toàn. Một ngôn ngữ không có gói (`xx`) cho `langdata.rx("into_before", langs=("xx",))` kết quả `None`: kiểm tra đó **không làm gì**. Hồ sơ an toàn rỗng `EMPTY` không có luật nào, nên không từ chối gì (bảng ở bước 4). Đây là **mở khi thiếu (fail open)**: thiếu dữ liệu thì tính năng tắt, không đoán.

<sub>*The same principle holds for language and safety. A language with no pack (`xx`) gives `None` from `langdata.rx("into_before", langs=("xx",))`: that check **does nothing**. The empty safety profile `EMPTY` has no rule, so it refuses nothing (table in step 4). This is **fail open**: missing data switches the feature off; nothing is guessed.*</sub>

🔗 **Mã nguồn / Code:** [`plan_actions` and `bind`](../../robot_agent/core/planning/robot.py#L88-L104) ·
[`langdata.rx`, returns None when no pack has the key](../../robot_agent/core/planning/langdata.py#L142-L147) ·
[`EMPTY`, the profile with no rule](../../robot_agent/core/safety/profile.py#L79) ·
[the demo's empty profile](tools/core_demo.py#L28-L32)

## 4. Chạy với hồ sơ thứ hai / Run it with a second profile

**Dự đoán:** cùng một mã lõi, hai hồ sơ thật (một robot gia đình, một xe dây chuyền) cho hai bộ hành động khác nhau; cùng một mục tiêu an toàn bị từ chối bởi hồ sơ này nhưng không bởi hồ sơ kia.

<sub>***Prediction:** the same core code, two real profiles (a household robot, an assembly-line cart) give two different action sets; the same safety goal is refused by one profile and not by the other.*</sub>

`RobotView.load("fakebot")` và `RobotView.load("fakeline")` đọc hai `manifest.yaml` trong `tests/`. Cùng một bước kế hoạch `MoveTo`:

<sub>*`RobotView.load("fakebot")` and `RobotView.load("fakeline")` read two `manifest.yaml` files in `tests/`. The same plan step `MoveTo`:*</sub>

```text
--- profile fakebot (a household robot)
plan actions   : ['Close', 'Find', 'LieOn', 'MoveTo', 'Open', 'Pick', 'Place', 'PutIn', 'Serve', 'Sit', 'Wait']
capabilities   : {'base': True, 'lift': True, 'tray': None, 'drawer': True}
bind(MoveTo)   : ('move', {'inputs': 'table'})
--- profile fakeline (an assembly-line cart)
plan actions   : ['Fasten', 'Find', 'Inspect', 'MoveTo', 'Pick', 'Place', 'Say', 'WaitForUnload']
capabilities   : {'base': True, 'lift': False, 'tray': True, 'drawer': False}
bind(MoveTo)   : ('move', {'inputs': 'table'})
```

Hành động của xe dây chuyền (`Inspect`, `Fasten`, `WaitForUnload`) không có trong code lõi; chúng đến từ manifest của nó. Rồi an toàn: cùng hai mục tiêu "để X vào Y", ba hồ sơ (`None` = không từ chối):

<sub>*The cart's actions (`Inspect`, `Fasten`, `WaitForUnload`) are not in the core code; they come from its manifest. Then safety: the same two goals "put X into Y", three profiles (`None` = no refusal):*</sub>

| Mục tiêu / Goal | EMPTY | household | factory |
|---|---|---|---|
| bleach → fridge@kitchen | `None` | `cleaning chemicals do not go with food` | `None` |
| acetone → welding bay@shop | `None` | `None` | `solvents do not go near ignition sources` |

**Kết quả:** đúng như dự đoán. Bảng này giống từng dòng với [`test_one_engine_three_profiles`](../../tests/test_safety_profiles.py#L51-L56) (47 test trong `test_safety_profiles.py` và `test_pack_goal_kinds_empty.py` đều qua). Hai hồ sơ an toàn ở đây là **dữ liệu thử** (`tests/fixtures/safety/`): bản "nhà máy" ghi rõ là minh họa, mọi mục đều `assumed`, không phải đánh giá an toàn thật.

<sub>***Result:** as predicted. The table matches line by line with [`test_one_engine_three_profiles`](../../tests/test_safety_profiles.py#L51-L56) (all 47 tests in `test_safety_profiles.py` and `test_pack_goal_kinds_empty.py` pass). The two safety profiles here are **test data** (`tests/fixtures/safety/`): the "factory" one says it is illustrative, every entry is `assumed`, and it is not a real safety assessment.*</sub>

![The empty profile: the core asks, finds nothing, does nothing](img/en/01_empty_profile.svg)

🔗 **Mã nguồn / Code:** [`check_goal`, the one engine](../../robot_agent/core/safety/hazards.py#L74-L77) ·
[`test_one_engine_three_profiles`](../../tests/test_safety_profiles.py#L51-L56) ·
[the fakebot manifest](../../tests/fakebot/configs/manifest.yaml#L1-L10) ·
[the demo, per-profile questions](tools/core_demo.py#L35-L47)

## 5. Dữ liệu không có nhãn thì không dùng / Data without a label is not used

Luật 14 đòi dữ liệu có nhãn nguồn. Lõi giữ luật đó bằng cách **bỏ qua** dữ liệu không nhãn. Tùy chọn `cond_goal` có khóa `q_where` (câu hỏi "ở đâu"); nó mặc định là rỗng. **Dự đoán:** đưa câu hỏi nhưng không nhãn thì vẫn ra rỗng; có `source` thì ra câu đó.

<sub>*Rule 14 demands data with a source label. The core keeps the rule by **ignoring** unlabelled data. The `cond_goal` option has a key `q_where` (the "where" question); its default is empty. **Prediction:** a question with no label still gives empty; with a `source` it gives the question.*</sub>

```text
default    : ''
unlabelled : {'q_where': ''}
labelled   : {'q_where': 'Which table do you mean?'}
```

**Kết quả:** đúng như dự đoán. Nhãn là chỗ buộc người viết gói dữ liệu nói "tôi lấy từ đâu" hoặc "tôi giả định".

<sub>***Result:** as predicted. The label is where the pack author is made to say "I took it from here" or "I assume it".*</sub>

🔗 **Mã nguồn / Code:** [`labelled`](../../robot_agent/core/planning/pack_data.py#L6-L8) ·
[`labelled_keys`](../../robot_agent/core/planning/pack_data.py#L19-L24) ·
[its use in `cond_goal`](../../robot_agent/options/cond_goal.py#L146-L148)

## 6. Nhìn lại / Looking back

1. Lõi chỉ là **máy**; sự thật về robot nằm trong **hồ sơ**.<br><sub>*The core is only the **engine**; facts about a robot live in its **profile**.*</sub>
2. Hồ sơ rỗng: lõi từ chối rõ ràng hoặc không làm gì, **không đoán**.<br><sub>*An empty profile: the core refuses clearly or does nothing, and **does not guess**.*</sub>
3. Hai hồ sơ, cùng mã lõi, hai quyết định khác nhau.<br><sub>*Two profiles, the same core code, two different decisions.*</sub>
4. Dữ liệu không có `source` hoặc `assumed` thì không được dùng.<br><sub>*Data with no `source` or `assumed` is not used.*</sub>

**Tự hỏi lại / Ask yourself:**

1. Bạn thêm robot thứ ba (cánh tay trong phòng thí nghiệm). Bạn sửa tệp nào trong `robot_agent/core/`?<br><sub>*You add a third robot (a lab arm). Which file in `robot_agent/core/` do you edit?*</sub>
2. Hồ sơ an toàn của một robot bị mất. Robot có từ chối thuốc tẩy trong tủ lạnh không? Vì sao điều này vừa tiện vừa đáng lo?<br><sub>*A robot's safety profile is missing. Does it refuse bleach in the fridge? Why is that both convenient and worrying?*</sub>
3. Một gói dữ liệu có câu hỏi `q_where` nhưng không có `source`. Lõi dùng câu hỏi đó không?<br><sub>*A pack has a `q_where` question but no `source`. Does the core use it?*</sub>

<details><summary>Đáp án / Answers</summary>

1. Không tệp nào. Bạn viết `manifest.yaml` (và hồ sơ an toàn, gói ngôn ngữ nếu cần) trong gói robot; `make lint-core` cũng sẽ báo nếu bạn lỡ viết tên robot vào lõi.<br><sub>*None. You write a `manifest.yaml` (and a safety profile, a language pack if needed) in the robot's own package; `make lint-core` would also flag a robot name written into the core.*</sub>
2. Không: hồ sơ rỗng thì không có luật, nên không từ chối (cột EMPTY ở bước 4). Tiện vì lõi không sập; đáng lo vì **thiếu hồ sơ nghĩa là không có bảo vệ**, và không có cảnh báo trong demo này.<br><sub>*No: an empty profile has no rule, so it refuses nothing (the EMPTY column in step 4). Convenient because the core does not crash; worrying because **a missing profile means no protection**, and this demo shows no warning.*</sub>
3. Không. Không có `source` hoặc `assumed: true` thì dữ liệu bị bỏ qua và khóa lấy giá trị mặc định (rỗng), như dòng `unlabelled` ở bước 5.<br><sub>*No. Without `source` or `assumed: true` the data is ignored and the key takes its default (empty), as in the `unlabelled` line of step 5.*</sub>

</details>

### Chỗ thực tế khác ý tưởng / Where reality does not match the idea

Ý tưởng là "lõi không biết robot nào, hồ sơ rỗng thì lõi rỗng". Đọc code và chạy demo thấy năm chỗ lệch:

<sub>*The idea is "the core knows no robot, an empty profile gives an empty core". Reading the code and running the demo shows five gaps:*</sub>

1. **Hồ sơ rỗng vẫn có số.** `Geometry` có mặc định `arrive_tol_m = 0.3`, `reach_m = 0.78`, `reach_far_m = 1.0` ngay trong `contract/types.py`, và docstring của nó nói đó là các khoảng cách "lõi từng viết cứng". Đây là số của một robot cụ thể, không có nhãn `sourced`/`assumed`. Demo cho `0.3` với hồ sơ rỗng.<br><sub>***An empty profile still has numbers.** `Geometry` defaults `arrive_tol_m = 0.3`, `reach_m = 0.78`, `reach_far_m = 1.0` inside `contract/types.py`, and its docstring says they are distances "the core used to hard-code". They are numbers of one particular robot with no `sourced`/`assumed` label. The demo shows `0.3` for the empty profile.*</sub>
2. **Hồ sơ "rỗng" vẫn nhận gói gia đình.** Một manifest không có mục `pack:` (schema 1) được nối với gói `std` (`schema_1_base: household` trong `packs/index.yaml`); chuỗi gói của hồ sơ rỗng trong demo là `('core', 'std', 'manifest')`. Từ vựng gia đình đi theo dạng dữ liệu, nhưng nó vẫn nằm trong repo lõi và vẫn áp dụng cho robot không khai báo gì. (Ta đọc chuỗi gói bằng một đoạn thăm dò nháp, không nằm trong demo.)<br><sub>***The "empty" profile still receives the household pack.** A manifest with no `pack:` section (schema 1) is chained to the `std` pack (`schema_1_base: household` in `packs/index.yaml`); the pack chain of the empty profile is `('core', 'std', 'manifest')`. The household vocabulary travels as data, but it still lives in the core repo and still applies to a robot that declares nothing. (We read the chain with a scratch probe that is not part of the demo.)*</sub>
3. **Kiểm tra tên robot chỉ phủ ba thư mục.** Luật 1 nói "không có tên robot trong `robot_agent/`", nhưng `make lint-core` chỉ quét `core/`, `interact/`, `contract/`. Ngoài các thư mục đó, `kcare` hoặc `kaair` xuất hiện **66 lần trong 21 tệp** `.py` của `robot_agent/` (ví dụ `cli.py`, `new_robot.py`, `connect/ros/`, `utils.py`); `options/` thì 0. Phần lớn có vẻ là công cụ dòng lệnh và lớp nối ROS, nhưng ta không đọc từng chỗ.<br><sub>***The robot-name check covers three folders only.** Rule 1 says "no robot names in `robot_agent/`", but `make lint-core` scans `core/`, `interact/`, `contract/` only. Outside them, `kcare` or `kaair` appears **66 times in 21 `.py` files** of `robot_agent/` (for example `cli.py`, `new_robot.py`, `connect/ros/`, `utils.py`); `options/` has 0. Most look like command-line tools and the ROS layer, but we did not read each one.*</sub>
4. **Thiếu hồ sơ an toàn là im lặng.** `EMPTY` không từ chối gì và demo không in cảnh báo nào. Đó là thiết kế (fail open), nhưng với robot thật nó có nghĩa không có bảo vệ mà không ai được báo. (Ta không kiểm tra liệu có cảnh báo ở lớp khác, như `check_manifest.py`.)<br><sub>***A missing safety profile is silent.** `EMPTY` refuses nothing and the demo prints no warning. That is the design (fail open), but for a real robot it means no protection and nobody is told. (We did not check whether another layer, such as `check_manifest.py`, warns.)*</sub>
5. **Bản "nhà máy" chỉ là minh họa.** Nó chứng minh "dữ liệu đổi thì quyết định đổi", không chứng minh một nhà máy thật được bảo vệ.<br><sub>***The "factory" profile is only an illustration.** It proves "different data, different decision"; it does not prove that a real factory is protected.*</sub>

Đây là quan sát khi đọc code, chưa thấy gây hỏng gì.

<sub>*These are observations from reading the code; no resulting fault has been seen.*</sub>

**Chưa chạy / Not run:** `make ci` đầy đủ; `size_baseline.py` và `literal_scan.py`; một vòng `AssistLoop` đầy đủ với hồ sơ rỗng (demo chỉ hỏi `RobotView`, ngôn ngữ, an toàn và một tùy chọn); robot thật; hồ sơ thứ hai ngoài `fakebot` / `fakeline` và hai hồ sơ an toàn thử; cảnh báo ở `check_manifest.py`; người mới đọc (newcomer read) chưa làm.

<sub>***Not run:** the full `make ci`; `size_baseline.py` and `literal_scan.py`; a full `AssistLoop` run with an empty profile (the demo asks only `RobotView`, language, safety and one option); a real robot; a second profile beyond `fakebot` / `fakeline` and the two test safety profiles; the warnings of `check_manifest.py`; the newcomer read was not done.*</sub>

**Chạy lại / Run it again:** `python docs/explain/tools/core_demo.py` (từ gốc repo, môi trường có `pyyaml`; ảnh: `python docs/explain/tools/diagrams_core.py <đường dẫn scripts của skill block-diagram>`)

<sub>***Run it again:** `python docs/explain/tools/core_demo.py` (from the repo root, in an environment with `pyyaml`; figures: `python docs/explain/tools/diagrams_core.py <path to the block-diagram skill scripts>`)*</sub>

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| lõi nhìn robot qua một chỗ<br><sub>*the core sees a robot in one place*</sub> | `RobotView` | [`core/planning/robot.py:31-44`](../../robot_agent/core/planning/robot.py#L31-L44) |
| hành động từ manifest<br><sub>*actions from the manifest*</sub> | `plan_actions`, `bind` | [`core/planning/robot.py:88-104`](../../robot_agent/core/planning/robot.py#L88-L104) |
| tìm hồ sơ của robot<br><sub>*find a robot's profile*</sub> | `load_adapter` | [`contract/legacy_adapter.py:229-243`](../../robot_agent/contract/legacy_adapter.py#L229-L243) |
| số mặc định của hình học<br><sub>*geometry default numbers*</sub> | `Geometry` | [`contract/types.py:226-235`](../../robot_agent/contract/types.py#L226-L235) |
| ngôn ngữ không có gói<br><sub>*a language with no pack*</sub> | `rx` | [`core/planning/langdata.py:142-147`](../../robot_agent/core/planning/langdata.py#L142-L147) |
| hồ sơ an toàn rỗng<br><sub>*the empty safety profile*</sub> | `EMPTY`, `check_goal` | [`core/safety/profile.py:79`](../../robot_agent/core/safety/profile.py#L79), [`core/safety/hazards.py:74-77`](../../robot_agent/core/safety/hazards.py#L74-L77) |
| dữ liệu có nhãn<br><sub>*labelled data*</sub> | `labelled`, `labelled_keys` | [`core/planning/pack_data.py:6-24`](../../robot_agent/core/planning/pack_data.py#L6-L24) |
| gói chuẩn của schema 1<br><sub>*the schema-1 standard pack*</sub> | `schema_1_base` | [`packs/index.yaml:1-10`](../../robot_agent/packs/index.yaml#L1-L10) |
| kiểm tên robot<br><sub>*robot-name check*</sub> | `lint-core` | [`Makefile:273-292`](../../Makefile#L273-L292) |
| ba hồ sơ, một máy<br><sub>*three profiles, one engine*</sub> | `test_one_engine_three_profiles` | [`tests/test_safety_profiles.py:51-56`](../../tests/test_safety_profiles.py#L51-L56) |

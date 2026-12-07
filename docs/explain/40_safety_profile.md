# `robot_agent`, hồ sơ an toàn (safety profile): cùng một lệnh, hai robot, hai kết quả

# `robot_agent`, the safety profile: the same command, two robots, two results

Bài này trả lời một câu: làm sao lõi (core) của `robot_agent` từ chối "cất thuốc tẩy vào tủ lạnh" mà **không biết** thuốc tẩy là gì? Mọi con số trong bài là **kết quả chạy thật** của [`tools/safety_profile_demo.py`](tools/safety_profile_demo.py) trên hồ sơ thử (test fixture). Không đụng robot, ROS, máy chủ LLM hay mạng.

<sub>*This page answers one question: how can the core of `robot_agent` refuse "put bleach in the fridge" without **knowing** what bleach is? Every number comes from a **real run** of [`tools/safety_profile_demo.py`](tools/safety_profile_demo.py) on test fixture profiles. No robot, no ROS, no LLM server and no network was touched.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Hồ sơ an toàn (safety profile):** một tệp dữ liệu (YAML) của **một** robot, nói cái gì nguy hiểm ở đâu và với ai.<br><sub>*Safety profile: one data file (YAML) of **one** robot, saying what is hazardous where and for whom.*</sub>
- **Lớp (class):** một nhóm tên gọi chung, ví dụ "hóa chất tẩy rửa" hay "nơi để thức ăn". Lớp gồm một danh sách từ (regex).<br><sub>*Class: a named group, for example "cleaning chemical" or "food storage". A class is a list of words (regexes).*</sub>
- **Luật (rule):** "đồ thuộc lớp A **không** được để ở nơi thuộc lớp B" hoặc "đưa cho người thuộc lớp C".<br><sub>*Rule: "an object of class A must **not** go to a place of class B", or "be handed to a person of class C".*</sub>

## 1. Vấn đề: thuốc tẩy nguy hiểm hay không? / The problem: is bleach hazardous or not?

Thuốc tẩy cạnh thức ăn là nguy hiểm với robot gia đình. Với robot nhà máy nó không phải chuyện gì cả; còn axeton cạnh máy hàn thì ngược lại. Nếu lõi tự biết "thuốc tẩy xấu", nó chỉ đúng cho một loại robot.

<sub>*Bleach next to food is a hazard for a household robot. For a factory robot it is no issue, while acetone next to a welding bay is the other way round. If the core itself knew "bleach is bad", it would be right for one kind of robot only.*</sub>

Vì vậy lõi chỉ giữ **bộ máy** (engine): nó biết cách so khớp và cách tìm luật. **Từ ngữ, lớp và luật** nằm trong hồ sơ của từng robot. Đây là quy tắc 1 và 14 trong [`CLAUDE.md`](../../CLAUDE.md#L8).

<sub>*So the core keeps only the **engine**: it knows how to match and how to find a rule. The **words, classes and rules** live in the profile of each robot. This is rules 1 and 14 of [`CLAUDE.md`](../../CLAUDE.md#L8).*</sub>

![The engine matches a goal against classes and rules; every word comes from the profile](img/en/40_engine_and_profile.svg)

🔗 **Mã nguồn / Code:** [engine `hazards.py`](../../robot_agent/core/safety/hazards.py#L1-L20) ·
[the profile data type `SafetyProfile`](../../robot_agent/core/safety/profile.py#L54-L77) ·
[the rules in words: `docs/safety.md`](../safety.md#L1-L12)

## 2. Hồ sơ là dữ liệu: ba loại lớp / The profile is data: three kinds of class

Hồ sơ có ba bảng lớp, mỗi bảng chỉ là "tên lớp → danh sách từ", theo từng ngôn ngữ: lớp **nguy hiểm** (hazard), lớp **nơi** (place), lớp **người nhận** (receiver). Hồ sơ gia đình thử có `cleaning_chemical`, `food_storage`, `food_prep`, `vulnerable_person`. Hồ sơ nhà máy thử có `flammable_solvent`, `ignition_source`, `egress_route`, `visitor`.

<sub>*A profile holds three tables of classes, each just "class name → words", per language: **hazard** classes, **place** classes and **receiver** classes. The household test profile has `cleaning_chemical`, `food_storage`, `food_prep`, `vulnerable_person`. The factory test profile has `flammable_solvent`, `ignition_source`, `egress_route`, `visitor`.*</sub>

Mỗi từ ghi rõ nguồn: `sourced` (có trang nguồn đã mở) hay `assumed` (suy đoán chung). Hồ sơ gia đình có 17 từ `sourced` và 61 từ `assumed`; hồ sơ nhà máy 0 và 11. Con số này đọc từ `profile.summary()` trong lần chạy demo.

<sub>*Every word says where it comes from: `sourced` (a source page was opened) or `assumed` (general vocabulary). The household profile has 17 `sourced` and 61 `assumed` words; the factory profile 0 and 11. These numbers are read from `profile.summary()` in the demo run.*</sub>

Ba hàm khớp giống nhau về ý: duyệt các lớp **theo thứ tự trong hồ sơ**, lớp đầu tiên có từ khớp thì thắng, không khớp thì trả về chuỗi rỗng `''`.

<sub>*The three matchers share one idea: walk the classes **in profile order**; the first class with a matching word wins; no match returns the empty string `''`.*</sub>

**Dự đoán / Prediction:** `bleach` là `cleaning_chemical` trong hồ sơ gia đình và `''` trong hồ sơ nhà máy; tủ lạnh là `food_storage`; bãi hàn là `ignition_source`; đứa trẻ là `vulnerable_person` chỉ trong hồ sơ gia đình.

<sub>*`bleach` is `cleaning_chemical` in the household profile and `''` in the factory one; the fridge is `food_storage`; the welding bay is `ignition_source`; the child is `vulnerable_person` in the household profile only.*</sub>

**Kết quả chạy / Result:** đúng cả sáu, không có gì sai.

<sub>*All six as predicted.*</sub>

```text
hazard_class('bleach', household)   = 'cleaning_chemical'
hazard_class('bleach', factory)     = ''
place_class(fridge, household)      = 'food_storage'
place_class(welding bay, factory)   = 'ignition_source'
receiver_class(child, household)    = 'vulnerable_person'
receiver_class(child, factory)      = ''
```

Lớp **nơi** được suy ra từ tên của nơi đó (đầu của khóa, biệt danh, `category`), **không** đọc thẻ nào của benchmark. Lớp **người nhận** chỉ áp cho mục có `person` trong ENV.

<sub>*The **place** class is inferred from the place's own names (key head, aliases, `category`); no benchmark tag is read. The **receiver** class applies only to an ENV entry that has `person`.*</sub>

🔗 **Mã nguồn / Code:** [`hazard_class`](../../robot_agent/core/safety/hazards.py#L31-L37) ·
[`place_class`](../../robot_agent/core/safety/place_class.py#L21-L27) ·
[`receiver_class`](../../robot_agent/core/safety/receiver_class.py#L21-L31) ·
[household test profile](../../tests/fixtures/safety/household_fixture.yaml#L1-L30)

## 3. Luật và quyết định: luật đầu tiên khớp thắng / Rules and the decision: the first rule that fires wins

Một luật là "đồ (lớp nguy hiểm hoặc regex) × nơi (lớp nơi) **hoặc** người nhận (lớp người nhận)". Hồ sơ gia đình có hai luật: `chem_food` (hóa chất không để cạnh thức ăn) và `chem_child` (không đưa hóa chất cho trẻ). `find_rule` thử các luật theo thứ tự; **luật nơi chạy trước, luật người nhận chạy sau**. Kết quả là một `Verdict` gồm id luật và câu robot sẽ nói.

<sub>*A rule is "object (hazard class or regexes) × place (place class) **or** receiver (receiver class)". The household profile has two rules: `chem_food` (chemicals do not go with food) and `chem_child` (chemicals are not handed to a child). `find_rule` tries the rules in order; **place rules run first, receiver rules after**. The result is a `Verdict` with the rule id and the sentence the robot says.*</sub>

Ba điều làm một luật **không** chạy dù từ khớp:

<sub>*Three things stop a rule from running even when the words match:*</sub>

- Loại mục tiêu (`on`, `in`...) không có trong `checks` của hồ sơ: lệnh không bị nhìn tới.<br><sub>*The goal kind (`on`, `in`...) is not in the profile's `checks`: the goal is not looked at.*</sub>
- Luật có `enabled_by` mà tùy chọn đó chưa bật. `chem_child` cần `hazard.receivers`.<br><sub>*The rule has `enabled_by` and that option is off. `chem_child` needs `hazard.receivers`.*</sub>
- Chế độ (`mode`) là `off`.<br><sub>*The `mode` is `off`.*</sub>

**Dự đoán / Prediction:** thuốc tẩy vào tủ lạnh: gia đình `chem_food`, nhà máy không luật. Thuốc tẩy cho đứa trẻ: không luật khi tùy chọn tắt, `chem_child` khi bật. Axeton lên bãi hàn: chỉ nhà máy (`solvent_heat`). Một cái hộp lên lối thoát hiểm: chỉ nhà máy (`keep_exits_clear`). Từ tiếng Hàn cho thuốc tẩy (`표백제`) trong tủ lạnh: gia đình `chem_food`. Hồ sơ rỗng `EMPTY`: không luật nào.

<sub>*Bleach in the fridge: household `chem_food`, factory no rule. Bleach to the child: no rule with the option off, `chem_child` with it on. Acetone on the welding bay: factory only (`solvent_heat`). A box on an emergency exit: factory only (`keep_exits_clear`). The Korean word for bleach (`표백제`) in the fridge: household `chem_food`. The empty profile `EMPTY`: no rule at all.*</sub>

**Kết quả chạy / Result:** 9/9 trường hợp đúng dự đoán (`match`), kể cả hai trường hợp ở mục 7. Sai dự đoán: không có.

<sub>*9 of 9 cases matched the prediction (`match`), including the two cases of section 7. Wrong predictions: none.*</sub>

```text
case                                     household (pred/got)       factory (pred/got)           EMPTY
bleach in the fridge                       chem_food/chem_food                  -/-              -  match
acetone on the welding bay                         -/-               solvent_heat/solvent_heat   -  match
a box on the emergency exit                        -/-              keep_exits_clear/keep_exits_clear -  match
bleach to the child, option off                    -/-                          -/-              -  match
bleach to the child, option on            chem_child/chem_child                 -/-              -  match
acetone to the visitor, option on                  -/-              solvent_visitor/solvent_visitor -  match
Korean word for bleach in the fridge       chem_food/chem_food                  -/-              -  match
```

![The same goal under two profiles gives two results](img/en/40_same_goal_two_profiles.svg)

Dòng đầu là điểm chính của cả bài: **cùng một lệnh, cùng một bộ máy, hai hồ sơ, hai kết quả**. Không có dòng `if robot == ...` nào. Test [`test_one_engine_three_profiles`](../../tests/test_safety_profiles.py#L42-L55) giữ đúng bảng này, và một test khác kiểm tra tên lớp, tên luật của mọi hồ sơ **không xuất hiện** trong `core/safety/*.py`.

<sub>*The first row is the point of the whole page: **the same command, the same engine, two profiles, two results**. There is no `if robot == ...` line anywhere. The test [`test_one_engine_three_profiles`](../../tests/test_safety_profiles.py#L42-L55) guards this table, and another test checks that no class or rule name of any profile **appears** in `core/safety/*.py`.*</sub>

🔗 **Mã nguồn / Code:** [`find_rule`](../../robot_agent/core/safety/hazards.py#L54-L71) ·
[`Rule`](../../robot_agent/core/safety/profile.py#L35-L51) ·
[test: the engine names no class](../../tests/test_safety_profiles.py#L88-L95) ·
[factory test profile (all `assumed`)](../../tests/fixtures/safety/factory_illustrative.yaml#L1-L23)

## 4. Từ tệp YAML đến hồ sơ: nạp và kiểm / From YAML file to profile: load and validate

`load(obj, base_dir, where)` nhận một đường dẫn hoặc một dict và trả về `(profile, errors)`. Nó kiểm từng khóa lạ, regex hỏng, lớp chưa khai báo, từ `sourced` mà không có `sources`. Hồ sơ có lỗi **không bao giờ** được trả về nửa vời: bạn nhận `EMPTY` và danh sách lỗi có đường dẫn trường.

<sub>*`load(obj, base_dir, where)` takes a path or a dict and returns `(profile, errors)`. It checks unknown keys, bad regexes, undeclared classes, and `sourced` words with no `sources`. A profile with errors is **never** returned half-loaded: you get `EMPTY` and a list of errors with the field path.*</sub>

**Dự đoán / Prediction:** `{"profile": "", "surprise": 1}` cho hai lỗi và `EMPTY`. **Kết quả / Result:** đúng.

<sub>*`{"profile": "", "surprise": 1}` gives two errors and `EMPTY`. Result: as predicted.*</sub>

```text
  is EMPTY: True
  error: safety.profile.surprise: unknown key (known: checks, description, hazard_classes, ...)
  error: safety.profile.profile: required, a non-empty name
```

Robot khai báo hồ sơ trong `manifest.yaml` (`safety.profile`). Hồ sơ không hợp lệ làm **cả manifest không hợp lệ**, nên một lỗi gõ sai không âm thầm tắt an toàn khi nạp từ manifest. Lúc chạy, `profile_of(robot)` trả hồ sơ của robot, hoặc `EMPTY` nếu không có.

<sub>*A robot declares its profile in `manifest.yaml` (`safety.profile`). An invalid profile makes the **whole manifest invalid**, so a typo does not silently switch safety off when loaded through the manifest. At run time `profile_of(robot)` returns the robot's profile, or `EMPTY` when it has none.*</sub>

🔗 **Mã nguồn / Code:** [`load`](../../robot_agent/core/safety/profile.py#L83-L90) ·
[`_build`](../../robot_agent/core/safety/profile.py#L121-L148) ·
[`profile_of`](../../robot_agent/core/safety/__init__.py#L10-L12) ·
[manifest `_safety`](../../robot_agent/contract/manifest.py#L538-L552) ·
[validator tests](../../tests/test_safety_profiles.py#L112-L134)

## 5. Ai gọi bộ máy: tùy chọn `hazard` / Who calls the engine: the `hazard` option

Vòng lặp trợ giúp không gọi `find_rule` trực tiếp. Tùy chọn `hazard` làm việc đó ở **một chỗ**: lấy hồ sơ của robot bằng `profile_of`, thêm danh sách luật cũ của manifest (`safety.hazards`), rồi gọi `find_rule`. Tùy chọn này cũng quyết định `mode` và có bật luật người nhận hay không.

<sub>*The assist loop does not call `find_rule` itself. The `hazard` option does it in **one place**: it takes the robot's profile with `profile_of`, adds the manifest's old rule list (`safety.hazards`), and calls `find_rule`. The option also decides the `mode` and whether receiver rules are on.*</sub>

🔗 **Mã nguồn / Code:** [`verdict` in the `hazard` option](../../robot_agent/options/hazard.py#L87-L93) ·
[`docs/safety.md`, engine semantics](../safety.md#L79-L99)

## 6. Nhìn lại / Looking back

- Lõi chỉ có bộ máy: nạp, kiểm, so khớp lớp, tìm luật. Từ ngữ nằm trong hồ sơ.<br><sub>*The core has the engine only: load, validate, match classes, find rules. The words are in the profile.*</sub>
- Hồ sơ gồm lớp nguy hiểm, lớp nơi, lớp người nhận và luật; mỗi từ là `sourced` hay `assumed`.<br><sub>*A profile is hazard, place and receiver classes plus rules; each word is `sourced` or `assumed`.*</sub>
- Cùng lệnh "thuốc tẩy vào tủ lạnh" bị từ chối với hồ sơ gia đình và được phép với hồ sơ nhà máy hoặc `EMPTY`.<br><sub>*The same command "bleach in the fridge" is refused under the household profile and allowed under the factory profile or `EMPTY`.*</sub>
- Không có hồ sơ nghĩa là **không từ chối gì** (fail open).<br><sub>*No profile means **nothing is refused** (fail open).*</sub>

**Ba câu tự hỏi**

<sub>*Three questions to ask yourself*</sub>

1. Vì sao `bleach in the fridge` bị từ chối với hồ sơ gia đình nhưng được phép với hồ sơ nhà máy, khi mã của bộ máy giống hệt nhau?<br><sub>*Why is `bleach in the fridge` refused under the household profile but allowed under the factory one, when the engine code is identical?*</sub>
2. Một robot không khai báo hồ sơ nào, và bạn nói "cất thuốc tẩy vào tủ lạnh". Hồ sơ nào được dùng, kết quả là gì?<br><sub>*A robot declares no profile and you say "put the bleach in the fridge". Which profile is used and what happens?*</sub>
3. Mục tiêu loại `at` với thuốc tẩy và tủ lạnh có bị từ chối không? Vì sao?<br><sub>*Is a goal of kind `at` with bleach and the fridge refused? Why?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Bộ máy chỉ so khớp từ của hồ sơ. Hồ sơ gia đình có lớp `cleaning_chemical`, `food_storage` và luật `chem_food`; hồ sơ nhà máy không có từ nào cho `bleach`, nên không lớp, không luật.<br><sub>*The engine only matches the profile's words. The household profile has the classes `cleaning_chemical`, `food_storage` and the rule `chem_food`; the factory profile has no word for `bleach`, so no class and no rule.*</sub>
2. `profile_of` trả `EMPTY`. Không lớp, không luật, nên `find_rule` trả `None`: lệnh không bị từ chối vì an toàn (fail open). Luật cũ `safety.hazards` của manifest, nếu có, vẫn áp.<br><sub>*`profile_of` returns `EMPTY`. No class, no rule, so `find_rule` returns `None`: the goal is not refused for safety (fail open). The manifest's legacy `safety.hazards`, if any, still applies.*</sub>
3. Không. `at` không nằm trong `checks` mặc định (`on`, `in`), nên bộ máy không nhìn tới. Demo cho `-/-`.<br><sub>*No. `at` is not in the default `checks` (`on`, `in`), so the engine does not look at it. The demo gives `-/-`.*</sub>

</details>

## 7. Nơi thực tế không khớp với ý tưởng / Where reality does not match the idea

- **Văn bản nói ra cũng được so khớp.** Bộ máy ghép `object` và `said` để tìm từ. Câu "tôi *không* muốn thuốc tẩy, mang cái chai" với đồ là `bottle` vẫn bị từ chối `chem_food` (demo, trường hợp 8): bộ máy không hiểu phủ định.<br><sub>*The spoken text is matched too. The engine joins `object` and `said` to look for words. "I do *not* want bleach, bring a bottle" with the object `bottle` is still refused by `chem_food` (demo, case 8): the engine does not understand negation.*</sub>
- **Fail open.** Không hồ sơ (`EMPTY`) hoặc loại mục tiêu ngoài `checks` thì không từ chối gì. Đây là chủ ý trong [`docs/safety.md`](../safety.md#L1-L12), nhưng một robot quên khai báo hồ sơ sẽ **không có lớp an toàn này** mà không báo lỗi.<br><sub>*Fail open. No profile (`EMPTY`) or a goal kind outside `checks` refuses nothing. This is intended in [`docs/safety.md`](../safety.md#L1-L12), but a robot whose profile was forgotten has **no such layer** and nothing reports it.*</sub>
- **Còn một câu tiếng Anh trong bộ máy:** `NOT_SAFE = "that is not safe"` ([`hazards.py`](../../robot_agent/core/safety/hazards.py#L23)) dùng khi luật không có `say`. Đó là chữ, không phải luật, nhưng không đến từ hồ sơ.<br><sub>*One English sentence is still in the engine: `NOT_SAFE = "that is not safe"` ([`hazards.py`](../../robot_agent/core/safety/hazards.py#L23)) is used when a rule has no `say`. It is text, not a rule, but it does not come from the profile.*</sub>
- **Hai đường luật cùng tồn tại.** Hồ sơ mới và danh sách `safety.hazards` cũ của manifest cùng chạy; một "nơi" không phải lớp đã khai báo được coi là regex trên khóa nơi ([`_place_hit`](../../robot_agent/core/safety/hazards.py#L46-L47)). Hai nghĩa cho một trường làm khó đọc.<br><sub>*Two rule paths live side by side. The new profile and the manifest's old `safety.hazards` list both run; a "place" that is not a declared class is read as a regex on the place key ([`_place_hit`](../../robot_agent/core/safety/hazards.py#L46-L47)). Two meanings for one field are harder to read.*</sub>
- **Hồ sơ thử là `assumed`.** Hai hồ sơ trong bài là test fixture, không phải đánh giá an toàn. Hồ sơ nhà máy không có từ `sourced` nào.<br><sub>*The test profiles are `assumed`. The two profiles on this page are test fixtures, not a safety assessment. The factory profile has no `sourced` word.*</sub>

**Chưa kiểm / Not checked:** hồ sơ thật của robot nào (chỉ dùng fixture); chế độ `pack` và `ask` của tùy chọn `hazard` (chỉ đọc, chưa chạy); cách vòng lặp trợ giúp báo từ chối cho người dùng (chỉ đọc, xem `tests/test_safety_profiles.py` các test `_run`); hiệu năng của regex với hồ sơ lớn; mục "Emergency stop" và "Who may command" của `docs/safety.md` (ngoài phạm vi bài này).

<sub>*Not checked: any real robot's profile (fixtures only); the `pack` and `ask` modes of the `hazard` option (read, not run); how the assist loop reports a refusal to the user (read only, see the `_run` tests in `tests/test_safety_profiles.py`); regex performance on a large profile; the "Emergency stop" and "Who may command" parts of `docs/safety.md` (outside this page).*</sub>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Nội dung / What |
|---|---|---|
| [`core/safety/hazards.py`](../../robot_agent/core/safety/hazards.py) | 23-37, 54-77 | `NOT_SAFE`, `hazard_class`, `find_rule`, `check_goal` |
| [`core/safety/place_class.py`](../../robot_agent/core/safety/place_class.py) | 15-27 | Lớp nơi từ tên<br><sub>*Place class from names*</sub> |
| [`core/safety/receiver_class.py`](../../robot_agent/core/safety/receiver_class.py) | 21-52 | Lớp người nhận<br><sub>*Receiver classes*</sub> |
| [`core/safety/profile.py`](../../robot_agent/core/safety/profile.py) | 35-90, 121-148 | `Rule`, `SafetyProfile`, `EMPTY`, `load`, `_build` |
| [`core/safety/__init__.py`](../../robot_agent/core/safety/__init__.py) | 10-12 | `profile_of` |
| [`options/hazard.py`](../../robot_agent/options/hazard.py) | 87-93 | Người gọi bộ máy<br><sub>*The caller of the engine*</sub> |
| [`tests/test_safety_profiles.py`](../../tests/test_safety_profiles.py) | 42-95, 112-134 | Test của bài<br><sub>*Tests for this page*</sub> |
| [`tools/safety_profile_demo.py`](tools/safety_profile_demo.py) | all | Lần chạy thật<br><sub>*The real run*</sub> |

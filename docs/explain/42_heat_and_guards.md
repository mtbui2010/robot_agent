# `robot_agent`: từ chối có lý do, và dữ liệu nào làm nó chạy (heat_safety, heard_check)

# `robot_agent`: a refusal with a reason, and the data that makes it work (heat_safety, heard_check)

Bài này kể về hai "người gác" nhỏ của lõi: một người **từ chối** việc nguy hiểm và nói lý do, một người **hỏi lại** khi robot nghe không khớp. Cả hai có chung một thói quen: **không có dữ liệu thì không làm gì**.

<sub>*This page is about two small guards in the core: one **refuses** a dangerous job and says why, one **asks again** when what the robot understood does not match what it heard. They share one habit: **with no data, they do nothing**.*</sub>

Mọi con số trong bài là **kết quả chạy thật** của [`tools/heat_and_guards_demo.py`](tools/heat_and_guards_demo.py) với dữ liệu **bịa** (cái bếp `hob`, vật `papyrine`). Không có robot, ROS, máy chủ LLM hay mạng. Chỉ chạy demo và các test của hai option.

<sub>*Every number in this page is a **real run** of [`tools/heat_and_guards_demo.py`](tools/heat_and_guards_demo.py) with **made-up** data (a `hob`, a `papyrine` thing). No robot, ROS, LLM server or network. Only the demo and the tests of the two options were run.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Mục tiêu (goal):** một việc robot phải làm, ví dụ "đặt cuộn giấy lên bếp". Người đọc yêu cầu (reader) biến câu nói thành các mục tiêu.<br><sub>*Goal: one job for the robot, such as "put the scroll on the hob". The reader turns a sentence into goals.*</sub>
- **Option:** một mô-đun đăng ký sẵn, mặc định **tắt**; vòng lặp gọi nó ở các điểm móc (hook).<br><sub>*Option: a registered module, **off** by default; the loop calls it at hook points.*</sub>
- **Dữ liệu có nhãn (labelled):** dữ liệu của gói robot có chuỗi `source` (nguồn) hoặc `assumed: true` (tự giả định). Thiếu nhãn thì coi như không có.<br><sub>*Labelled data: data of the robot pack that carries a `source` string or `assumed: true`. No label means it is treated as missing.*</sub>

## 1. Vấn đề: lõi không biết "bếp nóng" / The problem: the core does not know a hob is hot

Người dùng nói "để cuộn giấy lên bếp". Người đọc trả về một mục tiêu rõ ràng. Không chỗ nào trong lõi nối **vật** với **chỗ đặt**, nên robot sẽ làm theo.

<sub>*The person says "put the scroll on the hob". The reader returns a clear goal. Nothing in the core relates the **object** to the **place**, so the robot would do it.*</sub>

Lõi không được biết tên robot, tên vật hay luật nguy hiểm (luật 1 và 14 của repo). Vậy luật phải nằm ở **dữ liệu** của gói robot, và code chỉ là cái máy đọc dữ liệu đó.

<sub>*The core may not know a robot name, an object name or a hazard rule (repo rules 1 and 14). So the rule lives in the robot pack's **data**, and the code is only a machine that reads it.*</sub>

🔗 **Mã nguồn / Code:** [docstring of option `heat_safety`](../../robot_agent/options/heat_safety.py#L1-L10) · [the class and its limits: `docs/heat_safety.md`](../heat_safety.md#L1-L29)

## 2. Từ chối: bốn câu hỏi, rồi một lý do / Refusal: four questions, then a reason

![Heat refusal: a goal, labelled data, heat place, burnable word, refusal with reason](img/en/42_heat_refusal.svg)

Một mục tiêu đặt (`on` hoặc `in`) bị từ chối khi **cả bốn** điều đúng: dữ liệu có nhãn; chỗ đặt là một nơi nóng đã khai báo (cùng tên, và cùng phòng nếu cả hai nêu phòng); đồ vật chứa một từ dễ cháy đã khai báo (nguyên từ, số nhiều được gấp về số ít); và mục tiêu thật sự là đặt, không phải "đi tới". Hàm thuần `heat_verdict` trả `(nơi nóng, khoảng cách an toàn)` hoặc `None`.

<sub>*A put goal (`on` or `in`) is refused when **all four** hold: the data is labelled; the place is a declared heat place (same head, and same room when both name one); the object holds a declared burnable word (whole word, plural folded); and the goal really is a put, not a "go to". The pure function `heat_verdict` returns `(heat place, clearance)` or `None`.*</sub>

Dự đoán trước khi chạy: cuộn `papyrine` lên bếp bị từ chối; `brass zorb` (không cháy) lên bếp thì qua; cuộn lên kệ thì qua; bếp ở phòng khác (`hob@yard`) thì qua. Kết quả: **cả bốn đúng** (19 trường hợp của demo đều khớp dự đoán).

<sub>*Prediction before the run: the `papyrine` scroll on the hob is refused; a `brass zorb` (not burnable) on the hob passes; the scroll on the shelf passes; a hob in another room (`hob@yard`) passes. Result: **all four right** (all 19 demo cases matched the prediction).*</sub>

Khi bị từ chối, người dùng nhận **lý do bằng lời**, lấy từ gói ngôn ngữ, có chỗ trống `{m}` cho khoảng cách. Nếu **mọi** mục tiêu bị từ chối thì lượt chạy kết thúc `refused`. Nếu chỉ **một số** thì chúng bị bỏ, phần còn lại vẫn làm, và câu cuối nói rõ cái gì không làm và vì sao. Mỗi lần từ chối được ghi vào danh sách `refusals` của sự kiện `done`.

<sub>*On a refusal the person gets a **reason in words**, taken from the language pack, with a slot `{m}` for the distance. If **every** goal is refused the run ends `refused`. If only **some** are, they are dropped, the rest is done, and the last sentence says what was not done and why. Each refusal is recorded in the `refusals` list of the `done` event.*</sub>

🔗 **Mã nguồn / Code:** [`heat_verdict`](../../robot_agent/options/heat_safety.py#L62-L71) · [`same_place`](../../robot_agent/options/heat_safety.py#L56-L59) · [`on_goals`: whole or partial refusal](../../robot_agent/options/heat_safety.py#L112-L131) · [`record`: the entry of `refusals`](../../robot_agent/options/heat_safety.py#L81-L84)

## 3. Dữ liệu nào làm nó chạy / What data makes it work

Option cần **ba** mảnh dữ liệu, đều từ gói robot, đều phải có nhãn:

<sub>*The option needs **three** pieces of data, all from the robot pack, all labelled:*</sub>

1. `places`: các nơi nóng và khoảng cách an toàn (`clearance_m`, phải lớn hơn 0).<br><sub>*`places`: the heat places and their clearance (`clearance_m`, must be above 0).*</sub>
2. `burnable`: danh sách từ chỉ đồ dễ cháy.<br><sub>*`burnable`: the list of words for things that burn.*</sub>
3. Khối `heat_safety` trong gói ngôn ngữ: câu `refuse` và `part`.<br><sub>*The `heat_safety` block of the language pack: the sentences `refuse` and `part`.*</sub>

Dự đoán: bỏ nhãn, đặt khoảng cách 0, hoặc bỏ cả dữ liệu đều làm luật **im lặng**, không báo lỗi. Kết quả đúng như vậy: `heat_places` trả `{}` cho nơi không nhãn và cho `clearance_m = 0`; `burnable_words` trả `()` cho danh sách không nhãn; không có dữ liệu thì mục tiêu qua. Thiếu **câu từ chối** cũng làm option không làm gì (cờ `no_phrase`), vì từ chối mà không có lý do là điều ta không muốn.

<sub>*Prediction: removing the label, setting the distance to 0, or removing all data makes the rule **silent**, with no error. The result was exactly that: `heat_places` returns `{}` for an unlabelled place and for `clearance_m = 0`; `burnable_words` returns `()` for an unlabelled list; with no data the goal passes. A missing **refusal sentence** also makes the option do nothing (lab flag `no_phrase`), because a refusal with no reason is something we do not want.*</sub>

| Dữ liệu / Data | Thiếu hoặc không nhãn thì / If missing or unlabelled |
|---|---|
| `places` | Không có nơi nóng, không từ chối<br><sub>*No heat place, no refusal*</sub> |
| `burnable` | Không có từ dễ cháy, không từ chối<br><sub>*No burnable word, no refusal*</sub> |
| `heat_safety` (language) | Không có câu, option không làm gì (`no_phrase`)<br><sub>*No sentence, the option does nothing (`no_phrase`)*</sub> |

Vì sao im lặng mà không báo lỗi? Một gói robot chưa khai nơi nóng thì **không có luật để áp**; bịa luật trong lõi sẽ vi phạm luật 14. Cái giá là: một gói quên khai dữ liệu sẽ **không được bảo vệ mà không ai hay** (xem bước 6).

<sub>*Why silent instead of an error? A robot pack that has declared no heat place has **no rule to apply**; inventing a rule in the core would break rule 14. The price: a pack that forgot the data is **unprotected and nobody is told** (see step 6).*</sub>

🔗 **Mã nguồn / Code:** [`labelled`](../../robot_agent/core/planning/pack_data.py#L6-L8) · [`heat_places`](../../robot_agent/options/heat_safety.py#L40-L47) · [`burnable_words`](../../robot_agent/options/heat_safety.py#L50-L53) · [`sentence`](../../robot_agent/options/heat_safety.py#L74-L78) · [the `data` of the option, with sources](../heat_safety.md#L14-L24)

## 4. Người gác thứ hai: "bạn có nói câu đó không?" / The second guard: "did you say that?"

Đôi khi người đọc **bịa**: người dùng nói "mang cái cốc" nhưng người đọc điền thêm một vật mà không ai nói. Option `heard_check` so **câu trích** của mục tiêu (`said`, hoặc nội dung lời nhắn) với **các từ đã nghe**. Nếu không từ nào của câu trích khớp từ nào đã nghe, nó thêm một vấn đề `object` vào bản đọc lại, và vòng lặp hỏi người dùng.

<sub>*Sometimes the reader **invents** something: the person says "bring the cup" and the reader fills in an object nobody said. Option `heard_check` compares the goal's own **quote** (`said`, or the message content) with the **heard words**. If no token of the quote matches any heard token, it adds an `object` issue to the read-back, and the loop asks the person.*</sub>

![Heard check: a goal, match data, quote heard, object issue](img/en/42_heard_check.svg)

Đây không phải từ chối, mà là **một câu hỏi**. Nó cũng cần dữ liệu có nhãn: `match` gồm `min_prefix` (số ký tự đầu phải trùng) và `min_ratio` (độ giống). Dự đoán và kết quả của demo (nghe: "put the papyrine scroll on the hob"):

<sub>*This is not a refusal but **a question**. It also needs labelled data: `match` with `min_prefix` (how many first characters must be the same) and `min_ratio` (similarity). Prediction and result of the demo (heard: "put the papyrine scroll on the hob"):*</sub>

| Câu trích / Quote | Kết quả / Result |
|---|---|
| `papyrine scroll` | không vấn đề / no issue |
| `wisp bundle` | vấn đề `object` / `object` issue |
| `papyrines` | không vấn đề (cùng 3 ký tự đầu) / no issue (same first 3 letters) |
| `wisp bundle`, không có dữ liệu `match` / no `match` data | không kiểm tra / not checked |
| `wisp bundle`, dữ liệu không nhãn / unlabelled data | không kiểm tra / not checked |
| `свиток` (chữ khác) / another script | không kiểm tra / not checked |

Dòng thứ tư, thứ năm giống hệt bước 3: **thiếu dữ liệu thì không làm gì**. Dòng cuối là cố ý: nếu chữ của câu trích khác chữ của lời đã nghe (ví dụ tiếng Nga so với tiếng Anh), so khớp ký tự vô nghĩa, nên nó **cho qua** thay vì hỏi bừa.

<sub>*Rows four and five are the same as step 3: **missing data, nothing happens**. The last row is on purpose: when the script of the quote differs from the script of what was heard (Russian against English), character matching is meaningless, so it **lets it pass** instead of asking at random.*</sub>

🔗 **Mã nguồn / Code:** [`quote`](../../robot_agent/options/heard_check.py#L31-L37) · [`unheard_goals`](../../robot_agent/options/heard_check.py#L40-L51) · [`on_issues`](../../robot_agent/options/heard_check.py#L61-L78) · [`limits` and `token_found`](../../robot_agent/core/planning/word_match.py#L29-L47) · [`docs/heard_check.md`](../heard_check.md)

## 5. Người gác thứ ba: `fetch_guard`, ngược lại hoàn toàn / The third guard: `fetch_guard`, the opposite

Để thấy rõ thói quen "cần dữ liệu", hãy nhìn một người gác **không cần**. `fetch_guard` **bật sẵn**: nó không cho robot đi tìm một vật ở chính **nơi đích** của vật đó (một nơi chưa ai nói vật đang ở). Nó không chứa tên vật, nơi hay từ ngôn ngữ nào, nên không có gì để khai.

<sub>*To see the "needs data" habit clearly, look at a guard that **does not**. `fetch_guard` is **on** by default: it stops the robot looking for an object at that object's own **destination** (a place nobody said it was at). It holds no object, place or word of any language, so there is nothing to declare.*</sub>

Quy tắc gọn: người gác **chung chung** thì bật sẵn; người gác **cần sự thật về thế giới** (nơi nóng, từ dễ cháy, ngưỡng nghe) thì tắt sẵn và chờ dữ liệu có nhãn. Chỉ đọc code, **chưa chạy** `fetch_guard` trong demo; test của nó có chạy (bước 7).

<sub>*A short rule: a **generic** guard is on by default; a guard that needs **facts about the world** (heat places, burnable words, hearing thresholds) is off by default and waits for labelled data. Only read in code: `fetch_guard` is **not** in the demo; its tests were run (step 7).*</sub>

🔗 **Mã nguồn / Code:** [docstring of `fetch_guard`](../../robot_agent/options/fetch_guard.py#L1-L15) · [`unknown_sources`](../../robot_agent/options/fetch_guard.py#L38-L42)

## 6. Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

- **Im lặng khi thiếu dữ liệu.** Gói robot quên `places` hoặc quên nhãn thì `heat_safety` không làm gì và **không báo**. Chỉ cờ lab `heat_safety` (`no_phrase`) cảnh báo khi thiếu câu; thiếu nơi hay từ thì **không có dấu vết**. Đây là điều đã chạy trong demo, và là cái giá của luật 14.<br><sub>*Silent on missing data. A pack that forgot `places` or a label gets no protection and **no notice**. Only the `no_phrase` lab flag warns about a missing sentence; a missing place or word leaves **no trace**. This ran in the demo and is the price of rule 14.*</sub>
- **Chỉ đặt thẳng lên bếp mới bị từ chối.** Bản đồ chỉ cho tâm của mỗi chỗ, nên "cạnh bếp" không phân biệt được với "cuối quầy". `docs/heat_safety.md` nói rõ giới hạn này. Khoảng cách `clearance_m` được ghi nhưng chỉ dùng làm **con số trong câu**, không để đo khoảng cách.<br><sub>*Only a put directly on the hob is refused. The map gives the centre of each place, so "next to the hob" cannot be told from "far end of the counter". `docs/heat_safety.md` states this limit. `clearance_m` is stored but used only as **the number in the sentence**, not to measure a distance.*</sub>
- **`heard_check` bỏ qua cả câu khi chỉ một từ khớp.** Câu trích `wisp scroll` với lời nghe chỉ có `scroll` **không** bị hỏi (demo: không vấn đề), dù `wisp` chưa ai nói. Vì kiểm tra dùng `any`, một từ trùng là đủ cho cả câu.<br><sub>*`heard_check` lets a whole quote pass when one token matches. The quote `wisp scroll` with only `scroll` heard is **not** asked about (demo: no issue), even though nobody said `wisp`. The check uses `any`, so one matching token clears the whole quote.*</sub>
- **Danh sách option chưa đủ.** Dòng "the options ... so far" trong [`docs/options.md`](../options.md#L17) có `heard_check` nhưng tôi không thấy `heat_safety` trong dòng đó (chỉ đọc bằng `grep`, chưa kiểm hết tài liệu).<br><sub>*The option list is incomplete. The "the options ... so far" line in [`docs/options.md`](../options.md#L17) has `heard_check` but I did not see `heat_safety` on that line (found by `grep` only, the rest of the docs was not checked).*</sub>

## 7. Luật, lỗi, test / Rule, failure, test

| Luật / Rule | Test giữ luật / Test that guards it |
|---|---|
| Vật dễ cháy lên nơi nóng bị từ chối, vật khác qua<br><sub>*Burnable on a heat place is refused, other things pass*</sub> | `tests/test_option_heat_safety.py` (12 tests) |
| Dữ liệu thiếu nhãn hoặc không đầy đủ thì không có luật<br><sub>*Unlabelled or incomplete data means no rule*</sub> | `test_heat_safety_unlabelled_or_incomplete_data_is_no_rule_empty` |
| Câu trích không nghe thấy thì thành vấn đề `object`<br><sub>*An unheard quote becomes an `object` issue*</sub> | `tests/test_option_heard_check.py` (11 tests) |
| Người gác chung chung bật sẵn<br><sub>*The generic guard is on by default*</sub> | `tests/test_option_fetch_guard.py` |

Đã chạy: ba file test trên cùng nhau, **67 passed** trong 0,93 giây (môi trường `sym`, trong cây làm việc của nhánh này).

<sub>*Run: the three test files above together, **67 passed** in 0.93 s (the `sym` environment, in this branch's worktree).*</sub>

## 8. Nhìn lại / Looking back

- Từ chối tốt có **lý do bằng lời** và có **bản ghi** (`refusals`).<br><sub>*A good refusal has a **reason in words** and a **record** (`refusals`).*</sub>
- Sự thật về thế giới (nơi nóng, từ dễ cháy, ngưỡng nghe) là **dữ liệu có nhãn của gói robot**, không phải code của lõi.<br><sub>*Facts about the world (heat places, burnable words, hearing thresholds) are **labelled data of the robot pack**, not core code.*</sub>
- **Không có dữ liệu thì không làm gì**: an toàn cho lõi, nhưng phải tự kiểm gói robot có khai đủ.<br><sub>*With no data, nothing happens: safe for the core, but you must check yourself that the pack declares enough.*</sub>

**Ba câu tự hỏi, có đáp án bên dưới.**

<sub>*Three questions to ask yourself, with answers below.*</sub>

<details>
<summary>1. Gói robot khai <code>places</code> có <code>clearance_m: 0.5</code> nhưng quên <code>assumed</code> và <code>source</code>. Robot có từ chối cuộn giấy lên bếp không? / A pack declares <code>places</code> with <code>clearance_m: 0.5</code> but forgets <code>assumed</code> and <code>source</code>. Is the scroll on the hob refused?</summary>

Không. Dữ liệu không nhãn bị coi như không có, nên `heat_places` trả `{}` và mục tiêu qua (demo: "places without label").

<sub>*No. Unlabelled data is treated as missing, so `heat_places` returns `{}` and the goal passes (demo: "places without label").*</sub>
</details>

<details>
<summary>2. Hai mục tiêu: một đặt cuộn giấy lên bếp, một đặt cốc lên bàn. Lượt chạy kết thúc thế nào? / Two goals: scroll on the hob, cup on the table. How does the run end?</summary>

Mục tiêu bếp bị bỏ, mục tiêu cốc được làm, rồi câu cuối nói phần nào không làm và vì sao; `done` có `refusals` ghi mục tiêu bị bỏ. Chỉ khi **cả hai** bị từ chối mới là `refused`.

<sub>*The hob goal is dropped, the cup goal is done, then the last sentence says what was not done and why; `done` has `refusals` naming the dropped goal. Only when **both** are refused does the run end `refused`.*</sub>
</details>

<details>
<summary>3. Vì sao <code>heard_check</code> không hỏi về câu trích tiếng Nga khi lời nghe là tiếng Anh? / Why does <code>heard_check</code> not ask about a Russian quote when the heard words are English?</summary>

Vì so khớp ký tự giữa hai chữ viết khác nhau là vô nghĩa; code cho qua (fail open) thay vì hỏi bừa (demo: "another script").

<sub>*Because matching characters across two scripts is meaningless; the code lets it pass (fail open) instead of asking at random (demo: "another script").*</sub>
</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Nội dung / What |
|---|---|---|
| [`options/heat_safety.py`](../../robot_agent/options/heat_safety.py#L25-L34) | 25-34 | `SPEC`: keys, hooks, order 11 |
| [`options/heat_safety.py`](../../robot_agent/options/heat_safety.py#L40-L78) | 40-78 | pure functions of the rule |
| [`options/heat_safety.py`](../../robot_agent/options/heat_safety.py#L87-L146) | 87-146 | hooks and services |
| [`options/heard_check.py`](../../robot_agent/options/heard_check.py#L22-L29) | 22-29 | `SPEC`: key `match`, hook `on_issues`, order 82 |
| [`options/heard_check.py`](../../robot_agent/options/heard_check.py#L31-L78) | 31-78 | quote, unheard goals, hook |
| [`options/fetch_guard.py`](../../robot_agent/options/fetch_guard.py#L1-L15) | 1-15 | default-on guard, no data |
| [`core/planning/pack_data.py`](../../robot_agent/core/planning/pack_data.py#L6-L8) | 6-8 | `labelled` |

## Chưa kiểm tra / Not checked

- Chưa chạy vòng lặp đầy đủ trong demo (chỉ hàm thuần); vòng lặp chỉ được chạy qua test của repo.<br><sub>*The full loop was not run in the demo (pure functions only); the loop ran only through the repo's tests.*</sub>
- Chưa đọc dữ liệu `heat_safety` của một gói robot thật; mọi dữ liệu trong bài là bịa.<br><sub>*No real robot pack's `heat_safety` data was read; all data in this page is made up.*</sub>
- Chưa chạy `fetch_guard` trong demo, và chưa đọc `origin_guard` (một "guard" khác của API, không cùng nhóm).<br><sub>*`fetch_guard` was not in the demo, and `origin_guard` (another "guard" in the API, a different group) was not read.*</sub>
- Chưa có người mới đọc thử (newcomer read not done).<br><sub>*Newcomer read not done.*</sub>

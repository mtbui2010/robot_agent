# `robot_agent`, khởi động trước các máy chủ AI: `warmup_servers`

# `robot_agent`, warming up the AI servers: `warmup_servers`

Lần đầu bạn hỏi robot một câu, máy chủ AI phải nạp mô hình lên GPU. Việc đó mất vài giây đến vài chục giây, nên câu trả lời đầu tiên rất chậm. Kỹ năng lõi `warmup_servers` nạp trước các mô hình, để câu hỏi thật không phải chờ.

<sub>*The first time you ask the robot something, the AI server must load its model onto the GPU. That takes seconds to tens of seconds, so the first answer is very slow. The core skill `warmup_servers` loads the models in advance, so the real question does not wait.*</sub>

Mọi kết quả trong bài là **chạy thật** của [`tools/warmup_demo.py`](tools/warmup_demo.py) trên **máy chủ giả** (fake servers). Không mạng, không ROS, không máy chủ LLM, không robot. Chỉ có demo này và vài file test được chạy.

<sub>*Every result in this page is a **real run** of [`tools/warmup_demo.py`](tools/warmup_demo.py) on **fake servers**. No network, no ROS, no LLM server, no robot. Only this demo and a few test files were run.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-vấn-đề-và-ba-từ--the-problem-and-three-words) | Vấn đề là gì?<br><sub>*What is the problem?*</sub> |
| [2](#2-chọn-dòng-nào-để-nạp--which-lines-to-load) | Nạp những dòng nào?<br><sub>*Which lines are loaded?*</sub> |
| [3](#3-nạp-cùng-lúc--loading-at-once) | Nạp thế nào?<br><sub>*How is it loaded?*</sub> |
| [4](#4-chấm-mức-ok--warn--error--grading-ok--warn--error) | Khi nào là tốt, khi nào là lỗi?<br><sub>*When is it fine, when is it an error?*</sub> |
| [5](#5-hình-dạng-kết-quả--the-shape-of-the-result) | Kết quả trông thế nào?<br><sub>*What does the result look like?*</sub> |
| [6](#6-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## 1. Vấn đề và ba từ / The problem and three words

Bạn cần ba từ:

<sub>*You need three words:*</sub>

- **Thẻ (card):** một vai trò AI của robot, ví dụ "mắt dò vật" hay "tai nghe". Mỗi thẻ có một hoặc nhiều dòng.<br><sub>*Card: one AI role of the robot, such as "object detector" or "ear". A card has one or more lines.*</sub>
- **Dòng (line):** một máy chủ cụ thể của thẻ. Dòng 1 là dòng chính, các dòng sau là dự phòng (reserve).<br><sub>*Line: one concrete server of a card. Line 1 is the main one, the next ones are reserves.*</sub>
- **Mức (level):** `ok` (mọi dòng chính chạy), `warn` (có dòng chính hỏng nhưng còn dòng khác chạy), `error` (không dòng nào chạy).<br><sub>*Level: `ok` (every main line works), `warn` (a main line failed but another works), `error` (nothing works).*</sub>

Cả kỹ năng là một đường thẳng năm bước:

<sub>*The whole skill is one straight road of five steps:*</sub>

![The five steps of warmup_servers: read the call, pick lines, load at once, grade, result](img/en/23_warmup_flow.svg)

Kỹ năng không di chuyển robot và không nói gì. Nó chỉ gửi yêu cầu nạp tới các máy chủ rồi báo lại.

<sub>*The skill moves nothing and says nothing. It only sends load requests to the servers and reports back.*</sub>

🔗 **Mã nguồn / Code:** [module docstring](../../robot_agent/core/warmup.py#L1-L14) ·
[`warmup_servers`, the entry point](../../robot_agent/core/warmup.py#L158-L175) ·
[the feature doc](../server_warmup.md#L1-L5)

## 2. Chọn dòng nào để nạp / Which lines to load

Mặc định chỉ nạp **dòng 1** của mỗi thẻ (dòng bật đầu tiên). Dòng dự phòng chỉ nạp khi gọi với `all_lines`. Ba loại máy chủ được nạp mặc định: `vlms`, `visions`, `voices`. Loại `vlas` nặng (mỗi lần nạp chiếm cả GPU) nên chỉ nạp khi được hỏi.

<sub>*By default only **line 1** of each card is loaded (the first enabled line). Reserve lines are loaded only with `all_lines`. Three kinds are loaded by default: `vlms`, `visions`, `voices`. The `vlas` kind is heavy (each load fills a GPU), so it is loaded only when asked.*</sub>

Hai luật nhỏ: một dòng `visions` hay `vlas` **không khai mô hình** thì không có gì để nạp, nên bị bỏ qua; và `cards='stt'` chọn thẻ theo tên thay vì theo loại.

<sub>*Two small rules: a `visions` or `vlas` line that **declares no model** has nothing to load, so it is skipped; and `cards='stt'` picks cards by name instead of by kind.*</sub>

**Dự đoán trước khi chạy:** cuộc gọi mặc định với bốn thẻ (llm, detector có 2 dòng, stt, policy) sẽ chạm đúng 3 máy chủ: llm, dòng 1 của detector, stt. Không chạm dòng dự phòng, không chạm policy.

<sub>***Prediction before the run:** the default call with four cards (llm, a two-line detector, stt, policy) touches exactly 3 servers: llm, line 1 of the detector, stt. No reserve line, no policy.*</sub>

Kết quả chạy thật (cảnh A, B, C của demo):

<sub>*Real result (scenes A, B, C of the demo):*</sub>

```text
A default call        -> 3 calls: llm-model, det-a (line 1 only), ear        level ok
B visions,vlas + all  -> 3 calls: det-a, det-b (the reserve), pol-a          level ok
C cards='stt'         -> 1 call : ear                                        level ok
```

Dự đoán đúng. Chú ý cảnh C: chọn thẻ `stt` thì loại `voices` tự được chọn, không cần nói `kinds`.

<sub>*The prediction was right. Note scene C: choosing the card `stt` picks the kind `voices` by itself, no `kinds` needed.*</sub>

🔗 **Mã nguồn / Code:** [`parse_kinds`](../../robot_agent/core/warmup.py#L33-L44) ·
[`_chosen`, kinds and card names](../../robot_agent/core/warmup.py#L65-L80) ·
[`_lines`, the lines that have something to load](../../robot_agent/core/warmup.py#L82-L88) ·
[test: line 1 of every card](../../tests/test_core_warmup.py#L131-L143)

## 3. Nạp cùng lúc / Loading at once

Mỗi dòng được nạp trong một luồng (thread) riêng, nên tổng thời gian gần bằng dòng chậm nhất, không phải tổng cộng. Ngoại lệ: các dòng `vlas` nạp **lần lượt** trong một luồng, vì mỗi lần nạp chiếm một GPU.

<sub>*Each line loads in its own thread, so the total time is about that of the slowest line, not the sum. One exception: the `vlas` lines load **one after the other** in one thread, because each load fills a GPU.*</sub>

Mỗi dòng cho ra một hàng kết quả: `connection, idx, label, primary, ok, sec, error`. Lỗi của máy chủ không làm đổ cả kỹ năng: hàm bắt mọi ngoại lệ (exception) của dòng đó và ghi vào `error`.

<sub>*Each line produces one result row: `connection, idx, label, primary, ok, sec, error`. A server error does not bring the whole skill down: the function catches every exception of that line and puts it into `error`.*</sub>

🔗 **Mã nguồn / Code:** [`_warm_line`, one line](../../robot_agent/core/warmup.py#L91-L102) ·
[`_warm`, all lines, VLAs in order](../../robot_agent/core/warmup.py#L105-L116) ·
[`ServerPool.warm`, what a line really sends](../../robot_agent/connect/pool.py#L477-L500)

## 4. Chấm mức: ok / warn / error / Grading: ok / warn / error

Mỗi loại được chấm theo các hàng của nó: không hàng nào `ok` là `error`; một dòng **chính** hỏng mà dòng khác chạy là `warn`; còn lại là `ok`. Mức tổng là mức xấu nhất của các loại. Một loại được chọn mà **không nạp được gì** (không khai mô hình) cũng kéo mức tổng xuống `warn`: không bao giờ báo xanh khi chưa nạp gì.

<sub>*Each kind is graded by its rows: no `ok` row is `error`; a failed **main** line while another works is `warn`; otherwise `ok`. The overall level is the worst of the kinds. A chosen kind that **loaded nothing** (no model declared) also pulls the overall level down to `warn`: it never reports green when nothing was loaded.*</sub>

**Dự đoán:** detector có 2 dòng. Nếu `det-a` (chính) hỏng, `det-b` còn chạy: `warn`, `isdone` vẫn `true`. Nếu cả hai hỏng: `error`, `isdone` `false`. Loại visions không khai mô hình: `warn`, không có lỗi.

<sub>***Prediction:** the detector has 2 lines. If `det-a` (main) fails and `det-b` works: `warn`, `isdone` still `true`. If both fail: `error`, `isdone` `false`. A visions line with no model: `warn`, no failure.*</sub>

Kết quả chạy thật (cảnh D, E, F):

<sub>*Real result (scenes D, E, F):*</sub>

```text
D det-a fails, det-b ok -> level warn,  isdone True   msg: Visions fallback (1/2): detector #1 ... no model det-a
E both fail             -> level error, isdone False  msg: Visions FAILED (0/2): ...
F line without a model  -> level warn,  isdone True   kinds {}  skipped {'visions': 'no model declared'}
```

Dự đoán đúng cả ba.

<sub>*All three predictions were right.*</sub>

🔗 **Mã nguồn / Code:** [`_level`](../../robot_agent/core/warmup.py#L119-L123) ·
[`_result`, the overall level and `skipped`](../../robot_agent/core/warmup.py#L147-L156) ·
[test: a failed main server with a reserve is a warning](../../tests/test_core_warmup.py#L199-L205)

## 5. Hình dạng kết quả / The shape of the result

Kết quả là một dict với năm khóa: `isdone`, `level`, `kinds`, `skipped`, `msg`. `kinds` có một mục cho mỗi loại **đã nạp**; loại được chọn mà không nạp được nằm trong `skipped` kèm lý do. `isdone` chỉ `False` khi mọi máy chủ của một loại hỏng, hoặc cuộc gọi không đọc được.

<sub>*The result is a dict with five keys: `isdone`, `level`, `kinds`, `skipped`, `msg`. `kinds` has one entry per kind that **was loaded**; a chosen kind that could not load sits in `skipped` with a reason. `isdone` is `False` only when every server of some kind failed, or the call cannot be read.*</sub>

Cuộc gọi sai không ném ngoại lệ ra ngoài mà trả về cùng hình dạng, `level: 'error'` và `msg` nói rõ lý do.

<sub>*A bad call does not throw out of the skill; it returns the same shape with `level: 'error'` and a `msg` that says why.*</sub>

```text
G kinds='audio'    -> isdone False, level error, msg: warmup_servers: unknown kind audio (use vlms, visions, voices, vlas)
H cards='nothing'  -> isdone False, level error, msg: warmup_servers: no card 'nothing'
```

Với robot **không khai thẻ AI** (`cards_on` sai) kết quả có cùng hình dạng, nhưng chỉ nạp mọi dòng bật của `vlms` và `voices`; `cards` và `all_lines` không được đọc. Đường này **chưa chạy trong demo** (xem phần chưa kiểm).

<sub>*For a robot that **declares no AI cards** (`cards_on` false) the result has the same shape, but only every enabled line of `vlms` and `voices` is loaded; `cards` and `all_lines` are not read. This path was **not run in the demo** (see the not-checked list).*</sub>

🔗 **Mã nguồn / Code:** [`_jobs`, with and without cards](../../robot_agent/core/warmup.py#L136-L145) ·
[test: calls that cannot be read](../../tests/test_core_warmup.py#L211-L219) ·
[registered as a core skill](../../robot_agent/core/skill_registry.py#L37-L38)

## Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

- `cards` và `all_lines` bị **bỏ qua im lặng** với robot không có thẻ: gọi `cards='x'` không báo lỗi, chỉ nạp `vlms` và `voices`.<br><sub>*`cards` and `all_lines` are **silently ignored** on a robot without cards: calling `cards='x'` gives no error, it just loads `vlms` and `voices`.*</sub>
- Số luồng là `min(16, số dòng khác VLA + 1)`. Với hơn 15 dòng, luồng nạp VLA có thể phải chờ một chỗ. Chưa đo, chỉ đọc code.<br><sub>*The thread count is `min(16, non-VLA lines + 1)`. With more than 15 lines, the VLA thread may wait for a slot. Not measured, only read from the code.*</sub>
- `_warm` luôn tạo khóa `'vlas'` (có thể rỗng); vô hại vì `_result` bỏ loại rỗng, nhưng dễ gây hiểu nhầm khi đọc.<br><sub>*`_warm` always creates the key `'vlas'` (maybe empty); harmless because `_result` drops empty kinds, but easy to misread.*</sub>
- Lỗi lấy từ `pool.state[i].error` không bị cắt, còn lỗi từ ngoại lệ bị cắt ở 120 ký tự: hai độ dài khác nhau trong cùng một cột `error`.<br><sub>*An error taken from `pool.state[i].error` is not cut, while one from the exception is cut at 120 characters: two lengths in the same `error` column.*</sub>
- Khi chạy demo có dòng `No module named 'langdetect'` in ra từ phần import khác của repo; không ảnh hưởng kết quả.<br><sub>*Running the demo prints `No module named 'langdetect'` from another import of the repo; it does not change the results.*</sub>

🔗 **Mã nguồn / Code:** [`_warm_line` error cut](../../robot_agent/core/warmup.py#L97-L98) · [`_warm` threads](../../robot_agent/core/warmup.py#L105-L116)

## Chưa kiểm / Not checked

- Máy chủ thật, GPU thật, thời gian nạp thật: demo chỉ dùng máy chủ giả và để `sec` về 0.<br><sub>*Real servers, a real GPU, real load times: the demo uses fake servers and sets `sec` to 0.*</sub>
- Đường không thẻ (`cards_on` sai): chỉ đọc code; test ở `tests/test_ai_cards_review.py` (54 test của ba file warm-up đều qua, một lần chạy).<br><sub>*The no-card path (`cards_on` false): read from the code only; its test is in `tests/test_ai_cards_review.py` (all 54 tests of three warm-up test files passed in one run).*</sub>
- Đường nạp thật của `ServerPool.warm` (ollama, đám mây, VLA): chỉ đọc, không chạy ngoài các hàm giả.<br><sub>*The real load path of `ServerPool.warm` (ollama, cloud, VLA): read only, not run beyond the fakes.*</sub>
- Việc nạp song song có thật sự nhanh hơn nạp tuần tự: chưa đo.<br><sub>*Whether parallel loading is really faster than sequential: not measured.*</sub>
- Bài chưa qua bước đọc thử bởi người mới (newcomer read): chưa làm.<br><sub>*A newcomer read has not been done for this page.*</sub>

## 6. Nhìn lại / Looking back

- Nạp trước = gửi yêu cầu nạp, không di chuyển gì.<br><sub>*Warm-up = send load requests; nothing moves.*</sub>
- Mặc định: dòng 1 của mỗi thẻ `vlms`, `visions`, `voices`; `vlas` chỉ khi hỏi; dòng không có mô hình thì bỏ qua.<br><sub>*Default: line 1 of each `vlms`, `visions`, `voices` card; `vlas` only when asked; a line without a model is skipped.*</sub>
- Mức: `ok`, `warn` (dòng chính hỏng, còn dự phòng), `error` (không gì chạy); chưa nạp gì thì không bao giờ xanh.<br><sub>*Level: `ok`, `warn` (main failed, reserve works), `error` (nothing works); nothing loaded is never green.*</sub>

**Ba câu tự hỏi**<br><sub>*Three ask-yourself questions*</sub>

1. Robot có thẻ `detector` hai dòng, gọi `warmup_servers()` không tham số. Mấy yêu cầu nạp được gửi cho detector?<br><sub>*A robot has a two-line `detector` card and calls `warmup_servers()` with no arguments. How many load requests go to the detector?*</sub>
2. Dòng chính hỏng, dòng dự phòng chạy. `level` và `isdone` là gì?<br><sub>*The main line fails, the reserve works. What are `level` and `isdone`?*</sub>
3. Thẻ `visions` không khai mô hình. Kết quả có `ok` không, và `kinds` có mục `visions` không?<br><sub>*A `visions` card declares no model. Is the result `ok`, and does `kinds` have a `visions` entry?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Một. Chỉ dòng 1 được nạp, trừ khi gọi với `all_lines` (khi đó là hai).<br><sub>*One. Only line 1 is loaded, unless called with `all_lines` (then two).*</sub>
2. `level` là `warn`, `isdone` là `True` (cảnh D).<br><sub>*`level` is `warn`, `isdone` is `True` (scene D).*</sub>
3. Không `ok`: là `warn`. `kinds` không có mục `visions`; nó nằm trong `skipped` với lý do `no model declared` (cảnh F).<br><sub>*Not `ok`: it is `warn`. `kinds` has no `visions` entry; it is in `skipped` with the reason `no model declared` (scene F).*</sub>

</details>

## Phụ lục: file và dòng / Appendix: files and lines

| File | Dòng / Lines | Nội dung / What |
|---|---|---|
| [`core/warmup.py`](../../robot_agent/core/warmup.py) | 33-56 | `parse_kinds`, `_names` |
| [`core/warmup.py`](../../robot_agent/core/warmup.py#L58-L88) | 58-88 | chọn thẻ, dòng<br><sub>*pick cards and lines*</sub> |
| [`core/warmup.py`](../../robot_agent/core/warmup.py#L91-L116) | 91-116 | nạp một dòng, nạp tất cả<br><sub>*load one line, load all*</sub> |
| [`core/warmup.py`](../../robot_agent/core/warmup.py#L119-L175) | 119-175 | chấm mức, kết quả, điểm vào<br><sub>*grading, result, entry point*</sub> |
| [`tests/test_core_warmup.py`](../../tests/test_core_warmup.py) | 219 dòng / lines | máy chủ giả<br><sub>*fake servers*</sub> |
| [`docs/server_warmup.md`](../server_warmup.md) | | mô tả tính năng<br><sub>*feature description*</sub> |
| [`tools/warmup_demo.py`](tools/warmup_demo.py) | | demo chạy thật<br><sub>*the real run*</sub> |

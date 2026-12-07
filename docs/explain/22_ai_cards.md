# `robot_agent`, thẻ AI (AI cards): một tên, hai dòng máy chủ, một thẻ bắt buộc

# `robot_agent`, AI cards: one name, two server lines, one mandatory card

Robot cần hỏi một mô hình AI (hiểu câu, lập kế hoạch, nhìn ảnh, nghe tiếng). Máy chủ AI có thể sập, hoặc người dùng muốn đổi sang máy khác. Skill không nên biết địa chỉ máy chủ, cũng không nên chết khi một máy sập.

<sub>*The robot must ask an AI model (understand a sentence, plan, look at an image, listen). An AI server can go down, or the user may want another machine. A skill should not know server addresses, and should not die when one machine goes down.*</sub>

Mọi câu trả lời dưới đây là **kết quả chạy thật** của [`tools/ai_cards_demo.py`](tools/ai_cards_demo.py) với **máy chủ giả** (đối tượng Python, không mạng, không máy chủ LLM, không robot). Phần chưa chạy được ghi rõ ở cuối.

<sub>*Every answer below is a **real run** of [`tools/ai_cards_demo.py`](tools/ai_cards_demo.py) with **fake servers** (plain Python objects: no network, no LLM server, no robot). What was not run is listed at the end.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Thẻ (card):** một cái tên (`vlm`, `detector`, `stt`...) đứng cho "một việc AI". Skill chỉ gọi tên.<br><sub>*Card: one name (`vlm`, `detector`, `stt`...) that stands for "one AI job". A skill only calls the name.*</sub>
- **Dòng (line):** một máy chủ cụ thể trong thẻ (địa chỉ và mô hình). Một thẻ có một danh sách dòng có thứ tự.<br><sub>*Line: one concrete server inside a card (address and model). A card has an ordered list of lines.*</sub>
- **Dòng dự phòng (reserve line):** dòng 2, 3... chỉ được hỏi khi dòng trước hỏng.<br><sub>*Reserve line: line 2, 3... is asked only when the line before it fails.*</sub>

![The five steps of ai(name): name, card found, usable, line 1, reserve line](img/en/22_ai_card_call.svg)

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-thẻ-bắt-buộc-vlm-và-bí-danh--the-mandatory-card-vlm-and-its-alias) | Thẻ nào luôn phải có?<br><sub>*Which card must always exist?*</sub> |
| [2](#2-không-có-thẻ-thì-sao--what-if-there-is-no-card) | Không có thẻ thì sao?<br><sub>*What if there is no card?*</sub> |
| [3](#3-dòng-1-rồi-dòng-dự-phòng--line-1-then-the-reserve-line) | Máy chủ sập thì sao?<br><sub>*What if a server goes down?*</sub> |
| [4](#4-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## 1. Thẻ bắt buộc `vlm` và bí danh / The mandatory card `vlm` and its alias

Bước nào của robot không có thẻ riêng (`understand`, `translate`, `plan`, `verify`, `dialog`, `repair`) thì dùng **một thẻ chính**. Thẻ chính tên `vlm`, là thẻ duy nhất bắt buộc, không xóa hay đổi tên được. Tên cũ `llm` vẫn gọi được vì là **bí danh (alias)** của `vlm`, không phải một thẻ riêng.

<sub>*Every robot step that has no card of its own (`understand`, `translate`, `plan`, `verify`, `dialog`, `repair`) uses **one main card**. The main card is called `vlm`; it is the only mandatory card and cannot be deleted or renamed. The old name `llm` still works because it is an **alias** of `vlm`, not a card of its own.*</sub>

**Dự đoán:** `ai('llm')` và `ai('plan')` đều trả về thẻ tên `vlm`; `ai('detector')` (không ai khai báo) báo lỗi.

<sub>***Prediction:** `ai('llm')` and `ai('plan')` both return the card named `vlm`; `ai('detector')` (nobody declared it) raises an error.*</sub>

**Kết quả (phần A của demo):** đúng.

<sub>***Result (part A of the demo):** right.*</sub>

```text
main card: vlm
ai('vlm').name  = vlm
ai('llm').name  = vlm (alias)
ai('plan').name = vlm (a step card that does not exist -> main card)
```

Quy tắc "bước không có thẻ thì dùng thẻ chính" nằm ở một hàm nhỏ; thẻ `stt` thì **không** có thẻ thay thế (không phải bước).

<sub>*The rule "a step without a card uses the main card" lives in one small function; the `stt` card has **no** stand-in (it is not a step).*</sub>

🔗 **Mã nguồn / Code:** [`names.py`: main card, alias, step cards](../../robot_agent/core/ai_cards/names.py#L5-L9) ·
[`_entry`: a missing step card is the main card](../../robot_agent/core/ai_cards/call.py#L93-L98) ·
[`card_entry`: aliases count](../../robot_agent/core/device_manager.py#L496-L500) ·
[test: a step card that does not exist gives the main card](../../tests/test_ai_cards_call.py#L63-L67)

## 2. Không có thẻ thì sao / What if there is no card

Gọi tên một thẻ không tồn tại thì ném `CardNotConfigured`. Đây là lỗi **có thể bỏ qua**: một skill có thể làm việc không cần mô hình (chẳng hạn không có `detector`). Nhưng nếu thiếu chính `vlm` thì gần như skill nào hỏi mô hình cũng hỏng, nên lúc khởi động robot nói một câu rõ ràng chỉ việc cần làm.

<sub>*Calling a name that has no card raises `CardNotConfigured`. This is an error that **may be skipped**: a skill can work without a model (for example, no `detector`). But if `vlm` itself is missing, almost every skill that asks a model fails, so at start the robot says one clear sentence about what to do.*</sub>

**Dự đoán:** robot khai báo thẻ nhưng không có `vlm` sẽ in cảnh báo lúc khởi động và `ai('vlm')` ném `CardNotConfigured`.

<sub>***Prediction:** a robot that declares cards but no `vlm` prints a warning at start and `ai('vlm')` raises `CardNotConfigured`.*</sub>

**Kết quả (phần B và A):** đúng.

<sub>***Result (parts B and A):** right.*</sub>

```text
ai(detector) -> CardNotConfigured : AI card 'detector' is not configured: add card detector in the AI panel | is a CardError: True
problem said at start: AI card 'vlm' is missing (every skill that asks a model needs it): add card vlm in the AI panel
ai(vlm) -> CardNotConfigured : AI card 'vlm' is not configured: add card vlm in the AI panel
```

`CardNotConfigured` là con của `CardError`, nên ai bắt `CardError` bắt luôn nó. Ngoài ra `CardError` còn nói: thẻ sai loại (gọi `chat` trên thẻ ảnh), hoặc thẻ không còn dòng nào bật (phần E: `AI card 'off' has no enabled line`).

<sub>*`CardNotConfigured` is a child of `CardError`, so whoever catches `CardError` catches it too. `CardError` also covers a card of the wrong kind (calling `chat` on an image card) and a card with no line switched on (part E: `AI card 'off' has no enabled line`).*</sub>

🔗 **Mã nguồn / Code:** [`CardError`, `CardNotConfigured`](../../robot_agent/core/ai_cards/call.py#L12-L17) ·
[`ai()`: the checks in order](../../robot_agent/core/ai_cards/call.py#L101-L113) ·
[`main_card_problem`: the sentence said at start](../../robot_agent/core/ai_cards/problems.py#L12-L23) ·
[test: the main card is `vlm`, `llm` its alias](../../tests/test_ai_cards_mandatory.py#L22-L27)

## 3. Dòng 1, rồi dòng dự phòng / Line 1, then the reserve line

Một thẻ có thể có hai dòng. Dòng 1 trả lời trước. Nếu dòng 1 hỏng (không nối được, quá hạn, lỗi HTTP), thẻ **chuyển sang dòng 2**, và dòng 1 bị bỏ qua trong **thời gian nghỉ (cooldown)** 60 giây để robot không mất thời gian chờ một máy chết ở mọi câu hỏi. Dòng bị tắt (`enabled: false`) thì không được hỏi; khi đó dòng 2 trở thành dòng đầu.

<sub>*A card can have two lines. Line 1 answers first. If line 1 fails (cannot connect, timeout, HTTP error), the card **switches to line 2**, and line 1 is skipped for a **cooldown** of 60 seconds, so the robot does not waste time waiting for a dead machine on every question. A line that is switched off (`enabled: false`) is never asked; then line 2 becomes the first line.*</sub>

**Dự đoán (phần C):** (1) cả hai sống: dòng 1 trả lời. (2) dòng 1 sập: dòng 2 trả lời, `fallback` là `True`. (3) dòng 1 sống lại ngay: vẫn chỉ hỏi dòng 2 vì đang nghỉ. (4) hết nghỉ: quay về dòng 1. (5) cả hai sập: một lỗi `CardError` nêu cả hai dòng.

<sub>***Prediction (part C):** (1) both up: line 1 answers. (2) line 1 down: line 2 answers, `fallback` is `True`. (3) line 1 back at once: still only line 2 is asked, because of the cooldown. (4) cooldown over: back to line 1. (5) both down: one `CardError` that names both lines.*</sub>

**Kết quả:** (1) đến (4) đúng. **(5) sai:** lỗi là `PoolError`, không phải `CardError`.

<sub>***Result:** (1) to (4) right. **(5) wrong:** the error is a `PoolError`, not a `CardError`.*</sub>

```text
1 both up   : answered by http://fake-vision:2 | used = {'line': 0, 'label': 'fake-vision:2', 'model': 'det-a', 'fallback': False}
2 line 1 down: answered by http://fake-vision-2:2 | used = {'line': 1, 'label': 'fake-vision-2:2', 'model': 'det-b', 'fallback': True}
  pool state : [('down', 'unreachable'), ('ok', '')]
3 line 1 back: servers asked = ['http://fake-vision-2:2'] (line 1 is in its cooldown)
4 cooldown over: servers asked = ['http://fake-vision:2'] | used = {'line': 0, 'label': 'fake-vision:2', 'model': 'det-a', 'fallback': False}
5 both down : PoolError : detector: every server failed — #1 fake-vision:2: unreachable; #2 fake-vision-2:2: unreachable
```

Bước (4) tôi **không chờ 60 giây**: demo đặt `until = 0` bằng tay để giả vờ hết nghỉ. Phần D cho thẻ `vlm` thật (hỏi bằng `chat`) với dòng 1 bị tắt: `reply: answer of http://fake-llm-2:1/api/chat`, `used = {'line': 1, ..., 'fallback': True}`, `enabled lines: [1]`.

<sub>*In step (4) I did **not wait 60 seconds**: the demo sets `until = 0` by hand to pretend the cooldown is over. Part D uses a real `vlm` card (asked with `chat`) whose line 1 is switched off: `reply: answer of http://fake-llm-2:1/api/chat`, `used = {'line': 1, ..., 'fallback': True}`, `enabled lines: [1]`.*</sub>

`card.used` cho biết dòng nào vừa trả lời; `fallback` là `True` khi đó không phải dòng 1. Nhờ đó giao diện hiển thị được "đang chạy bằng máy dự phòng".

<sub>*`card.used` says which line just answered; `fallback` is `True` when it was not line 1. This is how a dashboard can show "running on the reserve machine".*</sub>

🔗 **Mã nguồn / Code:** [`Card._call` and `_note`](../../robot_agent/core/ai_cards/call.py#L28-L61) ·
[`ServerPool.order`: servers not in a cooldown first](../../robot_agent/connect/pool.py#L268-L272) ·
[`ServerPool.mark`: a failure starts the cooldown](../../robot_agent/connect/pool.py#L277-L285) ·
[`ServerPool.call`: first server that answers](../../robot_agent/connect/pool.py#L371-L394) ·
[test: a failed line is skipped for the cooldown](../../tests/test_ai_cards_call.py#L31-L39) ·
[the fake servers](../../tests/ai_cards_support.py#L21-L60)

## 4. Nhìn lại / Looking back

- Skill gọi một **tên** (`ai('plan')`), không biết địa chỉ máy chủ.<br><sub>*A skill calls a **name** (`ai('plan')`), never a server address.*</sub>
- `vlm` là thẻ bắt buộc duy nhất; bước không có thẻ riêng dùng nó; `llm` chỉ là bí danh.<br><sub>*`vlm` is the only mandatory card; a step without its own card uses it; `llm` is only an alias.*</sub>
- Thiếu thẻ: `CardNotConfigured` (có thể bỏ qua). Dòng 1 hỏng: dòng 2 trả lời, dòng 1 nghỉ 60 giây.<br><sub>*Missing card: `CardNotConfigured` (may be skipped). Line 1 fails: line 2 answers, line 1 rests for 60 seconds.*</sub>

### Tự hỏi / Ask yourself

1. Robot khai báo thẻ nhưng quên `vlm`. Skill nào sẽ hỏng, và robot báo ở đâu?<br><sub>*A robot declares cards but forgets `vlm`. Which skills break, and where does the robot say so?*</sub>
2. Dòng 1 sập lúc 10:00:00 và sống lại lúc 10:00:10. Câu hỏi lúc 10:00:20 đi đến dòng nào, vì sao?<br><sub>*Line 1 goes down at 10:00:00 and is back at 10:00:10. Which line gets the question at 10:00:20, and why?*</sub>
3. Một skill chỉ bắt `CardError` quanh `card.predict()`. Cả hai dòng sập. Chuyện gì xảy ra?<br><sub>*A skill catches only `CardError` around `card.predict()`. Both lines are down. What happens?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Mọi skill hỏi mô hình mà không có thẻ riêng (các bước `plan`, `understand`...) vì chúng dùng `vlm`. Robot nói lúc khởi động (`AI card 'vlm' is missing ...`) và trong `/ai/cards`.<br><sub>*Every skill that asks a model without a card of its own (the `plan`, `understand` steps...), because they use `vlm`. The robot says so at start (`AI card 'vlm' is missing ...`) and in `/ai/cards`.*</sub>
2. Dòng 2, vì dòng 1 còn nghỉ đến 10:01:00 dù đã sống lại.<br><sub>*Line 2, because line 1 rests until 10:01:00 even though it is back.*</sub>
3. `PoolError` (con của `RuntimeError`) đi thẳng lên, không bị bắt. Xem mục dưới.<br><sub>*A `PoolError` (a `RuntimeError`) goes straight up, uncaught. See the section below.*</sub>

</details>

## Chỗ thực tế không khớp với ý tưởng / Where reality does not match the idea

- **`PoolError` không phải `CardError`.** Docstring của `ai()` nói "CardError: not configured, not of *kind*, or no enabled line" và mọi lỗi của thẻ dùng `CardError`, nhưng khi mọi dòng cùng sập, lỗi đến từ pool là `PoolError(RuntimeError)`. Ngoài `connect/pool.py`, tôi không thấy mã nào trong `robot_agent/` nhắc tên `PoolError` (tìm bằng grep), nên một skill chỉ bắt `CardError` sẽ bị lỗi lọt qua. Tôi **không sửa** (bài chỉ là tài liệu).<br><sub>*`PoolError` is not a `CardError`. The docstring of `ai()` lists the `CardError` cases and every card error uses `CardError`, but when every line is down the error from the pool is `PoolError(RuntimeError)`. Outside `connect/pool.py` I found no code in `robot_agent/` that names `PoolError` (grep), so a skill that catches only `CardError` lets it through. I did **not fix** it (this page is documentation only).*</sub>
- **Cooldown không chờ thật:** tôi đặt `until = 0` thay vì chờ 60 giây.<br><sub>*The cooldown was not really waited: I set `until = 0` instead of waiting 60 seconds.*</sub>
- **Hai kiểu hỏi hơi khác nhau:** `chat()` gọi thẳng client của pool rồi ghi `used` từ `pool.last_used`, còn `predict`, `transcribe`, `post` đi qua `Card._call`. Cùng kết quả, hai đường code.<br><sub>*Two slightly different paths: `chat()` calls the pool's client directly and records `used` from `pool.last_used`, while `predict`, `transcribe` and `post` go through `Card._call`. Same result, two code paths.*</sub>

## Chưa kiểm tra / Not checked

- Máy chủ thật (Ollama, visionserve, Whisper, VLA, API đám mây), thời gian thật 60 giây, độ chậm (`slow`) và thẻ có khóa API: **chưa chạy**.<br><sub>*Real servers (Ollama, visionserve, Whisper, VLA, cloud APIs), a real 60-second wait, the `slow` state and cards with an API key: **not run**.*</sub>
- Migration từ cấu hình cũ, API HTTP `/ai/cards` và việc khởi tạo thẻ khai báo của robot: **chưa chạy** trong bài này (chỉ nhắc tên).<br><sub>*Migration from the old configuration, the `/ai/cards` HTTP API and creating the declared cards of a robot: **not run** in this page (only named).*</sub>
- Bài chưa qua bước "newcomer read" (một người đọc chỉ có trang này).<br><sub>*Not yet through a newcomer read (a reader given only this page).*</sub>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Nội dung / What |
|---|---|---|
| [`core/ai_cards/names.py`](../../robot_agent/core/ai_cards/names.py#L1-L16) | 1-16 | `vlm`, `llm` alias, step cards |
| [`core/ai_cards/call.py`](../../robot_agent/core/ai_cards/call.py#L1-L123) | 1-123 | `ai()`, `Card`, errors |
| [`core/ai_cards/problems.py`](../../robot_agent/core/ai_cards/problems.py#L1-L34) | 1-34 | what is wrong with the main card |
| [`connect/pool.py`](../../robot_agent/connect/pool.py#L246-L394) | 246-394 | `ServerPool`: order, mark, call |
| [`tests/ai_cards_support.py`](../../tests/ai_cards_support.py#L21-L60) | 21-60 | fake servers |
| [`tools/ai_cards_demo.py`](tools/ai_cards_demo.py) | whole file | the real run of this page |

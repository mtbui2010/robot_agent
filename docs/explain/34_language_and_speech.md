# Ngôn ngữ và giọng nói: robot nghe tiếng Hàn, nghĩ bằng tiếng Anh, trả lời tiếng Hàn

# Language and speech: the robot hears Korean, thinks in English, answers in Korean

Bài này đi theo đường của một câu nói: từ micro, qua thẻ `stt`, qua lớp ngôn ngữ, vào lõi, rồi quay ra loa. Mỗi bước chỉ thêm **một** ý mới. Tên trong code chỉ xuất hiện sau khi đã hiểu ý.

<sub>*This page follows one spoken sentence: from the microphone, through the `stt` card, through the language layer, into the core, and back out to the speaker. Each step adds **one** new idea. A name from the code appears only after the idea is explained.*</sub>

Mọi kết quả trong bài là **lần chạy thật** của [`tools/language_speech_demo.py`](tools/language_speech_demo.py) với **đồ giả**: client Whisper giả, bộ dịch giả, gTTS giả. Không có ROS, máy chủ, mạng hay micro. Lần chạy: Python của môi trường `sym`, 27 ca, 25 ca đoán đúng ngay lần đầu (2 ca sai, nói rõ ở bước 5).

<sub>*Every result here is a **real run** of [`tools/language_speech_demo.py`](tools/language_speech_demo.py) with **fakes**: a fake Whisper client, a fake translator, a fake gTTS. No ROS, no server, no network, no microphone. Run: the `sym` environment's Python, 27 cases, 25 predicted right at the first try (2 were wrong, told in step 5).*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| [1](#1-ý-tưởng-lõi-nói-tiếng-anh--the-idea-an-english-core) | Robot hiểu tiếng Hàn bằng cách nào?<br><sub>*How does the robot understand Korean?*</sub> |
| [2](#2-ngôn-ngữ-là-dữ-liệu-không-phải-code--a-language-is-data-not-code) | Ngôn ngữ nằm ở đâu trong repo?<br><sub>*Where does a language live in the repo?*</sub> |
| [3](#3-nghe-từ-âm-thanh-đến-chữ--hearing-from-sound-to-text) | Âm thanh thành chữ thế nào?<br><sub>*How does sound become text?*</sub> |
| [4](#4-hai-ngôn-ngữ-vào-cùng-lúc--two-languages-in-one-run) | Người dùng nói cả Hàn lẫn Anh thì sao?<br><sub>*What if the user speaks both Korean and English?*</sub> |
| [5](#5-gợi-ý-từ-vựng-cho-bộ-nghe--a-vocabulary-hint-for-the-listener) | Làm sao bộ nghe đỡ nghe nhầm tên phòng?<br><sub>*How does the listener stop mishearing room names?*</sub> |
| [6](#6-từ-chữ-hàn-sang-tiếng-anh--from-korean-text-to-english) | Câu tiếng Hàn thành tiếng Anh ra sao?<br><sub>*How does a Korean sentence become English?*</sub> |
| [7](#7-nói-lại-thang-bốn-bậc--speaking-back-a-four-rung-ladder) | Robot nói lại bằng tiếng Hàn thế nào?<br><sub>*How does the robot say it back in Korean?*</sub> |
| [8](#8-giọng-nói-tts--the-voice-tts) | Chữ thành tiếng ở đâu?<br><sub>*Where does text become sound?*</sub> |
| [9](#9-nhìn-lại--looking-back) | Nhớ được gì?<br><sub>*What should you remember?*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Gói ngôn ngữ (language pack):** một tệp JSON cho mỗi ngôn ngữ, chứa chữ, mẫu câu, quy tắc của ngôn ngữ đó. Code không biết tên ngôn ngữ nào.<br><sub>*Language pack: one JSON file per language with the words, patterns and rules of that language. The code names no language.*</sub>
- **Thẻ `stt` (stt card):** một khai báo "máy chủ nhận dạng giọng nói nào" (Whisper). Không có thẻ thì robot không nghe được.<br><sub>*The `stt` card: a declaration of "which speech-recognition server" (Whisper). No card, no hearing.*</sub>
- **Lớp ngôn ngữ (language adapter):** một module duy nhất, `LanguageAdapter`, dịch câu vào sang tiếng Anh (`hear`) và câu ra sang ngôn ngữ của người dùng (`speak`).<br><sub>*Language adapter: one module, `LanguageAdapter`, that turns what comes in into English (`hear`) and what goes out into the user's language (`speak`).*</sub>

## 1. Ý tưởng: lõi nói tiếng Anh / The idea: an English core

Người dùng nói tiếng Hàn. Nếu mỗi phần của robot (hiểu câu, lập kế hoạch, kiểm an toàn, nhật ký) đều phải biết tiếng Hàn thì thêm tiếng Nhật là viết lại tất cả.

<sub>*The user speaks Korean. If every part of the robot (understanding, planning, the safety gate, the logs) had to know Korean, adding Japanese would mean rewriting all of it.*</sub>

Vì vậy lõi chỉ làm việc bằng tiếng Anh. Ngôn ngữ của người dùng chỉ là **lớp vỏ I/O**: câu vào được dịch sang tiếng Anh **một lần**, câu ra được dịch ngược lại. Bản gốc của người dùng không bị thay: lõi vẫn giữ nó để kiểm độ phủ và đọc lại.

<sub>*So the core works only in English. The user's language is just an **I/O shell**: what comes in is translated to English **once**, what goes out is translated back. The user's original is never replaced: the core keeps it for the coverage check and the read-back.*</sub>

![The round trip: hear, to English, English core, to the user, say](img/en/34_language_round_trip.svg)

Hai ô màu xanh là lớp ngôn ngữ. Mọi thứ nằm giữa chúng là tiếng Anh.

<sub>*The two blue boxes are the language adapter. Everything between them is English.*</sub>

🔗 **Mã nguồn / Code:** [module doc and `LanguageAdapter`](../../robot_agent/core/planning/language.py#L1-L30) · [the `hear` method](../../robot_agent/core/planning/language.py#L539-L555) · [the `speak` method](../../robot_agent/core/planning/language.py#L434-L445)

## 2. Ngôn ngữ là dữ liệu, không phải code / A language is data, not code

Quy tắc 14 của repo: không để từ ngữ của một ngôn ngữ trong lõi. Chúng nằm trong gói ngôn ngữ, và thiếu dữ liệu thì tính năng **không làm gì** (không lỗi).

<sub>*Rule 14 of the repo: no words of a language in the core. They live in a language pack, and missing data means the feature **does nothing** (no error).*</sub>

Dự đoán trước: có 5 gói (`en`, `ja`, `ko`, `vi`, `zh`); `vi` không có khối `script` nhưng vẫn là ngôn ngữ dịch được; `fr` không có gói. Kết quả: **đúng cả ba**.

<sub>*Prediction first: 5 packs (`en`, `ja`, `ko`, `vi`, `zh`); `vi` has no `script` block yet is still a translate target; `fr` has no pack. Result: **all three right**.*</sub>

```
ko pack keys: ['ask_next', 'asr', 'detect_marks', 'dialogue', 'dialogue_ext', 'grammar', 'guard', 'heat_safety',
               'lang', 'name', 'particles', 'patterns', 'register', 'script', 'speech', 'words']
vi pack keys: ['answer_unsure', 'articles', 'detect_marks', 'dialogue', 'dialogue_ext', 'grammar', 'latin_script',
               'name', 'non_ascii_min', 'object_aliases', 'patterns', 'register', 'review', 'words']
```

Hai gói rất khác nhau: tiếng Hàn nhận ra bằng bảng chữ (`script`), tiếng Việt viết bằng chữ Latin nên nhận ra bằng tỉ lệ chữ có dấu (`latin_script`, `non_ascii_min`). Hàm `localized(text, lang)` đọc đúng những khối đó để trả lời "câu này đã ở ngôn ngữ X chưa?". Dự đoán: `[True, False, False, True, False, True]` cho 6 câu mẫu (Hàn thật, Anh trong lượt Hàn, Hàn lẫn chữ Anh, Việt có dấu, Anh trong lượt Việt, và `fr` không có gói). Kết quả: **đúng**. Câu cuối đúng vì "không có gói thì luôn coi là xong" (không gì chứng minh được là sai).

<sub>*The two packs are very different: Korean is recognised by its alphabet (`script`), Vietnamese is written in Latin letters, so it is recognised by the share of accented letters (`latin_script`, `non_ascii_min`). `localized(text, lang)` reads exactly those blocks to answer "is this sentence already in language X?". Prediction: `[True, False, False, True, False, True]` for six samples (real Korean, English in a Korean run, Korean mixed with an English word, accented Vietnamese, English in a Vietnamese run, and `fr` with no pack). Result: **right**. The last one is true because "no pack means always counted as done" (nothing can prove it wrong).*</sub>

🔗 **Mã nguồn / Code:** [what a pack may hold](../../robot_agent/core/planning/langdata.py#L1-L40) · [`languages()` and `get()`](../../robot_agent/core/planning/langdata.py#L86-L100) · [`LANGS` read from the packs](../../robot_agent/core/planning/language.py#L48-L80) · [`localized`](../../robot_agent/core/planning/language.py#L121-L143)

## 3. Nghe: từ âm thanh đến chữ / Hearing: from sound to text

Micro cho ra mẫu âm thanh. Một máy chủ Whisper (thẻ `stt`) biến chúng thành chữ qua một API chuẩn kiểu OpenAI. `WhisperClient` gửi âm thanh kèm ngôn ngữ (`language`), danh sách từ nên đợi (`prompt`) và bộ lọc im lặng (`vad_filter`).

<sub>*The microphone gives samples. A Whisper server (the `stt` card) turns them into text through an OpenAI-style API. `WhisperClient` sends the audio with the language (`language`), a list of words to expect (`prompt`) and a silence filter (`vad_filter`).*</sub>

Whisper có tật: trên im lặng hay tiếng ồn nó bịa ra câu ("다음 영상에서 만나요"), hoặc lặp một từ mãi. Client loại ba thứ: câu bịa đã biết (danh sách nằm trong **gói ngôn ngữ**, khối `grammar.asr_hallucinations`), đoạn có `compression_ratio` trên 2.4, và bản lặp (một từ chiếm từ 60% trở lên của ít nhất 4 từ).

<sub>*Whisper has a habit: over silence or noise it invents sentences, or repeats one word forever. The client drops three things: known inventions (the list lives in the **language packs**, block `grammar.asr_hallucinations`), segments with `compression_ratio` above 2.4, and repetition (one word making up at least 60% of 4 or more words).*</sub>

Dự đoán, rồi kết quả (client thật, đường HTTP giả):

<sub>*Prediction, then result (the real client, a fake HTTP session):*</sub>

- `clean_transcript` cho câu bịa, câu lặp, câu thật, câu trống: dự đoán `['', '', 'bring me the cup', '']` → **đúng**. Có 12 câu bịa trong các gói.<br><sub>*`clean_transcript` on an invention, a repetition, a real sentence, and a blank: predicted `['', '', 'bring me the cup', '']`, **right**. The packs hold 12 inventions.*</sub>
- `transcribe` với hai đoạn (một đoạn sạch, một đoạn nén 3.1): giữ `물 주세요`, form gửi `language=ko`, `prompt`, `vad_filter=true`, và nhớ `last_language='ko'` → **đúng cả ba**.<br><sub>*`transcribe` with two segments (one clean, one compressed at 3.1): keeps `물 주세요`, the form carries `language=ko`, `prompt`, `vad_filter=true`, and `last_language='ko'` is remembered: **all three right**.*</sub>

Thẻ nào là "thẻ `stt`"? `DeviceManager.stt_client` chọn: robot có thẻ AI thì **chỉ** dùng thẻ `stt` (không có đường lùi); không có thẻ thì dùng kết nối giọng nói đầu tiên.

<sub>*Which one is "the `stt` card"? `DeviceManager.stt_client` picks it: a robot with AI cards uses **only** the `stt` card (no fallback); a robot without cards takes the first speech connection.*</sub>

🔗 **Mã nguồn / Code:** [the client's `transcribe`](../../robot_agent/connect/stt/__init__.py#L95-L133) · [`clean_transcript`](../../robot_agent/connect/stt/__init__.py#L45-L65) · [`stt_client` picks the card](../../robot_agent/core/device_manager.py#L540-L549) · [`speech_to_text` with no card](../../robot_agent/utils.py#L431-L434)

## 4. Hai ngôn ngữ vào cùng lúc / Two languages in one run

Một người nói tiếng Hàn lúc này, tiếng Anh lúc khác. Nếu Whisper bị ghim vào tiếng Hàn, câu tiếng Anh thành rác Hangul. Chế độ `auto` (người dùng chọn `lang: auto` trên bảng điều khiển) làm hai việc: nghe **không ghim**, hỏi Whisper "đây là tiếng gì", rồi chỉ nhận câu trả lời khi tiếng đó nằm trong danh sách ứng viên **và** câu đủ dài (ít nhất 6 chữ cái). Ngược lại, nghe lại **có ghim** theo ngôn ngữ đang dùng.

<sub>*A person speaks Korean now and English later. If Whisper is pinned to Korean, an English sentence becomes Hangul garbage. The `auto` mode (the user picks `lang: auto` on the dashboard) does two things: it listens **unpinned**, asks Whisper "which language was that", and takes the answer only when that language is among the candidates **and** the phrase is long enough (at least 6 letters). Otherwise it listens again **pinned** to the language in use.*</sub>

Ba ca với client giả hai ngôn ngữ (`candidates=['ko','en']`, lượt chạy tiếng Hàn). Dự đoán cả ba đều đúng và **đúng**:

<sub>*Three cases with a fake two-language client (`candidates=['ko','en']`, a Korean run). All three predicted right, and **right**:*</sub>

| Ca / Case | Whisper nghe không ghim / Unpinned | Kết quả / Result | Số lần gọi / Calls |
|---|---|---|---|
| câu Anh rõ ràng<br><sub>*a clear English sentence*</sub> | `en`, "please bring me the noodles" | `en`, nhận luôn<br><sub>*`en`, taken*</sub> | `[None]` |
| câu ngắn "Nay"<br><sub>*the short "Nay"*</sub> | `en` | `ko` "네": quá ngắn, nghe lại ghim `ko`<br><sub>*`ko` "네": too short, heard again pinned to `ko`*</sub> | `[None, 'ko']` |
| tiếng Nhật (không là ứng viên)<br><sub>*Japanese (not a candidate)*</sub> | `ja` | `ko`, nghe lại ghim `ko`<br><sub>*`ko`, heard again pinned to `ko`*</sub> | `[None, 'ko']` |

Chữ "Nay" ở dòng hai là lý do có ngưỡng 6 chữ cái: "네" (có) bị Whisper nghe thành "Nay" (tiếng Anh). Ngôn ngữ nghe được còn được ghi lại để lượt sau biết (`last_stt_language()`).

<sub>*The "Nay" in row two is why the 6-letter floor exists: "네" (yes) is heard by Whisper as "Nay" (English). The language heard is also stored so the next turn knows (`last_stt_language()`).*</sub>

🔗 **Mã nguồn / Code:** [`speech_to_text` and its `auto` branch](../../robot_agent/utils.py#L388-L430) · [`_too_short`](../../robot_agent/utils.py#L383-L385) · [`start_run_language`: `auto` switch](../../robot_agent/core/languages.py#L116-L130) · [the repo's own test with a fake Whisper](../../tests/test_detect_language.py#L1-L48)

## 5. Gợi ý từ vựng cho bộ nghe / A vocabulary hint for the listener

Whisper nghe "Story Room" cho "study room". Nếu cho nó tên các chỗ trong nhà trước, nó nghiêng về chúng. `stt_hint` lấy tên phòng và đồ vật từ ENV (môi trường nhà) mà robot **đã có**, chỉ giữ tên cùng bảng chữ với ngôn ngữ của lượt chạy, bỏ tên người, rồi ghép vào `prompt`. Mặc định **tắt** (`ROBOT_AGENT_STT_HINT=1` để bật), tối đa 400 ký tự.

<sub>*Whisper hears "Story Room" for "study room". If it is given the names of the places in the home first, it leans to them. `stt_hint` takes the room and object names from the ENV (the home) the robot **already has**, keeps only names in the same script as the run's language, leaves out people's names, and merges them into the `prompt`. **Off** by default (`ROBOT_AGENT_STT_HINT=1` turns it on), at most 400 characters.*</sub>

Hai dự đoán **sai** (đã ghi nguyên văn trong demo):

<sub>*Two predictions were **wrong** (kept as written in the demo):*</sub>

- Gợi ý tiếng Anh: tôi đoán `study room, study desk, mug`; thật ra là `study room, kitchen, study desk, mug`. Tôi quên rằng **mọi tên phòng** đều thành từ gợi ý, kể cả "kitchen" của cái cốc.<br><sub>*English hint: I predicted `study room, study desk, mug`; the real one is `study room, kitchen, study desk, mug`. I forgot that **every room name** becomes a hint word, including the "kitchen" of the mug.*</sub>
- `merge("one two", "two, 머그컵")`: tôi đoán `one two, 머그컵`; thật ra `one two 머그컵`. Prompt của người gọi và từ mới được nối bằng **dấu cách**, không dấu phẩy.<br><sub>*`merge("one two", "two, 머그컵")`: I predicted `one two, 머그컵`; the real one is `one two 머그컵`. The caller's prompt and the new words are joined by a **space**, not a comma.*</sub>

Các ca còn lại **đúng**: gợi ý tiếng Hàn `서재 책상, 머그컵` (không có tên người, không có bí danh tiếng Anh); tắt mặc định, giới hạn 400.

<sub>*The other cases were **right**: the Korean hint is `서재 책상, 머그컵` (no person, no English alias); off by default, limit 400.*</sub>

🔗 **Mã nguồn / Code:** [`names`](../../robot_agent/core/planning/stt_hint.py#L35-L52) · [`vocabulary` and `merge`](../../robot_agent/core/planning/stt_hint.py#L55-L71) · [where `speech_to_text` adds it](../../robot_agent/utils.py#L363-L375) · [its test](../../tests/test_stt_hint.py#L1-L20)

## 6. Từ chữ Hàn sang tiếng Anh / From Korean text to English

Có chữ rồi. `hear` quyết định có cần dịch không, và chỉ dịch khi cần. Không dịch (không tốn lần gọi nào) nếu: lượt chạy là tiếng Anh, câu trống, `input_pivot` là `none`, hay câu **không có dấu hiệu** của ngôn ngữ khác (`detect_marks` trong gói). Đã dịch rồi thì dùng lại bản cũ.

<sub>*Now there is text. `hear` decides whether to translate, and translates only when needed. No translation (no call at all) when: the run is English, the text is empty, `input_pivot` is `none`, or the text has **no marks** of another language (`detect_marks` in the packs). A text translated before is reused.*</sub>

Câu dịch bị **không tin** (`trusted=False`) khi bộ dịch đáp `UNCLEAR` (tiếng ồn), khi kết quả không phải tiếng Anh, hay khi mất tên một chỗ mà câu gốc có. Khi đó robot hỏi người dùng nói lại.

<sub>*A translation is **distrusted** (`trusted=False`) when the translator answers `UNCLEAR` (noise), when its output is not English, or when it lost the name of a place the original had. The robot then asks the user to repeat.*</sub>

Bộ dịch giả, từng ca (dự đoán đúng cả bốn):

<sub>*A fake translator, case by case (all four predicted right):*</sub>

| Ca / Case | Kết quả / Result | Tổng số lần gọi bộ dịch / Translator calls so far |
|---|---|---|
| `머그컵을 가져와`<br><sub>*"bring the mug", in Korean*</sub> | `Heard(original='머그컵을 가져와', english='Bring the mug.', trusted=True)` | 1 |
| cùng câu lần hai<br><sub>*the same text again*</sub> | lấy từ bộ nhớ<br><sub>*from the cache*</sub> | 1 |
| `Bring the mug.` (tiếng Anh trong lượt Hàn)<br><sub>*English in a Korean run*</sub> | không dịch<br><sub>*not translated*</sub> | 1 |
| `으으 음` (tiếng ồn)<br><sub>*noise*</sub> | `trusted=False`, lý do "the text is not an understandable sentence" | 2 |

🔗 **Mã nguồn / Code:** [`hear`](../../robot_agent/core/planning/language.py#L539-L555) · [`_translate_in`: the checks on the translation](../../robot_agent/core/planning/language.py#L557-L583) · [`untrusted`](../../robot_agent/core/planning/language.py#L600-L603) · [the translate prompt](../../robot_agent/core/planning/language.py#L90-L93)

## 7. Nói lại: thang bốn bậc / Speaking back: a four-rung ladder

Lõi đưa ra một câu (tiếng Anh, hay một "câu có khóa" `LocalText`). `speak` phải biến nó thành tiếng Hàn **mà không bịa**. Nó thử từng bậc, bậc rẻ đứng trước:

<sub>*The core hands over a sentence (English, or a "keyed sentence", `LocalText`). `speak` must turn it into Korean **without inventing**. It tries one rung after another, the cheap ones first:*</sub>

![The speak ladder: pack phrase, cache, translator, guard, plain phrase](img/en/34_speak_ladder.svg)

1. **Câu của gói** (không gọi mô hình): robot có câu tiếng Hàn cho khóa đó thì dùng.<br><sub>***Pack phrase** (no model call): if the robot has Korean text for that key, use it.*</sub>
2. **Bộ nhớ:** cùng câu, cùng ngôn ngữ thì dùng lại.<br><sub>***Cache:** the same text in the same language is reused.*</sub>
3. **Bộ dịch:** có ngân sách số lần gọi, thử tối đa hai lần, lần hai nói rõ sai ở đâu.<br><sub>***Translator:** a budgeted call, at most two tries, the second names what was wrong.*</sub>
4. **Cổng kiểm (guard):** kết quả phải đúng bảng chữ, không còn chữ Anh (trừ tên cần giữ). Hỏng thì tới bậc cuối: **câu thường** của gói, **cùng loại** (câu hỏi vẫn là câu hỏi).<br><sub>***Guard:** the result must be in the right script with no English words left (except names to keep). If it fails, the last rung: the pack's **plain phrase** of the **same kind** (a question stays a question).*</sub>

Dự đoán rồi kết quả, ghi tổng số lần gọi:

<sub>*Prediction, then result, with the running number of calls:*</sub>

| Ca / Case | Kết quả / Result | Lần gọi / Calls |
|---|---|---|
| `LocalText("q_repeat")` | `다시 말씀해 주시겠어요?` từ gói<br><sub>*from the pack*</sub> | 2 (không tăng / unchanged) |
| `"Where shall I put it?"` | `어디에 둘까요?` dịch một lần<br><sub>*translated once*</sub> | 3 |
| câu đó lần hai<br><sub>*the same line again*</sub> | `어디에 둘까요?` từ bộ nhớ<br><sub>*from the cache*</sub> | 3 |
| bộ dịch trả lại tiếng Anh<br><sub>*translator answers English*</sub> | `죄송해요, 지금은 말씀드리기 어려워요.` (câu thường của gói), đếm 1 lần lùi<br><sub>*the pack's plain phrase, 1 fallback counted*</sub> | 2 trong bộ đếm mới / 2 on a fresh counter |
| lượt chạy tiếng Anh<br><sub>*an English run*</sub> | giữ nguyên, không dịch<br><sub>*unchanged, no translation*</sub> | không tăng / unchanged |

Cả năm dòng **đúng dự đoán**. Dòng bốn cho thấy bộ dịch được gọi **hai lần** (lần thử + một lần thử lại) rồi cổng kiểm từ chối cả hai. Gói không có câu thường thì mới trả câu tiếng Anh, và đếm vào `_say_not_in_lang`.

<sub>*All five rows were **right**. Row four shows the translator is called **twice** (the try and one retry) and the guard refuses both. Only when the pack has no plain phrase does the English text come out, counted in `_say_not_in_lang`.*</sub>

🔗 **Mã nguồn / Code:** [`_speak`: the ladder](../../robot_agent/core/planning/language.py#L447-L477) · [`_translate_out`: two tries](../../robot_agent/core/planning/language.py#L494-L513) · [`_fallback`: the plain phrase](../../robot_agent/core/planning/language.py#L515-L537) · [`speech.guard`](../../robot_agent/core/planning/speech.py#L255-L282) · [`phrase`: robot, pack, shipped](../../robot_agent/core/planning/speech.py#L176-L198) · [shipped phrases](../../robot_agent/core/pack/phrases.py#L1-L40)

## 8. Giọng nói: TTS / The voice: TTS

Câu đã là tiếng Hàn, còn phải thành âm thanh. Có **hai đường** TTS (text to speech), cả hai dùng gTTS (cần internet):

<sub>*The sentence is Korean now; it still has to become sound. There are **two roads** for TTS (text to speech), both using gTTS (which needs the internet):*</sub>

- **Loa của robot:** `utils.text2voice` đọc qua thiết bị âm thanh.<br><sub>***The robot's speaker:** `utils.text2voice` plays through the audio device.*</sub>
- **Bảng điều khiển:** `GET /tts?text=&lang=` trả mp3 (`core/tts.py`), vì ghi màn hình không bắt được giọng nói của trình duyệt. Từ trên 600 ký tự bị từ chối, câu giống nhau được lưu 64 mục.<br><sub>***The dashboard:** `GET /tts?text=&lang=` returns an mp3 (`core/tts.py`), because screen recording cannot capture the browser's own voice. More than 600 characters are refused, repeated sentences are cached (64 entries).*</sub>

Với gTTS giả, dự đoán đúng cả ba: hai lần gọi cùng câu chỉ dựng một lần (`(b'ID3fake', 1)`); `"KOREAN"` bị cắt thành `ko`; câu trống và câu dài hơn 600 ký tự bị `TtsError` (`empty text`, `text longer than 600 characters`).

<sub>*With a fake gTTS all three were predicted right: two calls with the same text build once (`(b'ID3fake', 1)`); `"KOREAN"` is cut to `ko`; an empty text and one over 600 characters raise `TtsError` (`empty text`, `text longer than 600 characters`).*</sub>

🔗 **Mã nguồn / Code:** [`synthesize_mp3`](../../robot_agent/core/tts.py#L21-L38) · [the `/tts` route](../../robot_agent/api/tts.py#L17-L28) · [`text2voice`](../../robot_agent/utils.py#L133-L175) · [its test](../../tests/test_tts.py#L1-L60)

## 9. Nhìn lại / Looking back

- Lõi chỉ nói tiếng Anh; ngôn ngữ người dùng là lớp vỏ, qua **một** module (`LanguageAdapter`).<br><sub>*The core speaks only English; the user's language is a shell, through **one** module (`LanguageAdapter`).*</sub>
- Ngôn ngữ là **gói dữ liệu**; thiếu dữ liệu thì tính năng không làm gì, không đoán.<br><sub>*A language is a **data pack**; with missing data the feature does nothing, it does not guess.*</sub>
- Nghe: Whisper qua thẻ `stt`, lọc câu bịa; chế độ `auto` cho hai ngôn ngữ, ngưỡng 6 chữ cái.<br><sub>*Hearing: Whisper through the `stt` card, inventions filtered; `auto` gives two languages, with a 6-letter floor.*</sub>
- Nói: thang câu của gói, bộ nhớ, bộ dịch, cổng kiểm, câu thường; không bao giờ để robot nói tiếng Anh với người nói tiếng Hàn nếu gói có câu thay.<br><sub>*Speaking: pack phrase, cache, translator, guard, plain phrase; the robot never speaks English to a Korean speaker if the pack has a replacement.*</sub>

### Tự hỏi / Ask yourself

1. Người dùng nói "네" nhưng Whisper nghe không ghim ra "Nay" (tiếng Anh). Robot làm gì và vì sao?<br><sub>*The user says "네" but unpinned Whisper hears "Nay" (English). What does the robot do and why?*</sub>
2. Thêm tiếng Nhật đầy đủ (hiểu "nếu... thì", chặn câu bịa) cần sửa code Python không?<br><sub>*Does adding full Japanese support (understanding "if... then", filtering inventions) need Python changes?*</sub>
3. Bộ dịch trả lại một câu tiếng Anh cho người nói tiếng Hàn. Người dùng nghe gì?<br><sub>*The translator returns an English sentence for a Korean speaker. What does the user hear?*</sub>

<details><summary>Đáp án / Answers</summary>

1. "Nay" chỉ có 3 chữ cái, dưới ngưỡng 6, nên nghe lại **có ghim** `ko` và nhận `네`. Lần chạy: `('네', 'ko', [None, 'ko'])`.<br><sub>*"Nay" has 3 letters, under the floor of 6, so it listens again **pinned** to `ko` and takes `네`. In our run: `('네', 'ko', [None, 'ko'])`.*</sub>
2. Về nguyên tắc không: chỉ thêm dữ liệu vào gói `ja.json` (chữ, `patterns.condition`, `grammar.asr_hallucinations`...) và bật tùy chọn `lang_words`. Gói `ja` hiện chỉ có tên, giọng điệu và dấu hiệu chữ, nên **các tính năng khác đang không làm gì** cho tiếng Nhật. (Ta đọc thấy; chưa thử thêm dữ liệu.)<br><sub>*In principle no: only data goes into `ja.json` (letters, `patterns.condition`, `grammar.asr_hallucinations`...) plus the `lang_words` option. The `ja` pack today has only a name, a register and detect marks, so **the other features do nothing** for Japanese. (We read this; we did not try adding data.)*</sub>
3. Cổng kiểm từ chối cả hai lần, người dùng nghe câu thường của gói: `죄송해요, 지금은 말씀드리기 어려워요.`<br><sub>*The guard refuses both tries and the user hears the pack's plain phrase: `죄송해요, 지금은 말씀드리기 어려워요.`*</sub>

</details>

### Chỗ thực tế khác ý tưởng / Where reality does not match the idea

Ý tưởng là "không có tên ngôn ngữ nào trong code". Đọc code thấy có ngoại lệ:

<sub>*The idea is "no language name in the code". Reading the code shows exceptions:*</sub>

1. **Loa robot chỉ có hai giọng.** `utils._TTS_LANGS = ('ko', 'en')`, ngôn ngữ nào khác (`ja`, `zh`, `vi` đều có gói) bị đọc bằng **giọng tiếng Anh**. Đường `/tts` của bảng điều khiển thì cho mọi ngôn ngữ gTTS biết. Hai đường TTS xử lý ngôn ngữ không giống nhau, và tên ngôn ngữ nằm trong code, trái quy tắc 14. (Ta đọc thấy; chưa chạy `text2voice`, vì nó cần gTTS, mạng và loa.)<br><sub>***The robot speaker has only two voices.** `utils._TTS_LANGS = ('ko', 'en')`; any other language (`ja`, `zh`, `vi` all have packs) is read in the **English voice**. The dashboard's `/tts` route takes any language gTTS knows. The two TTS roads treat languages differently, and language names sit in code, against rule 14. (We read this; we did not run `text2voice`, which needs gTTS, a network and a speaker.)*</sub>
2. **Gói `ja` và `zh` rất mỏng:** chỉ có `name`, `register`, `detect_marks`, `non_ascii_min`. Chúng là ngôn ngữ dịch được (có `name`) nhưng không có `script`, `guard`, `dialogue`: cổng kiểm không kiểm bảng chữ và các câu "có/không" tiếng Nhật không có từ. (Đọc từ tệp JSON; chưa chạy một lượt tiếng Nhật.)<br><sub>***The `ja` and `zh` packs are thin:** only `name`, `register`, `detect_marks`, `non_ascii_min`. They are translate targets (they have `name`) but have no `script`, `guard` or `dialogue`: the guard does not check the script and Japanese "yes / no" has no words. (Read from the JSON files; no Japanese run was made.)*</sub>
3. **`en` không có `name`**, nên `en` không nằm trong `LANGS`: tiếng Anh là ngôn ngữ của lõi chứ không phải "ngôn ngữ dịch được". Đúng ý thiết kế, nhưng bất ngờ nếu bạn thử `"en" in LANGS`.<br><sub>***`en` has no `name`**, so `en` is not in `LANGS`: English is the core's language, not a "translate target". That is the design, but a surprise if you try `"en" in LANGS`.*</sub>
4. **Nhập `utils.py` in ra `No module named 'langdetect'`** khi chưa cài `langdetect` (dòng đầu của lần chạy demo). `text2voice(lang=None)` cần nó để đoán ngôn ngữ; không có thì lời gọi đó sẽ lỗi.<br><sub>***Importing `utils.py` prints `No module named 'langdetect'`** when `langdetect` is not installed (the first line of the demo run). `text2voice(lang=None)` needs it to guess the language; without it that call fails.*</sub>
5. **Bước dịch vào bỏ qua câu không có dấu hiệu** (`hear` kiểm `detect_marks`). Một câu tiếng Việt không dấu ("mang coc den") sẽ không được dịch và đi vào lõi như tiếng Anh. (Ta đọc thấy; chưa chạy ca này.)<br><sub>***The translate-in step skips text with no marks** (`hear` checks `detect_marks`). A Vietnamese sentence without accents ("mang coc den") is not translated and enters the core as if it were English. (We read this; we did not run this case.)*</sub>

Đây là quan sát khi đọc code, chưa thấy gây hậu quả trong lần chạy.

<sub>*These are observations from reading the code; no fault from them was seen in our run.*</sub>

**Chưa chạy / Not run:** Whisper thật, gTTS thật, micro và loa thật; một lượt hội thoại tiếng Hàn đầu-cuối qua `AssistLoop`; bộ dịch thật (chỉ dùng bộ giả với bảng câu); tiếng Nhật, Trung, Việt qua `speak`; `lang_words` bật; `listen_dashboard` và đường `POST /agent/listen`; tải ngân sách dịch (`_take`) khi hết lượt.

<sub>***Not run:** real Whisper, real gTTS, a real microphone and speaker; an end-to-end Korean dialogue through `AssistLoop`; a real translator (only a fake with a sentence table); Japanese, Chinese or Vietnamese through `speak`; `lang_words` switched on; `listen_dashboard` and the `POST /agent/listen` road; the translate budget (`_take`) running out.*</sub>

**Chạy lại:** `PYTHONPATH=. python docs/explain/tools/language_speech_demo.py`

<sub>*Run it again: the same command.*</sub>

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| gói ngôn ngữ<br><sub>*language pack*</sub> | `langdata.get`, `languages` | [`core/planning/langdata.py:86-100`](../../robot_agent/core/planning/langdata.py#L86-L100) |
| đã ở ngôn ngữ X chưa<br><sub>*is it already in language X*</sub> | `localized` | [`core/planning/language.py:121-143`](../../robot_agent/core/planning/language.py#L121-L143) |
| dịch vào<br><sub>*translate in*</sub> | `hear`, `_translate_in` | [`core/planning/language.py:539-583`](../../robot_agent/core/planning/language.py#L539-L583) |
| nói ra<br><sub>*speak out*</sub> | `speak`, `_speak` | [`core/planning/language.py:434-477`](../../robot_agent/core/planning/language.py#L434-L477) |
| câu thường<br><sub>*plain phrase*</sub> | `_fallback` | [`core/planning/language.py:515-537`](../../robot_agent/core/planning/language.py#L515-L537) |
| cổng kiểm bản dịch<br><sub>*translation guard*</sub> | `speech.guard` | [`core/planning/speech.py:255-282`](../../robot_agent/core/planning/speech.py#L255-L282) |
| câu mặc định của gói<br><sub>*shipped default phrases*</sub> | `phrases.texts`, `other` | [`core/pack/phrases.py:48-73`](../../robot_agent/core/pack/phrases.py#L48-L73) |
| client Whisper<br><sub>*Whisper client*</sub> | `WhisperClient.transcribe` | [`connect/stt/__init__.py:95-133`](../../robot_agent/connect/stt/__init__.py#L95-L133) |
| lọc câu bịa<br><sub>*hallucination filter*</sub> | `clean_transcript` | [`connect/stt/__init__.py:45-65`](../../robot_agent/connect/stt/__init__.py#L45-L65) |
| chọn thẻ stt<br><sub>*pick the stt card*</sub> | `DeviceManager.stt_client` | [`core/device_manager.py:540-549`](../../robot_agent/core/device_manager.py#L540-L549) |
| nghe hai ngôn ngữ<br><sub>*two-language hearing*</sub> | `speech_to_text(auto=True)` | [`utils.py:388-430`](../../robot_agent/utils.py#L388-L430) |
| gợi ý từ vựng<br><sub>*vocabulary hint*</sub> | `stt_hint.vocabulary`, `merge` | [`core/planning/stt_hint.py:55-71`](../../robot_agent/core/planning/stt_hint.py#L55-L71) |
| TTS cho bảng điều khiển<br><sub>*dashboard TTS*</sub> | `synthesize_mp3` | [`core/tts.py:21-38`](../../robot_agent/core/tts.py#L21-L38) |
| TTS cho loa robot<br><sub>*robot speaker TTS*</sub> | `text2voice` | [`utils.py:133-175`](../../robot_agent/utils.py#L133-L175) |

Link là đường dẫn tương đối trong repo. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths inside the repo. Line numbers are correct at the time of writing (2026-12-07).*</sub>

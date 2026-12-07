# Cấu hình hai lớp: một file chung, mỗi site chỉ sửa vài khóa

# Two config layers: one shared file, each site changes only a few keys

Bài này trả lời một câu hỏi: nhiều nơi dùng cùng một robot, làm sao giữ **một** bộ cấu hình chung mà nơi nào cũng sửa được vài giá trị riêng?

<sub>*This page answers one question: when many places run the same robot, how do you keep **one** shared set of settings and still let each place change a few values?*</sub>

Mọi câu trả lời trong bài là **kết quả chạy thật** của [`tools/config_layers_demo.py`](tools/config_layers_demo.py) trên một **gói robot giả** và một **client HTTP giả** (`TestClient`). Không có ROS, máy chủ thật, LLM hay mạng. Mỗi ca có **dự đoán viết trước**; một dự đoán đã sai và được ghi lại ở bước 3.

<sub>*Every answer in this page comes from a **real run** of [`tools/config_layers_demo.py`](tools/config_layers_demo.py) on a **fake robot package** and a **fake HTTP client** (`TestClient`). No ROS, no real server, no LLM, no network. Each case has a **prediction written first**; one prediction was wrong and is reported in step 3.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Nhóm (group):** một cụm cấu hình có tên, ví dụ `GRIP_CONFIGS = {force, speed, pads}`.<br><sub>*Group: one named block of settings, for example `GRIP_CONFIGS = {force, speed, pads}`.*</sub>
- **Lớp (layer):** một nguồn giá trị. Có ba lớp: giá trị trong code Python của robot (tasks), **file chung** (common), **file của site** (site).<br><sub>*Layer: one source of values. There are three: the Python value in the robot code (tasks), the **common file**, and the **site file**.*</sub>
- **Bắt buộc (required):** nhóm chỉ thuộc về từng site (ví dụ `MAP`, `ENV`), không có giá trị chung.<br><sub>*Required: a group that belongs to each site alone (for example `MAP`, `ENV`) and has no common value.*</sub>

## 1. Ý tưởng: lấy giá trị chung, rồi vá từng khóa / The idea: take the shared value, then patch key by key

Trước đây file của site thay **cả nhóm**. Muốn đổi một số `force`, site phải chép lại mọi khóa khác, và khi giá trị chung đổi thì site không biết. Giờ site chỉ ghi khóa nó thật sự khác.

<sub>*Before, a site file replaced the **whole group**. To change one `force` number, a site had to copy every other key, and it never saw later changes of the shared value. Now a site lists only the keys that really differ.*</sub>

![Three layers: tasks value, common file, site file, then a per-key merge](img/en/21_config_layers.svg)

Công tắc nằm trong code của gói robot (`CONFIG_LAYERS`). **Tắt** (mặc định) thì mọi thứ như cũ; bật thì `ConfigManager.get` dùng các luật dưới đây.

<sub>*The switch lives in the robot package code (`CONFIG_LAYERS`). **Off** (the default) means everything works as before; on, `ConfigManager.get` follows the rules below.*</sub>

🔗 **Mã nguồn / Code:** [`read_switch`](../../robot_agent/core/config_layers.py#L15-L22) ·
[`docs/common_config.md`](../common_config.md#L1-L25)

## 2. Luật hợp theo khóa: `null` xóa, giá trị khác thay nguyên / The merge rule: `null` deletes, any other value replaces whole

Với mỗi khóa của site: `null` **xóa** khóa đó khỏi kết quả; giá trị khác **thay nguyên** khóa đó. Danh sách và dict lồng nhau **không** được hợp sâu, chúng bị thay hết.

<sub>*For each key of the site: `null` **deletes** that key from the result; any other value **replaces** that key **whole**. Lists and nested dicts are **not** merged deeply; they are replaced entirely.*</sub>

**Dự đoán:** gốc `{'a': {'x': 1, 'y': 2}, 'b': [1, 2], 'c': 3}` với site `{'a': {'x': 9}, 'b': null, 'd': 4}` cho `{'a': {'x': 9}, 'c': 3, 'd': 4}`: `a` mất `y`, `b` bị xóa, `d` được thêm.

<sub>*Prediction: base `{'a': {'x': 1, 'y': 2}, 'b': [1, 2], 'c': 3}` with site `{'a': {'x': 9}, 'b': null, 'd': 4}` gives `{'a': {'x': 9}, 'c': 3, 'd': 4}`: `a` loses `y`, `b` is deleted, `d` is added.*</sub>

```text
[merge_keys: replace whole, null deletes]
  result    : {'a': {'x': 9}, 'c': 3, 'd': 4}      -> OK
```

Hàm này thuần (không file, không mạng) và không sửa dữ liệu đầu vào, nên test được một mình.

<sub>*The function is pure (no file, no network) and does not touch its input, so it can be tested alone.*</sub>

🔗 **Mã nguồn / Code:** [`merge_keys`](../../robot_agent/core/config_layers.py#L25-L33) ·
[test `merge_keys`](../../tests/test_common_config.py#L47-L50)

## 3. Chạy thật: hợp hai lớp qua `ConfigManager` / A real run: merging two layers through `ConfigManager`

Demo dựng: giá trị tasks `GRIP = {force 1, speed 1, pads [1,2]}`, file chung `GRIP = {force 5, speed 1, pads [1,2,3]}` và `ARM = {reach 0.5, tool {a: 1}}`. Site `lab1` ghi `GRIP = {force 8, speed null, pads [9]}` và `ARM = {tool {b: 2}}`.

<sub>*The demo builds: tasks value `GRIP = {force 1, speed 1, pads [1,2]}`, common file `GRIP = {force 5, speed 1, pads [1,2,3]}` and `ARM = {reach 0.5, tool {a: 1}}`. Site `lab1` writes `GRIP = {force 8, speed null, pads [9]}` and `ARM = {tool {b: 2}}`.*</sub>

Thứ tự trong `resolve`: gốc (base) là nhóm trong file chung, nếu không có thì là giá trị tasks (để nhóm tính bằng Python vẫn chạy). Nếu cả gốc lẫn nhóm của site đều là dict thì hợp theo khóa; nếu không thì giá trị của site thay hết.

<sub>*Order in `resolve`: the base is the group in the common file, else the tasks value (so groups computed in Python keep working). If both the base and the site group are dicts they merge per key; otherwise the site value replaces.*</sub>

```text
GRIP_CONFIGS  prediction {'force': 8, 'pads': [9]}                         result same  OK
ARM_CONFIGS   prediction {'reach': 0.5, 'tool': {'b': 2}}                  result same  OK
              (tool {a:1} is replaced by tool {b:2}, not merged)
a group nobody defines: prediction None                                    result None  OK
```

Sau khi đổi file chung thành `GRIP = {force 6, speed 2}` qua API, tôi **dự đoán** `lab1` thấy `{'force': 8}`. **Sai.** Kết quả là `{'force': 8, 'pads': [9]}`: tôi quên rằng `lab1` tự ghi `pads`, và khóa mà file chung không còn vẫn được site **thêm vào**. Luật vẫn đúng; dự đoán của tôi thiếu một khóa.

<sub>*After changing the common file to `GRIP = {force 6, speed 2}` through the API, I **predicted** `lab1` would see `{'force': 8}`. **Wrong.** The result was `{'force': 8, 'pads': [9]}`: I forgot that `lab1` writes `pads` itself, and a key the common file no longer has is still **added** by the site. The rule is fine; my prediction missed one key.*</sub>

🔗 **Mã nguồn / Code:** [`resolve`](../../robot_agent/core/config_layers.py#L36-L45) ·
[`_layered_get` và `get`](../../robot_agent/core/config_manager.py#L63-L82) ·
[test hợp theo khóa](../../tests/test_common_config.py#L81-L90)

## 4. Nhóm bắt buộc: không bao giờ chặn / Required groups: never blocking

Nhóm `required` chỉ lấy giá trị của site. Nếu site thiếu, code trả giá trị tasks và báo nhóm đó là **thiếu (missing)**; không báo lỗi, không dừng. Lúc khởi động có một dòng log cho mỗi nhóm thiếu.

<sub>*A `required` group takes only the site value. If the site lacks it, the code returns the tasks value and reports the group as **missing**; no error, no stop. At startup there is one log line per missing group.*</sub>

```text
[ConfigManager] site lab1: required config group ENV is missing
[ConfigManager] site lab1: required config group MAP is missing
ENV at lab1: prediction (None, ['ENV', 'MAP'])   result same  OK
```

File chung có thể chứa một nhóm `required`, nhưng nó bị **bỏ qua** một cách im lặng (test ghi chú đúng điều này).

<sub>*The common file may contain a `required` group, but it is **ignored** silently (the test comment says so).*</sub>

🔗 **Mã nguồn / Code:** [`missing_required`](../../robot_agent/core/config_layers.py#L48-L50) ·
[`_report_missing`](../../robot_agent/core/config_manager.py#L187-L192) ·
[test nhóm bắt buộc](../../tests/test_common_config.py#L109-L118)

## 5. `/skill-configs/layers`: nhìn từng lớp, chưa hợp / `/skill-configs/layers`: see each layer, not merged

Bảng điều khiển cần thấy **từng lớp** để biết khóa nào đến từ đâu. Route này trả lớp chung và lớp site nguyên dạng, kèm `missing` và `shadowed`. Khi công tắc tắt, route trả 404.

<sub>*The dashboard needs to see **each layer** to know where a key comes from. This route returns the common and site layers raw, with `missing` and `shadowed`. With the switch off it answers 404.*</sub>

| Trường / Field | Ý nghĩa / Meaning |
|---|---|
| `common`, `site` | Hai lớp thô, đã ẩn bí mật<br><sub>*The two raw layers, secrets hidden*</sub> |
| `missing` | Nhóm bắt buộc mà site chưa lưu<br><sub>*Required groups the site has not saved*</sub> |
| `shadowed` | Mỗi nhóm: các khóa site ghi đè<br><sub>*Per group, the keys the site overrides*</sub> |
| `common_readonly` | Tiến trình này không ghi được file chung<br><sub>*This process cannot write the common file*</sub> |

```text
GET /skill-configs/layers   prediction missing ['ENV','MAP'], shadowed GRIP ['force','speed','pads'], ARM ['tool']   result same  OK
```

🔗 **Mã nguồn / Code:** [`get_layers`](../../robot_agent/api/configs.py#L56-L60) ·
[`layers_view`](../../robot_agent/core/config_manager.py#L202-L211) ·
[`shadowed_keys`](../../robot_agent/core/config_layers.py#L53-L61)

## 6. Sửa lớp chung và ai bị ảnh hưởng / Editing the common layer and who is affected

`PUT /skill-configs/common/{name}` ghi nhóm vào file chung và trả hai danh sách: site **thừa hưởng (inheriting)** và site **ghi đè (overriding)** (site có bất kỳ khóa nào của nhóm). `GET .../impact` trả cùng hai danh sách mà không ghi gì.

<sub>*`PUT /skill-configs/common/{name}` writes the group into the common file and answers two lists: **inheriting** sites and **overriding** sites (a site with any key of the group). `GET .../impact` answers the same two lists and writes nothing.*</sub>

```text
impact GRIP_CONFIGS         -> {'inheriting_sites': ['lab2'], 'overriding_sites': ['lab1']}   OK
impact of required ENV      -> HTTP 400                                                      OK
impact of unknown group     -> HTTP 404                                                      OK
PUT common GRIP_CONFIGS     -> 200, ok True                                                  OK
DELETE /skill-configs/site/GRIP_CONFIGS (lab1) -> value {'force': 6, 'speed': 2}              OK
PUT common on required ENV  -> HTTP 400                                                      OK
```

`DELETE /skill-configs/site/{name}` xóa nhóm khỏi file của site đang dùng; nhóm quay về lớp chung (đó là cách `lab1` thấy lại `force 6, speed 2`).

<sub>*`DELETE /skill-configs/site/{name}` removes the group from the active site file; the group falls back to the common layer (that is how `lab1` sees `force 6, speed 2` again).*</sub>

🔗 **Mã nguồn / Code:** [`put_common`, `delete_site_group`](../../robot_agent/api/configs.py#L70-L93) ·
[`common_impact`, `put_common`](../../robot_agent/core/config_manager.py#L223-L242) ·
[`sites_for`](../../robot_agent/core/config_layers.py#L80-L85)

## 7. File chung chỉ đọc / A read-only common file

Một robot có thể **đọc** file chung mà nó chỉ liên kết (ví dụ mô phỏng liên kết tới file của repo thật). Khi không ghi được, `PUT` trả 403 **trước** khi ghi bất cứ thứ gì. Demo đặt file ở chế độ `0444`:

<sub>*A robot may **read** a common file it only links to (for example a simulator linking the real repo's file). When it cannot write, `PUT` answers 403 **before** writing anything. The demo sets the file to mode `0444`:*</sub>

```text
read-only common file: prediction (common_readonly True, HTTP 403, file unchanged True)   result same  OK
```

🔗 **Mã nguồn / Code:** [`common_is_readonly`](../../robot_agent/core/config_layers.py#L88-L95) ·
[`CommonStore`](../../robot_agent/core/config_layers.py#L98-L126)

## Chỗ thực tế khác ý tưởng / Where reality does not match the idea

- **Dự đoán sai một lần** (bước 3): tôi quên khóa `pads` của site. Không phải lỗi code.<br><sub>*One prediction was wrong (step 3): I forgot the site's `pads` key. Not a code bug.*</sub>
- **`shadowed` tính cả khóa `null`:** `speed: null` là *xóa*, nhưng vẫn nằm trong danh sách "ghi đè" (`['force','speed','pads']`). Đúng nghĩa đen, nhưng dễ đọc nhầm là site "đặt giá trị".<br><sub>*`shadowed` counts `null` keys: `speed: null` means *delete*, yet it is listed as "overridden". Literally true, easy to misread as "the site sets a value".*</sub>
- **Nhóm `required` trong file chung bị bỏ qua im lặng:** không có log hay cảnh báo, người sửa file chung có thể không biết.<br><sub>*A `required` group in the common file is ignored silently: no log or warning, so the person editing the common file may not know.*</sub>
- **Không dùng `tests/fakebot`:** gói đó chưa có module `configs.tasks`, nên demo dựng gói giả riêng (`lp_demo`), như `tests/test_common_config.py` làm.<br><sub>*`tests/fakebot` is not used: it has no `configs.tasks` module, so the demo builds its own fake package (`lp_demo`), as `tests/test_common_config.py` does.*</sub>
- **Mã khác nhau cho "không biết":** `impact` trả 404 cho nhóm lạ nhưng 400 cho nhóm bắt buộc, `PUT common` khi công tắc tắt trả 400 còn `GET` trả 404. Đúng tài liệu, nhưng cần nhớ.<br><sub>*Different codes for "unknown": `impact` answers 404 for an unknown group but 400 for a required one; `PUT common` with the switch off answers 400 while `GET` answers 404. As documented, but worth remembering.*</sub>

**Chưa chạy / Not run:** gói robot thật; hai máy cùng ghi một file site (`SharedJson`); đọc lại file chung khi nó đổi giữa chừng (có test, bài này không chạy lại); PATCH `/skill-configs/{name}` trong chế độ hai lớp; khóa bí mật (`secrets.md`).

<sub>*Not run: a real robot package; two machines writing one site file (`SharedJson`); re-reading the common file when it changes mid-run (a test exists, not re-run here); PATCH `/skill-configs/{name}` in layered mode; secrets (`secrets.md`).*</sub>

## Nhìn lại / Looking back

- Giá trị cuối = gốc (file chung, hoặc tasks) + từng khóa của site.<br><sub>*Final value = base (common file, else tasks) + each key of the site.*</sub>
- `null` xóa khóa; mọi giá trị khác thay **nguyên** khóa, kể cả dict lồng và danh sách.<br><sub>*`null` deletes the key; any other value replaces the key **whole**, nested dicts and lists included.*</sub>
- Nhóm bắt buộc chỉ của site, thiếu thì báo nhưng không chặn.<br><sub>*Required groups are the site's alone; missing is reported, never blocking.*</sub>
- `/skill-configs/layers` cho thấy hai lớp thô; `impact` cho biết ai bị ảnh hưởng trước khi sửa lớp chung.<br><sub>*`/skill-configs/layers` shows the two raw layers; `impact` tells who is affected before you edit the common layer.*</sub>

## Tự hỏi / Ask yourself

1. Common `{a: {x: 1, y: 2}}`, site `{a: {x: 9}}`. Giá trị cuối của `a` là gì?<br><sub>*Common `{a: {x: 1, y: 2}}`, site `{a: {x: 9}}`. What is the final `a`?*</sub>
2. Site thiếu nhóm `MAP` (bắt buộc). Robot có dừng không? Có ai biết không?<br><sub>*The site lacks the required group `MAP`. Does the robot stop? Does anyone find out?*</sub>
3. File chung là liên kết tới file chỉ đọc. `PUT /skill-configs/common/X` trả gì, và có ghi gì không?<br><sub>*The common file is a link to a read-only file. What does `PUT /skill-configs/common/X` answer, and is anything written?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. `{x: 9}`. Dict lồng bị thay nguyên, `y` mất.<br><sub>*`{x: 9}`. The nested dict is replaced whole; `y` is gone.*</sub>
2. Không dừng: `get` trả giá trị tasks. Có biết: nhóm nằm trong `missing` của `/skill-configs/layers` và có một dòng log lúc khởi động.<br><sub>*No stop: `get` returns the tasks value. It is reported: the group is in `missing` of `/skill-configs/layers` and one log line appears at startup.*</sub>
3. HTTP 403 với thông báo "common config is read-only here"; không ghi gì (demo kiểm file không đổi).<br><sub>*HTTP 403 with "common config is read-only here"; nothing is written (the demo checks the file is unchanged).*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Việc / What |
|---|---|---|
| [`config_layers.py`](../../robot_agent/core/config_layers.py#L15-L61) | 15-61 | công tắc, hợp khóa, `resolve`, thiếu, ghi đè<br><sub>*switch, merge, `resolve`, missing, shadowed*</sub> |
| [`config_layers.py`](../../robot_agent/core/config_layers.py#L64-L126) | 64-126 | site, tác động, chỉ đọc, `CommonStore`<br><sub>*sites, impact, read-only, `CommonStore`*</sub> |
| [`config_manager.py`](../../robot_agent/core/config_manager.py#L56-L82) | 56-82 | `layers`, `get`<br><sub>*`layers`, `get`*</sub> |
| [`config_manager.py`](../../robot_agent/core/config_manager.py#L187-L242) | 187-242 | thiếu, view, xóa, tác động, ghi chung<br><sub>*missing, view, delete, impact, put common*</sub> |
| [`api/configs.py`](../../robot_agent/api/configs.py#L56-L93) | 56-93 | các route lớp<br><sub>*the layer routes*</sub> |
| [`docs/common_config.md`](../common_config.md) | 1-71 | tài liệu chính<br><sub>*the main reference*</sub> |
| [`tools/config_layers_demo.py`](tools/config_layers_demo.py) | toàn bộ / all | lần chạy thật của bài<br><sub>*the real run of this page*</sub> |

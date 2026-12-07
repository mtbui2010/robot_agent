# `robot_agent`, bí mật và thiết bị: vì sao khóa (key) không bao giờ lọt ra log

# `robot_agent`, secrets and devices: why keys never reach the logs

Một kết nối AI cần một khóa (API key) để chạy. Người dùng gõ khóa đó vào một biểu mẫu, rồi **cả trang web, log và thông báo lỗi** đều có thể vô tình in lại nó. Bài này cho thấy lõi giữ khóa ở đâu, và cái "bản che" (masked view) mà người ngoài nhìn thấy trông thế nào.

<sub>*An AI connection needs a key to work. A person types that key into a form, and then **the web page, the logs and the error messages** can all print it back by accident. This page shows where the core keeps the key, and what the "masked view" that outsiders see looks like.*</sub>

Ba từ cần biết. **Bí mật (secret):** giá trị không được hiện ra (khóa, token, mật khẩu, giá trị header). **Bản che (view):** bản sao của cấu hình đã bỏ hết bí mật. **Giữ lại (keep):** khi người dùng lưu lại bản che, lõi chèn lại bí mật cũ.

<sub>*Three words. **Secret:** a value that must not be shown (key, token, password, header value). **View:** a copy of the configuration with every secret removed. **Keep:** when a person saves the view back, the core puts the old secrets in again.*</sub>

Mọi kết quả dưới đây là **lần chạy thật** của [`tools/secrets_demo.py`](tools/secrets_demo.py) với giá trị bịa ra, không có mạng, ROS hay máy chủ. Lệnh: `PYTHONPATH=. python docs/explain/tools/secrets_demo.py`.

<sub>*Every result below is a **real run** of [`tools/secrets_demo.py`](tools/secrets_demo.py) with made-up values, no network, no ROS and no server. Command: `PYTHONPATH=. python docs/explain/tools/secrets_demo.py`.*</sub>

## 1. Ý tưởng: giá trị thật ở trong, câu trả lời đã che / The idea: the real value stays inside, the answer is masked

Lõi không cố "nhớ che" ở mọi chỗ in. Nó làm ngược lại: dữ liệu thật nằm trong `DeviceManager`, và **một cửa duy nhất** ([`connection_view`](../../robot_agent/core/secret_views.py#L124-L133)) biến nó thành thứ được phép trả lời. API đọc danh sách kết nối đều đi qua cửa đó.

<sub>*The core does not try to "remember to hide" at every print. It does the opposite: the real data sits inside `DeviceManager`, and **one single gate** ([`connection_view`](../../robot_agent/core/secret_views.py#L124-L133)) turns it into what may be answered. The API that lists connections always goes through that gate.*</sub>

![Stored file, DeviceManager, connection_view, API answer, save back](img/en/24_secret_flow.svg)

Hình chỉ nói một điều: các hộp 1-2 giữ giá trị thật, các hộp 3-4 chỉ còn bản che, hộp 5 (`keep`) đưa bí mật cũ trở lại khi lưu.

<sub>*The figure says one thing: boxes 1-2 hold the real values, boxes 3-4 only have the mask, box 5 (`keep`) brings the old secrets back when saving.*</sub>

🔗 **Mã nguồn / Code:** [`connection_view`](../../robot_agent/core/secret_views.py#L124-L133) · [`GET /connects`](../../robot_agent/api/devices.py#L49-L52) · [`docs/secrets.md`](../secrets.md)

## 2. Cái gì được coi là bí mật / What counts as a secret

Quy tắc đọc **tên** của trường, không đọc giá trị. Tên được đọc chữ thường, `-` thành `_`, ở mọi độ sâu. Dự đoán trước: `token`, `x-api-key`, `access_token` là bí mật; `token_env`, `max_tokens`, `eos_token`, `hotkey`, `key` thì không. Kết quả chạy: **đúng cả 8**.

<sub>*The rule reads the **name** of a field, not its value. A name is read in lower case, `-` as `_`, at any depth. Prediction first: `token`, `x-api-key`, `access_token` are secrets; `token_env`, `max_tokens`, `eos_token`, `hotkey`, `key` are not. Result of the run: **all 8 as predicted**.*</sub>

| Tên / Name | `is_secret` | Vì sao / Why |
|---|---|---|
| `token`, `x-api-key`, `access_token` | True | tên khớp hoặc kết thúc bằng từ khóa<br><sub>*the name matches or ends with a keyword*</sub> |
| `token_env` | False | chỉ là **tên** biến môi trường, không phải khóa<br><sub>*only the **name** of an environment variable, not the key*</sub> |
| `max_tokens`, `eos_token` | False | số, hoặc chữ mô hình đọc (có danh sách riêng)<br><sub>*a number, or text a model reads (an exact list)*</sub> |
| `hotkey`, `key` | False | không kết thúc bằng từ khóa nào<br><sub>*does not end with a keyword*</sub> |

Giá trị của mọi `headers` luôn bị che, và phần `user:mật_khẩu@` hay tham số `?api_key=` của một địa chỉ (url) cũng vậy.

<sub>*Every value of `headers` is always hidden, and so are the `user:password@` part and the `?api_key=` parameter of a url.*</sub>

🔗 **Mã nguồn / Code:** [`is_secret` and the name lists](../../robot_agent/core/secret_views.py#L7-L32) · [`hide`](../../robot_agent/core/secret_views.py#L76-L80)

## 3. Bản che trông thế nào / What the masked view looks like

Cấu hình thử có `token`, `url` có mật khẩu và `?api_key=`, hai header, và `max_tokens: 256`. Dự đoán: mọi bí mật biến mất, `max_tokens` và `token_env` ở lại, `secrets_set` kể tên những thứ đang có. Kết quả (đã rút gọn):

<sub>*The test configuration has a `token`, a `url` with a password and `?api_key=`, two headers and `max_tokens: 256`. Prediction: every secret disappears, `max_tokens` and `token_env` stay, `secrets_set` names what is set. Result (shortened):*</sub>

```text
config: {"headers": {"Accept": "", "X-Api-Key": ""}, "max_tokens": 256,
         "token_env": "AI_MY_KEY", "url": "https://api.example.test/v1?lang=vi"}
secrets_set: ["url.userinfo", "url.query", "token", "headers.X-Api-Key", "headers.Accept"]
any secret left in the view text? False
```

Giao diện vẫn biết "khóa này đã được đặt" nhờ `secrets_set`, mà không biết giá trị. Lưu ý: `Accept: json` cũng bị che vì **mọi** giá trị header đều coi là bí mật (xem phần 7).

<sub>*The page still knows "this key is set" thanks to `secrets_set`, without knowing the value. Note: `Accept: json` is hidden too because **every** header value counts as secret (see section 7).*</sub>

🔗 **Mã nguồn / Code:** [`_hide`](../../robot_agent/core/secret_views.py#L56-L73) · [`_hide_headers`](../../robot_agent/core/secret_views.py#L35-L41) · [test: the list hides every secret](../../tests/test_secret_hidden.py#L62-L68)

## 4. Thông báo lỗi và log / Error texts and logs

Lỗi từ một máy chủ hay in lại địa chỉ hoặc header đã gửi. Vì thế `connection_view` còn làm hai việc: lấy mọi chuỗi bí mật trong cấu hình ([`secret_values`](../../robot_agent/core/secret_views.py#L93-L112)), rồi xóa chúng khỏi `error`, `name` và `servers` ([`scrub`](../../robot_agent/core/secret_views.py#L115-L121)). Dự đoán: lỗi `401 ... api_key=<token> header <giá trị> Bearer <token>` thành `****`. Kết quả:

<sub>*A server error often prints back the address or header that was sent. So `connection_view` does two more things: collect every secret string of the configuration ([`secret_values`](../../robot_agent/core/secret_views.py#L93-L112)), then remove them from `error`, `name` and `servers` ([`scrub`](../../robot_agent/core/secret_views.py#L115-L121)). Prediction: the error `401 ... api_key=<token> header <value> Bearer <token>` becomes `****`. Result:*</sub>

```text
401 for https://api.example.test/v1?api_key=**** header **** Bearer ****
```

Đúng như dự đoán. Chuỗi `Bearer abc` cũng được tách để `abc` đứng một mình cũng bị che. Giá trị ngắn hơn 4 ký tự không bị che, để không xóa nhầm từ thường.

<sub>*As predicted. A `Bearer abc` string is also split so that `abc` alone is hidden too. Values shorter than 4 characters are not hidden, so ordinary words are not blanked.*</sub>

Đường lên log của chính lõi: đoạn `print` trong `DeviceManager` chỉ in **tên loại lỗi** (`type(e).__name__`) ở chỗ liên quan đến kết nối, nhưng hai chỗ in `{e}` / `{ex}` thì không qua `scrub` (xem phần 7).

<sub>*The core's own log path: the `print` calls in `DeviceManager` print only the **error type name** (`type(e).__name__`) where a connection is involved, but two places print `{e}` / `{ex}` without going through `scrub` (see section 7).*</sub>

🔗 **Mã nguồn / Code:** [`connection_view`](../../robot_agent/core/secret_views.py#L124-L133) · [`hide_in_text`](../../robot_agent/connect/safe_url.py#L79-L84) · [`print` in DeviceManager](../../robot_agent/core/device_manager.py#L399-L402)

## 5. Lưu lại bản che: `keep` / Saving the view back: `keep`

Người dùng sửa một ô rồi bấm Lưu: trình duyệt gửi lại bản che, trong đó `token` vắng mặt. Nếu lõi lưu nguyên, **khóa sẽ mất**. Nên `keep(new, old)` quy ước: bí mật vắng mặt hoặc `''` nghĩa là "giữ cái cũ"; một giá trị mới thì thay; tên nằm trong `clear` thì xóa; đổi địa chỉ máy chủ thì **không mang** bí mật cũ sang (khóa của nhà này không gửi cho nhà khác). Dự đoán 3 ca, kết quả cả 3 đúng:

<sub>*A person edits one field and presses Save: the browser sends the view back, with `token` absent. If the core saved that as it is, **the key would be lost**. So `keep(new, old)` has a convention: a secret that is absent or `''` means "keep the old one"; a new value replaces it; a name in `clear` removes it; a changed server address does **not** carry the old secrets over (one vendor's key is not sent to another). Three cases predicted, all three correct:*</sub>

```text
save back the masked view: same as stored?  True
clear=["token"]: token present? False | header kept? True
server changed: token kept? False | header values: {}
```

🔗 **Mã nguồn / Code:** [`keep`](../../robot_agent/core/secret_keep.py#L194-L196) · [`_keep`](../../robot_agent/core/secret_keep.py#L171-L191) · [`DeviceManager.update_connect`](../../robot_agent/core/device_manager.py#L444-L462) · [test: saving back keeps every secret](../../tests/test_secret_hidden.py#L79-L84)

## 6. `DeviceManager`: giữ giá trị thật, và khóa chỉ đi đúng chỗ / `DeviceManager`: holds the real value, and a key goes only to the right place

`DeviceManager` lưu cấu hình thật của mọi kết nối ([`_to_dict`](../../robot_agent/core/device_manager.py#L902-L913) trả `e.config` nguyên vẹn) và ghi chúng ra `connections.json` ([`_save`](../../robot_agent/core/device_manager.py#L772-L801)). Dự đoán: `get_all()` có token, bản che thì không, tệp trên đĩa có token. Kết quả: **đúng cả ba**.

<sub>*`DeviceManager` keeps the real configuration of every connection ([`_to_dict`](../../robot_agent/core/device_manager.py#L902-L913) returns `e.config` untouched) and writes them to `connections.json` ([`_save`](../../robot_agent/core/device_manager.py#L772-L801)). Prediction: `get_all()` has the token, the view does not, the file on disk has the token. Result: **all three as predicted**.*</sub>

```text
DeviceManager.get_all() config holds the token? True
connection_view(get_all()[0]) holds the token? False
the file on disk holds the token? True
```

Tức là bảo vệ này là **bảo vệ ở đầu ra**, không phải mã hóa. Khi gửi đi, [`http_token`](../../robot_agent/core/connect_secrets.py#L43-L54) lấy `token`, hoặc đọc biến môi trường mà `token_env` gọi tên; khóa của một nhà cung cấp lớn chỉ được gửi tới đúng địa chỉ của nhà đó, nếu không là `ValueError`. [`url_refusal`](../../robot_agent/core/connect_secrets.py#L23-L34) từ chối địa chỉ có dấu `\` khi có bí mật đi kèm, vì các bộ đọc url hiểu nó khác nhau.

<sub>*So this protection is **protection at the output**, not encryption. When sending, [`http_token`](../../robot_agent/core/connect_secrets.py#L43-L54) takes `token`, or reads the environment variable that `token_env` names; a big vendor's key goes only to that vendor's own address, otherwise `ValueError`. [`url_refusal`](../../robot_agent/core/connect_secrets.py#L23-L34) refuses an address with a `\` when a secret travels with it, because url parsers read it differently.*</sub>

🔗 **Mã nguồn / Code:** [`connect_secrets.py`](../../robot_agent/core/connect_secrets.py#L14-L64) · [`DeviceManager.get_all`](../../robot_agent/core/device_manager.py#L464-L466) · [`docs/secrets.md`](../secrets.md)

## 7. Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

1. **Tệp `connections.json` chứa khóa ở dạng chữ thường** (lần chạy trên). Che chỉ ở đầu ra API; ai đọc được thư mục dữ liệu là đọc được khóa.<br><sub>***`connections.json` holds the key in plain text** (the run above). The masking is only at the API output; whoever can read the data folder can read the key.*</sub>
2. **Mọi giá trị header bị che**, kể cả `Accept: json`; và `secret_values` đưa `json` (4 ký tự, đúng ngưỡng) vào danh sách xóa, nên chữ `json` trong thông báo lỗi của kết nối đó cũng thành `****`. Chưa thấy hậu quả, nhưng đó là che thừa.<br><sub>***Every header value is hidden**, even `Accept: json`; and `secret_values` puts `json` (4 characters, exactly the threshold) in the removal list, so the word `json` in that connection's error text would become `****` too. No harm seen, but it is over-hiding.*</sub>
3. **Hai dòng `print` của `DeviceManager` in chuỗi lỗi nguyên** (`Could not save devices: {e}` ở dòng 801 và `Error tearing down ...: {ex}` ở dòng 836), không qua `scrub`. Chưa chạy ca nào làm lỗi đó chứa khóa; đây là quan sát khi đọc code.<br><sub>***Two `print` lines in `DeviceManager` print the raw error text** (`Could not save devices: {e}` at line 801 and `Error tearing down ...: {ex}` at line 836), not through `scrub`. We did not run a case that makes such an error hold a key; this is an observation from reading the code.*</sub>
4. **Hộp 2 trong hình trả `e.config` thật**: an toàn chỉ vì mọi API đi qua `connection_view`. Một API mới quên gọi nó sẽ lộ khóa; không có chỗ nào ép buộc điều này ngoài test.<br><sub>***Box 2 in the figure returns the real `e.config`**: it is safe only because every API goes through `connection_view`. A new API that forgets to call it would leak the key; nothing enforces this except tests.*</sub>

**Chưa chạy / Not run:** API qua HTTP thật (`/connects`, `/diagnostics`); kết nối AI (pool, `key_names`, `machine_env`); chuyển hướng (redirect) giữ khóa; ca xóa `clear` của header và url; toàn bộ bộ test `tests/test_secret_*.py` (chỉ đọc, không chạy trong trang này); đua luồng.

<sub>***Not run:** the API over real HTTP (`/connects`, `/diagnostics`); AI connections (pool, `key_names`, `machine_env`); redirects keeping the key; the `clear` cases of headers and urls; the whole `tests/test_secret_*.py` suite (read only, not run for this page); thread races.*</sub>

## 8. Nhìn lại / Looking back

- Giá trị thật ở trong `DeviceManager` và trên đĩa; ra ngoài chỉ qua bản che.<br><sub>*The real value stays in `DeviceManager` and on disk; it goes out only as the mask.*</sub>
- Bí mật được nhận ra theo **tên** trường; `secrets_set` kể tên nhưng không kể giá trị.<br><sub>*A secret is recognised by the **name** of the field; `secrets_set` gives names, never values.*</sub>
- Lưu lại bản che không làm mất khóa nhờ `keep`; đổi máy chủ thì khóa cũ bị bỏ.<br><sub>*Saving the view back does not lose the key thanks to `keep`; a changed server drops the old key.*</sub>

### Tự hỏi / Ask yourself

1. Vì sao `token_env` không bị che còn `token` thì có?<br><sub>*Why is `token_env` not hidden while `token` is?*</sub>
2. Người dùng bấm Lưu mà không nhập lại khóa. Chuyện gì xảy ra với khóa đã lưu, và khi nào nó **không** được giữ?<br><sub>*A person presses Save without typing the key again. What happens to the stored key, and when is it **not** kept?*</sub>
3. Một lập trình viên thêm API `GET /connects/raw` trả `dm.get_all()`. Điều gì xảy ra và cái gì sẽ chặn nó?<br><sub>*A developer adds an API `GET /connects/raw` that returns `dm.get_all()`. What happens, and what would stop it?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. `token_env` chỉ là tên biến môi trường (ví dụ `AI_MY_KEY`), không phải khóa; che nó làm người dùng không sửa được. `token` chứa giá trị khóa thật.<br><sub>*`token_env` is only the name of an environment variable (for example `AI_MY_KEY`), not the key; hiding it would stop people editing it. `token` holds the real key value.*</sub>
2. Bản gửi lên không có `token` nên `keep` chèn lại giá trị cũ. Không giữ khi tên có trong `clear` (xóa có chủ ý) hoặc khi địa chỉ máy chủ đã đổi (không gửi khóa sang máy chủ khác).<br><sub>*The sent copy has no `token`, so `keep` puts the old value back. It is not kept when the name is in `clear` (deliberate removal) or when the server address changed (a key is not sent to another server).*</sub>
3. Khóa lộ ra ngoài, vì `get_all` trả cấu hình thật (phần 6, 7). Chỉ các test như `test_secret_hidden.py` kiểm các API hiện có; không có cơ chế tự động chặn một API mới.<br><sub>*The key leaks, because `get_all` returns the real configuration (sections 6, 7). Only tests like `test_secret_hidden.py` check the existing APIs; no mechanism automatically blocks a new one.*</sub>

</details>

**Chạy lại / Run it again:** `PYTHONPATH=. python docs/explain/tools/secrets_demo.py`

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| tên nào là bí mật<br><sub>*which names are secrets*</sub> | `is_secret` | [`core/secret_views.py:25-32`](../../robot_agent/core/secret_views.py#L25-L32) |
| bỏ bí mật khỏi bản sao<br><sub>*remove secrets from a copy*</sub> | `hide` | [`core/secret_views.py:56-80`](../../robot_agent/core/secret_views.py#L56-L80) |
| chuỗi bí mật để xóa khỏi lỗi<br><sub>*secret strings to remove from errors*</sub> | `secret_values`, `scrub` | [`core/secret_views.py:93-121`](../../robot_agent/core/secret_views.py#L93-L121) |
| bản che của một kết nối<br><sub>*the view of one connection*</sub> | `connection_view` | [`core/secret_views.py:124-133`](../../robot_agent/core/secret_views.py#L124-L133) |
| bản che của một skill<br><sub>*the view of one skill*</sub> | `skill_view` | [`core/secret_views.py:136-141`](../../robot_agent/core/secret_views.py#L136-L141) |
| giữ bí mật cũ khi lưu<br><sub>*keep old secrets on save*</sub> | `keep`, `_keep` | [`core/secret_keep.py:171-196`](../../robot_agent/core/secret_keep.py#L171-L196) |
| bí mật bị mất<br><sub>*lost secrets*</sub> | `lost_secrets` | [`core/secret_keep.py:227-230`](../../robot_agent/core/secret_keep.py#L227-L230) |
| token HTTP, từ chối url<br><sub>*HTTP token, url refusal*</sub> | `http_token`, `url_refusal` | [`core/connect_secrets.py:23-54`](../../robot_agent/core/connect_secrets.py#L23-L54) |
| lưu đè lên kết nối cũ<br><sub>*save over an old connection*</sub> | `update_connect` | [`core/device_manager.py:444-462`](../../robot_agent/core/device_manager.py#L444-L462) |
| cấu hình thật, tệp trên đĩa<br><sub>*real config, file on disk*</sub> | `_to_dict`, `_save` | [`core/device_manager.py:772-913`](../../robot_agent/core/device_manager.py#L772-L913) |
| API trả bản che<br><sub>*API returns the view*</sub> | `list_connects` | [`api/devices.py:49-52`](../../robot_agent/api/devices.py#L49-L52) |

Link là đường dẫn tương đối trên máy. Số dòng đúng tại thời điểm viết (07-12-2026).

<sub>*Links are relative paths on your machine. Line numbers are correct at the time of writing (2026-12-07).*</sub>

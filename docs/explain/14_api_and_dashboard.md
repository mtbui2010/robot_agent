# `robot_agent`, API và bảng điều khiển: ai được nói gì với robot

# `robot_agent`, the API and the dashboard: who may say what to the robot

Bảng điều khiển (dashboard) là một trang web hoặc một chương trình. Nó muốn dừng robot, xem camera, sửa cấu hình. Câu hỏi của bài: **lời nào đi qua, lời nào bị chặn, và vì sao**.

<sub>*The dashboard is a web page or a program. It wants to stop the robot, watch the camera, edit the configuration. The question of this page: **which words get through, which are blocked, and why**.*</sub>

Mọi câu trả lời dưới đây là **kết quả chạy thật** của [`tools/api_demo.py`](tools/api_demo.py): một bộ gọi thử (test client) nói chuyện với ứng dụng ngay trong bộ nhớ. Không có robot, không có máy chủ chạy, không có mạng. Phần robot (hook estop, bộ quản lý cấu hình, bảng camera) là đồ giả nhỏ viết ngay trong demo. Phía trang web (robotapp) không nằm trong repo này nên **chưa đọc**.

<sub>*Every answer below is a **real run** of [`tools/api_demo.py`](tools/api_demo.py): a test client talks to the app in memory. No robot, no running server, no network. The robot parts (estop hook, config manager, camera table) are tiny fakes written in the demo. The web page side (robotapp) is not in this repo, so it was **not read**.*</sub>

## Ba từ cần biết / Three words

- **Route (đường):** một địa chỉ như `/robot/estop` cùng một động từ (GET đọc, POST làm, PUT ghi).<br><sub>*Route: an address like `/robot/estop` plus a verb (GET reads, POST does, PUT writes).*</sub>
- **Guard (người gác):** đoạn code đứng trước mọi route, hỏi "trang này có được ra lệnh không".<br><sub>*Guard: code that stands in front of every route and asks "may this page command?".*</sub>
- **Event (sự kiện):** một tin JSON có tên (`start`, `step_done`, `done`) mà robot đẩy ra khi chạy.<br><sub>*Event: a JSON message with a name (`start`, `step_done`, `done`) that the robot pushes while it runs.*</sub>

## 1. Ý tưởng: một con đường, một người gác / The idea: one road, one guard

Một trình duyệt có thể mở **bất kỳ trang nào**, và trang đó có thể gọi tới robot. Nếu không có người gác, một trang lạ trên mạng có thể bấm "xóa estop". Vì vậy mỗi lời đi qua một con đường cố định, và người gác đứng ở cổng đầu.

<sub>*A browser can open **any page**, and that page can call the robot. Without a guard, a stranger's page could press "clear estop". So every request travels one fixed road, and the guard stands at the first gate.*</sub>

![The road of a request: dashboard, origin guard, CORS, router, core](img/en/14_api_road.svg)

Hàm `create_app` lắp đúng thứ tự này: CORS mở cho việc **đọc**, người gác (`dashboards.install`) đứng ngoài cùng, rồi 24 router, mỗi router là một tệp theo chủ đề trong `api/`. Người gác là một lớp trung gian (middleware): nó thấy cả lời gọi HTTP và WebSocket, nên một route mới thêm sau cũng được gác mà không cần sửa code.

<sub>*`create_app` builds exactly this order: CORS open for **reading**, the guard (`dashboards.install`) outermost, then 24 routers, each one a topic file in `api/`. The guard is a middleware: it sees both HTTP and WebSocket calls, so a route added later is guarded without any code.*</sub>

🔗 **Mã nguồn / Code:** [`create_app`](../../robot_agent/app_factory.py#L79-L144) ·
[CORS then the guard](../../robot_agent/app_factory.py#L130-L138)

## 2. Dừng khẩn: dừng thì luôn được, thả thì không / Estop: stopping always works, releasing does not

Ba route trong [`api/estop.py`](../../robot_agent/api/estop.py): `GET /robot/estop` (đọc), `POST /robot/estop` (khóa và dừng), `POST /robot/estop/clear` (thả khóa). Nút dừng không hỏi gì: không cần nội dung gửi kèm (body), không xác nhận. Nó nằm trong danh sách `OPEN_ROUTES` của người gác nên **mọi trang, mọi địa chỉ** đều bấm được.

<sub>*Three routes in [`api/estop.py`](../../robot_agent/api/estop.py): `GET /robot/estop` (read), `POST /robot/estop` (latch and stop), `POST /robot/estop/clear` (release). The stop asks nothing: no body, no confirmation. It is in the guard's `OPEN_ROUTES`, so **any page, any address** can press it.*</sub>

Thả khóa thì khác: route tự hỏi người gác một lần nữa (`require_may_clear`), kể cả khi router được gắn riêng mà không qua `create_app`.

<sub>*Releasing is different: the route asks the guard once more (`require_may_clear`), even when the router is mounted alone, without `create_app`.*</sub>

**Dự đoán trước khi chạy:** trang lạ `http://evil.example` bấm dừng được (200), thả thì bị 403 và khóa vẫn còn; chương trình trong mạng LAN không có `Origin` thả được.

<sub>*Prediction before the run: the stranger page can press stop (200) but its clear gets 403 and the latch stays; a program on the LAN with no `Origin` can clear.*</sub>

```text
GET  /robot/estop                              -> 200 {"estopped":false,"hook":false}
POST /robot/estop (evil page)                  -> 200 {"estopped":true,"hook":false,"ok":false,"code":"unsupported","msg":"this robot pack has no emergency-stop hook: ...
GET  /robot/estop                              -> 200 {"estopped":true,"hook":false}
POST /robot/estop/clear (evil page)            -> 403 {"detail": "this dashboard (http://evil.example) is not allowed to control the robot or clear the emergency stop. On the robot computer run: make a...
GET  /robot/dashboards (evil page)             -> 200 {"allowed":false,"reason":"this dashboard (http://evil.example) is not allowed ...
POST /robot/estop/clear (program on LAN)       -> 200 {"estopped":false,"hook":false,"ok":true,"code":"","msg":"cleared in the agent (this robot pack has no emergency-stop hook)",...
GET  /robot/estop                              -> 200 {"estopped":false,"hook":false}
```

Dự đoán đúng. Hai điều đáng để ý. Một: lời dừng trả **HTTP 200 dù `ok` là false** (ở đây robot giả không có hook dừng, nên `code` là `unsupported`, nhưng khóa vẫn đóng: `estopped: true`). Trang phải đọc thân trả lời, không chỉ mã HTTP. Hai: trang bị từ chối được nói rõ phải chạy lệnh nào để được tin (`make api-add URL=...`), và `GET /robot/dashboards` cho trang biết điều đó mà không cần thử.

<sub>*The prediction was right. Two things to notice. One: the stop answers **HTTP 200 even when `ok` is false** (here the fake robot has no stop hook, so `code` is `unsupported`, yet the latch is closed: `estopped: true`). A page must read the body, not only the HTTP code. Two: a refused page is told which command to run to be trusted (`make api-add URL=...`), and `GET /robot/dashboards` tells the page this without trying.*</sub>

🔗 **Mã nguồn / Code:** [the three estop routes](../../robot_agent/api/estop.py#L29-L41) ·
[`require_may_clear`](../../robot_agent/api/clear_origin.py#L10-L14) ·
[`OPEN_ROUTES`](../../robot_agent/api/dashboards.py#L20-L28) ·
[`check` and the access route](../../robot_agent/api/dashboards.py#L66-L77)

## 3. Cấu hình: mật khẩu không bao giờ đi ra / Configs: a secret never leaves

`GET /skill-configs` và `GET /skill-configs/{name}` trả cấu hình đã **giấu bí mật** (`hide`). Khi trang gửi lại nguyên nhóm đó bằng `PUT`, giá trị bí mật vắng mặt hoặc rỗng nghĩa là "giữ cái đã lưu" (`keep`). Vậy trang không bao giờ cần biết mật khẩu mới sửa được tốc độ.

<sub>*`GET /skill-configs` and `GET /skill-configs/{name}` return the configuration with **secrets hidden** (`hide`). When the page sends the same group back with `PUT`, a missing or empty secret means "keep the stored one" (`keep`). So the page never needs to know the password to change the speed.*</sub>

**Dự đoán:** token không có trong câu trả lời; `PUT` speed=3 từ chương trình LAN được 200 và token đã lưu còn nguyên; `PUT` từ trang lạ bị 403.

<sub>*Prediction: the token is not in the answer; a `PUT` with speed=3 from a LAN program gets 200 and the stored token is kept; a `PUT` from a stranger page gets 403.*</sub>

```text
GET  /skill-configs/HRI_CONFIGS                -> 200 {"speed":1,"server":{"url":"http://box.lan"}}
   token in the answer? False
PUT  same group, speed=3 (program on LAN)      -> 200 {"ok":true}
   stored speed, token: 3 tok-made-up-0123456789
PUT  from an evil page                         -> 403 {"detail": "this dashboard (http://evil.example) is not allowed to control the robot or clear the emergency stop. ...
GET  /skill-configs/NOPE                       -> 404 {"detail":"Config \"NOPE\" not found"}
```

Lần chạy đầu **dự đoán sai một chỗ**: `PUT` từ LAN bị 403 với lời "chỉ làm được trên chính máy robot". Lý do: `/skill-configs` nằm trong `LOCAL_ONLY` (nó đổi code, khóa, cài đặt) và demo chưa giả địa chỉ `testclient` là vòng lặp nội bộ (loopback) như `tests/conftest.py` làm. Sau khi sửa demo thì ra kết quả trên. Điều rút ra: `PUT` cấu hình đòi **hai** điều kiện, trang được tin **và** gọi từ chính máy robot.

<sub>*The first run **got one thing wrong**: the `PUT` from the LAN got 403 with "only on the robot computer itself". Reason: `/skill-configs` is in `LOCAL_ONLY` (it changes code, keys, settings) and the demo had not yet pretended that `testclient` is loopback, as `tests/conftest.py` does. After fixing the demo the result is the one above. Lesson: a config `PUT` needs **two** things, a trusted page **and** a call from the robot computer itself.*</sub>

🔗 **Mã nguồn / Code:** [list and get](../../robot_agent/api/configs.py#L38-L43) ·
[`update_config`](../../robot_agent/api/configs.py#L103-L113) ·
[`LOCAL_ONLY`](../../robot_agent/api/dashboards.py#L30-L47) ·
[the test of the layers](../../tests/test_common_config_api.py#L1-L30)

## 4. Lượt chạy: danh sách, tạm dừng, hủy / Runs: list, pause, cancel

Robot chỉ có **một lượt chạy (run) đang hoạt động**. `GET /runs` liệt kê, `POST /runs/{id}/pause` và `/cancel` điều khiển. Ai khởi động lượt chạy có một vai (`owner`, `member`, `guest`); vai thấp hơn không được ghi đè vai cao hơn.

<sub>*The robot has only **one active run**. `GET /runs` lists, `POST /runs/{id}/pause` and `/cancel` control it. Whoever started the run has a role (`owner`, `member`, `guest`); a lower role cannot override a higher one.*</sub>

**Dự đoán:** pause 200; hủy với vai `guest` lượt của `owner` bị 403; hủy với `owner` được 200; hủy lần hai là 409; id lạ là 404.

<sub>*Prediction: pause 200; a `guest` cancelling the `owner`'s run gets 403; the `owner` gets 200; a second cancel is 409; an unknown id is 404.*</sub>

```text
GET  /runs (nothing started)                   -> 200 {"active":null,"runs":[]}
POST /runs/<id>/pause                          -> 200 {"run_id":"...","action":"paused","ok":true}
POST /runs/<id>/cancel as guest                -> 403 {"detail":"run ... was started by someone (owner); a guest cannot override it"}
POST /runs/<id>/cancel as owner                -> 200 {"run_id":"...","action":"cancelled","ok":true}
POST /runs/<id>/cancel again                   -> 409 {"detail":"run ... is done"}
GET  /runs/nope                                -> 404 {"detail":"no run 'nope'"}
```

Dự đoán đúng. Ba mã lỗi có nghĩa riêng (hàm `_result_or_raise`): 404 không có lượt, 409 lượt đã xong, 403 không đủ quyền. Một lượt chạy **bắt đầu** ở `WS /ws/agent`: trang gửi một tin JSON có `prompt`, `planner`, `options`..., rồi nhận từng sự kiện. Demo này **không chạy** đường đó (cần agent giả); bài kiểm [`test_run_manager_api.py`](../../tests/test_run_manager_api.py) chạy nó với `FakeUA`.

<sub>*The prediction was right. Three error codes mean different things (`_result_or_raise`): 404 no such run, 409 the run is over, 403 not allowed. A run **starts** on `WS /ws/agent`: the page sends one JSON message with `prompt`, `planner`, `options`..., then receives events. This demo does **not run** that path (it needs a fake agent); the test [`test_run_manager_api.py`](../../tests/test_run_manager_api.py) runs it with `FakeUA`.*</sub>

🔗 **Mã nguồn / Code:** [`list_runs`](../../robot_agent/api/agent.py#L244-L251) ·
[`_result_or_raise`](../../robot_agent/api/agent.py#L237-L242) ·
[pause and cancel](../../robot_agent/api/agent.py#L285-L306) ·
[`/agent/cancel`](../../robot_agent/api/agent.py#L194-L205) ·
[`agent_ws`](../../robot_agent/api/agent.py#L441-L527)

## 5. Sự kiện: chỉ để xem / Events: to watch, not to touch

`/ws/agent` vừa **bắt đầu** lượt chạy vừa phát sự kiện, nên mở nó là một yêu cầu làm việc. Một trang chỉ muốn **xem** cần đường khác: `WS /ws/events`. Nó gửi `events_open`, rồi mọi sự kiện của lượt đang chạy và các lượt sau. Nó **không bao giờ** bắt đầu, chèn hay hủy gì.

<sub>*`/ws/agent` both **starts** a run and streams its events, so opening it is a request to work. A page that only wants to **watch** needs another road: `WS /ws/events`. It sends `events_open`, then every event of the active run and of later runs. It **never** starts, injects into or cancels anything.*</sub>

**Dự đoán:** tin đầu là `events_open` với id lượt đang chạy; một sự kiện `step_start` đi tới kèm `run_id`; nếu trang gõ gì lên socket thì nhận `refused / read_only`; đóng socket không hủy lượt.

<sub>*Prediction: the first message is `events_open` with the active run id; a `step_start` event arrives with `run_id`; anything the page types on the socket gets `refused / read_only`; closing the socket does not cancel the run.*</sub>

```text
first message   {'event': 'events_open', 'active': '<run id>'}
after publish   {'event': 'step_start', 'step': 1, 'run_id': '<run id>'}
client talks    {'event': 'refused', 'reason': 'read_only'}
active run after the socket closed: True
evil page      : stream is open (events are open to every page)
```

Dự đoán đúng. Dòng cuối là chủ ý (đọc luôn mở) nhưng đáng biết: **ai cũng xem được sự kiện** của robot, kể cả câu nói của người dùng trong `say`. Tên và trường của sự kiện được mô tả ở `GET /schema/events` (phiên bản `1.1.0`, 28 sự kiện trong lần chạy này) để trang tự sinh kiểu dữ liệu thay vì đoán.

<sub>*The prediction was right. The last line is intended (reading is always open) but worth knowing: **anyone can watch** the robot's events, including what the user said in `say`. The names and fields of the events are described at `GET /schema/events` (version `1.1.0`, 28 events in this run) so the page can generate its types instead of guessing.*</sub>

🔗 **Mã nguồn / Code:** [`events_ws`](../../robot_agent/api/event_stream.py#L64-L81) ·
[`follow`](../../robot_agent/api/event_stream.py#L18-L45) ·
[`events_schema`](../../robot_agent/api/events.py#L141-L160)

## 6. Camera: chỉ phục vụ kết nối camera / Camera: only camera connections are served

`WS /ws/camera/{id}` mở socket, tra kết nối `id` trong bảng thiết bị. Không phải camera thì gửi một lời `{"error": "Not a camera client"}` rồi đóng. Với camera thật, **một luồng làm việc cho mỗi camera**, bất kể bao nhiêu người xem; mỗi người xem có cài đặt độ sâu riêng (`depth_mode`, `depth_range`).

<sub>*`WS /ws/camera/{id}` opens the socket and looks the connection `id` up in the device table. If it is not a camera it sends `{"error": "Not a camera client"}` and closes. For a real camera there is **one worker per camera**, however many viewers; each viewer has its own depth settings (`depth_mode`, `depth_range`).*</sub>

```text
/ws/camera/nope  {'error': 'Not a camera client'}
/ws/camera/arm   {'error': 'Not a camera client'}
```

Cả hai trường hợp (không có id, có id nhưng không phải camera) cho **cùng một câu**. Với demo này ta không thể phân biệt hai lỗi. Khung hình thật **chưa chạy** ở đây; [`test_http_camera.py`](../../tests/test_http_camera.py) chạy với một máy chủ ảnh giả.

<sub>*Both cases (no such id, an id that is not a camera) give the **same sentence**. With this demo we cannot tell the two errors apart. Real frames were **not run** here; [`test_http_camera.py`](../../tests/test_http_camera.py) runs with a fake picture server.*</sub>

🔗 **Mã nguồn / Code:** [`camera_ws`](../../robot_agent/api/camera.py#L370-L427)

## Chỗ thực tế không giống ý tưởng / Where reality does not match the idea

- Lời dừng trả 200 dù thất bại (`ok: false`): trang chỉ nhìn mã HTTP sẽ tưởng đã dừng. Khóa của agent vẫn đóng, nhưng robot có thể chưa dừng thật.<br><sub>*The stop answers 200 even on failure (`ok: false`): a page that looks only at the HTTP code thinks it stopped. The agent's latch is closed, but the robot may not have stopped.*</sub>
- Lời từ chối của người gác dùng một câu cho mọi việc: khi `PUT` cấu hình bị chặn, câu nói "not allowed to control the robot or clear the emergency stop". Đúng về ý, nhưng gây nhầm.<br><sub>*The guard's refusal uses one sentence for everything: a blocked config `PUT` says "not allowed to control the robot or clear the emergency stop". Right in meaning, confusing to read.*</sub>
- `POST /agent/api-key` với nhà cung cấp lạ trả **200** `{"ok": false, "error": ...}` thay vì 4xx ([agent.py](../../robot_agent/api/agent.py#L117-L126)). Hai kiểu báo lỗi sống cạnh nhau.<br><sub>*`POST /agent/api-key` with an unknown provider answers **200** `{"ok": false, "error": ...}` instead of 4xx ([agent.py](../../robot_agent/api/agent.py#L117-L126)). Two styles of error live side by side.*</sub>
- `agent.py` dài 527 dòng và chứa cả khóa API, thế giới, lượt chạy và WebSocket: nhiều chủ đề trong một tệp, khác các tệp còn lại ("một tệp mỗi chủ đề").<br><sub>*`agent.py` is 527 lines and holds API keys, world, runs and the WebSocket: many topics in one file, unlike the other files ("one file per topic").*</sub>
- Chạy `estop.press` trong demo in thêm hai dòng lỗi ra stderr (`teleop stop_all: No active AgentState`, `No module named 'langdetect'`): nhắc rằng đường dừng chạm vào các phần khác khi không có agent đầy đủ. Dừng vẫn thành công.<br><sub>*Running `estop.press` in the demo prints two extra error lines on stderr (`teleop stop_all: No active AgentState`, `No module named 'langdetect'`): the stop path touches other parts when there is no full agent. The stop still succeeded.*</sub>
- Cách demo giả địa chỉ `testclient` là mượn từ `tests/conftest.py`; trong thực tế địa chỉ là IP thật và có thể khác.<br><sub>*The demo's pretend address `testclient` is borrowed from `tests/conftest.py`; in real life the address is a real IP and can differ.*</sub>

## Chưa kiểm tra / Not checked

- Trang web robotapp (cách nó thật sự gọi các route): không có trong repo này, chưa đọc.<br><sub>*The robotapp web page (how it really calls the routes): not in this repo, not read.*</sub>
- `/ws/agent` chạy trọn một lượt, camera với khung hình thật, `/teleop`, `/map`, `/recorder`, `/ai`: chưa chạy trong demo.<br><sub>*A full `/ws/agent` run, a camera with real frames, `/teleop`, `/map`, `/recorder`, `/ai`: not run in the demo.*</sub>
- Địa chỉ thật (IP, tên máy), CORS với trình duyệt thật, WebSocket qua mạng: chưa chạy. Chỉ có test client trong bộ nhớ.<br><sub>*Real addresses (IP, host name), CORS with a real browser, WebSocket over a network: not run. Only the in-memory test client.*</sub>
- Số liệu: một lần chạy `api_demo.py` (Python 3.12, FastAPI 0.165); thêm 93 test của repo (`test_clear_origin`, `test_run_manager_api`, `test_fleet_seams`, `test_common_config_api`, `test_http_camera`, `test_local_only`) đều qua.<br><sub>*Numbers: one run of `api_demo.py` (Python 3.12, FastAPI 0.165); plus 93 repo tests (`test_clear_origin`, `test_run_manager_api`, `test_fleet_seams`, `test_common_config_api`, `test_http_camera`, `test_local_only`), all passed.*</sub>

## Nhìn lại / Looking back

- Một con đường: người gác, CORS, router, lõi. Đọc luôn mở, **ra lệnh cần được tin**.<br><sub>*One road: guard, CORS, router, core. Reading is always open; **commanding needs trust**.*</sub>
- Dừng khẩn mở cho mọi trang; thả khóa thì không.<br><sub>*Emergency stop is open to every page; releasing the latch is not.*</sub>
- Cấu hình: bí mật không ra, lưu lại thì giữ; sửa cấu hình cần trang được tin **và** máy robot.<br><sub>*Configs: secrets do not come out, and a save keeps them; changing a config needs a trusted page **and** the robot computer.*</sub>
- `/ws/events` chỉ để xem; `/ws/agent` mới bắt đầu lượt chạy.<br><sub>*`/ws/events` only watches; `/ws/agent` starts a run.*</sub>

## Tự hỏi / Ask yourself

1. Vì sao một trang lạ bấm dừng được mà không thả khóa được?<br><sub>*Why can a stranger page press stop but not release the latch?*</sub>
2. Trang gửi `{"prompt": "go"}` lên `/ws/events`. Điều gì xảy ra với robot?<br><sub>*A page sends `{"prompt": "go"}` on `/ws/events`. What happens to the robot?*</sub>
3. `GET /skill-configs/X` không có token. Trang `PUT` lại đúng thân đó. Token đã lưu mất không?<br><sub>*`GET /skill-configs/X` has no token. The page `PUT`s the same body back. Is the stored token lost?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Dừng nằm trong `OPEN_ROUTES`: không bao giờ chờ danh sách tin cậy, vì dừng nhầm thì vô hại còn không dừng được thì nguy hiểm. Thả khóa thì tự hỏi người gác (`require_may_clear`), nên trang lạ nhận 403 và khóa còn nguyên.<br><sub>*The stop is in `OPEN_ROUTES`: it never waits for the trusted list, because a wrong stop is harmless while a stop that cannot happen is dangerous. Releasing asks the guard itself (`require_may_clear`), so a stranger gets 403 and the latch stays.*</sub>
2. Không gì cả: socket trả lại `{"event": "refused", "reason": "read_only"}`, không có lượt chạy nào bắt đầu. Muốn bắt đầu phải dùng `/ws/agent`, và nó có người gác.<br><sub>*Nothing: the socket answers `{"event": "refused", "reason": "read_only"}`, and no run starts. To start one the page must use `/ws/agent`, which is guarded.*</sub>
3. Không. Giá trị bí mật vắng hoặc rỗng nghĩa là "giữ cái đã lưu" (`keep`), nên lưu lại tốc độ không làm mất token (demo: token vẫn `tok-made-up-0123456789`).<br><sub>*No. A missing or empty secret means "keep the stored one" (`keep`), so saving the speed does not lose the token (demo: the token is still `tok-made-up-0123456789`).*</sub>

</details>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Việc / Job |
|---|---|---|
| [`app_factory.py`](../../robot_agent/app_factory.py#L79-L144) | 79-144 | Lắp app: CORS, người gác, router<br><sub>*Builds the app: CORS, guard, routers*</sub> |
| [`api/dashboards.py`](../../robot_agent/api/dashboards.py#L20-L84) | 20-84 | Người gác và danh sách luật<br><sub>*The guard and its rule lists*</sub> |
| [`api/estop.py`](../../robot_agent/api/estop.py#L29-L41) | 29-41 | Ba route dừng khẩn<br><sub>*The three estop routes*</sub> |
| [`api/configs.py`](../../robot_agent/api/configs.py#L38-L113) | 38-113 | Đọc, ghi cấu hình, giấu bí mật<br><sub>*Read and write configs, hide secrets*</sub> |
| [`api/agent.py`](../../robot_agent/api/agent.py#L194-L527) | 194-527 | Hủy, lượt chạy, `/ws/agent`<br><sub>*Cancel, runs, `/ws/agent`*</sub> |
| [`api/event_stream.py`](../../robot_agent/api/event_stream.py#L18-L81) | 18-81 | `/ws/events` chỉ đọc<br><sub>*Read-only `/ws/events`*</sub> |
| [`api/events.py`](../../robot_agent/api/events.py#L141-L160) | 141-160 | Lược đồ sự kiện<br><sub>*The event schema*</sub> |
| [`api/camera.py`](../../robot_agent/api/camera.py#L370-L427) | 370-427 | `/ws/camera/{id}`<br><sub>*`/ws/camera/{id}`*</sub> |
| [`tools/api_demo.py`](tools/api_demo.py#L1-L60) | 1-60 | Demo: bộ gọi thử, đồ giả<br><sub>*The demo: test client and fakes*</sub> |

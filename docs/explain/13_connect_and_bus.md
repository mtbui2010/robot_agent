# `robot_agent`: `connect/` và cổng bus, vì sao ROS chỉ nằm một chỗ

# `robot_agent`: `connect/` and the bus, why ROS lives in one place only

Một kỹ năng của robot cần đọc camera, đọc khớp và gửi lệnh. Nhưng lõi `robot_agent` phải chạy được trên robot ROS 2 Humble, ROS 2 Jazzy, trong mô phỏng và trong test không có ROS. Bài này giải thích cách làm điều đó: kỹ năng nói chuyện với **một cổng thuần Python**, còn ROS chỉ lộ ra ở **một thư mục**. Mỗi bước chỉ thêm **một** ý. Tên trong code chỉ xuất hiện sau khi đã hiểu ý.

<sub>*A robot skill must read a camera, read joints and send commands. But the `robot_agent` core has to run on a ROS 2 Humble robot, a ROS 2 Jazzy robot, in a simulator and in tests without ROS. This page explains how: a skill talks to **one pure-Python port**, and ROS shows up in **one folder** only. Each step adds only **one** new idea. A name from the code appears only after you understand the idea behind it.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/connect_bus_demo.py`](tools/connect_bus_demo.py) (Python 3.12, repo ở commit `04f5438`, không ROS, không máy chủ, không mạng, không robot). Phần chưa chạy được ghi rõ ở cuối.

<sub>*Every result in this page is a **real run** of [`tools/connect_bus_demo.py`](tools/connect_bus_demo.py) (Python 3.12, repo at commit `04f5438`; no ROS, no server, no network, no robot). What was not run is listed at the end.*</sub>

| Bước / Step | Câu hỏi / Question |
|---|---|
| 1 | Kỹ năng cần gì, và vì sao không gọi ROS thẳng?<br><sub>*What does a skill need, and why not call ROS directly?*</sub> |
| 2 | Cổng `RobotBus` trông thế nào?<br><sub>*What does the `RobotBus` port look like?*</sub> |
| 3 | Ai chọn bộ nối?<br><sub>*Who picks the adapter?*</sub> |
| 4 | Bản giả `FakeBus` chạy và ghi lại thế nào?<br><sub>*How does the `FakeBus` run and record?*</sub> |
| 5 | Dừng khẩn cấp chặn mọi lệnh gửi ở đâu?<br><sub>*Where does the emergency stop block every send?*</sub> |
| 6 | `Ros2Bus` và `FakeRos`: làm sao thử bộ nối ROS khi không có ROS?<br><sub>*`Ros2Bus` and `FakeRos`: how do you test the ROS adapter without ROS?*</sub> |
| 7 | Luật 16: ai canh việc ROS chỉ nằm trong `connect/`?<br><sub>*Rule 16: who guards that ROS stays inside `connect/`?*</sub> |
| 8 | Codec: một cấu hình gọi tên hàm, không mang mã<br><sub>*Codecs: a config names a function, it does not carry code*</sub> |
| 9 | HTTP: máy khách và máy chủ nhỏ<br><sub>*HTTP: the small client and server*</sub> |
| 10 | Nhìn lại<br><sub>*Looking back*</sub> |

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Cổng (port)**: danh sách việc kỹ năng được làm (đọc camera, gửi lệnh...), viết bằng Python thuần, không nhắc tới ROS.<br><sub>*Port: the list of things a skill may do (read a camera, send a command...), written in plain Python, with no mention of ROS.*</sub>
- **Bộ nối (adapter)**: một lớp cắm vào cổng và làm việc thật. `Ros2Bus` nói chuyện với ROS; `FakeBus` chỉ đọc kịch bản.<br><sub>*Adapter: a class that plugs into the port and does the real work. `Ros2Bus` talks to ROS; `FakeBus` only reads a script.*</sub>
- **Bản giả (fake)**: một bộ nối hoặc một mô-đun giả có kịch bản, để test mà không cần robot.<br><sub>*Fake: a scripted stand-in adapter or module, so tests need no robot.*</sub>

## 1. Vấn đề: kỹ năng cần gì, và vì sao không gọi ROS thẳng / The problem: what a skill needs, and why not call ROS directly

Hình dung một kỹ năng "nhìn rồi cầm". Nó chỉ cần bốn việc: đọc ảnh mới nhất, đọc vị trí khớp, gửi một dãy số tới cánh tay, bật một bộ điều khiển. Nếu kỹ năng viết thẳng `import rclpy`, ba chuyện xấu xảy ra: test phải có ROS, mỗi bản ROS (Humble, Jazzy) đổi tên kiểu tin nhắn thì phải sửa kỹ năng, và lõi mang theo tên của một hệ điều hành robot. Luật 1 và luật 16 của repo cấm đúng điều này: "ROS types only under `connect/`".

<sub>*Picture a "look then grasp" skill. It needs only four things: read the newest image, read joint positions, send a list of numbers to the arm, switch a controller on. If the skill wrote `import rclpy` itself, three bad things would follow: tests would need ROS, every ROS release (Humble, Jazzy) that renames a message type would force a skill edit, and the core would carry the name of one robot operating system. Rules 1 and 16 of the repo forbid exactly this: "ROS types only under `connect/`".*</sub>

Cách giải: kỹ năng chỉ thấy một **cổng**. Phía sau cổng là bộ nối. Hình dưới là toàn bộ ý của bài.

<sub>*The fix: the skill sees only a **port**. Behind the port sits an adapter. The figure below is the whole idea of this page.*</sub>

![The skill talks to the RobotBus port; Ros2Bus and FakeBus plug in behind it; only Ros2Bus touches rclpy](img/en/13_bus_layers.svg)

Hai ô viền đỏ là hai chỗ duy nhất biết ROS. Viền xanh là cổng: nó không import gì ngoài thư viện chuẩn.

<sub>*The two red boxes are the only places that know ROS. The blue box is the port: it imports nothing beyond the standard library.*</sub>

🔗 **Mã nguồn / Code:** [CLAUDE.md, rule 16](../../CLAUDE.md#L26) · [`docs/bus.md`](../bus.md#L1-L5) · [`docs/rules.md`](../rules.md)

## 2. Cổng `RobotBus` / The `RobotBus` port

Cổng là một tệp, [`contract/bus.py`](../../robot_agent/contract/bus.py#L1-L17), chỉ có ba loại thứ. Một: **mô tả đóng băng (frozen spec)**, như `CameraSpec(name, topic, size_wh)`, nói "tôi muốn camera này". Hai: **cổng vai trò (role port)**, như `CameraStream.latest()` hay `JointCommand.publish()`. Ba: **lỗi**, tất cả con của `BusError`. Đơn vị luôn là SI, thời gian là số giây thực, ảnh luôn là mảng RGB `(H, W, 3)` chỉ đọc.

<sub>*The port is one file, [`contract/bus.py`](../../robot_agent/contract/bus.py#L1-L17), holding three kinds of things. One: **frozen specs**, like `CameraSpec(name, topic, size_wh)`, which say "I want this camera". Two: **role ports**, like `CameraStream.latest()` or `JointCommand.publish()`. Three: **errors**, all children of `BusError`. Units are always SI, time is float seconds, an image is always a read-only RGB array `(H, W, 3)`.*</sub>

Hai điều đáng nhớ. Một: cùng một spec cho ra **cùng một đối tượng** cổng (bộ nối lưu theo spec), nên gọi `bus.camera(spec)` hai lần không mở hai camera. Hai: "chưa có dữ liệu" **không phải lỗi**: `latest()` trả `None`, `wait_ready()` trả `False`; chỉ khi đối tác vắng mặt (`BusUnavailable`), im lặng (`BusTimeout`), từ chối (`BusRejected`), bị dừng khẩn cấp (`BusEstopped`) hoặc bạn gọi tên không có (`BusConfigError`) mới ném lỗi.

<sub>*Two things to remember. One: the same spec gives the **same port object** (the adapter caches by spec), so calling `bus.camera(spec)` twice does not open two cameras. Two: "no data yet" is **not an error**: `latest()` returns `None`, `wait_ready()` returns `False`; errors are raised only when the peer is absent (`BusUnavailable`), silent (`BusTimeout`), refusing (`BusRejected`), blocked by the emergency stop (`BusEstopped`) or you named something unknown (`BusConfigError`).*</sub>

🔗 **Mã nguồn / Code:** [errors](../../robot_agent/contract/bus.py#L20-L46) · [specs](../../robot_agent/contract/bus.py#L49-L126) · [role ports](../../robot_agent/contract/bus.py#L129-L170) · [`RobotBus`](../../robot_agent/contract/bus.py#L173-L204)

## 3. Ai chọn bộ nối / Who picks the adapter

Kỹ năng xin bus bằng `get_bus()`. Thứ tự chọn trong [`bus_factory.py`](../../robot_agent/connect/bus_factory.py#L41-L63): (1) bus được **tiêm** bằng `set_bus` (test, replay) thắng tất cả; (2) biến môi trường `ROBOT_AGENT_BUS=fake` cho `FakeBus`; (3) còn lại là `Ros2Bus`, và nếu không import được ROS thì ném `BusUnavailable("ROS 2 is not importable and no bus was set")`. Tệp này **không import ROS** lúc nạp; `Ros2Bus` chỉ được import bên trong hàm.

<sub>*A skill asks for the bus with `get_bus()`. The order of choice in [`bus_factory.py`](../../robot_agent/connect/bus_factory.py#L41-L63): (1) a bus **injected** with `set_bus` (tests, replay) wins; (2) the environment variable `ROBOT_AGENT_BUS=fake` gives the `FakeBus`; (3) otherwise `Ros2Bus`, and if ROS cannot be imported it raises `BusUnavailable("ROS 2 is not importable and no bus was set")`. This file **imports no ROS** at load time; `Ros2Bus` is imported only inside the function.*</sub>

🔗 **Mã nguồn / Code:** [`get_bus`, `set_bus`, `reset_bus`](../../robot_agent/connect/bus_factory.py#L19-L63) · [lazy names in `connect/__init__.py`](../../robot_agent/connect/__init__.py#L26-L31) · [`tests/test_bus_factory.py`](../../tests/test_bus_factory.py)

## 4. Bản giả `FakeBus`: chạy và ghi lại / The `FakeBus`: run and record

**Dự đoán trước khi chạy:** tôi cho `FakeBus` một camera (một khung 2x4), hai tin nhắn khớp (`j1,j2` rồi `j2,j3`), một service. Kỹ năng đọc camera, `snapshot()`, kéo hai tin khớp, `snapshot()` lần nữa, gửi một lệnh, bật bộ điều khiển, gọi service. Tôi đoán: snapshot đầu là `{}`; snapshot sau gộp cả hai tin, `j2` lấy giá trị mới nhất `0.5`; và nhật ký có **12 dòng**: 8 lần gọi (camera 1, khớp 4, lệnh 1, bộ điều khiển 1, service 1) cộng 4 dòng `open` (mỗi cổng mở một lần).

<sub>***Prediction before the run:** I give the `FakeBus` one camera (one 2x4 frame), two joint messages (`j1,j2` then `j2,j3`) and one service. The skill reads the camera, takes a `snapshot()`, pulls two joint messages, takes a `snapshot()` again, sends one command, switches a controller, calls the service. I expect: the first snapshot is `{}`; the second merges both messages, with `j2` at its newest value `0.5`; and the log has **12 rows** (camera 1, joints 4, command 1, switch 1, service 1, plus 4 `open` rows).*</sub>

Kết quả thật (`python docs/explain/tools/connect_bus_demo.py fakebus`):

<sub>*Real result (`python docs/explain/tools/connect_bus_demo.py fakebus`):*</sub>

```text
snapshot before any message: {}
snapshot after two messages: {'j1': 0.1, 'j2': 0.5, 'j3': 0.3}
log rows: 12 | roles: ['bus.open', 'camera.latest', 'bus.open', 'joints.snapshot', 'joints.latest',
  'joints.latest', 'joints.snapshot', 'bus.open', 'command.publish', 'bus.open', 'switch.switch', 'service.call']
missing service -> BusUnavailable | service /nope not available | last row error: BusUnavailable: service /nope not available
```

Dự đoán **đúng** (12 dòng). Mỗi lần gọi là một dòng JSON `BusCall(seq, t, role, op, target, args, result, error)`. Đồng hồ là `ScriptedClock`: mỗi dòng nhật ký là một nhịp 1 ms, nên giờ `t` lặp lại được từng chữ số. Ảnh không được ghi nguyên mảng, chỉ ghi `{"shape": [2, 4, 3], "sha1": ...}`. Lỗi cũng là một dòng: `error` ghi `BusUnavailable: ...`.

<sub>*The prediction was **right** (12 rows). Each call is one JSON row `BusCall(seq, t, role, op, target, args, result, error)`. The clock is a `ScriptedClock`: each logged row is one 1 ms tick, so the time `t` repeats digit for digit. An image is not stored whole, only `{"shape": [2, 4, 3], "sha1": ...}`. An error is also a row: `error` holds `BusUnavailable: ...`.*</sub>

**Phát lại (replay).** Nhật ký chính là một "vết vàng" (golden trace): `FakeBus.from_log(rows, arrays=...)` dựng một bus chỉ trả lời **đúng như đã ghi**. Chạy lại cùng kỹ năng trên bản phát lại cho snapshot giống hệt, 12 dòng, và `dump_log()` giống bản gốc từng ký tự (`True`). Nếu kỹ năng đổi hành vi, bản phát lại bắt ngay ở lần gọi khác đầu tiên:

<sub>***Replay.** The log is a "golden trace": `FakeBus.from_log(rows, arrays=...)` builds a bus that answers **exactly as recorded**. Running the same skill on the replay gives the identical snapshot, 12 rows, and `dump_log()` equals the original character for character (`True`). If the skill changes behaviour, the replay catches it at the first different call:*</sub>

```text
replayed snapshot: {'j1': 0.1, 'j2': 0.5, 'j3': 0.3} | answer: {'ok': True} | rows: 12
same log text as the original: True
diverged -> replay diverged at seq 3: expected {'seq': 3, 't': 1000.003, 'role': 'bus', 'op': 'open', 'target': '/joint_states', ...
```

Dự đoán của tôi cho ca lệch (chạy camera rồi gọi `command(...)` thay vì khớp) là: lệch ở **dòng 3**, không phải ở lúc `publish`, vì **mở cổng** (`bus.open`) cũng là một dòng phải khớp. Đúng: dòng 3 ghi `open` của `/joint_states`, nhưng kỹ năng lại mở cổng lệnh.

<sub>*My prediction for the diverging case (run the camera, then call `command(...)` instead of the joints) was: it diverges at **row 3**, not at the `publish`, because **opening a port** (`bus.open`) is also a row that must match. Right: row 3 records the `open` of `/joint_states`, but the skill opened the command port.*</sub>

🔗 **Mã nguồn / Code:** [`BusCall`](../../robot_agent/connect/fake.py#L24-L38) · [`ScriptedClock`](../../robot_agent/connect/fake.py#L41-L54) · [`FakeBus` và `_do`](../../robot_agent/connect/fake.py#L171-L225) · [`from_log`, `_replayed`](../../robot_agent/connect/fake.py#L199-L238) · [`tests/test_bus_contract.py`](../../tests/test_bus_contract.py)

## 5. Dừng khẩn cấp: một cổng cho mọi lệnh gửi / Emergency stop: one gate for every send

Khi nút dừng khẩn cấp (estop) đang giữ, lõi **không thể biết** một lệnh là "dừng lại" hay "đi tiếp". Cho nên quy tắc đơn giản: mọi lệnh gửi đều bị từ chối, trừ lệnh nằm trong **đường dừng** (`stop_path`) của chính lõi, và trừ những gì chỉ có thể dừng (hủy, tắt bộ điều khiển). Cả hai bộ nối và các agent đều hỏi **cùng một** mô-đun, [`stop_gate.py`](../../robot_agent/connect/stop_gate.py#L1-L13). Mô-đun này không import ROS và không import lõi.

<sub>*While the emergency stop (estop) is latched, the core **cannot tell** whether a command means "stop" or "keep going". So the rule is simple: every send is refused, except sends inside the core's own **stop path** (`stop_path`), and except things that can only stop (a cancel, a controller disable). Both adapters and the agents ask the **same** module, [`stop_gate.py`](../../robot_agent/connect/stop_gate.py#L1-L13). It imports no ROS and no core.*</sub>

![publish goes through stop_gate.passing; if latched and not in a stop path it raises BusEstopped, else it is sent](img/en/13_estop_gate.svg)

**Dự đoán:** khi chốt estop, `publish` ném `BusEstopped` và **không** để lại dòng nào trong nhật ký; trong `stop_path` thì đi qua (1 dòng); lệnh chỉ tắt bộ điều khiển (`deactivate` thuần) cũng đi qua. Kết quả thật (`... estop`): đúng cả ba, `rows = 0`, `1`, `1`.

<sub>***Prediction:** with estop latched, `publish` raises `BusEstopped` and leaves **no** row in the log; inside `stop_path` it passes (1 row); a disable-only controller switch also passes. Real result (`... estop`): all three right, `rows = 0`, `1`, `1`.*</sub>

```text
publish while latched -> BusEstopped | /arm/cmd: the emergency stop is latched; clear it first
rows for the refused publish: 0
```

🔗 **Mã nguồn / Code:** [`stop_path`](../../robot_agent/connect/stop_gate.py#L47-L57) · [`passing`](../../robot_agent/connect/stop_gate.py#L87-L100) · [`_FakeCommand.publish`](../../robot_agent/connect/fake.py#L143-L147) · [`docs/safety.md`](../safety.md) · [`tests/test_estop_bus_gate.py`](../../tests/test_estop_bus_gate.py)

## 6. `Ros2Bus` và `FakeRos`: thử bộ nối ROS khi không có ROS / `Ros2Bus` and `FakeRos`: testing the ROS adapter without ROS

`FakeBus` thay **bộ nối**. Nhưng bộ nối ROS thật, `Ros2Bus`, cũng phải được thử: nó có làm đúng những lời gọi `rclpy` mà code cũ đã làm không? Cho việc đó có `FakeRos`: nó nhét một `rclpy` giả và vài gói tin nhắn giả vào `sys.modules`, ghi lại từng lời gọi mức `rclpy` `(api, tên, tham số)`, và cho test "đẩy" một tin nhắn vào một topic.

<sub>*`FakeBus` replaces the **adapter**. But the real ROS adapter, `Ros2Bus`, must be tested too: does it make the same `rclpy` calls the old code made? That is what `FakeRos` is for: it puts a fake `rclpy` and a few fake message packages into `sys.modules`, records every `rclpy`-level call `(api, name, args)`, and lets a test push a message into a topic.*</sub>

**Dự đoán:** dựng `Ros2Bus.standalone()` chưa gọi `rclpy` lần nào (xây rẻ, tạo nút khi dùng lần đầu); lần dùng đầu tạo nút, bộ thực thi và một đăng ký; và import `robot_agent.connect.ros.bus` **vẫn chạy** khi `rclpy` bị chặn. Kết quả thật (`... rosstub`):

<sub>***Prediction:** building `Ros2Bus.standalone()` makes no `rclpy` call (construction is cheap, the node is made on first use); the first use creates the node, the executor and one subscription; and importing `robot_agent.connect.ros.bus` **still works** when `rclpy` is blocked. Real result (`... rosstub`):*</sub>

```text
rclpy before the stub: False
calls after construction: 0
first use -> ['rclpy.init', 'create_node', 'executor.create', 'executor.add_node', 'executor.spin', 'create_subscription']
snapshot: {'j1': 0.25} | bus.name: ros2:humble
published: [('/arm/cmd', [1.0, 2.0])]
rclpy after the stub is removed: False
import Ros2Bus with rclpy blocked: exit 0 1.0
```

Cả ba dự đoán **đúng**. Chú ý `published` ra `[1.0, 2.0]`: cổng đã đổi `[1, 2]` thành số thực, đúng lời hứa "values are converted with `float()`". Tên kiểu tin nhắn (như `sensor_msgs/msg/Image`) không nằm trong code mà trong **hồ sơ ROS** `connect/ros/profiles/<distro>.yaml`; thêm một bản ROS là thêm một tệp.

<sub>*All three predictions were **right**. Note `published` shows `[1.0, 2.0]`: the port turned `[1, 2]` into floats, as promised ("values are converted with `float()`"). Message type names (like `sensor_msgs/msg/Image`) are not in the code but in the **ROS profile** `connect/ros/profiles/<distro>.yaml`; adding a ROS release means adding one file.*</sub>

🔗 **Mã nguồn / Code:** [`FakeRos`](../../robot_agent/connect/fake_ros.py#L102-L225) · [`Ros2Bus`](../../robot_agent/connect/ros/bus.py#L174-L193) · [`_resolve`, the one place a type is imported](../../robot_agent/connect/ros/bus.py#L25-L31) · [`tests/test_ros2_adapter_stub.py`](../../tests/test_ros2_adapter_stub.py#L1-L40) · [`docs/bus.md`, profiles](../bus.md#L38-L46)

## 7. Luật 16: ai canh ROS chỉ nằm trong `connect/` / Rule 16: who guards that ROS stays in `connect/`

Một luật chỉ ghi trong tài liệu sẽ bị quên. Luật 16 được **máy kiểm**: `tools/lint_arch.py` đọc mọi tệp `.py` của gói, tìm `import` của một mô-đun trong danh sách `ros_modules` (`rclpy`, `std_msgs`, `sensor_msgs`, `tf2_ros`...), và báo lỗi nếu tệp đó không nằm dưới `robot_agent/connect/`. Có một danh sách ngoại lệ, `tools/ros_import_allowlist.txt`, tối đa 3 dòng, và hôm nay **trống**.

<sub>*A rule that lives only in a document gets forgotten. Rule 16 is **checked by a machine**: `tools/lint_arch.py` reads every `.py` file of the package, looks for an `import` of a module in the `ros_modules` list (`rclpy`, `std_msgs`, `sensor_msgs`, `tf2_ros`...), and reports an error if the file is not under `robot_agent/connect/`. There is an exception list, `tools/ros_import_allowlist.txt`, at most 3 lines, and today it is **empty**.*</sub>

**Dự đoán:** trong một repo thu nhỏ tôi đặt `import rclpy` ở `connect/ok.py` và ở `core/bad.py` (kèm `sensor_msgs`); lint chỉ phàn nàn về `core/bad.py`, hai lỗi; và trên repo thật có 0 lỗi `ros:`. Kết quả thật (`... lint`):

<sub>***Prediction:** in a tiny fake repo I put `import rclpy` in `connect/ok.py` and in `core/bad.py` (plus `sensor_msgs`); the lint complains only about `core/bad.py`, two findings; and the real repo has 0 `ros:` findings. Real result (`... lint`):*</sub>

```text
ros: robot_agent/core/bad.py -> rclpy
ros: robot_agent/core/bad.py -> sensor_msgs.msg
allowed in: ['robot_agent/connect/'] | allowlist max: 3
ros findings in the real repo: 0
```

Đúng như dự đoán. Gợi ý khi lỗi: "use `robot_agent.contract.bus`". Phần **thiết kế ngược** quan trọng: các kỹ năng không cần ROS nên test của chúng chạy được không cần ROS; chỉ `connect/ros/` cần `rclpy` (và tự import nó bên trong hàm, để import mô-đun không cần ROS, như phần 6 cho thấy).

<sub>*As predicted. The hint on failure: "use `robot_agent.contract.bus`". The important **design in reverse**: skills do not need ROS, so their tests run without ROS; only `connect/ros/` needs `rclpy` (and it imports it inside functions, so importing the module needs no ROS, as part 6 showed).*</sub>

🔗 **Mã nguồn / Code:** [`check_layers`, the `ros:` test](../../tools/lint_arch.py#L107-L139) · [`check_ros_allowlist`](../../tools/lint_arch.py#L153-L170) · [`ros_modules`, `ros_allowed_in`](../../tools/arch_rules.json#L20-L26) · [`ros_import_allowlist.txt`](../../tools/ros_import_allowlist.txt) · [`tests/test_lint_ros_rule.py`](../../tests/test_lint_ros_rule.py)

## 8. Codec: một cấu hình gọi tên hàm, không mang mã / Codecs: a config names a function, it does not carry code

Một kết nối (`connections.json`) cần các hàm như `encode_func`, `decode_func`, `run_func`. Cách cũ là dán **mã nguồn** vào tệp cấu hình. Cách mới: cấu hình chỉ **gọi tên**. [`codecs.py`](../../robot_agent/connect/codecs.py#L1-L26) hiểu ba dạng tên: `"codec:<tên>"` (hàm đã đăng ký bằng `@register_codec`), `"pkg.module:func"` (import), và đường dẫn chấm `"sensor_msgs/msg/Image"`. Dạng thứ tư, mã nguồn nằm ngay trong chuỗi (`"def f(d): ..."`, `lambda`), là **cũ và bị phản đối**: nó vẫn chạy, qua `_legacy_compile`, **chỗ `exec` duy nhất** của repo, kèm một `DeprecationWarning`; đặt `ROBOT_AGENT_NO_INLINE_CODE=1` để tắt hẳn.

<sub>*A connection (`connections.json`) needs functions like `encode_func`, `decode_func`, `run_func`. The old way pasted **source code** into the config file. The new way: the config only **names** them. [`codecs.py`](../../robot_agent/connect/codecs.py#L1-L26) understands three kinds of name: `"codec:<name>"` (a function registered with `@register_codec`), `"pkg.module:func"` (imported), and a dotted path `"sensor_msgs/msg/Image"`. The fourth, source code inside the string (`"def f(d): ..."`, `lambda`), is **old and deprecated**: it still works, through `_legacy_compile`, **the one `exec`** of the repo, with a `DeprecationWarning`; set `ROBOT_AGENT_NO_INLINE_CODE=1` to turn it off completely.*</sub>

**Dự đoán:** `codec:double` chạy; `os.path:join` và `json.dumps` chạy; tên lạ cho `KeyError` kèm danh sách codec đã đăng ký; mã nguồn trong chuỗi chạy **và** kèm một `DeprecationWarning`; với biến môi trường thì ném `InlineCodeDisabled`; `scan` liệt kê hai mục mã nguồn. Kết quả thật (`... codecs`): đúng cả sáu.

<sub>***Prediction:** `codec:double` works; `os.path:join` and `json.dumps` work; an unknown name gives a `KeyError` with the list of registered codecs; source inside a string works **and** gives one `DeprecationWarning`; with the env variable it raises `InlineCodeDisabled`; `scan` lists the two source entries. Real result (`... codecs`): all six right.*</sub>

```text
codec:double -> 42
os.path:join -> a/b | dotted json.dumps -> [1]
unknown codec -> "unknown codec 'nope' (registered: double)"
inline code works: 2 | warnings: ['DeprecationWarning']
with NO_INLINE -> InlineCodeDisabled
scan -> [('cam', 'run_func', 'def r(**k): return k'), ('arm', 'decode_func', 'lambda d: d')]
```

Đây là chỗ luật 7 ("không bao giờ `eval`/`exec`") gặp thực tế; xem phần "Chỗ thực tế không khớp ý tưởng".

<sub>*This is where rule 7 ("never `eval`/`exec`") meets reality; see "Where reality does not match the idea".*</sub>

🔗 **Mã nguồn / Code:** [`register_codec`](../../robot_agent/connect/codecs.py#L55-L66) · [`_legacy_compile`](../../robot_agent/connect/codecs.py#L100-L119) · [`resolve`](../../robot_agent/connect/codecs.py#L122-L144) · [`scan`](../../robot_agent/connect/codecs.py#L158-L176) · [`DeviceManager` gọi `resolve`](../../robot_agent/core/device_manager.py#L120-L135) · [`tests/test_connect_codecs.py`](../../tests/test_connect_codecs.py)

## 9. HTTP: máy khách và máy chủ nhỏ / HTTP: the small client and server

`connect/http/` có hai lớp cùng khuôn với TCP, ZMQ, WebSocket (cùng hợp đồng `send` / `run_func`). [`HttpClient`](../../robot_agent/connect/http/client.py#L21-L71) gửi JSON bằng `send`, hoặc tải một khung ảnh dạng `.npy` bằng `infer_array`. [`HttpServer`](../../robot_agent/connect/http/server.py#L5-L62) là một ứng dụng FastAPI nhỏ có một đường `POST /run` và `GET /health`, gọi `run_func(**body)`.

<sub>*`connect/http/` holds two classes shaped like the TCP, ZMQ and WebSocket ones (same `send` / `run_func` contract). [`HttpClient`](../../robot_agent/connect/http/client.py#L21-L71) sends JSON with `send`, or uploads an image frame as `.npy` with `infer_array`. [`HttpServer`](../../robot_agent/connect/http/server.py#L5-L62) is a small FastAPI app with one `POST /run` route and `GET /health`, calling `run_func(**body)`.*</sub>

Điều đáng học ở máy khách là **bí mật**: nếu có token, header hoặc khóa trong URL thì phiên là `SameOriginSession`, chỉ theo chuyển hướng (redirect) về **cùng máy chủ**; và câu trả lời lỗi của máy chủ bị xóa mọi thứ vừa gửi đi (nhỡ máy chủ "vọng lại" token). Tôi thử bằng một bộ chuyển đổi giả trong tiến trình (không ổ cắm, không mạng). **Dự đoán:** phiên không bí mật là `Session`, phiên có token là `SameOriginSession`; chuyển hướng sang máy khác bị từ chối và trả `None` sau **1** yêu cầu; câu trả lời `{"error": "bad TOKEN-1234"}` bị che. Kết quả thật (`... http`):

<sub>*What is worth learning in the client is **secrets**: with a token, header or key in the URL the session is a `SameOriginSession`, which follows a redirect only to the **same server**; and an error answer from the server has everything just sent wiped out of it (in case the server "echoes" the token). I tried it with a fake in-process adapter (no socket, no network). **Prediction:** a no-secret session is a `Session`, one with a token is a `SameOriginSession`; a redirect to another host is refused and returns `None` after **1** request; the answer `{"error": "bad TOKEN-1234"}` is masked. Real result (`... http`):*</sub>

```text
plain send -> {'ok': True} | session type: Session
token session type: SameOriginSession
HTTP send error: HTTP 302: redirect to another server refused for a request with a token or header (set the final url)
redirect to another host -> None | requests seen: 1
error answer -> {'error': 'bad ****'}
HTTP send error: 500 Server Error: None for url: http://host.test/run
status 500 -> None
```

Cả bốn dự đoán **đúng**. Dòng cuối là một quan sát: trạng thái 500 và chuyển hướng bị từ chối **cùng** trả `None`; người gọi không phân biệt được lỗi với "không có gì" (xem phần sau).

<sub>*All four predictions were **right**. The last line is an observation: a 500 status and a refused redirect **both** return `None`; the caller cannot tell an error from "nothing" (see the next section).*</sub>

🔗 **Mã nguồn / Code:** [`HttpClient.send`](../../robot_agent/connect/http/client.py#L76-L111) · [`SameOriginSession`, `carries_secret`](../../robot_agent/connect/keyed.py#L54-L69) · [`clear_error_answer`](../../robot_agent/connect/echo.py#L55-L62) · [`HttpServer`](../../robot_agent/connect/http/server.py#L5-L62) · [`docs/secrets.md`](../secrets.md)

## 10. Nhìn lại / Looking back

- Kỹ năng chỉ thấy cổng `RobotBus`; ROS chỉ lộ ra trong `connect/ros/` và hồ sơ ROS.<br><sub>*A skill sees only the `RobotBus` port; ROS shows up only in `connect/ros/` and the ROS profile.*</sub>
- `get_bus()` chọn: bus được tiêm, rồi `ROBOT_AGENT_BUS=fake`, rồi `Ros2Bus`.<br><sub>*`get_bus()` picks: an injected bus, then `ROBOT_AGENT_BUS=fake`, then `Ros2Bus`.*</sub>
- `FakeBus` ghi mỗi lần gọi thành một dòng JSON; nhật ký đó phát lại được và bắt mọi thay đổi hành vi.<br><sub>*`FakeBus` logs every call as one JSON row; that log can be replayed and catches any change of behaviour.*</sub>
- Một cổng `stop_gate` duy nhất chặn mọi lệnh gửi khi estop chốt.<br><sub>*One `stop_gate` blocks every send while the estop is latched.*</sub>
- Luật 16 do `tools/lint_arch.py` canh, không phải do lòng tin.<br><sub>*Rule 16 is guarded by `tools/lint_arch.py`, not by trust.*</sub>
- Cấu hình gọi hàm bằng tên (`codec:`, `pkg.mod:func`); mã nguồn trong chuỗi là đường cũ, có cảnh báo.<br><sub>*A config calls functions by name (`codec:`, `pkg.mod:func`); source in a string is the old path, with a warning.*</sub>

### Tự hỏi / Ask yourself

**1.** Vì sao `bus.camera(spec)` gọi hai lần với cùng `spec` không mở hai camera? Và `latest()` trả `None` thì kỹ năng nên làm gì?

<sub>*Why does calling `bus.camera(spec)` twice with the same `spec` not open two cameras? And when `latest()` returns `None`, what should the skill do?*</sub>

**2.** Bạn viết một kỹ năng mới và muốn thử nó mà không có robot, nhưng nó phải gửi lệnh rồi kiểm "đã gửi đúng `[0.0, 0.5]`". Bạn dùng gì, và đọc kết quả ở đâu?

<sub>*You write a new skill and want to test it without a robot, but it must send a command and you must check "`[0.0, 0.5]` was sent". What do you use, and where do you read the result?*</sub>

**3.** Một đồng nghiệp thêm `from sensor_msgs.msg import Image` vào `core/vision.py`. Điều gì xảy ra khi chạy `make lint-core`, và sửa thế nào?

<sub>*A colleague adds `from sensor_msgs.msg import Image` to `core/vision.py`. What happens on `make lint-core`, and how do you fix it?*</sub>

<details><summary>Đáp án / Answers</summary>

**1.** Bộ nối lưu cổng theo spec (spec là `frozen` nên so sánh được), nên cùng spec cho **cùng đối tượng**; demo mở camera một lần (một dòng `bus.open`). `None` nghĩa là "chưa có khung", **không phải lỗi**: kỹ năng nên chờ bằng `wait_ready(timeout_s)` hoặc thử lại, không ném lỗi.

<sub>*The adapter caches ports by spec (a frozen spec can be compared), so the same spec gives the **same object**; the demo opens the camera once (one `bus.open` row). `None` means "no frame yet", **not an error**: the skill should wait with `wait_ready(timeout_s)` or retry, not raise.*</sub>

**2.** Dùng `FakeBus` (tiêm bằng `set_bus`, hoặc `ROBOT_AGENT_BUS=fake`). Đọc `bus.calls('command', 'publish')`: dòng có `args["values"] == [0.0, 0.5]`; hoặc so `dump_log()` với vết vàng.

<sub>*Use a `FakeBus` (inject it with `set_bus`, or `ROBOT_AGENT_BUS=fake`). Read `bus.calls('command', 'publish')`: the row with `args["values"] == [0.0, 0.5]`; or compare `dump_log()` with a golden trace.*</sub>

**3.** Lint báo `ros: robot_agent/core/vision.py -> sensor_msgs.msg` ("only `robot_agent/connect/` may import it, use `robot_agent.contract.bus`"). Sửa: để kỹ năng dùng `bus.camera(CameraSpec(...))` và nhận `CameraFrame.rgb`; chỗ cần kiểu tin nhắn đưa vào `connect/ros/`.

<sub>*The lint reports `ros: robot_agent/core/vision.py -> sensor_msgs.msg` ("only `robot_agent/connect/` may import it, use `robot_agent.contract.bus`"). Fix: let the skill use `bus.camera(CameraSpec(...))` and receive `CameraFrame.rgb`; anything that needs the message type goes into `connect/ros/`.*</sub>

</details>

## Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

1. **`connect/` không chỉ là ROS.** Tên nghe như "chỗ của ROS", nhưng nó còn chứa TCP, ZMQ, WebSocket, WebRTC, LLM, HTTP, hồ bơi luồng (`pool.py`, 895 dòng). Luật 16 đúng ("ROS chỉ ở đây") nhưng chiều ngược lại không đúng: nhiều thứ trong `connect/` không liên quan ROS. [`connect/__init__.py`](../../robot_agent/connect/__init__.py#L1-L21) nói nó "absorbed from the former external `pyconnect`".<br><sub>***`connect/` is not only ROS.** The name sounds like "the home of ROS", but it also holds TCP, ZMQ, WebSocket, WebRTC, LLM, HTTP and a thread pool (`pool.py`, 895 lines). Rule 16 is right ("ROS only here") but the reverse is not true: much in `connect/` has nothing to do with ROS. [`connect/__init__.py`](../../robot_agent/connect/__init__.py#L1-L21) says it was "absorbed from the former external `pyconnect`".*</sub>
2. **Luật 7 có một ngoại lệ có mặc định bật.** Quy tắc nói "không bao giờ `exec`", nhưng [`_legacy_compile`](../../robot_agent/connect/codecs.py#L100-L119) `exec` chuỗi trong `connections.json`, và `run_func` luôn được xem là mã nguồn (`inline="always"`). Mặc định **bật**; `ROBOT_AGENT_NO_INLINE_CODE=1` mới tắt. Nó là cấu hình chứ không phải đầu ra của LLM, nên chưa vi phạm chữ của luật, nhưng ai ghi được `connections.json` thì chạy được mã. Tôi **chưa kiểm** ai ghi được tệp đó qua API.<br><sub>***Rule 7 has an exception that is on by default.** The rule says "never `exec`", but [`_legacy_compile`](../../robot_agent/connect/codecs.py#L100-L119) `exec`s strings of `connections.json`, and `run_func` is always treated as source (`inline="always"`). The default is **on**; only `ROBOT_AGENT_NO_INLINE_CODE=1` turns it off. It is configuration, not LLM output, so it does not break the letter of the rule, but whoever can write `connections.json` can run code. I did **not check** who can write that file through the API.*</sub>
3. **Một bản sao chết.** [`device_manager.py:23-44`](../../robot_agent/core/device_manager.py#L23-L44) có `_resolve_dotted` giống hệt hàm trong `codecs.py`; `grep` cho thấy nó chỉ được **định nghĩa**, không ai gọi. Trái luật "không sao chép".<br><sub>***A dead copy.** [`device_manager.py:23-44`](../../robot_agent/core/device_manager.py#L23-L44) has a `_resolve_dotted` identical to the one in `codecs.py`; `grep` shows it is only **defined**, never called. It goes against "no copies".*</sub>
4. **Lệnh bị từ chối không có trong nhật ký.** Phần 5 cho thấy `publish` bị estop chặn để lại **0 dòng**: vết vàng không chứa những lần gửi bị từ chối, nên một test phát lại không thấy được "kỹ năng cứ cố gửi khi đang dừng khẩn cấp".<br><sub>***A refused send is not in the log.** Part 5 shows that a `publish` blocked by the estop leaves **0 rows**: the golden trace does not contain refused sends, so a replay test cannot see "the skill keeps trying to send during an emergency stop".*</sub>
5. **`HttpClient` nuốt lỗi.** [`send`](../../robot_agent/connect/http/client.py#L108-L111) in lỗi bằng `print` rồi trả `None`; lỗi 500, chuyển hướng bị từ chối và mất kết nối đều thành `None` (phần 9). Và `__init__` gọi `ping()` ngay, một yêu cầu HEAD tới `url` với hạn tới 5 giây, nên **dựng** đối tượng đã chạm mạng. Tôi chưa chạy với URL thật.<br><sub>***`HttpClient` swallows errors.** [`send`](../../robot_agent/connect/http/client.py#L108-L111) prints the error and returns `None`; a 500, a refused redirect and a lost connection all become `None` (part 9). And `__init__` calls `ping()` at once, a HEAD request to `url` with up to 5 s, so **building** the object already touches the network. I did not run it with a real URL.*</sub>
6. **Lint chỉ biết tên trong danh sách.** `ros_modules` là danh sách tay trong [`arch_rules.json`](../../tools/arch_rules.json#L20-L24): một gói tin nhắn mới không có trong danh sách sẽ lọt qua. Theo cách đọc code, lint thấy các câu `import`; một `importlib.import_module("rclpy")` bằng chuỗi thì sẽ không thấy. Điều này **chưa chạy thử**.<br><sub>***The lint knows only names on a list.** `ros_modules` is a hand-kept list in [`arch_rules.json`](../../tools/arch_rules.json#L20-L24): a new message package not on the list slips through. From reading the code, the lint sees `import` statements; a string `importlib.import_module("rclpy")` it would not see. This was **not run**.*</sub>

Các điểm trên là quan sát khi đọc code và chạy demo, chưa thấy gây sự cố.

<sub>*The points above are observations from reading code and running the demo; no resulting fault has been seen.*</sub>

**Chưa chạy / Not run:** `Ros2Bus` trên ROS thật (Humble hay Jazzy); `HttpClient`/`HttpServer` qua ổ cắm thật hoặc FastAPI/uvicorn; `infer_array` với máy chủ suy luận; WebRTC, ZMQ, TCP, WebSocket, LLM trong `connect/`; `send_action` và `get_transform` (chỉ đọc code); mặt phẳng điều khiển cổng estop với nhiều luồng (`carry`, `run_parallel`); cả bộ test của repo (chỉ chạy 6 tệp test liên quan: 83 passed trong 1,9 giây, Python 3.12, `-p no:cacheprovider`).

<sub>***Not run:** `Ros2Bus` on real ROS (Humble or Jazzy); `HttpClient`/`HttpServer` over a real socket or FastAPI/uvicorn; `infer_array` against an inference server; WebRTC, ZMQ, TCP, WebSocket, LLM in `connect/`; `send_action` and `get_transform` (read only); the estop gate with many threads (`carry`, `run_parallel`); the whole test suite of the repo (only the 6 related test files ran: 83 passed in 1.9 s, Python 3.12, `-p no:cacheprovider`).*</sub>

**Chạy lại / Run it again:** `PYTHONPATH=. python docs/explain/tools/connect_bus_demo.py` (hoặc một cảnh: `fakebus replay estop rosstub lint codecs http`). Hình: `python docs/explain/tools/diagrams_connect_bus.py <đường dẫn scripts của block-diagram>`.

<sub>***Run it again:** `PYTHONPATH=. python docs/explain/tools/connect_bus_demo.py` (or one scene: `fakebus replay estop rosstub lint codecs http`). Figures: `python docs/explain/tools/diagrams_connect_bus.py <path to the block-diagram scripts>`.*</sub>

---

## Phụ lục: tra trong code / Appendix: find it in the code

| Ý trong bài / Idea in this text | Tên trong code / Name in code | Tệp và dòng / File and lines |
|---|---|---|
| cổng và lỗi<br><sub>*port and errors*</sub> | `RobotBus`, `BusError` | [`contract/bus.py:21-204`](../../robot_agent/contract/bus.py#L21-L204) |
| chọn bộ nối<br><sub>*picking the adapter*</sub> | `get_bus`, `set_bus` | [`connect/bus_factory.py:19-63`](../../robot_agent/connect/bus_factory.py#L19-L63) |
| bản giả và nhật ký<br><sub>*the fake and its log*</sub> | `FakeBus`, `BusCall` | [`connect/fake.py:24-225`](../../robot_agent/connect/fake.py#L24-L225) |
| phát lại<br><sub>*replay*</sub> | `from_log`, `_replayed` | [`connect/fake.py:199-238`](../../robot_agent/connect/fake.py#L199-L238) |
| cổng estop<br><sub>*the estop gate*</sub> | `passing`, `stop_path` | [`connect/stop_gate.py:47-100`](../../robot_agent/connect/stop_gate.py#L47-L100) |
| bộ nối ROS<br><sub>*the ROS adapter*</sub> | `Ros2Bus` | [`connect/ros/bus.py:174-193`](../../robot_agent/connect/ros/bus.py#L174-L193) |
| rclpy giả<br><sub>*the fake rclpy*</sub> | `FakeRos` | [`connect/fake_ros.py:102-225`](../../robot_agent/connect/fake_ros.py#L102-L225) |
| lint luật 16<br><sub>*the rule 16 lint*</sub> | `check_layers` | [`tools/lint_arch.py:107-139`](../../tools/lint_arch.py#L107-L139) |
| danh sách mô-đun ROS<br><sub>*the list of ROS modules*</sub> | `ros_modules` | [`tools/arch_rules.json:20-26`](../../tools/arch_rules.json#L20-L26) |
| codec<br><sub>*codecs*</sub> | `register_codec`, `resolve` | [`connect/codecs.py:55-144`](../../robot_agent/connect/codecs.py#L55-L144) |
| `exec` duy nhất<br><sub>*the one `exec`*</sub> | `_legacy_compile` | [`connect/codecs.py:100-119`](../../robot_agent/connect/codecs.py#L100-L119) |
| máy khách HTTP<br><sub>*HTTP client*</sub> | `HttpClient` | [`connect/http/client.py:21-212`](../../robot_agent/connect/http/client.py#L21-L212) |
| phiên giữ bí mật<br><sub>*the secret-safe session*</sub> | `SameOriginSession` | [`connect/keyed.py:54-69`](../../robot_agent/connect/keyed.py#L54-L69) |
| máy chủ HTTP<br><sub>*HTTP server*</sub> | `HttpServer` | [`connect/http/server.py:5-93`](../../robot_agent/connect/http/server.py#L5-L93) |

Link là đường dẫn tương đối trên máy. Số dòng đúng tại thời điểm viết (07-12-2026, commit `04f5438`).

<sub>*Links are relative paths on your machine. Line numbers are correct at the time of writing (2026-12-07, commit `04f5438`).*</sub>

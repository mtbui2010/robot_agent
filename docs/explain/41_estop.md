# Nút dừng khẩn mềm: khóa lại, từ chối lệnh, rồi mở khóa

# The software emergency stop: latch it, see commands refused, clear it

Có lúc robot phải dừng **ngay**, và sau đó **không được tự chạy lại**. Một lệnh còn nằm trong hàng đợi, một kỹ năng (skill) chạy ngầm hay một luồng (thread) cũ đều không được phép đẩy robot đi tiếp. Bài này đi theo đúng thứ tự: bấm, bị từ chối, mở khóa.

<sub>*Sometimes the robot must stop **now**, and afterwards it must **not start again by itself**. A command still in a queue, a skill running in the background or an old thread must not push the robot on. This page follows the real order: press, refusal, clear.*</sub>

Mọi kết quả trong bài là **kết quả chạy thật** của [`tools/estop_demo.py`](tools/estop_demo.py) trên **bus giả** (`FakeBus`). Không có ROS, máy chủ, mạng hay robot. Không chạy: robot thật, ROS thật, nút cứng.

<sub>*Every result on this page is a **real run** of [`tools/estop_demo.py`](tools/estop_demo.py) on the **fake bus** (`FakeBus`). No ROS, no server, no network, no robot. Not run: a real robot, real ROS, the hard button.*</sub>

## Trước khi bắt đầu: ba từ cần biết / Before you start: three words

- **Chốt khóa (latch):** một cờ trong bộ nhớ, bật khi bấm dừng và **giữ nguyên** cho đến khi có người mở.<br><sub>*Latch: a flag in memory, set when the stop is pressed and **kept** until a person clears it.*</sub>
- **Từ chối (refused):** lệnh gửi tới robot bị chặn bằng một lỗi có lý do, và **không có gì rời máy**.<br><sub>*Refused: a send to the robot is blocked with an error that gives a reason, and **nothing leaves the machine**.*</sub>
- **Đường dừng (stop path):** đoạn code được phép gửi lệnh **dù đang khóa**, vì chính nó đang dừng robot.<br><sub>*Stop path: the code that may still send **while latched**, because it is the one stopping the robot.*</sub>

## 1. Bấm dừng làm năm việc theo thứ tự / Pressing does five things in order

Hàm `press()` không chỉ bật cờ. Nó làm năm việc, theo thứ tự dưới đây, và **không bao giờ ném lỗi** (một nút dừng mà tự văng lỗi thì vô dụng).

<sub>*`press()` does more than set a flag. It does five things in the order below and **never raises** (a stop button that throws is useless).*</sub>

![The five steps of a press: latch, tell outside, stop commands, pack hook, cancel run](img/en/41_estop_press.svg)

1. Bật cờ và đếm lần bấm.<br><sub>*Set the flag and count the press.*</sub>
2. Báo ra ngoài qua topic giữ lại `/estop/state` (để bộ điều khiển ngoài như teleop biết).<br><sub>*Tell the outside through the retained topic `/estop/state` (so outside controllers such as teleop know).*</sub>
3. Gửi **một lần** các lệnh dừng mà kỹ năng đang chạy đã khai báo trước (`stop_command`).<br><sub>*Send **once** the stop commands that the running skill declared beforehand (`stop_command`).*</sub>
4. Gọi hook `estop(node=...)` của gói robot, trong luồng riêng, tối đa 5 giây. Hook phải **nói rõ "đã dừng"**; im lặng không được tính là xác nhận.<br><sub>*Call the robot pack's `estop(node=...)` hook in its own thread, for at most 5 s. The hook must **say "stopped"**; silence does not count as confirmation.*</sub>
5. Hủy lần chạy (run) đang diễn ra. Hook được gọi **trước** việc hủy, để robot không phải chờ việc hủy.<br><sub>*Cancel the run in flight. The hook is called **before** the cancel, so the robot does not wait for it.*</sub>

Câu trả lời là một dict `{ok, estopped, hook, code, msg, cancelled, errors, unconfirmed}`. `ok` chỉ đúng khi mọi bước đều được xác nhận.

<sub>*The answer is a dict `{ok, estopped, hook, code, msg, cancelled, errors, unconfirmed}`. `ok` is true only when every step was confirmed.*</sub>

🔗 **Mã nguồn / Code:** [`press`](../../robot_agent/core/estop.py#L159-L198) · [`_start_hook`, the hook in its own thread](../../robot_agent/core/estop.py#L133-L151) · [`_must_say`, silence is no confirmation](../../robot_agent/core/estop.py#L123-L130)

## 2. Khóa rồi thì lệnh nào bị từ chối / Once latched, what is refused

**Dự đoán trước khi chạy:** gói robot không có hook; sau khi bấm, `publish` và `service` bị từ chối, nhưng `cancel` và `disable` vẫn đi (chúng chỉ có thể dừng thứ gì đó). `press` trả `ok False`, mã `unsupported`.

<sub>***Prediction before the run:** the robot pack has no hook; after the press `publish` and `service` are refused, but `cancel` and `disable` still go out (they can only stop something). `press` answers `ok False`, code `unsupported`.*</sub>

```text
--- scene 1: before any press
sends: {'publish': 'sent', 'service': 'sent', 'cancel': 'sent', 'disable': 'sent'}
--- scene 2: press (pack has no hook)
press: {'ok': False, 'estopped': True, 'hook': False, 'code': 'unsupported'}
sends: {'publish': 'refused', 'service': 'refused', 'cancel': 'sent', 'disable': 'sent'}
```

Dự đoán đúng. Điểm cần nhớ: `ok False` **không** có nghĩa là chưa khóa. Agent đã khóa và đã hủy lần chạy; chỉ là **robot chưa được dừng bởi gói robot**, nên nó có thể vẫn đang chuyển động. Đó là lý do `unsupported` được nói to thay vì im lặng.

<sub>*The prediction was right. Remember: `ok False` does **not** mean "not latched". The agent is latched and the run is cancelled; only the **robot was not stopped by the pack**, so it may still be moving. That is why `unsupported` is said loudly instead of silently.*</sub>

Chạy ở môi trường `sym`, bản kết quả của cả demo: 6 cảnh, 23 dòng, không lỗi. (Stderr có vài dòng log `teleop stop_all`, không ảnh hưởng.)

<sub>*Run in the `sym` env; the whole demo: 6 scenes, 23 lines, no errors. (Stderr has a few `teleop stop_all` log lines; harmless.)*</sub>

🔗 **Mã nguồn / Code:** [`latched`, `reset`, `state`](../../robot_agent/core/estop.py#L38-L50) · [`refusal`, the legacy skill answer](../../robot_agent/core/estop.py#L89-L92) · [the HTTP routes](../../robot_agent/api/estop.py#L29-L42)

## 3. Một cổng duy nhất chặn mọi đường gửi / One gate on every road out

Làm sao biết mọi đường gửi đều bị chặn? Lõi **không phân biệt được** lệnh dừng với lệnh chạy, nên nó chặn **tất cả** mọi lần gửi, trừ ba loại. Tất cả đi qua một cổng: `stop_gate.passing`.

<sub>*How do we know every road out is blocked? The core **cannot tell** a stopping message from a moving one, so it blocks **every** send except three kinds. All of them pass one gate: `stop_gate.passing`.*</sub>

![One send passes three questions: only stops, stop path, latched](img/en/41_estop_gate.svg)

- Chỉ-để-dừng (hủy goal, tắt controller): luôn qua, không chờ.<br><sub>*Only-stops (a goal cancel, a controller disable): always passes, never waits.*</sub>
- Luồng đang ở đường dừng: qua.<br><sub>*A thread inside a stop path: passes.*</sub>
- Còn lại: kiểm tra cờ **trong cùng một khóa** với việc gửi (`_SENDING`). Nhờ vậy không có khe hở giữa "kiểm tra" và "gửi".<br><sub>*Everything else: the flag is checked **under the same lock** as the send (`_SENDING`). So there is no gap between "check" and "send".*</sub>

Sau khi bật cờ, `settle()` chờ tối đa 0,2 s cho các lệnh đã qua kiểm tra nhưng chưa rời máy, để **không lệnh cũ nào đến sau lệnh dừng**. Quá 0,2 s thì bỏ chờ: một lần gửi kẹt không được giữ lệnh dừng lại.

<sub>*After the flag is set, `settle()` waits up to 0.2 s for sends already past the check but not yet out, so that **no older command follows the stop command**. After 0.2 s it gives up: a stuck send must not hold the stop back.*</sub>

🔗 **Mã nguồn / Code:** [`passing`, the gate](../../robot_agent/connect/stop_gate.py#L87-L98) · [`settle`](../../robot_agent/connect/stop_gate.py#L101-L105) · [`GatedRaw`, `agent.raw` behind the gate](../../robot_agent/connect/stop_gate.py#L119-L150)

## 4. Đường dừng thuộc về một luồng / The stop path belongs to one thread

Hook của gói robot **phải** gửi được lệnh khi đang khóa. Vậy cổng cho nó một "thẻ qua" (pass). Thẻ này thuộc về **luồng đã mở nó**; luồng con không thừa kế. Muốn đưa thẻ cho luồng con, code dừng phải bọc đích của luồng bằng `stop_gate.carry`. Thẻ hết hiệu lực khi đường dừng đóng.

<sub>*The robot pack's hook **must** be able to send while latched. So the gate gives it a "pass". The pass belongs to the **thread that opened it**; child threads do not inherit it. To hand it on, stop code wraps the thread's target in `stop_gate.carry`. The pass is worth nothing once the stop path closes.*</sub>

**Dự đoán:** luồng con không bọc `carry` bị từ chối; luồng con có `carry` gửi được.

<sub>***Prediction:** a child thread without `carry` is refused; one with `carry` sends.*</sub>

```text
--- scene 4: pack WITH hooks; the hook sends in the stop path
press: {'ok': True, 'estopped': True, 'hook': True, 'code': ''}
hook send reached bus: [('command', 'arm')]
--- scene 5: a thread does NOT inherit the stop pass; carry() hands it over
thread without carry: refused
thread with carry: sent
```

Dự đoán đúng. Vì sao thiết kế khó chịu thế này? Vì nếu thẻ được thừa kế, một luồng đẻ ra trong hook (ví dụ một worker trong pool) sẽ sống lâu hơn hook và thành **đường vòng qua chốt khóa**. Test `test_a_thread_born_in_a_stop_hook_loses_the_pass_when_the_hook_ends` giữ luật này.

<sub>*The prediction was right. Why this awkward design? If the pass were inherited, a thread born in the hook (say a pool worker) would outlive the hook and become a **way around the latch**. The test `test_a_thread_born_in_a_stop_hook_loses_the_pass_when_the_hook_ends` guards this rule.*</sub>

🔗 **Mã nguồn / Code:** [`stop_path`](../../robot_agent/connect/stop_gate.py#L47-L57) · [`carry`](../../robot_agent/connect/stop_gate.py#L60-L75) · [`refuses`](../../robot_agent/connect/stop_gate.py#L78-L80) · [test](../../tests/test_estop_bus_gate.py#L115-L136)

## 5. Kỹ năng tự khai báo lệnh dừng của nó / A skill declares its own stop command

Có kỹ năng tự lái một kênh lệnh (ví dụ forward controller). Chỉ nó biết "gửi gì thì dừng". Nó không gửi được khi đang khóa, nên nó **khai báo một hàm dựng lệnh** (`build`) bằng khối `with estop.stop_command(build):`. Lúc bấm, lõi gọi `build()` **một lần** và tự gửi kết quả. `build` chỉ được đọc và quyết định; không được gửi.

<sub>*Some skills drive a command channel themselves (a forward controller, say). Only they know "what stops this". They cannot send while latched, so they **declare a builder function** (`build`) with the block `with estop.stop_command(build):`. At the press the core calls `build()` **once** and sends the result itself. `build` may read and decide; it may not send.*</sub>

Các lệnh được kiểm tra **tất cả hoặc không gì cả**: một số không hữu hạn (NaN, vô cực) thì không lệnh nào được gửi. Một builder không trả lệnh nào thì đếm là "chưa xác nhận" (`unconfirmed`), không phải lỗi.

<sub>*The commands are checked **all or nothing**: one non-finite number (NaN, infinity) and none is sent. A builder that returns no command counts as "unconfirmed", not as a failure.*</sub>

🔗 **Mã nguồn / Code:** [`stop_command`, the block](../../robot_agent/core/estop.py#L53-L67) · [`_send`, finite check then publish](../../robot_agent/core/stop_commands.py#L24-L40) · [`start`, one thread per builder](../../robot_agent/core/stop_commands.py#L43-L65)

## 6. Mở khóa: chỉ khi robot nhận lời / Clearing: only when the robot accepts

`clear()` gọi hook `estop_clear` của gói robot và **chỉ mở chốt khi robot nhận**. Nếu robot từ chối, chốt vẫn khóa. Nếu có người bấm lại **trong lúc** đang mở, `clear` bấm dừng lại lần nữa và trả mã `estop`, vì lần mở có thể đã gỡ lần dừng đó trên robot.

<sub>*`clear()` calls the pack's `estop_clear` hook and **releases the latch only when the robot accepts**. If the robot refuses, the latch stays. If someone presses again **while** clearing, `clear` presses once more and answers code `estop`, because the clear may have undone that stop on the robot.*</sub>

Trên HTTP, `POST /robot/estop/clear` cần cùng quyền như mọi lệnh khác (403 nếu không), vì CORS mở và không cần body, nên nếu không thì bất kỳ trang web nào trong trình duyệt cũng mở khóa được. Bấm dừng thì **không** cần quyền, không cần body, không kiểm tra gì.

<sub>*Over HTTP, `POST /robot/estop/clear` needs the same permission as any command (403 otherwise): CORS is open and no body is needed, so otherwise any web page in a browser could release the latch. Pressing needs **no** permission, no body, no check.*</sub>

**Dự đoán:** sau khi mở khóa ở scene 3 và 4, cả bốn loại lệnh đều gửi được; ở scene 6 (robot nói "no") chốt vẫn khóa.

<sub>***Prediction:** after the clear in scenes 3 and 4 all four kinds go out; in scene 6 (the robot says no) the latch stays.*</sub>

```text
--- scene 3: clear
clear: {'ok': True, 'estopped': False, 'hook': False, 'msg': 'cleared in the agent (this robot pack has no emergency-stop hook)'}
sends: {'publish': 'sent', 'service': 'sent', 'cancel': 'sent', 'disable': 'sent'}
--- scene 6: the pack refuses to confirm; the latch stays
clear: {'ok': False, 'estopped': True, 'msg': 'robot says no'}
latched: True
```

Dự đoán đúng cả ba cảnh.

<sub>*The prediction was right in all three scenes.*</sub>

🔗 **Mã nguồn / Code:** [`clear`](../../robot_agent/core/estop.py#L201-L229) · [`clear_estop` route and the permission](../../robot_agent/api/estop.py#L39-L42) · [test: pressed again while clearing](../../tests/test_uniform_estop.py#L166-L180)

## 7. Nói với bên ngoài: topic `/estop/state` / Telling the outside: the `/estop/state` topic

Bộ điều khiển ngoài agent (teleop) cần biết chốt. Agent phát `{"estopped": true|false}` lên topic giữ lại (`transient_local`) để ai vào sau cũng đọc được trạng thái cuối. Việc phát chạy trong **luồng riêng** với hàng đợi: nút dừng không bao giờ chờ một publisher chậm hoặc hỏng. Một agent mới khởi động **không nói gì** (không bao giờ nói "không dừng"); chỉ agent đang khóa mới nói `true`.

<sub>*Controllers outside the agent (teleop) need to know the latch. The agent publishes `{"estopped": true|false}` on a retained (`transient_local`) topic so a late joiner reads the last state. Publishing runs in **its own thread** with a queue: the stop never waits for a slow or broken publisher. A freshly started agent **says nothing** (never "not stopped"); only a latched agent says `true`.*</sub>

🔗 **Mã nguồn / Code:** [`Announcer`](../../robot_agent/core/estop_state.py#L13-L36) · [`publisher`, ROS side](../../robot_agent/connect/ros/estop_state.py#L12-L18) · [`announce_on`](../../robot_agent/core/estop.py#L73-L86)

## Nhìn lại / Looking back

- Bấm dừng = khóa + báo ngoài + lệnh dừng khai báo + hook của gói robot + hủy lần chạy.<br><sub>*Press = latch + tell outside + declared stop commands + the pack's hook + cancel the run.*</sub>
- Một cổng duy nhất (`stop_gate.passing`) chặn mọi đường gửi; chỉ-để-dừng và đường dừng được qua.<br><sub>*One gate (`stop_gate.passing`) blocks every road out; only-stops and the stop path pass.*</sub>
- Thẻ qua thuộc về một luồng; luồng con phải được đưa thẻ bằng `carry`.<br><sub>*The pass belongs to one thread; child threads get it only through `carry`.*</sub>
- Im lặng không phải xác nhận, cả khi dừng lẫn khi mở khóa.<br><sub>*Silence is not confirmation, for the stop and for the clear.*</sub>

## Tự hỏi / Ask yourself

1. Gói robot không có hook `estop`. Bấm dừng trả `ok False`. Robot đã dừng chưa, agent còn gửi lệnh được không?<br><sub>*The robot pack has no `estop` hook. The press answers `ok False`. Has the robot stopped, and can the agent still send?*</sub>
2. Vì sao luồng con sinh ra trong hook không tự được gửi lệnh khi đang khóa?<br><sub>*Why may a thread born in a hook not send while latched, by default?*</sub>
3. Robot nói "no" khi mở khóa. Chốt ở trạng thái nào, và agent gửi được lệnh chưa?<br><sub>*The robot says "no" at the clear. What is the latch state, and can the agent send yet?*</sub>

<details>
<summary>Đáp án / Answers</summary>

1. Chưa chắc: mã `unsupported` nghĩa là chỉ agent đã dừng (khóa, hủy lần chạy). Robot có thể vẫn chuyển động. Agent **không** gửi được lệnh thường (cảnh 2: `publish` và `service` bị từ chối).<br><sub>*Not sure: code `unsupported` means only the agent stopped (latched, run cancelled). The robot may still move. The agent **cannot** send ordinary commands (scene 2: `publish` and `service` refused).*</sub>
2. Nếu thừa kế, một worker sống lâu hơn hook sẽ thành đường vòng qua chốt khóa. Thẻ thuộc về luồng đã mở nó và hết hiệu lực khi đường dừng đóng; muốn đưa cho luồng con thì dùng `carry` (cảnh 5).<br><sub>*If inherited, a worker outliving the hook would be a way around the latch. The pass belongs to the opening thread and dies when the stop path closes; to hand it on use `carry` (scene 5).*</sub>
3. Chốt **vẫn khóa** (`estopped: True`), nên mọi lệnh thường vẫn bị từ chối (cảnh 6).<br><sub>*The latch **stays** (`estopped: True`), so ordinary commands stay refused (scene 6).*</sub>

</details>

## Chỗ thực tế không khớp ý tưởng / Where reality does not match the idea

- **Chốt chỉ nằm trong bộ nhớ.** Agent khởi động lại thì không còn khóa; chỉ chốt riêng của dịch vụ robot (nếu có) còn lại. Code nói rõ điều này, nhưng đó là khoảng trống an toàn.<br><sub>*The latch lives in memory only. A restarted agent is unlatched; only a robot service's own latch (if any) remains. The code says so, but it is a safety gap.*</sub>
- **Chốt và topic có thể lệch nhau.** Gói có hook `estop` nhưng không có `estop_clear`: `clear()` mở chốt trong agent và trả `ok False, unsupported`, nhưng **không** phát `false` (chạy thật bằng kịch bản tạm: `latched False`, topic chỉ nói `[True]`). Có thể là chủ ý (robot chưa nhận), nhưng khi đó agent gửi lệnh được trong lúc teleop ngoài vẫn thấy "đang dừng".<br><sub>*Latch and topic can disagree. A pack with an `estop` hook but no `estop_clear`: `clear()` releases the latch in the agent and answers `ok False, unsupported`, but does **not** publish `false` (real run with a scratch script: `latched False`, the topic said only `[True]`). It may be on purpose (the robot did not accept), but then the agent can send while outside teleop still sees "stopped".*</sub>
- **Nhận ra "dừng vì estop" bằng so chuỗi.** `say_why_ended` so `msg == 'Cancelled by user'`; đổi câu chữ ở nơi khác thì mã `estop` biến mất mà không test hỏng ngay.<br><sub>*"Ended by the estop" is detected by string match. `say_why_ended` compares `msg == 'Cancelled by user'`; change the wording elsewhere and code `estop` disappears.*</sub>
- **Hook quá 5 s** thì `press` trả `timeout`, nhưng luồng hook (daemon) vẫn chạy tiếp và vẫn giữ thẻ đường dừng cho đến khi nó xong. Chưa chạy trường hợp này.<br><sub>*A hook over 5 s makes `press` answer `timeout`, but the (daemon) hook thread keeps running and keeps its stop pass until it ends. Not run.*</sub>

## Chưa kiểm / Not checked

- Robot thật, ROS thật (`rclpy`), nút cứng; chỉ `FakeBus` và hook giả.<br><sub>*A real robot, real ROS (`rclpy`), the hard button; only `FakeBus` and fake hooks.*</sub>
- Tranh chấp giữa hai lần bấm và `clear` đồng thời (chỉ đọc code và test, chưa chạy lại).<br><sub>*Races between two presses and a concurrent `clear` (read from code and tests only, not re-run).*</sub>
- Đường `GatedRaw` (`agent.raw`) và các agent service/action: chỉ đọc code.<br><sub>*The `GatedRaw` road (`agent.raw`) and the service/action agents: code read only.*</sub>
- Chưa có người mới đọc thử (newcomer read).<br><sub>*No newcomer read yet.*</sub>

## Phụ lục: tệp và dòng / Appendix: files and lines

| Tệp / File | Dòng / Lines | Vai trò / Role |
|---|---|---|
| [`core/estop.py`](../../robot_agent/core/estop.py#L1-L229) | 229 | press, clear, latch, stop_command |
| [`core/stop_commands.py`](../../robot_agent/core/stop_commands.py#L1-L65) | 65 | sends declared stop commands<br><sub>*sends the declared stop commands*</sub> |
| [`core/estop_state.py`](../../robot_agent/core/estop_state.py#L1-L36) | 36 | queue and thread that say the latch<br><sub>*queue and thread that say the latch*</sub> |
| [`connect/stop_gate.py`](../../robot_agent/connect/stop_gate.py#L1-L174) | 174 | the one gate, stop path, `carry` |
| [`connect/ros/estop_state.py`](../../robot_agent/connect/ros/estop_state.py#L1-L18) | 18 | retained ROS publisher |
| [`api/estop.py`](../../robot_agent/api/estop.py#L1-L42) | 42 | HTTP routes |
| [`tools/estop_demo.py`](tools/estop_demo.py) | - | the real run of this page<br><sub>*the real run of this page*</sub> |

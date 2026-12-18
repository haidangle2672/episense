# EpiSense — Hợp đồng MQTT

> Mô tả **đúng như code hiện tại** (firmware `airnode`, `ingestor`, `alerter2`, `robot/pose_bridge.py`, `mosquitto/config/acl`).
> Khi code và file này lệch nhau thì sửa cho khớp, và ghi lại thay đổi vào `docs/ROADMAP.md` hoặc ADR.
> Cập nhật lần cuối: 2026-12-18

## 1. Kết nối

| Mục | Giá trị |
|---|---|
| Giao thức | MQTT 3.1.1 trên TCP |
| Thiết bị, mini PC ROS (từ ngoài vào) | `mqtt.episense.io.vn:8883`, TLS, kiểm tra chứng chỉ bằng CA riêng (`ca_cert.h` / `ca.crt`) và tên máy chủ |
| Service backend (trong Docker) | `mosquitto:1883`, không TLS, cổng này **không** publish ra host |
| Xác thực | Bắt buộc username + password (`allow_anonymous false`), mỗi client một tài khoản |
| Quyền | `mosquitto/config/acl`, mặc định cấm; mẫu `%u` buộc username trùng `device_id` |
| Giờ | Mọi `ts` là epoch **UTC** lấy từ NTP. TLS cần giờ đúng nên thiết bị chưa đồng bộ NTP thì không kết nối |

Ngày giờ lệch quá 24 giờ so với server thì `ingestor` loại tin; lệch quá 120 giây thì chỉ ghi cảnh báo trong log.

## 2. Topic

```
iot/v1/{site}/{device_id}/{loại}
```

- `site` = `home`. `device_id` = `node-01..node-03`, `robot-01`. Cả hai chỉ gồm chữ, số, `_`, `-`.
- `ingestor` lấy `site` và `device_id` **từ topic, không tin trong payload**.

| Loại | Chiều | QoS | Retain | Người gửi → người nhận |
|---|---|---|---|---|
| `telemetry` | thiết bị → server | 0 | không | ESP32 → `ingestor`, `alerter2` |
| `status` | thiết bị → server | 1 (LWT), 0 (tin "online") | **có** | ESP32 → `ingestor` |
| `pose` | mini PC ROS → server | 1 | không | `robot-01-ros` → `ingestor` |
| `detection` | mini PC ROS → server | 1 | không | `robot-01-ros` → `ingestor` |
| `cmd` | server → thiết bị | 1 | không | **chưa có bên gửi** → ESP32 |
| `ack` | thiết bị → server | 0 | không | ESP32 → (không ai đọc) |

`ingestor` subscribe ở QoS 1 nhưng tin telemetry vẫn đến ở QoS 0 vì broker hạ xuống QoS của bên gửi.

## 3. Quyền theo tài khoản (ACL)

| Tài khoản | Ghi | Đọc |
|---|---|---|
| mỗi thiết bị (username = `device_id`) | `iot/v1/+/<tên mình>/{telemetry,status,ack}` | `iot/v1/+/<tên mình>/cmd` |
| `robot-01-ros` | `iot/v1/home/robot-01/{pose,detection}` | không |
| `ingestor` | không | `iot/v1/+/+/{telemetry,status,pose,detection}` |
| `alerter` (dùng cho `alerter2`) | `iot/v1/+/+/cmd` | `iot/v1/+/+/{telemetry,ack}` |
| `monitor` (healthcheck Docker) | không | `$SYS/broker/uptime` |
| `admin` (chỉ để thử, MQTT Explorer) | `#` | `#`, `$SYS/#` |

- Thêm hoặc cấp lại mật khẩu thiết bị: `bash tools/add-device.sh <device_id>`; ACL không phải sửa nhờ mẫu `%u`.
- Tài khoản `robot-01-ros` **không** ghi được `telemetry` của `robot-01` (hai nguồn độc lập).

## 4. Payload

Mọi payload là JSON object, UTF-8. Trường lạ được bỏ qua. `null` nghĩa là "không có số đo", khác với `0`.

### 4.1 `telemetry` (v2, firmware `airnode` 0.2.0)

```json
{"v":2,"device_id":"node-01","ts":1765700000,"seq":42,
 "temp_c":27.3,"hum_pct":61.0,"aqi":2,"tvoc_ppb":110,"eco2_ppm":650,
 "ens_valid":0,"sens":3,"rssi":-58,"fw":"0.2.0"}
```

| Trường | Kiểu / khoảng (do `ingestor` kiểm) | Ý nghĩa |
|---|---|---|
| `v` | 1 hoặc 2 | Phiên bản payload. `alerter2` chỉ xử lý v2 |
| `device_id` | chuỗi | Chỉ để đối chiếu; server dùng tên trong topic |
| `ts` | số nguyên 0..4102444800, **bắt buộc** | Epoch giây UTC lúc gửi |
| `seq` | số nguyên ≥ 0 | Tăng dần từ lúc khởi động, để phát hiện mất tin (về 0 sau khi reset) |
| `temp_c` | −40..80 | °C. v1 bắt buộc; v2 cho phép `null` |
| `hum_pct` | 0..100 | %RH. v1 bắt buộc; v2 cho phép `null` |
| `aqi` | số nguyên 1..5 | AQI của ENS160 (thang UBA); `null` khi ENS160 lỗi (`ens_valid` = 3) hoặc số đo cũ hơn 10 s |
| `tvoc_ppb` | số nguyên 0..65535 | như `aqi` |
| `eco2_ppm` | số nguyên 0..65535 | như `aqi` |
| `ens_valid` | số nguyên 0..3 | Cờ hợp lệ của ENS160: 0 bình thường, 1 làm nóng, 2 chạy lần đầu (có thể ~1 giờ), 3 không có số đo hoặc cảm biến lỗi |
| `sens` | số nguyên 0..3 | Mặt nạ bit cảm biến khởi tạo được: bit0 AHT21, bit1 ENS160 |
| `rssi` | số nguyên −127..0 | Cường độ Wi-Fi (dBm) |
| `fw` | chuỗi ≤ 32 ký tự | Phiên bản firmware |

- Chu kỳ gửi: nút cố định 15 s, robot 2 s.
- Khi `ens_valid` là 1 hoặc 2 (đang làm nóng, chạy lần đầu) firmware vẫn gửi số, nhưng chưa đáng tin: `alerter2` bỏ qua và API trả `null` cho tới khi `ens_valid` về 0.
- Chống trùng trong DB: khóa `(device_id, ts)`; tin trùng bị bỏ qua, không báo lỗi.
- `alerter2` còn lọc lại theo khoảng riêng: `aqi` 1..5, `tvoc_ppb` 0..65000, `eco2_ppm` 400..65000; ngoài khoảng thì coi như không có số đo.

### 4.2 `status`

```json
{"v":1,"state":"online"}      // thiết bị tự gửi sau khi kết nối, retained
{"v":1,"state":"offline"}     // LWT: broker gửi khi thiết bị mất kết nối, QoS 1, retained
```

- `state` chỉ nhận `online` hoặc `offline`, sai thì `ingestor` loại tin.
- Vì retained, `ingestor` vừa khởi động sẽ nhận ngay trạng thái cuối của mọi thiết bị. Thiết bị chưa từng kết nối thì không có dòng nào.
- Kết nối ESP32: `client_id = episense-<device_id>`, keepalive 15 s, tự nối lại với backoff 2 → 30 s. 15 phút không gửi được telemetry thì khởi động lại.

### 4.3 `pose` (v1, `episense_bridge` phía robot, 1 Hz)

```json
{"v":1,"ts":1765700000.123,"seq":17,"device_id":"robot-01",
 "run_id":"20261214-093000","map_id":"hospital","x":1.234,"y":-0.5,"yaw":1.5708}
```

| Trường | Ràng buộc | Ý nghĩa |
|---|---|---|
| `v` | phải bằng 1 | |
| `ts` | số thực, 0..4102444800, lệch ≤ 24 giờ so với server | **Giờ thật**, không lấy `header.stamp` của Gazebo (giờ mô phỏng bắt đầu từ 0, sẽ bị loại) |
| `seq` | số nguyên ≥ 0 | |
| `run_id`, `map_id` | `[A-Za-z0-9][A-Za-z0-9_-]{0,63}` | Một lượt tuần tra = các tin cùng `run_id` (mỗi lần chạy node là một lượt). `map_id` là tên file bản đồ trong `maps/` nên cấm dấu chấm và gạch chéo |
| `x`, `y` | −10000..10000, mét | Hệ tọa độ `map` của ROS |
| `yaw` | −6.3..6.3, radian | Ngược chiều kim đồng hồ |

- Gửi QoS 1, không retain, `client_id = robot-01-ros-pose`, keepalive 30 s.
- Mất mạng: paho giữ tối đa 3600 tin (khoảng 1 giờ) rồi gửi bù khi nối lại; hàng đợi đầy thì bỏ tin mới. QoS 1 có thể gửi trùng nên DB chặn trùng theo `(device_id, ts)`.
- TF cũ hơn 5 s thì không gửi, để khỏi vẽ sai vị trí.

### 4.4 `cmd` và `ack` (giao thức còn nguyên, **hiện không có bên gửi**)

```json
// cmd (server -> thiết bị)
{"v":1,"cmd_id":"c-001","action":"ping","value":"","ts":1765700000,"ttl_s":30}
// ack (thiết bị -> server)
{"v":1,"device_id":"node-01","cmd_id":"c-001","status":"ok","ts":1765700001}
```

- Firmware kiểm theo thứ tự: JSON hợp lệ → `v == 1` và có `cmd_id` → trùng `cmd_id` của lệnh vừa chạy thì trả `ok`, `reason:"duplicate"` → quá hạn (`ts + ttl_s`, mặc định 30 s, chỉ khi đã có giờ) thì `expired` → chạy `action`.
- `ack.status` ∈ `ok` | `error` | `expired`. `reason` có thể là `bad_json`, `bad_cmd`, `duplicate`, `unsupported`.
- Hiện chỉ có `action:"ping"` (kit không có bộ phận chấp hành); action khác trả `error` / `unsupported`.
- Phía gửi (retry, timeout) nằm trong `alerter` cũ đã gỡ ở bước 3.9a; ai viết lại phải có `cmd_id` duy nhất, `ttl_s`, chờ `ack`, có timeout và retry.

### 4.5 `detection` (v1, `episense_bridge` phía robot, một tin mỗi cửa sổ `window_s`)

Số muỗi robot đếm được, kèm vị trí robot, để vẽ heatmap mật độ muỗi. **Không** gửi qua `telemetry` của `robot-01`
(hai nguồn tách riêng, và `alerter2` đọc `telemetry` để xử lý chất lượng không khí).

```json
{"v":1,"ts":1765700005.0,"seq":3,"device_id":"robot-01",
 "run_id":"20261218-093000","map_id":"hospital","x":1.234,"y":-0.5,"yaw":1.5708,
 "count":2,"conf_max":0.81,"frames":24,"window_s":5.0,"model":"mosq_y26n_e50_640"}
```

| Trường | Ràng buộc (do `ingestor` kiểm) | Ý nghĩa |
|---|---|---|
| `v` | phải bằng 1 | |
| `ts` | số thực, 0..4102444800, lệch ≤ 24 giờ so với server | Giờ thật (UTC) lúc **kết thúc** cửa sổ |
| `seq` | số nguyên ≥ 0 | Tăng dần trong một `run_id`, để phát hiện mất tin |
| `device_id` | chuỗi | Chỉ để đối chiếu; server dùng tên trong topic |
| `run_id`, `map_id` | `[A-Za-z0-9][A-Za-z0-9_-]{0,63}` | Như `pose`; cùng `run_id` với `pose` của lượt đó |
| `x`, `y`, `yaw` | như `pose` | Vị trí **robot**, không phải vị trí con muỗi |
| `count` | số nguyên 0..100, bắt buộc | Số muỗi lớn nhất thấy trong **một khung** của cửa sổ (cận dưới, không đếm trùng) |
| `conf_max` | 0..1 hoặc `null` | Độ tin cậy cao nhất trong cửa sổ; `null` khi `count` = 0 |
| `frames` | số nguyên 1..10000, bắt buộc | Số khung detector đã xử lý trong cửa sổ (độ phủ quan sát) |
| `window_s` | số thực, 0 < `window_s` ≤ 600, bắt buộc | Độ dài thật của cửa sổ, giây |
| `model` | chuỗi, cùng regex với `map_id`, bắt buộc | Tên model ONNX, để so sánh kết quả giữa các model |

- **Cửa sổ không thấy muỗi vẫn gửi với `count` = 0**: heatmap cần phân biệt "đã quan sát, không có muỗi" với "chưa quan sát".
- Vị trí là pose tại khung có `count` lớn nhất của cửa sổ (khung cuối nếu `count` = 0). Robot đi tối đa 0,5 m/s nên trong 5 s có thể lệch tới 2,5 m; muốn chính xác hơn thì giảm `window_s`.
- Robot không gửi khi cửa sổ không có khung nào (camera hoặc detector chết) hoặc không có TF mới (≤ 5 s, giống `pose`).
- Gửi QoS 1, không retain, chung kết nối và hàng đợi 3600 tin với `pose`. Với `window_s` = 5 s là 720 tin/giờ, khoảng 230 byte/tin.
- Lưu ở bảng `robot_detection` (migration `011`), khóa `(device_id, time)` nên tin trùng bị bỏ qua; giữ 90 ngày.
- Chỉ gửi **số**, không gửi ảnh. Muốn xem ảnh phát hiện thì cần kênh khác (HTTP upload), không đi qua MQTT.

## 5. Ai làm gì với tin

| Service | MQTT client_id | Subscribe | Việc làm |
|---|---|---|---|
| `ingestor` | `episense-ingestor` | `telemetry`, `status`, `pose`, `detection` (QoS 1) | Kiểm tra, ghi `telemetry`, `robot_pose`, `robot_detection`, upsert `device_status` bằng role DB `ingestor` |
| `alerter2` | `episense-alerter-air` | `telemetry` (QoS 0) | Chạy luật AQI/TVOC/eCO2 và cảnh báo health; gửi Telegram, ghi `air_alert_events` |
| `api`, Grafana | — | không dùng MQTT | Đọc dữ liệu từ DB |

Tin sai định dạng hoặc ngoài khoảng bị loại và ghi log `bad message`; một tin hỏng không làm sập service.

## 6. Quy tắc khi thay đổi hợp đồng

- Đổi topic, giao thức hay schema DB: **hỏi trước**, rồi cập nhật file này và `docs/ROADMAP.md` (hoặc ADR).
- Đổi topic hoặc tài khoản thì sửa đủ: `acl` + `tools/add-device.sh` nếu cần, `ingestor`, `alerter2`, firmware, `robot/`, test (`tools/test-pose.sh`, `alerter2/test_*.py`).
- Đổi nghĩa trường hoặc bắt buộc thêm trường thì tăng `v` (v1 → v2 đã làm vậy); consumer cũ phải tiếp tục chạy được trong lúc nâng cấp thiết bị dần.
- Thiết bị mới cần tài khoản riêng và username trùng `device_id`.

## 7. Chỗ chưa khớp hoặc cần quyết định

- **`status` thiếu `device_id`, `ts`, `seq`**, trong khi `CLAUDE.md` nói mọi payload có đủ. Hiện chưa gây lỗi vì `ingestor` chỉ cần `state` và lấy thời điểm từ server.
- **`ttl` hay `ttl_s`:** `CLAUDE.md` ghi `ttl`, firmware đọc `ttl_s`. Bên gửi mới phải dùng `ttl_s`, hoặc sửa firmware và file này cho thống nhất.
- **`ack` ở QoS 0**, trong khi `CLAUDE.md` yêu cầu lệnh có ACK + retry: `ack` mất gói thì bên gửi sẽ thử lại và gặp `duplicate`, vô hại, nhưng nên nâng lên QoS 1 khi có bên gửi thật.
- **Không ai đọc `ack`** (`alerter` được phép đọc nhưng `alerter2` không subscribe).
- **ACL thiết bị dùng `+` cho `site`:** một thiết bị ghi được topic của đúng tên mình ở site bất kỳ. Chấp nhận được khi chỉ có một site `home`; cần siết khi thêm site.
- **ACL `alerter` còn quyền ghi `cmd`** dù không còn bên gửi nào: nên thu hồi nếu không có kế hoạch dùng.
- **Tài khoản `admin` có `readwrite #`**: chỉ nên có trên máy dev; kiểm tra server có tài khoản này không.
- **`pose` và `detection` chỉ nhận site `home` và `robot-01`** (ACL ghi cứng đường dẫn); đổi `SITE` hoặc `DEVICE_ID` trong `robot.env` mà không sửa ACL thì bị broker từ chối im lặng.

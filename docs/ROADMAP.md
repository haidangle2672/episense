# EpiSense — Lộ trình & định hướng

## Mục tiêu sản phẩm
Hệ thống IoT end-to-end giám sát chất lượng không khí trong nhà (nhiệt độ, độ ẩm, AQI, TVOC, eCO2) phục vụ
y tế cộng đồng / dịch tễ: thu thập → lưu trữ → cảnh báo → dashboard web → chatbot AI hỏi đáp dữ liệu.
Mở rộng: robot tuần tra Kobuki/TurtleBot2 (ROS Noetic) mang cảm biến + phát hiện muỗi bằng Edge AI (YOLO).

## Phi chức năng (luôn giữ)
Bảo mật mặc định (TLS mọi kênh, xác thực từng thiết bị, ACL, login + roles, không hard-code secret) ·
mở rộng nhiều thiết bị/phòng/người dùng · tin cậy (LWT, reconnect, healthcheck, backup) ·
quan sát (log có cấu trúc, metrics) · chất lượng (test, OpenAPI, ADR).

## Lộ trình 1 — Nền tảng (XONG)
1.1 Mosquitto Docker · 1.2 ESP32 publish + LWT · 1.3 ingestor → TimescaleDB · 1.4 Grafana ·
1.5 alerter (hysteresis/cooldown, cmd/ack quạt) · 1.6 ACL + user MQTT từng thiết bị · 1.7 TLS 8883 · 1.8 backup/restore DB

## Lộ trình 2 — Lên Internet (XONG phần chính)
2.1 Telegram · 2.2 REST API read-only · 2.3 SSE realtime · 2.4 VPS + domain episense.io.vn + Caddy HTTPS + login ·
2.5 website Astro + React islands (dashboard, trang công khai)
Còn lại, chuyển sang sau Lộ trình 3: 2.6 chatbot AI (tool read-only) — XONG 2026-12-10 · 2.7 monitoring/CI-CD/ADR/test (tùy chọn)

## Lộ trình 3 — Nâng cấp phần cứng & cảnh báo chất lượng không khí (XONG 2026-12-14; còn treo: thử ESP32 trên robot)
Quyết định đã chốt:
- Phần cứng: 4 bộ ESP32-C3 Super Mini + ENS160/AHT21 (thay DHT22). 3 nút cố định `node-01..03` (Phòng 1–3, gửi 15 s), 1 trên robot `robot-01` (gửi 2 s).
- Không có actuator trên kit nhưng **giữ giao thức cmd/ack**.
- Cảnh báo chuyển sang AQI (UBA 1–5), TVOC, eCO2; mức 4 (Chú ý) trở lên gửi Telegram. Thêm cảnh báo health (thiết bị offline, sensor lỗi).
- Dashboard thiết kế lại (layout A: bốn ô "specimen"), tab quản lý người dùng chỉ admin thấy.
- Roles: admin, operator, viewer (mở rộng được). Retention raw 90 ngày.
Các bước:
- 3.0 backup/restore DB — XONG
- 3.1 firmware `airnode` + `tools/add-device.sh` — XONG, đã test
- 3.2 migration 005 (cột AQI/TVOC/eCO2, bảng `devices`) + ingestor v2 + API trả trường mới — XONG
- 3.3 alerter2: luật AQI/TVOC/eCO2 trong DB (`alert_rules`), shadow mode — XONG, đã test
- 3.4 alerter2: cảnh báo health (offline, lỗi cảm biến) — XONG, đã test
- 3.5 API `/overview`, `/config/rules` và dashboard v2 (layout A) — XONG (đặc tả ở mục dưới)
- 3.6 quản lý user, backend: role ghi DB riêng (tách `api_ro`), CSRF, `session_version`, `audit_log`, quyền admin/operator/viewer, sửa luật cảnh báo — XONG (đặc tả ở mục dưới)
- 3.7 giao diện tab quản trị: tab Người dùng (chỉ admin thấy), tab Luật cảnh báo (admin, operator) — XONG, đã chạy trên server
- 3.8 robot `robot-01`: pose, patrol runs, bản đồ ROS (PNG + YAML) — XONG (đặc tả ở mục dưới; chưa thử với ESP32 trên robot)
- 3.9 tích hợp và rà soát toàn hệ thống — **làm SAU CÙNG** (duyệt 2026-12-09, gồm 3.9a–e: gỡ `alerter` cũ + `/api/v1/alerts` (3.9a XONG 2026-12-14); HSTS và thu hồi phiên khi đăng xuất (3.9b XONG 2026-12-14); mount `mosquitto/config` `:ro` (3.9c XONG 2026-12-14); rà `robot-01` với `alerter2`/backup, dọn `sim-01`, `.gitignore` `firmware/airnode/` (3.9d XONG 2026-12-14); cập nhật `CLAUDE.md` (3.9e XONG 2026-12-14) + ADR (tùy chọn, chưa viết))
- 3.10 topic `detection` (số muỗi kèm vị trí robot) phía server: ACL, migration `011_robot_detection.sql`, `ingestor`, hợp đồng mục 4.5 — XONG, đã deploy 2026-12-18
- 3.11 heatmap mật độ muỗi: API `/api/v1/robot/heatmap` + `/robot/runs` và lớp heatmap trên tab Robot (đặc tả `docs/2026-12-18_heatmap.md`) — XONG, đã deploy 2026-12-18; đổi sang gom theo waypoint (bán kính 1 m), chờ deploy lại
- 3.9f role DB riêng cho `ingestor` (migration `010_ingestor_role.sh`): `INSERT` vào `telemetry`, `robot_pose`; `SELECT, INSERT, UPDATE` trên `device_status` — XONG và đã deploy 2026-12-14
Thứ tự đã đổi (2026-12-09): làm **2.6 chatbot** ngay sau 3.8, rồi 3.9 rà soát một lần cho cả hệ thống, 2.7 monitoring/CI-CD/test sau cùng.

### Đặc tả bước 3.5
Cách làm: **một bước con mỗi lần**, và với mỗi bước con Claude Code phải *đề xuất trước* (hợp đồng JSON, thiết kế màn hình, danh sách file sẽ sửa), chờ tôi duyệt rồi mới viết code.
- 3.5a API `GET /api/v1/overview`
- 3.5b API `GET /api/v1/config/rules`
- 3.5c khung dashboard v2: thanh điều hướng nhiều tab, bảng màu 5 bậc, trạng thái kết nối
- 3.5d layout A: bốn ô "specimen", mỗi thiết bị một ô (`node-01..03`, `robot-01`)
- 3.5e biểu đồ lịch sử (AQI/TVOC/eCO2/nhiệt độ/độ ẩm) và danh sách cảnh báo

Ràng buộc:
- Không đổi schema DB và không cần migration mới: role `api_ro` đã có SELECT trên `devices`, `alert_rules`, `air_alert_events`.
- API chỉ đọc, mọi endpoint yêu cầu đăng nhập (deny-by-default). Chưa kiểm quyền theo role (làm ở 3.6) nhưng viết sao cho dễ thêm sau. Tab quản lý user chỉ để chỗ trống, chưa làm (3.7).
- Không đổi stack (giữ FastAPI, Astro + React islands, Recharts) và không đụng `alerter2`, firmware.

Thang bậc (nguồn sự thật: `alerter2/rules.py`, hằng `EDGES` và hàm `level_of`; API và web phải dùng cùng giá trị):
- AQI: 1–5 (UBA). TVOC (ppb), cận dưới các bậc 2–5: 65 / 220 / 650 / 2200. eCO2 (ppm): 600 / 800 / 1000 / 1500.
- Tên bậc: 1 Rất tốt, 2 Tốt, 3 Trung bình, 4 Kém, 5 Không lành mạnh. Mức Chú ý = bậc 4, Nguy hại = bậc 5.
- Cần test tự động đảm bảo hàm tính bậc của API khớp `rules.py`.

`/overview` (cho dashboard, một lần gọi): mảng thiết bị chưa loại bỏ (`retired_at` rỗng), mỗi phần tử gồm:
- định danh: `device_id`, `display_name`, `kind` (fixed/mobile), `site`
- trạng thái: `state` (online/offline/unknown), `last_seen`, `maintenance_until`
- số đo mới nhất: `temp_c`, `hum_pct`, `aqi`, `tvoc_ppb`, `eco2_ppm`, kèm `levels` (bậc của từng chỉ số) và `worst_level`
- chất lượng dữ liệu: `ens_valid`, `sens`; khi `ens_valid` ≠ 0 thì đánh dấu số đo ENS160 là chưa hợp lệ, không trả hay vẽ số 0
- `open_alerts`: các cảnh báo đang mở (loại `warn`/`critical`/`offline`/`sensor`, thời điểm mở), lấy từ sự kiện cuối của mỗi (thiết bị, loại) trong `air_alert_events` có `kind='open'` và **`shadow=false`**

`/config/rules`: trả các luật `enabled` trong `alert_rules` (scope, metric, severity, ngưỡng mở/đóng, thời gian duy trì), cùng bảng cạnh bậc ở trên, để web hiển thị đúng ngưỡng đang dùng. Chỉ đọc; việc sửa luật thuộc bước 3.6.

`/air-alerts` (thêm ở 3.5e, cho tab Lịch sử và Cảnh báo): tham số `device_id` (tùy chọn), `hours`, `limit`; trả các đợt đã ghép
`{id, device_id, type, opened_at, closed_at, detail}` từ `air_alert_events` với `shadow=false`; đợt còn mở luôn được trả.
`/api/v1/alerts` (nhiệt độ, alerter cũ) và service `alerter` đã gỡ ở 3.9a; bảng `alert_events` giữ lại làm lịch sử.

Dashboard v2:
- Layout A: mỗi ô "specimen" có tên thiết bị, trạng thái online/offline, AQI dạng đồng hồ 5 cung, TVOC và eCO2 dạng thanh bullet có vạch ngưỡng, nhiệt độ/độ ẩm, nhãn cảnh báo đang mở.
- Bảng màu 5 bậc, bậc 5 là tím `#7A1F5C`; màu bậc 1–4 do Claude Code đề xuất để tôi duyệt, đạt độ tương phản, và **không chỉ dựa vào màu** (luôn kèm chữ hoặc số bậc).
- Điều hướng nhiều tab (đề xuất: Tổng quan, Lịch sử, Cảnh báo; tab Quản lý user chỉ admin thấy, làm ở 3.7). Giữ phong cách dịch tễ học và chuyển động mượt đã có.
- Dữ liệu: tải ban đầu bằng `/overview`, cập nhật realtime bằng SSE `/api/v1/stream` sẵn có. Ô thiết bị offline hoặc mất cảm biến phải nhìn ra ngay.

Xong bước 3.5 khi: hai API trả đúng và có test; dashboard hiển thị cả 4 thiết bị đúng bậc/màu; thử thiết bị offline và `ens_valid` ≠ 0 hiển thị đúng; build web bằng `tools/build-web.sh` không lỗi; docs/STATUS.md được cập nhật.

### Đặc tả bước 3.6 (backend quản lý user)
- DB (migration `008_user_admin.sh`): role `operator`; cột `app_users.session_version` (lấy từ sequence chung); bảng `audit_log`
  chỉ thêm; role `api_rw` (ghi `app_users`, sửa một số cột `alert_rules`, thêm `audit_log`). `api_ro` vẫn chỉ đọc.
- Quyền (cấm mặc định, nguồn sự thật `api/app/policy.py`): viewer chỉ đọc; operator thêm `rules:write`; admin thêm `users:manage`, `audit:read`.
- Phiên: cookie không chứa role; mỗi request đối chiếu `session_version` và đọc role từ DB; đăng xuất tăng `session_version` (đăng xuất mọi thiết bị, 3.9b); SSE kiểm lại mỗi 30 giây.
- CSRF: mọi request không phải GET/HEAD/OPTIONS (trừ login) phải có header `X-CSRF-Token` lấy từ `/api/v1/auth/me`.
- Endpoint: `GET|POST /api/v1/admin/users`, `PATCH|DELETE /api/v1/admin/users/{username}`, `GET /api/v1/admin/rules`,
  `PATCH /api/v1/admin/rules/{id}`, `GET /api/v1/admin/audit`.
- Chưa có (làm khi cần): tự đổi mật khẩu của mình, thêm/xóa luật riêng theo thiết bị, ghi nhật ký đăng nhập.

### Đặc tả bước 3.8 (robot)
Duyệt ngày 2026-12-09. Xong khi một lượt tuần tra hiện trên bản đồ, vệt đường tô màu theo bậc, tua lại được.

- Hai nguồn độc lập, `api` ghép theo thời gian (cả hai phải đồng bộ NTP): ESP32 trên robot gửi `telemetry` (2 s),
  mini PC HP chạy ROS Noetic gửi vị trí (1 Hz).
- Topic mới `iot/v1/{site}/{device_id}/pose`, QoS1, không retain. Payload:
  `{"v":1,"ts":<giây, có phần thập phân>,"seq":n,"device_id","run_id","map_id","x","y","yaw"}`
  (`x`, `y` mét và `yaw` radian trong hệ `map`; `run_id`, `map_id` chỉ gồm chữ, số, `_`, `-`).
- Tài khoản MQTT riêng `robot-01-ros`: ghi được `pose` của `robot-01`, không ghi được số đo của `robot-01`.
- DB (migration `009_robot_pose.sql`): hypertable `robot_pose`, retention 90 ngày. Không có bảng `patrol_runs`:
  một lượt = các dòng cùng `run_id`; mỗi lần chạy node gửi vị trí là một lượt.
- `ts` là giờ thật. Gazebo dùng giờ mô phỏng bắt đầu từ 0 nên node không được lấy `header.stamp` làm `ts`.
- Bản đồ: PNG + YAML trong thư mục `maps/` (không commit), chỉ phát qua `api` sau khi đăng nhập, không đặt trong `web/public`.
- API (3.8b, chỉ đọc, yêu cầu đăng nhập): `GET /api/v1/maps/{map_id}` → `{map_id, resolution, origin, width, height}`;
  `GET /api/v1/maps/{map_id}/image` → PNG; `GET /api/v1/patrols?device_id&limit` → mỗi lượt `{device_id, run_id,
  map_id, started_at, ended_at, points, active}`; `GET /api/v1/patrols/{device_id}/{run_id}` →
  `{…, points:[{time, x, y, yaw, reading}]}`, `reading` giống `/overview`, ghép số đo gần nhất trong ±3 s
  (null nếu không có), tối đa 2000 điểm. Chưa hỗ trợ bản đồ có `origin` yaw khác 0.
- Node ROS (3.8d, `robot/pose_bridge.py`): đọc TF `map` → `base_footprint` mỗi giây, gửi qua MQTT/TLS 8883 bằng tài khoản `robot-01-ros`;
  kiểm tra chứng chỉ bằng CA riêng (`ca.crt`) và tên máy chủ; QoS1 giữ tối đa 3600 vị trí khi mất mạng rồi gửi bù; TF cũ hơn 5 s thì không gửi;
  `client_id` cố định nên chạy hai node cùng lúc sẽ đá nhau thay vì gửi trùng.
- Giao diện: tab "Robot" (mọi người đăng nhập đều xem được): danh sách lượt, bản đồ có vệt theo bậc kèm số bậc, thanh tua.
- Bước con: 3.8a migration + ACL + ingestor + `tools/sim-patrol.sh` · 3.8b API bản đồ và lượt tuần tra ·
  3.8c tab Robot · 3.8d node ROS gửi vị trí (đọc TF `map` → `base_footprint`).
- Để sau: đánh dấu điểm "dừng đo" (cảm biến khí phản ứng chậm hàng chục giây nên vệt màu bị lệch khi robot đang chạy),
  bộ đệm gửi bù trên ESP32, lượt tuần tra có nút bắt đầu/kết thúc.

### Đặc tả bước 2.6 (chatbot hỏi đáp dữ liệu)
Duyệt ngày 2026-12-09. Làm ngay sau 3.8; 3.9 để sau cùng.
- Chạy trong `api` hiện có (không thêm service), dùng lại phiên đăng nhập + CSRF. **Mọi người đăng nhập đều dùng được** (cả viewer): tool chỉ trả dữ liệu mà viewer vốn đã đọc được.
- Model chỉ gọi tool cố định trong `api/app/chat_tools.py`: `get_overview`, `get_history`, `list_alerts`, `get_thresholds`, `list_patrols`.
  Không SQL tự do, không shell, không đọc file/`.env`, không đụng `app_users`/`audit_log`/ghi DB. Tham số kiểm theo chính `input_schema` của tool; kết quả giới hạn 12000 ký tự.
- Gọi LLM qua HTTPS 443 từ `api` ra ngoài; khóa trong `.env` (`LLM_API_KEY`), không log. Địa chỉ gọi (`LLM_BASE_URL`) và tên model cấu hình bằng biến môi trường.
  Dữ liệu gửi ra ngoài: số đo, tên phòng, cảnh báo, câu hỏi. Không gửi tên đăng nhập, mật khẩu, email.
- Chống lạm dụng/tốn phí (2.6b): giới hạn tin nhắn mỗi người mỗi giờ, trần toàn hệ thống mỗi ngày, độ dài câu hỏi, số vòng gọi tool, `max_tokens`. Ghi câu hỏi và tool đã gọi vào `audit_log`.
- Bước con: 2.6a bộ tool + test (chưa cần LLM) · 2.6b endpoint chat + vòng gọi tool + giới hạn · 2.6c giao diện chat (hiện từng tool đã chạy).
- 2.6b đã làm: `POST /api/v1/chat` body `{messages:[{role,content}]}` (client chỉ gửi chữ, tối đa 8 tin, câu hỏi ≤1000 ký tự) → `{answer, tools:[{name,input,ok}], usage, remaining}`; không streaming. Model mặc định `claude-haiku-5-5` (`LLM_MODEL`), tối đa 4 lượt tool, `max_tokens` 800. Giới hạn 20 câu/người/giờ và 200 câu/ngày cả hệ thống (`CHAT_PER_HOUR`, `CHAT_PER_DAY`), đếm từ `audit_log` (action `chat.ask`, ghi cả câu lỗi). Chưa cấu hình khóa thì trả 503.
- 2.6c đã làm (đổi 2026-12-10 từ tab sang khung nổi): nút tròn góc dưới phải ở mọi trang (chữ "Mở trợ lý AI" khi rê chuột), bấm ra khung chat; chỉ đăng nhập mới hỏi được (mọi role), khách chưa đăng nhập bấm nút thì thấy lời mời đăng nhập; gợi ý câu hỏi đổi theo tab dashboard, hiện các bước tra dữ liệu dưới mỗi câu trả lời, báo rõ dữ liệu gửi tới Anthropic, hội thoại giữ ở `sessionStorage` (qua trang và tải lại, mất khi đóng tab/đăng xuất), văn bản thuần (không render markdown). Dashboard không còn tab "Hỏi đáp".
- Xong 2.6a khi: `python api/test_chat_tools.py` đạt và `tools/test-pose.sh` đạt (tool chạy trên DB thật bằng `api_ro`).

## Ngoài phạm vi hiện tại (đừng tự làm khi chưa được yêu cầu)
Đổi stack (vd. bỏ MQTT sang HTTP, bỏ TimescaleDB, đổi Astro sang Next.js), Kubernetes, app mobile, thanh toán.

# EpiSense — Trạng thái hiện tại

> Cập nhật file này sau mỗi bước xong (Claude đề xuất nội dung, tôi duyệt rồi commit).
> Cập nhật lần cuối: 2026-12-07

## Đang chạy
- Production: server mới (Debian 13, user `danglh`, `~/episense`), IP tĩnh. https://episense.io.vn, grafana.episense.io.vn và `/api` hoạt động.
- Cổng **8883** đã mở từ Internet; ESP32 kết nối được tới MQTT broker (TLS).
- Services: mosquitto, db, ingestor, grafana, alerter (cũ, sắp tắt), alerter2, api, caddy.
- DB migration đã áp dụng đến `007` (005 air quality + devices, 006 alert_rules + air_alert_events, 007 health alerts).
- Thiết bị: `node-01..03` (Phòng 1–3, gửi 15 s), `robot-01` (gửi 2 s), payload v2.

## Đã xong và đã test đạt
- Firmware `firmware/airnode` (ESP32-C3 Super Mini + ENS160/AHT21): kết nối MQTT TLS, gửi payload v2, watchdog, tự reconnect.
- `alerter2`: luật AQI/TVOC/eCO2 trong bảng `alert_rules` (hysteresis, thời gian duy trì, cooldown), cảnh báo health (offline, lỗi cảm biến), shadow mode, gửi Telegram thật.
- Ingestor v2 và API trả thêm các trường AQI/TVOC/eCO2.

## Quyết định đã chốt (2026-12-06)
- Vấn đề cổng 8883 đã giải quyết; IP server mới là IP tĩnh.
- Tắt `alerter` (cũ): `alerter2` đã thay thế hoàn toàn. Việc cần làm: `docker compose stop alerter`, rồi gỡ service `alerter` khỏi `docker-compose.yml` (chưa thực hiện). Alerter cũ còn cảnh báo nhiệt độ và lệnh quạt, không còn dùng.
- Bước tiếp theo là **3.5**.

## Bước đang làm
**3.5 — API `/overview`, `/config/rules` và dashboard v2 (layout A: bốn ô "specimen")**
- API `/overview`: tổng quan từng thiết bị (giá trị hiện tại, bậc AQI/TVOC/eCO2, online/offline, lỗi cảm biến, cảnh báo đang mở).
- API `/config/rules`: đọc luật từ `alert_rules` (chỉ đọc; sửa luật nằm ở bước quản lý user/admin).
- Dashboard v2 theo layout A, bảng màu 5 bậc, tab điều hướng; tab quản lý user chỉ admin thấy (làm ở bước sau).

Tiến độ bước con:
- 3.5a `GET /api/v1/overview` — XONG, đã test trên máy dev.
- 3.5b `GET /api/v1/config/rules` — XONG, đã test trên máy dev (unit test: `python api/test_levels.py`).
- 3.5c-1 SSE: `telemetry` có `levels`, thêm event `air_alert` — XONG, đã deploy và chạy trên server (`python api/test_realtime.py`).
- 3.5c-2 khung dashboard (tab bằng hash, một `EventSource`, danh sách tạm) — XONG, đã chạy được (`web/test_overview.mjs`).
- 3.5d layout A (bốn ô "specimen") — XONG, đã chạy được.
  Thanh TVOC/eCO2 chia 5 đoạn bằng nhau theo bậc (không tỉ lệ tuyến tính), đoạn bậc 5 kết thúc ở gấp đôi cạnh cuối.
- 3.5e lịch sử (5 biểu đồ) + danh sách cảnh báo (`GET /api/v1/air-alerts`) — code xong, test và build đạt (`web/test_history.mjs`,
  `api/test_sql.py`); **chờ kiểm tra với dữ liệu thật và deploy (phải build lại cả `api` và web)**.
  Đã sửa lỗi cú pháp SQL làm `/devices/{id}/telemetry` luôn lỗi. Bỏ giao diện nhiệt độ cũ trên web.
- API `/overview`, `/config/rules` đã deploy cùng 3.5c-1.

Quyết định của 3.5 (2026-12-07):
- Web coi thiết bị là offline nếu `state=offline` **hoặc** có cảnh báo `offline` đang mở. Thiết bị offline vẫn trả số đo cũ kèm thời điểm.
- `ens_valid` ≠ 0 thì API trả AQI/TVOC/eCO2 là null.
- `dev01` đặt `retired_at` (sửa dữ liệu, làm trên từng môi trường).
- Hàm tính bậc chép sang `api/app/levels.py`, test giữ khớp `alerter2/rules.py`.
- `/config/rules` trả luật thô; web tự áp "luật theo `device_id` ghi đè luật `*`".
- SSE bổ sung `levels` và event `air_alert` ở 3.5c (giữ event `alert` cũ).
- Web lấy cảnh báo từ `/api/v1/air-alerts`; nhật ký nhiệt độ cũ (`alert_events`) chỉ còn xem trong DB/Grafana.
- Màu bậc 1→5, nền sáng: `#2A669F` `#1B9579` `#B17000` `#AF2B25` `#7A1F5C` (chữ trên nhãn: trắng, `#0C1226`, `#0C1226`, trắng, trắng).
- Màu bậc 1→5, nền tối: `#47B7F1` `#41EDC2` `#F2CA1B` `#F98662` `#C35C9B` (chữ trên nhãn: `#0C1226`). Nhãn luôn kèm số và tên bậc.

## Bước tiếp theo (dự kiến, theo thứ tự)
- Quản lý user: backend (role ghi DB riêng, CSRF, `session_version`, `audit_log`, quyền admin/operator/viewer) rồi giao diện tab admin.
- Robot `robot-01`: pose, patrol runs, bản đồ ROS (PNG + YAML).
- Tích hợp và rà soát toàn hệ thống.
- 2.7 monitoring / CI-CD / ADR / test, rồi 2.6 chatbot AI (tool read-only).

## Việc còn treo
- Hiệu chuẩn nhiệt độ AHT21: kit đọc khoảng 34–35 °C là cao; so với nhiệt kế tham chiếu rồi lưu offset vào `devices.calibration`.
- `ens_valid=2` (lần chạy đầu của ENS160) có thể kéo dài khoảng 1 giờ; dữ liệu giai đoạn này bị alerter2 bỏ qua có chủ ý.
- `firmware/airnode/` chưa được commit (đang untracked); kiểm tra `secrets.h` nằm trong `.gitignore` trước khi `git add`.
- Áp migration thủ công trên từng môi trường (Windows, server) vì `db/init` chỉ tự chạy với DB mới.

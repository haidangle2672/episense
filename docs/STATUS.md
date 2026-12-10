# EpiSense — Trạng thái hiện tại

> Cập nhật file này sau mỗi bước xong (Claude đề xuất nội dung, tôi duyệt rồi commit).
> Cập nhật lần cuối: 2026-12-09

## Đang chạy
- Production: server mới (Debian 13, user `danglh`, `~/episense`), IP tĩnh. https://episense.io.vn, grafana.episense.io.vn và `/api` hoạt động.
- Cổng **8883** đã mở từ Internet; ESP32 kết nối được tới MQTT broker (TLS).
- Services: mosquitto, db, ingestor, grafana, alerter (cũ, sắp tắt), alerter2, api, caddy.
- DB migration đã áp dụng đến `008` (005 air quality + devices, 006 alert_rules + air_alert_events, 007 health alerts, 008 quản lý user); `009` (vị trí robot) chưa áp dụng.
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
**2.6 — chatbot AI hỏi đáp dữ liệu (tool read-only)** — đã duyệt (2026-12-09, mọi người đăng nhập đều dùng được). 2.6a XONG (`api/app/chat_tools.py`, `python api/test_chat_tools.py`, thêm vào `api/test_sql.py`). 2.6b: code xong và test đạt với LLM giả (`api/app/chat.py`, `chat_loop.py`, `api/test_chat_loop.py`, `api/test_chat_http.py` trong `tools/test-pose.sh`); đã thử với khóa thật trên máy dev. 2.6c: XONG và đã chạy trên server. Đổi giao diện (2026-12-10): bỏ tab "Hỏi đáp", thay bằng khung chat nổi ở mọi trang (`web/src/components/ChatWidget.tsx` + `.css`, gắn trong `Base.astro`; `web/src/lib/chat.ts`, `web/test_chat.mjs`; nhãn `chat.ask` ở tab Người dùng). Khách chưa đăng nhập vẫn thấy nút tròn, bấm ra lời mời đăng nhập (không có ở trang đăng nhập); gợi ý đổi theo tab dashboard (`suggestionsFor` trong `web/src/lib/chat.ts`); hội thoại lưu ở `sessionStorage` (qua trang, mất khi đóng tab hoặc đăng xuất). Đã thử bằng Edge headless với API giả; **chờ deploy bản khung nổi lên server** (`bash tools/build-web.sh`, không đổi api).
3.9 (rà soát hệ thống) đã duyệt nhưng để SAU CÙNG, làm một lần (danh sách trong ROADMAP).

3.8 — XONG (2026-12-09): lượt tuần tra Gazebo thật đã hiện trên tab Robot ở production (800 điểm / 13 phút).
- Còn treo: chưa thử với ESP32 `robot-01` gắn trên robot, nên vệt đường chưa có màu (mọi điểm "không có số đo hợp lệ"). Làm sau khi gắn ESP32.
- Số đo trong lượt (khi có) là của ESP32 `robot-01` thật, còn vị trí lấy từ Gazebo: dữ liệu demo, đừng dùng làm số liệu nghiên cứu (lượt có `map_id=hospital`).
- Dev web mặc định proxy sang production; đặt `API_PROXY=http://host.docker.internal:8000` để dùng api trên máy (cần `tools/add-user.sh` tạo tài khoản trên DB dev).

3.7 — XONG, đã chạy trên server (tab "Người dùng", "Luật cảnh báo").

3.6 — XONG, đã chạy được (`bash tools/test-admin.sh`, `python api/test_policy.py`).

3.5 — XONG (API `/overview`, `/config/rules`, `/air-alerts`; dashboard: Tổng quan, Lịch sử, Cảnh báo).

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
- 3.9 tích hợp và rà soát toàn hệ thống (sau 2.6).
- 2.7 monitoring / CI-CD / ADR / test, rồi 2.6 chatbot AI (tool read-only).

## Việc còn treo
- Chatbot: thêm `LLM_API_KEY=` vào `.env.example`; đặt khóa thật trong `.env` (máy dev, server). Câu hỏi được ghi vào `audit_log` (admin xem được ở tab Người dùng).
- Hiệu chuẩn nhiệt độ AHT21: kit đọc khoảng 34–35 °C là cao; so với nhiệt kế tham chiếu rồi lưu offset vào `devices.calibration`.
- `ens_valid=2` (lần chạy đầu của ENS160) có thể kéo dài khoảng 1 giờ; dữ liệu giai đoạn này bị alerter2 bỏ qua có chủ ý.
- `firmware/airnode/` chưa được commit (đang untracked); kiểm tra `secrets.h` nằm trong `.gitignore` trước khi `git add`.
- Áp migration thủ công trên từng môi trường (Windows, server) vì `db/init` chỉ tự chạy với DB mới.

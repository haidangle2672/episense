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
Còn lại, chuyển sang sau Lộ trình 3: 2.6 chatbot AI (tool read-only) · 2.7 monitoring/CI-CD/ADR/test (tùy chọn)

## Lộ trình 3 — Nâng cấp phần cứng & cảnh báo chất lượng không khí (ĐANG LÀM)
Quyết định đã chốt:
- Phần cứng: 4 bộ ESP32-C3 Super Mini + ENS160/AHT21 (thay DHT22). 3 nút cố định `node-01..03` (Phòng 1–3, gửi 15 s), 1 trên robot `robot-01` (gửi 2 s).
- Không có actuator trên kit nhưng **giữ giao thức cmd/ack**.
- Cảnh báo chuyển sang AQI (UBA 1–5), TVOC, eCO2; mức 4 (Chú ý) trở lên gửi Telegram. Thêm cảnh báo health (thiết bị offline, sensor lỗi).
- Dashboard thiết kế lại (layout A: bốn ô "specimen"), tab quản lý người dùng chỉ admin thấy.
- Roles: admin, operator, viewer (mở rộng được). Retention raw 90 ngày.
Các bước: 3.0 backup · 3.1 firmware `airnode` + `tools/add-device.sh` · alerter2 (luật + health) · dashboard mới · quản lý user · (robot)

## Ngoài phạm vi hiện tại (đừng tự làm khi chưa được yêu cầu)
Đổi stack (vd. bỏ MQTT sang HTTP, bỏ TimescaleDB, đổi Astro sang Next.js), Kubernetes, app mobile, thanh toán.

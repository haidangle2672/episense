# EpiSense — Trạng thái hiện tại

> Cập nhật file này sau mỗi bước xong (Claude đề xuất nội dung, tôi duyệt rồi commit).
> Cập nhật lần cuối: 2026-12-05

## Đang chạy
- Production: server mới (Debian 13, user `danglh`, `~/episense`). https://episense.io.vn, grafana.episense.io.vn và `/api` hoạt động.
- Services: mosquitto, db, ingestor, grafana, alerter, alerter2, api, caddy.

## Vấn đề đang mở
- Cổng **8883** không vào được từ Internet dù mosquitto lắng nghe `0.0.0.0:8883` → bị chặn phía nhà cung cấp, chờ chủ server mở. Chưa xác nhận IP tĩnh.
- `alerter` (cũ) và `alerter2` (mới) đang cùng chạy → cần quyết định khi nào tắt `alerter`. <!-- TODO: kiểm tra lại -->

## Bước đang làm
<!-- TODO: ghi rõ bước của Lộ trình 3 bạn đang làm, ví dụ: -->
- Lộ trình 3: alerter2 (luật AQI/TVOC/eCO2 + health) đã có test; firmware `firmware/airnode` đang làm. <!-- TODO: sửa cho đúng -->

## Bước tiếp theo
- <!-- TODO -->

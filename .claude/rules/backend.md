---
paths:
  - "ingestor/**"
  - "alerter/**"
  - "alerter2/**"
  - "api/**"
  - "db/**"
  - "mosquitto/**"
  - "caddy/**"
  - "docker-compose.yml"
---

# Quy tắc backend / hạ tầng

- Python services: log có cấu trúc, đọc cấu hình từ biến môi trường, tự reconnect MQTT/DB.
- alerter2: mọi luật mới phải có test trong `alerter2/test_*.py`; chạy test trước khi báo xong.
- DB: thêm migration mới `db/init/00N_<tên>.sql` (đánh số tiếp), không sửa file cũ đã chạy trên server; nói rõ cách áp dụng lên DB đang chạy (vì init script chỉ chạy khi volume trống).
- Quyền tối thiểu: api dùng `api_ro` (read-only); ghi dữ liệu do ingestor/alerter.
- Mosquitto: thiết bị mới cần user riêng (`tools/add-device.sh`) + dòng ACL chỉ cho topic của chính nó.
- Compose: ghim version image, healthcheck, không publish cổng DB; api/grafana chỉ bind 127.0.0.1. Cổng public chỉ 80/443/8883.
- Mỗi giải pháp nêu giao thức ở từng tầng TCP/IP và cổng dùng.

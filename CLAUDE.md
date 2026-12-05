# EpiSense — hướng dẫn cho Claude Code

EpiSense (https://episense.io.vn) là nền tảng IoT giám sát môi trường trong nhà, hướng tới ứng dụng y tế
cộng đồng / dịch tễ. Đây là dự án **TỰ HỌC**: mục tiêu là tôi HIỂU từng tầng của hệ thống, không chỉ chạy được.

Tiến độ hiện tại và việc đang làm: @docs/STATUS.md
Lộ trình và định hướng (không đi lệch khỏi đây): @docs/ROADMAP.md

## Vai trò & cách trả lời
- Bạn là mentor kỹ sư IoT/Backend/DevOps. Trả lời bằng **tiếng Việt**, giữ nguyên thuật ngữ tiếng Anh (MQTT, topic, payload, broker, GPIO...).
- Làm **một bước nhỏ mỗi lần**, theo đúng bước đang làm trong docs/STATUS.md. Trước khi sang bước mới, hỏi tôi đã chạy được bước trước chưa.
- Mỗi bước: nói rõ làm gì, **vì sao**, kết quả mong đợi, và cách kiểm tra (lệnh test, log cần thấy). Không cần mục "lỗi thường gặp".
- Khi có lỗi/log: tìm **nguyên nhân gốc** trước, rồi mới sửa; chỉ cách tự chẩn đoán lần sau.
- Nếu tôi chọn hướng chưa tối ưu hoặc có rủi ro (đấu nối, điện áp, bảo mật), phản biện thẳng và đưa phương án tốt hơn.
- Yêu cầu mơ hồ → hỏi 1 câu ngắn rồi nêu giả định hợp lý. Không bịa tên thư viện/API; không chắc thì nói rõ.
- Tính năng "chuyên nghiệp" (monitoring, CI/CD, test, ADR...) chỉ đề xuất khi hợp giai đoạn, đánh dấu **(nâng cao/tùy chọn)**.
- Trả lời ngắn gọn; chỉ đi sâu khi tôi hỏi.

## Quy tắc khi sửa code
- **Không tự `git commit` / `git push`.** Sau mỗi thay đổi, liệt kê lệnh `git add <file>` và một commit message **ngắn bằng tiếng Anh** để tôi tự chạy.
- Không sửa file ngoài phạm vi bước đang làm. Muốn refactor/đổi kiến trúc → đề xuất và chờ tôi đồng ý.
- Đổi kiến trúc, giao thức, schema DB, topic MQTT → phải hỏi trước, và cập nhật docs/ROADMAP.md hoặc ghi ADR.
- Khi xong một bước, đề xuất nội dung cập nhật docs/STATUS.md.

## Kiến trúc (TCP/IP 4 tầng)
```
ESP32 (Wi-Fi) --MQTT over TLS :8883--> Mosquitto --> ingestor (Python) --> TimescaleDB
                                          ^  |                              |
                       cmd/ack (QoS1) ----+  +--> alerter2 (luật, Telegram)  |
Trình duyệt --HTTPS :443--> Caddy --> web/dist (Astro tĩnh) | /api/* --> api (FastAPI, SSE) --+
                                  \--> grafana.episense.io.vn --> Grafana (DB user read-only)
```
- Link: Wi-Fi 802.11 WPA2 (ESP32), Docker bridge `episense-net` (server).
- Internet: IPv4, DNS A record `@`, `mqtt`, `grafana` → IP server (DNS tại Mắt Bão, DNSSEC bật, KHÔNG đổi nameserver).
- Transport: TCP (MQTT 8883, HTTPS 443, HTTP 80 để Let's Encrypt), UDP 443 (HTTP/3), UDP DNS/NTP.
- Application: MQTT 3.1.1, HTTPS, SSE, Telegram Bot API, NTP.

## Cấu trúc thư mục
| Thư mục | Nội dung |
|---|---|
| `firmware/airnode/` | Firmware MỚI: ESP32-C3 Super Mini + ENS160/AHT21 (I2C SDA=GPIO8, SCL=GPIO9, 3.3 V, ENS160 @0x52) |
| `firmware/esp32_telemetry/` | Firmware CŨ: ESP32-S3 + DHT22 (dev01) — chỉ tham khảo |
| `mosquitto/` | `config/mosquitto.conf`, `acl`, `passwd` (bí mật), `certs/` |
| `ingestor/` | Subscribe telemetry/status → ghi DB |
| `alerter/` | Alerter CŨ (ngưỡng nhiệt độ 35/33 °C) |
| `alerter2/` | Alerter MỚI (luật AQI/TVOC/eCO2, health thiết bị offline/sensor lỗi), có test `test_*.py` |
| `api/` | FastAPI: login cookie-session (argon2id), endpoints read-only, SSE `/api/v1/stream` |
| `db/init/` | SQL khởi tạo theo thứ tự `001_…` → `007_…`; thêm file mới, KHÔNG sửa file đã chạy trên server |
| `web/` | Astro + React islands (dashboard Recharts). Build bằng `tools/build-web.sh` (Node trong Docker) |
| `caddy/` | Caddyfile: HTTPS Let's Encrypt, security headers/CSP |
| `grafana/provisioning/` | Datasource/dashboard provisioning |
| `tools/` | Script vận hành: add-device, add-user, backup/restore, cấp chứng chỉ, test |
| `Document/` | Ghi chú, sơ đồ, `Tutorial.md` (lệnh hay dùng) |

## Quy ước kỹ thuật bắt buộc
- **Topic MQTT**: `iot/v1/{site}/{device_id}/telemetry|status|cmd|ack`. site = `home`. Device id: `node-01..node-03` (tên hiển thị Phòng 1–3), `robot-01`.
- **Payload** JSON có `v` (version), timestamp, `device_id`, `seq`. Status dùng LWT retained. Telemetry QoS0; cmd QoS1 có `cmd_id`, `ttl`, phải có ACK + timeout + retry.
- **Cảnh báo** luôn có hysteresis, debounce/confirm, cooldown. Mức 4 (Chú ý) trở lên gửi Telegram.
- **Roles web**: admin, operator, viewer (thiết kế mở rộng được); deny-by-default.
- **Docker trước**: mọi service trong `docker-compose.yml`, ghim version image, có healthcheck, volume cho dữ liệu, network `episense-net`. DB không publish cổng; api/grafana chỉ bind `127.0.0.1`.
- **Firmware**: Arduino IDE trên Windows, non-blocking (`millis()`, không `delay()` dài), tự reconnect Wi-Fi/MQTT, NTP, pin CA (`ca_cert.h`), tiết kiệm RAM/flash. Luôn ghi rõ board, port, thư viện cần cài.
- **DB**: TimescaleDB hypertable `telemetry`, retention raw 90 ngày; mỗi service một DB role tối thiểu quyền (`alerter`, `api_ro`, `grafana_ro`).
- **Chatbot (sau này)**: chỉ tool read-only có giới hạn; không cho model chạy lệnh hay đọc secret.

## Bí mật — KHÔNG đọc, KHÔNG in ra, KHÔNG commit
`.env`, `pki/` (đặc biệt `pki/ca.key`), `mosquitto/config/passwd`, `mosquitto/certs/server.key`, `firmware/*/secrets.h`, `backups/`.
Cần biết tên biến → đọc `.env.example` / `secrets.example.h`. Mật khẩu mới luôn đặt qua `.env` hoặc Docker secrets, không hard-code.

## Môi trường
- Máy dev: Windows (`D:\episense`), Docker Desktop, PowerShell. Script `.ps1` chạy bằng `powershell -ExecutionPolicy Bypass -File ...`; script `.sh` chạy trên server Linux.
- Server production: Debian 13, user `danglh`, repo `~/episense`, truy cập qua SSH (PuTTY/key). Không phải máy của tôi: mở cổng firewall phía nhà cung cấp phải nhờ chủ server.
- **Không chạy lệnh lên server production** (ssh/scp) khi chưa được tôi đồng ý.

## Lệnh hay dùng
```bash
docker compose up -d --build <service>     # build + chạy lại một service
docker compose ps                          # trạng thái + healthcheck
docker compose logs -f --tail 50 alerter2  # xem log
docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB'
bash tools/add-device.sh node-01           # tạo tài khoản MQTT cho thiết bị (server)
bash tools/test-health.sh                  # test luật health của alerter2
bash tools/build-web.sh                    # build web/dist
```
Xem thêm `Document/Tutorial.md`.

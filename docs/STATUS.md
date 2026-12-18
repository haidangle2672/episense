# EpiSense — Trạng thái hiện tại

> Cập nhật file này sau mỗi bước xong (Claude đề xuất nội dung, tôi duyệt rồi commit).
> Cập nhật lần cuối: 2026-12-18

## Đang chạy
- Production: server mới (Debian 13, user `danglh`, `~/episense`), IP tĩnh. https://episense.io.vn, grafana.episense.io.vn và `/api` hoạt động.
- Cổng **8883** đã mở từ Internet; ESP32 kết nối được tới MQTT broker (TLS).
- Services: mosquitto, db, ingestor, grafana, alerter2, api, caddy. (`alerter` cũ đã gỡ ở 3.9a.)
- DB migration đã áp dụng đến `009` (005 air quality + devices, 006 alert_rules + air_alert_events, 007 health alerts, 008 quản lý user, 009 vị trí robot); `010` (role `ingestor`, 2026-12-14); `011` (bảng `robot_detection`) **chưa áp dụng trên server**.
- Thiết bị: `node-01..03` (Phòng 1–3, gửi 15 s), `robot-01` (gửi 2 s), payload v2.

## Đã xong và đã test đạt
- Firmware `firmware/airnode` (ESP32-C3 Super Mini + ENS160/AHT21): kết nối MQTT TLS, gửi payload v2, watchdog, tự reconnect.
- `alerter2`: luật AQI/TVOC/eCO2 trong bảng `alert_rules` (hysteresis, thời gian duy trì, cooldown), cảnh báo health (offline, lỗi cảm biến), shadow mode, gửi Telegram thật.
- Ingestor v2 và API trả thêm các trường AQI/TVOC/eCO2.

## Quyết định đã chốt (2026-12-06)
- Vấn đề cổng 8883 đã giải quyết; IP server mới là IP tĩnh.
- Tắt `alerter` (cũ): `alerter2` đã thay thế hoàn toàn. Việc cần làm: `docker compose stop alerter`, rồi gỡ service `alerter` khỏi `docker-compose.yml` (đã làm ở 3.9a, 2026-12-14). Alerter cũ còn cảnh báo nhiệt độ và lệnh quạt, không còn dùng.
- Bước tiếp theo là **3.5**.

## Bước đang làm
**3.11 — heatmap mật độ muỗi trên tab Robot** — XONG trong repo (2026-12-18), **chờ deploy server** (cần `011` và `ingestor` của 3.10 đã chạy). Nguồn: `docs/2026-12-18_heatmap.md`.
- API (chỉ đọc, `api_ro`, cần đăng nhập): `GET /api/v1/robot/heatmap?map_id&from&to&run_id&model&cell&min_obs` (gom ô trung bình `avg(count)`, kèm `n`, `max`, cờ `enough`; gióng ô theo `origin` của bản đồ) và `GET /api/v1/robot/runs?map_id` (lượt có số liệu phát hiện, kèm danh sách model). File `api/app/heatmap.py`; test `api/test_heatmap_http.py` (chạy trong `tools/test-pose.sh`, đạt) và `api/test_sql.py`.
- Khác đặc tả: đường dẫn có tiền tố `/api/v1/` theo quy ước của repo (đặc tả ghi `/api/robot/...`).
- Dashboard: tab Robot có hai công tắc lớp "Đường đi" và "Heatmap mật độ muỗi". Heatmap vẽ ô vuông đè lên ảnh bản đồ bằng **cùng hàm `toPixel`** với đường đi (`cellRect` trong `web/src/lib/patrol.ts`, có test), một màu đậm dần theo thang cố định 0..vmax (chọn 1/2/3/5, mặc định 2), ô chưa đủ `min_obs` chỉ có viền đứt, rê chuột ra `n`, trung bình, lớn nhất. Bộ lọc: khoảng thời gian (mặc định 24 giờ; chọn một lượt thì bỏ giới hạn thời gian), lượt, model, cạnh ô. Mã ở `web/src/components/dashboard/Heatmap.tsx`.
- Thời gian một lần quan sát lấy từ `window_s` trong từng tin (robot đặt, mặc định 5 s): API trả `window_s` {min, max} của bộ lọc và `seconds` (tổng thời gian đã quan sát) của từng ô; chú giải ghi độ dài thật và cảnh báo khi các lần quan sát dùng cửa sổ khác nhau (muỗi / lần quan sát khi đó chưa so sánh trực tiếp được). Tooltip ô ghi cả tổng thời gian.
- Chưa làm: hiển thị `min_obs` như bộ lọc (cố định 3), xuất CSV cho luận văn, kiểm tra bằng mắt trên dữ liệu thật (mục 5 của đặc tả: gửi dữ liệu thử `test-heatmap-01` tại `phong_benh_1` và `kho_xe_lan`, đối chiếu với quỹ đạo của một lượt thật).

**3.10 — topic `detection' (số muỗi kèm vị trí robot), phía server** — XONG trong repo (2026-12-18), **chờ deploy server**. Nguồn: `docs/2026-12-18_detection.md` (đề xuất của phía robot, đã duyệt).
- Đã làm: ACL (`robot-01-ros` ghi `iot/v1/home/robot-01/detection`, `ingestor` đọc `detection`), migration `db/init/011_robot_detection.sql` (hypertable `robot_detection`, retention 90 ngày; `ingestor` chỉ INSERT, `api_ro`/`grafana_ro` SELECT), `ingestor` nhận và kiểm tin `detection` (dùng chung phần kiểm của `pose`), mục 4.5 trong `docs/MQTT_CONTRACT.md`, kịch bản `detection` trong `tools/test-pose.sh` (đạt).
- Trả lời hai câu hỏi của phía robot (giả định, chờ bạn xác nhận): không cần ảnh trong MQTT; `window_s` = 5 s tạm chấp nhận, đổi được mà không sửa server (`window_s` nằm trong từng tin).
- Chưa làm: heatmap (API và tab web). Thứ tự deploy: `git pull`, `docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1' < db/init/011_robot_detection.sql`, `docker compose kill -s HUP mosquitto` (nạp lại ACL), `docker compose up -d --build ingestor`; sau đó phía robot mới bật `detection:=true`.
- `restore-db.sh`/`restore-test.sh` chưa đếm `robot_detection` (bản sao lưu cũ chưa có bảng này nên sẽ lỗi nếu đếm); thêm sau khi có bản sao lưu mới.

**3.9 — rà soát toàn hệ thống** — XONG (2026-12-14).
- 3.9a XONG, đã deploy (2026-12-14): gỡ service và thư mục `alerter/`, `GET /api/v1/alerts`, sự kiện SSE `alert`, và các biến `T_HIGH`/`T_LOW`/`CONFIRM_N`/`COOLDOWN_S`/`ACK_TIMEOUT_S`/`MAX_RETRIES` (alerter2 không đọc). Giữ: tài khoản MQTT và DB role `alerter` cùng `ALERTER_DB_PASSWORD`/`MQTT_ALERT_*` (alerter2 dùng), ACL, bảng `alert_events` (lịch sử).
- Hệ quả của 3.9a: **không còn thành phần nào gửi lệnh `cmd`** (phía gửi, retry, timeout nằm trong alerter cũ; còn lại trong lịch sử git). Topic và ACL `cmd`/`ack` giữ nguyên.
- 3.9b XONG, đã deploy (2026-12-14):
  - Đăng xuất tăng `session_version`: cookie cũ hết hiệu lực ở server và **mọi thiết bị** của user đó cùng bị đăng xuất (tài khoản dùng chung cũng vậy). `POST /auth/logout` giờ đòi phiên + CSRF.
  - HSTS `max-age=31536000` cho `episense.io.vn` và `grafana.episense.io.vn` (không `includeSubDomains`/`preload`).
- 3.9c XONG, đã deploy (2026-12-14): `mosquitto/config` mount `:ro`, broker không còn đổi chủ file sang uid 1883 (nguyên nhân `git pull` từng bị kẹt ở `acl`). Sau khi recreate, trả quyền một lần cho user deploy (riêng `passwd` vẫn `1883:1883`, `600`). Dòng `chown: ... Read-only file system` trong log khi khởi động là bình thường.
- 3.9d XONG, đã deploy (2026-12-14):
  - `alerter2`: cờ tắt thông báo của robot chỉ còn áp cho offline, lỗi cảm biến vẫn gửi Telegram; mất dữ liệu quá 120 s thì đếm lại thời gian lỗi cảm biến.
  - `restore-db.sh`/`restore-test.sh` đếm thêm `devices`, `alert_rules`, `air_alert_events`, `robot_pose`; khôi phục thử trên dev đạt. Ảnh bản đồ `maps/` không nằm trong backup (bản gốc ở máy ROS).
  - `.gitignore`: `secrets.h` ở mọi thư mục, `__pycache__/`; `firmware/airnode/` đã commit.
- 3.9e XONG: cập nhật `CLAUDE.md` và `.claude/rules/backend.md` theo hệ thống hiện tại. ADR (tùy chọn) chưa viết.
- 3.9f XONG, đã deploy (2026-12-14): `ingestor` dùng role DB riêng (chỉ ghi số đo, migration `010`) thay cho tài khoản chủ DB. Cần biến `INGESTOR_DB_PASSWORD` trong `.env` ở **mọi máy**; thiếu thì `docker compose` dừng ngay. Trên server đã thấy `ingestor` kết nối bằng role mới và ghi trạng thái thiết bị; chưa thấy số đo thật ghi vào vì các node đang tắt (số đo cuối của `node-01` là 07/12), nên lần bật node tiếp theo cần xem log có `first telemetry from ...`.

**2.6 — chatbot AI hỏi đáp dữ liệu (tool read-only)** — XONG (2026-12-10), đã chạy trên server.
- Backend: `api/app/chat_tools.py` (5 tool chỉ đọc), `chat_loop.py`, `chat.py`; test `api/test_chat_tools.py`, `api/test_chat_loop.py`, `api/test_chat_http.py` (trong `tools/test-pose.sh`). Giới hạn 20 câu/người/giờ, 200 câu/ngày; câu hỏi ghi vào `audit_log` (nhãn `chat.ask`, admin xem ở tab Người dùng).
- Giao diện: khung chat nổi ở mọi trang (`web/src/components/ChatWidget.tsx` + `.css`, gắn trong `Base.astro`; logic thuần `web/src/lib/chat.ts`, test `web/test_chat.mjs`). Nút tròn góc dưới phải, chữ "Mở trợ lý AI" khi rê chuột. Đã bỏ tab "Hỏi đáp" khỏi dashboard.
- Khách chưa đăng nhập vẫn thấy nút, bấm ra lời mời đăng nhập (ẩn ở trang đăng nhập). Gợi ý câu hỏi đổi theo tab dashboard (`suggestionsFor`). Hội thoại lưu ở `sessionStorage` (qua trang, mất khi đóng tab hoặc đăng xuất).
- Giới hạn đã biết: không streaming; dòng "Còn N câu trong giờ này" chỉ hiện sau câu hỏi đầu tiên của mỗi lần tải trang.

**Trang công khai — XONG (2026-12-10), đã deploy.** Viết lại theo hướng giám sát muỗi bằng robot tự hành + IoT:
- Trang Giới thiệu theo `docs/gioi-thieu-spec.md` (hero, 6 thẻ tính năng, sơ đồ 4 bước, đối tượng, công nghệ, "Về dự án"); footer 4 dòng có thông tin luận văn trên mọi trang.
- Trang chủ (giữ biểu đồ động, đổi chữ + mục "EpiSense làm gì?"), Liên hệ, Đăng nhập (form giữa trang, có dòng hướng dẫn liên hệ khi chưa có tài khoản); `SITE.tagline` đổi theo.
- Bo góc chung `--radius: 6px` trong `web/src/styles/theme.css` cho toàn site.
- Công tắc sáng/tối ở thanh đầu trang (`Base.astro`): mặc định theo hệ điều hành, bấm thì lưu `localStorage['theme']` và đặt `data-theme` trên `<html>`. Màu khai báo một lần bằng `light-dark()` trong `theme.css`; ảnh tin tức có hai bản `x.svg` / `x-dark.svg` (script đổi `src`). Chưa có lựa chọn "theo hệ điều hành" sau khi đã bấm; muốn quay lại thì xóa `theme` trong localStorage.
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
- 2.7a sao lưu DB tự động: script `tools/backup-db.sh` đã tự xóa bản cũ (`KEEP`); còn **cài `cron` trên server** (dòng mẫu ở đầu script), rồi kiểm tra `backups/backup.log` sau đêm đầu. Chưa có bản sao ngoài server (cần chỗ lưu riêng).
- 2.7 phần còn lại: monitoring / CI-CD / ADR / test (tùy chọn).

## Việc còn treo
- Chatbot: kiểm tra `.env.example` đã có dòng `LLM_API_KEY=` (không chứa khóa thật) rồi commit; theo dõi chi phí ở Anthropic Console.
- Nội dung trang công khai chưa khớp hệ thống thật: trang Giới thiệu nói về nhận diện muỗi bằng AI (YOLO), robot ưu tiên nơi dễ có muỗi, đếm muỗi, nhưng các phần này chưa có (tạm thời chưa xử lý theo ý chủ dự án). Cân nhắc thêm một câu lưu ý "không chẩn đoán hay dự báo bệnh" (trang cũ có, trang mới không).
- Tin tức (2026-12-12): viết lại 2 bài cũ và thêm 3 bài (sốt xuất huyết 2024, nhiệt độ/độ ẩm và muỗi vằn, bẫy thông minh + AI) trong `web/src/content/news/`; ảnh minh họa là SVG tự vẽ ở `web/public/news/`. **Cần tự kiểm tra trước khi công bố:** trang WHO và hai nguồn nhiệt độ (Prasad 2024, tổng quan Raza/Pora/Iba) không mở được lúc biên soạn, số liệu lấy từ kết quả tìm kiếm; chỉ hai bài Liu 2023 và Oliveira–Mafra 2024 đã đọc phần tóm tắt gốc.
- Bảng `.episodes` (danh sách đợt cảnh báo) chưa bo góc vì `border-collapse`; muốn bo thì bọc bảng trong khung.
- Hiệu chuẩn nhiệt độ AHT21: kit đọc khoảng 34–35 °C là cao; so với nhiệt kế tham chiếu rồi lưu offset vào `devices.calibration`.
- `ens_valid=2` (lần chạy đầu của ENS160) có thể kéo dài khoảng 1 giờ; dữ liệu giai đoạn này bị alerter2 bỏ qua có chủ ý.
- Áp migration thủ công trên từng môi trường (Windows, server) vì `db/init` chỉ tự chạy với DB mới.

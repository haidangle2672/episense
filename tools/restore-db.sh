#!/usr/bin/env bash
# Khôi phục bản sao lưu vào DB THẬT (xóa và tạo lại DB episense). Dùng khi dựng lại máy chủ.
# Chỉ để service db chạy; chưa bật api, ingestor, alerter2, grafana.
# Cách dùng: bash tools/restore-db.sh backups/episense-XXXXXXXX-XXXXXX.dump
set -euo pipefail
cd "$(dirname "$0")/.."

file="${1:?cách dùng: bash tools/restore-db.sh backups/episense-XXXX.dump}"
[ -s "$file" ] || { echo "File rỗng hoặc không tồn tại: $file" >&2; exit 1; }

running="$(docker compose ps --status running --services)"
echo "$running" | grep -qx db || { echo "Dịch vụ db chưa chạy. Chạy: docker compose up -d db" >&2; exit 1; }
others="$(echo "$running" | grep -vx db || true)"
[ -z "$others" ] || { echo "Hãy dừng các dịch vụ khác trước: docker compose stop $(echo $others)" >&2; exit 1; }

echo "CẢNH BÁO: sẽ XÓA DB 'episense' hiện có và thay bằng nội dung của $file"
read -rp "Gõ XOA để tiếp tục: " ans
[ "$ans" = "XOA" ] || { echo "Đã hủy"; exit 1; }

sql() { docker compose exec -T db sh -c "psql -U \"\$POSTGRES_USER\" -d $1 -v ON_ERROR_STOP=1 -Atc \"$2\""; }

echo "[1/6] Tạo lại DB episense"
sql postgres "DROP DATABASE IF EXISTS episense WITH (FORCE)" >/dev/null
sql postgres "CREATE DATABASE episense" >/dev/null

echo "[2/6] Chuẩn bị TimescaleDB"
sql episense "CREATE EXTENSION IF NOT EXISTS timescaledb" >/dev/null 2>&1 || true
sql episense "SELECT timescaledb_pre_restore()" >/dev/null

echo "[3/6] Khôi phục"
rc=0
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d episense --no-owner' < "$file" || rc=$?
echo "pg_restore thoát với mã $rc (cảnh báo 'already exists' của extension là bình thường)"

echo "[4/6] Hoàn tất TimescaleDB"
sql episense "SELECT timescaledb_post_restore()" >/dev/null

echo "[5/6] Cấp lại quyền kết nối (quyền mức DB không nằm trong bản sao lưu)"
for r in alerter grafana_ro api_ro api_rw ingestor; do sql episense "GRANT CONNECT ON DATABASE episense TO $r" >/dev/null; done

echo "[6/6] Kiểm tra số dòng"
for t in telemetry device_status alert_events app_users devices alert_rules air_alert_events robot_pose; do
  printf '%-16s %s\n' "$t" "$(sql episense "SELECT count(*) FROM $t" | tr -d '[:space:]')"
done
echo "Xong. Bật các dịch vụ còn lại bằng docker compose up -d"
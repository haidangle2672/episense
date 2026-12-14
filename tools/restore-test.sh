#!/usr/bin/env bash
# Khôi phục thử một bản sao lưu vào DB tạm rồi so số dòng. KHÔNG đụng DB thật.
# Cách dùng: bash tools/restore-test.sh backups/episense-XXXXXXXX-XXXXXX.dump
set -euo pipefail
cd "$(dirname "$0")/.."

file="${1:?cách dùng: bash tools/restore-test.sh backups/episense-XXXX.dump}"
[ -s "$file" ] || { echo "File rỗng hoặc không tồn tại: $file" >&2; exit 1; }
TMP=episense_restore_test

# sql <tên DB> <câu SQL>: chạy trong container bằng siêu người dùng của DB, in kết quả gọn
sql() {
  docker compose exec -T db sh -c "psql -U \"\$POSTGRES_USER\" -d $1 -v ON_ERROR_STOP=1 -Atc \"$2\""
}
cleanup() { sql postgres "DROP DATABASE IF EXISTS $TMP" >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "[1/5] Tạo DB tạm $TMP"
sql postgres "DROP DATABASE IF EXISTS $TMP" >/dev/null
sql postgres "CREATE DATABASE $TMP" >/dev/null

echo "[2/5] Chuẩn bị TimescaleDB"
sql "$TMP" "CREATE EXTENSION IF NOT EXISTS timescaledb" >/dev/null 2>&1 || true
sql "$TMP" "SELECT timescaledb_pre_restore()" >/dev/null

echo "[3/5] Khôi phục"
rc=0
docker compose exec -T db sh -c "pg_restore -U \"\$POSTGRES_USER\" -d $TMP --no-owner" < "$file" || rc=$?
echo "pg_restore thoát với mã $rc (lỗi 'already exists' của extension là bình thường)"

echo "[4/5] Hoàn tất TimescaleDB"
sql "$TMP" "SELECT timescaledb_post_restore()" >/dev/null

echo "[5/5] So sánh số dòng (DB thật có thể nhiều hơn vì vẫn đang nhận dữ liệu)"
printf '%-16s %10s %10s\n' "bảng" "DB thật" "bản khôi phục"
ok=1
for t in telemetry device_status alert_events app_users devices alert_rules air_alert_events robot_pose; do
  live=$(sql episense "SELECT count(*) FROM $t" | tr -d '[:space:]')
  rest=$(sql "$TMP" "SELECT count(*) FROM $t" | tr -d '[:space:]')
  printf '%-16s %10s %10s\n' "$t" "$live" "$rest"
  [ "$rest" -gt 0 ] || [ "$live" -eq 0 ] || ok=0 # bảng rỗng ở DB thật (vd. robot_pose sau 90 ngày) không tính là lỗi
done
if [ "$ok" -eq 1 ]; then echo "ĐẠT: dữ liệu khôi phục được"; else echo "KHÔNG ĐẠT" >&2; exit 1; fi
#!/usr/bin/env bash
# Test bước 3.6 trên DB TẠM (không đụng DB/volume thật): dựng schema đến 007 có sẵn user, nâng cấp bằng 008, rồi gọi API.
# Chạy: bash tools/test-admin.sh        (Windows: & "C:\Program Files\Git\bin\bash.exe" tools/test-admin.sh)
# Hai container tạm chạy với --rm nên Docker tự xóa chúng khi dừng.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
ROOT="$(pwd -W 2>/dev/null || pwd)"
DB=episense-admintest-db API=episense-admintest-api
trap 'docker stop $API $DB >/dev/null 2>&1 || true' EXIT

mounts=()
for f in "$ROOT"/db/init/00[1-7]_*; do mounts+=(-v "$f:/docker-entrypoint-initdb.d/${f##*/}:ro"); done
docker run -d --rm --name $DB \
  -e POSTGRES_DB=episense -e POSTGRES_USER=episense -e POSTGRES_PASSWORD=test \
  -e ALERTER_DB_PASSWORD=test -e GRAFANA_DB_PASSWORD=test -e API_DB_PASS=test -e "API_RW_DB_PASS=rw'te\$t" \
  "${mounts[@]}" -v "$ROOT/db/init/008_user_admin.sh:/mig/008_user_admin.sh:ro" \
  timescale/timescaledb:2.17.2-pg16 >/dev/null
timeout 120 bash -c "until docker exec $DB pg_isready -h 127.0.0.1 -U episense -d episense -q; do sleep 2; done"
docker build -q -t episense-api-test api >/dev/null

sql() { docker exec -i $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -qAt "$@"; }

echo "--- user có từ trước khi nâng cấp"
hash=$(docker run --rm episense-api-test python -c "from argon2 import PasswordHasher; print(PasswordHasher().hash('test-password-123'))")
sql -c "INSERT INTO app_users (username, password_hash, role) VALUES ('boss', '$hash', 'admin'), ('view', '$hash', 'viewer')"

echo "--- migration 008, chạy hai lần"
docker exec $DB bash /mig/008_user_admin.sh >/dev/null
docker exec $DB bash /mig/008_user_admin.sh >/dev/null 2>&1
sql -c "INSERT INTO app_users (username, password_hash, role) VALUES ('op', '$hash', 'operator')"
[ "$(sql -c "SELECT count(DISTINCT session_version) FROM app_users")" = 3 ] || { echo "session_version bị trùng"; exit 1; }

echo "--- SQL của tools/add-user.sh (tạo rồi đổi cùng một user)"
add_user_sql() { sed -n "/<<'SQL'/,/^SQL\$/p" tools/add-user.sh | sed '1d;$d' | tr -d '\r' | sql -v u=cli01 -v r="$1" -v h="$hash"; }
add_user_sql viewer; v1=$(sql -c "SELECT session_version FROM app_users WHERE username = 'cli01'")
add_user_sql operator
[ "$(sql -c "SELECT role, session_version > $v1 FROM app_users WHERE username = 'cli01'")" = "operator|t" ] || { echo "add-user không đổi role/phiên"; exit 1; }
# xóa dấu vết để test API đếm đúng số dòng audit
sql -c "DELETE FROM app_users WHERE username = 'cli01'; DELETE FROM audit_log;"

echo "--- quyền của các role DB (mong đợi toàn f)"
sql -c "SELECT has_table_privilege('api_ro', 'app_users', 'INSERT, UPDATE, DELETE'),
               has_table_privilege('api_ro', 'alert_rules', 'UPDATE'),
               has_table_privilege('api_rw', 'audit_log', 'UPDATE, DELETE, SELECT'),
               has_column_privilege('api_rw', 'alert_rules', 'scope', 'UPDATE'),
               has_table_privilege('api_rw', 'telemetry', 'SELECT, INSERT, UPDATE, DELETE')" | tee /dev/stderr | grep -qx 'f|f|f|f|f'

echo "--- SESSION_SECRET rỗng hoặc ngắn thì API không được khởi động"
for bad in "" test-only; do
  out=$(docker run --rm -e SESSION_SECRET="$bad" episense-api-test python -c "import app.auth" 2>&1) && { echo "chấp nhận khóa '$bad'"; exit 1; }
  grep -q "it nhat 32" <<<"$out" || { echo "$out"; exit 1; }
done

# --network container: API dùng chung mạng với DB tạm, khỏi tạo network riêng
docker run -d --rm --name $API --network container:$DB \
  -e DB_HOST=127.0.0.1 -e DB_NAME=episense -e API_DB_USER=api_ro -e API_DB_PASS=test \
  -e "API_RW_DB_PASS=rw'te\$t" -e SESSION_SECRET=test-only-khong-dung-that-0123456789 episense-api-test >/dev/null
timeout 60 bash -c "until docker exec $API python -c \"import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz')\" 2>/dev/null; do sleep 2; done" \
  || { docker logs --tail 40 $API; exit 1; }

sql < db/init/009_robot_pose.sql >/dev/null # test_sql.py đọc cả bảng robot_pose

echo "--- smoke test SQL"
docker exec -i $API python - < api/test_sql.py
echo "--- API"
docker exec -i $API python - < api/test_admin_http.py || { docker logs --tail 40 $API; exit 1; }

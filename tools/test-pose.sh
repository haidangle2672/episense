#!/usr/bin/env bash
# Test bước 3.8a trên broker và DB TẠM (không đụng volume thật): migration 009, ACL thật, ingestor thật.
# Chạy: bash tools/test-pose.sh      (Windows: & "C:\Program Files\Git\bin\bash.exe" tools/test-pose.sh)
# Ba container tạm chạy với --rm nên Docker tự xóa chúng khi dừng.
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
ROOT="$(pwd -W 2>/dev/null || pwd)"
MQ=episense-posetest-mq DB=episense-posetest-db ING=episense-posetest-ing
trap 'docker stop $ING $DB $MQ >/dev/null 2>&1 || true' EXIT

# Broker tạm, mật khẩu giả "t", dùng đúng file ACL của repo
docker run -d --rm --name $MQ -v "$ROOT/mosquitto/config/acl:/acl:ro" eclipse-mosquitto:2.0.18 sh -c '
  : > /tmp/pw
  for u in ingestor robot-01 robot-01-ros; do mosquitto_passwd -b /tmp/pw $u t; done
  chmod 644 /tmp/pw
  printf "listener 1883\nallow_anonymous false\npassword_file /tmp/pw\nacl_file /acl\n" > /tmp/m.conf
  exec mosquitto -c /tmp/m.conf' >/dev/null

docker run -d --rm --name $DB --network container:$MQ \
  -e POSTGRES_DB=episense -e POSTGRES_USER=episense -e POSTGRES_PASSWORD=test \
  -e ALERTER_DB_PASSWORD=test -e GRAFANA_DB_PASSWORD=test -e API_DB_PASS=test -e API_RW_DB_PASS=test \
  -v "$ROOT/db/init:/docker-entrypoint-initdb.d:ro" timescale/timescaledb:2.17.2-pg16 >/dev/null
timeout 120 bash -c "until docker exec $DB pg_isready -h 127.0.0.1 -U episense -d episense -q; do sleep 2; done"

sql() { docker exec -i $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -qAt -c "$1"; }
check() { local got; got=$(sql "$2"); [ "$got" = "$3" ] || { echo "SAI: $1 (được '$got', mong đợi '$3')"; docker logs --tail 30 $ING; exit 1; }; echo "ok  $1"; }

docker exec $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -q -f /docker-entrypoint-initdb.d/009_robot_pose.sql >/dev/null 2>&1
echo "ok  migration 009 chạy lại được"
check "api_ro chỉ đọc robot_pose" "SELECT has_table_privilege('api_ro','robot_pose','SELECT'), has_table_privilege('api_ro','robot_pose','INSERT, UPDATE, DELETE')" "t|f"

docker build -q -t episense-ingestor-test ingestor >/dev/null
docker run -d --rm --name $ING --network container:$MQ \
  -e MQTT_HOST=127.0.0.1 -e MQTT_USER=ingestor -e MQTT_PASS=t \
  -e POSTGRES_HOST=127.0.0.1 -e POSTGRES_DB=episense -e POSTGRES_USER=episense -e POSTGRES_PASSWORD=test \
  episense-ingestor-test >/dev/null
timeout 60 bash -c "until docker logs $ING 2>&1 | grep -q 'MQTT connected'; do sleep 1; done"
sleep 1

now=$(date +%s)
pub() { docker exec $MQ mosquitto_pub -h localhost -u "$1" -P t -t "iot/v1/home/robot-01/$2" -q 1 -m "$3"; }
# pose <ts> <run_id> <map_id> <x>
pose() { printf '{"v":1,"ts":%s,"seq":1,"device_id":"robot-01","run_id":"%s","map_id":"%s","x":%s,"y":-0.45,"yaw":1.57}' "$@"; }

pub robot-01-ros pose "$(pose "$now.4" good home-f1 1.23)"
pub robot-01-ros pose "$(pose "$now.4" good home-f1 1.23)"          # gửi trùng (QoS1)
pub robot-01-ros pose "$(pose 12.5 simclock home-f1 1)"             # giờ mô phỏng Gazebo
pub robot-01-ros pose "$(pose "$now.5" traversal ../../etc 1)"      # map_id xấu
pub robot-01-ros pose "$(pose "$now.6" nan home-f1 '"1"')"          # x không phải số
pub robot-01     pose "$(pose "$now.7" fromesp home-f1 1)"          # ESP32 không được gửi pose
pub robot-01-ros telemetry '{"v":2,"ts":'"$now"',"temp_c":99}'      # máy ROS không được giả số đo
pub robot-01     telemetry '{"v":2,"ts":'"$now"',"temp_c":28.5,"hum_pct":60}'
sleep 3

check "chỉ một điểm hợp lệ được lưu" "SELECT string_agg(run_id || ':' || map_id, ',') FROM robot_pose" "good:home-f1"
check "giữ phần thập phân của ts" "SELECT (extract(epoch FROM time) - $now)::numeric(3,1) FROM robot_pose" "0.4"
check "telemetry của ESP32 vẫn vào, của máy ROS bị chặn" "SELECT count(*), max(temp_c) FROM telemetry" "1|28.5"

sql "DROP TABLE robot_pose"
pub robot-01-ros pose "$(pose "$now.8" nodb home-f1 1)"
pub robot-01     telemetry '{"v":2,"ts":'"$((now + 1))"',"temp_c":28.5,"hum_pct":60}'
sleep 3
check "thiếu bảng không làm sập ingestor" "SELECT count(*) FROM telemetry" 2
echo "ĐẠT"

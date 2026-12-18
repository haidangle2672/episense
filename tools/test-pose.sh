#!/usr/bin/env bash
# Test bước 3.8a-b trên broker và DB TẠM (không đụng volume thật): migration 009, ACL thật, ingestor, API.
# Chạy: bash tools/test-pose.sh      (Windows: & "C:\Program Files\Git\bin\bash.exe" tools/test-pose.sh)
# Các container tạm chạy với --rm nên Docker tự xóa chúng khi dừng.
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
  -e "INGESTOR_DB_PASSWORD=ing'te\$t" \
  -v "$ROOT/db/init:/docker-entrypoint-initdb.d:ro" timescale/timescaledb:2.17.2-pg16 >/dev/null
timeout 120 bash -c "until docker exec $DB pg_isready -h 127.0.0.1 -U episense -d episense -q; do sleep 2; done"

sql() { docker exec -i $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -qAt -c "$1"; }
check() { local got; got=$(sql "$2"); [ "$got" = "$3" ] || { echo "SAI: $1 (được '$got', mong đợi '$3')"; docker logs --tail 30 $ING; exit 1; }; echo "ok  $1"; }

docker exec $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -q -f /docker-entrypoint-initdb.d/009_robot_pose.sql >/dev/null 2>&1
echo "ok  migration 009 chạy lại được"
check "api_ro chỉ đọc robot_pose" "SELECT has_table_privilege('api_ro','robot_pose','SELECT'), has_table_privilege('api_ro','robot_pose','INSERT, UPDATE, DELETE')" "t|f"

docker exec $DB bash /docker-entrypoint-initdb.d/010_ingestor_role.sh >/dev/null 2>&1
echo "ok  migration 010 chạy lại được"
check "role ingestor không đọc, sửa, xóa được số đo hay user" "SELECT has_table_privilege('ingestor','telemetry','SELECT, UPDATE, DELETE'), has_table_privilege('ingestor','robot_pose','SELECT, UPDATE, DELETE'), has_table_privilege('ingestor','app_users','SELECT, INSERT, UPDATE, DELETE'), has_table_privilege('ingestor','device_status','DELETE')" "f|f|f|f"

docker exec $DB psql -U episense -d episense -v ON_ERROR_STOP=1 -q -f /docker-entrypoint-initdb.d/011_robot_detection.sql >/dev/null 2>&1
echo "ok  migration 011 chạy lại được"
check "ingestor chỉ ghi, api_ro chỉ đọc robot_detection" "SELECT has_table_privilege('ingestor','robot_detection','INSERT'), has_table_privilege('ingestor','robot_detection','SELECT, UPDATE, DELETE'), has_table_privilege('api_ro','robot_detection','SELECT'), has_table_privilege('api_ro','robot_detection','INSERT, UPDATE, DELETE')" "t|f|t|f"

docker build -q -t episense-ingestor-test ingestor >/dev/null
docker run -d --rm --name $ING --network container:$MQ \
  -e MQTT_HOST=127.0.0.1 -e MQTT_USER=ingestor -e MQTT_PASS=t \
  -e POSTGRES_HOST=127.0.0.1 -e POSTGRES_DB=episense -e POSTGRES_USER=ingestor -e "POSTGRES_PASSWORD=ing'te\$t" \
  episense-ingestor-test >/dev/null
timeout 60 bash -c "until docker logs $ING 2>&1 | grep -q 'MQTT connected'; do sleep 1; done"
sleep 1

now=$(date +%s)
pub() { docker exec $MQ mosquitto_pub -h localhost -u "$1" -P t -t "iot/v1/home/robot-01/$2" -q 1 -m "$3"; }
# pose <ts> <run_id> <map_id> <x>
pose() { printf '{"v":1,"ts":%s,"seq":1,"device_id":"robot-01","run_id":"%s","map_id":"%s","x":%s,"y":-0.45,"yaw":1.57}' "$@"; }

# det <ts> <count> <conf_max> <window_s> <model>
det() { printf '{"v":1,"ts":%s,"seq":1,"device_id":"robot-01","run_id":"d1","map_id":"home-f1","x":1.2,"y":-0.4,"yaw":1.57,"count":%s,"conf_max":%s,"frames":24,"window_s":%s,"model":"%s"}' "$@"; }

pub robot-01-ros pose "$(pose "$now.4" good home-f1 1.23)"
pub robot-01-ros pose "$(pose "$now.4" good home-f1 1.23)"          # gửi trùng (QoS1)
pub robot-01-ros pose "$(pose 12.5 simclock home-f1 1)"             # giờ mô phỏng Gazebo
pub robot-01-ros pose "$(pose "$now.5" traversal ../../etc 1)"      # map_id xấu
pub robot-01-ros pose "$(pose "$now.6" nan home-f1 '"1"')"          # x không phải số
pub robot-01     pose "$(pose "$now.7" fromesp home-f1 1)"          # ESP32 không được gửi pose
pub robot-01-ros telemetry '{"v":2,"ts":'"$now"',"temp_c":99}'      # máy ROS không được giả số đo
pub robot-01     telemetry '{"v":2,"ts":'"$now"',"temp_c":28.5,"hum_pct":60}'
pub robot-01     status '{"state":"online"}'
pub robot-01     status '{"state":"offline"}'                        # lần hai đi nhánh UPDATE của upsert
pub robot-01-ros detection "$(det "$now.1" 2 0.81 5.0 m1)"
pub robot-01-ros detection "$(det "$now.1" 2 0.81 5.0 m1)"          # gửi trùng (QoS1)
pub robot-01-ros detection "$(det "$now.2" 0 null 5.0 m1)"          # cửa sổ không thấy muỗi vẫn phải lưu
pub robot-01-ros detection "$(det "$now.3" 101 0.5 5.0 m1)"         # count quá lớn
pub robot-01-ros detection "$(det "$now.4" 1 0.5 0 m1)"             # window_s = 0
pub robot-01-ros detection "$(det "$now.5" 1 0.5 5.0 ../m)"        # model xấu
pub robot-01-ros detection "$(det 12.5 1 0.5 5.0 m1)"               # giờ mô phỏng Gazebo
pub robot-01     detection "$(det "$now.6" 1 0.5 5.0 m1)"           # ESP32 không được gửi detection
sleep 3

check "chỉ một điểm hợp lệ được lưu" "SELECT string_agg(run_id || ':' || map_id, ',') FROM robot_pose" "good:home-f1"
check "trạng thái được thêm rồi cập nhật" "SELECT state FROM device_status WHERE device_id = 'robot-01'" "offline"
check "giữ phần thập phân của ts" "SELECT (extract(epoch FROM time) - $now)::numeric(3,1) FROM robot_pose" "0.4"
check "telemetry của ESP32 vẫn vào, của máy ROS bị chặn" "SELECT count(*), max(temp_c) FROM telemetry" "1|28.5"
check "chỉ hai bản tin detection hợp lệ được lưu, count 0 vẫn có" "SELECT string_agg(count::text || ':' || coalesce(conf_max::text, 'null'), ',' ORDER BY time) FROM robot_detection" "2:0.81,0:null"

echo "--- 3.8b: API bản đồ và lượt tuần tra"
docker build -q -t episense-api-test api >/dev/null
hash=$(docker run --rm episense-api-test python -c "from argon2 import PasswordHasher; print(PasswordHasher().hash('test-password-123'))")
sql "INSERT INTO app_users (username, password_hash, role) VALUES ('view', '$hash', 'viewer'), ('view2', '$hash', 'viewer')"
# Lượt "air": 4 điểm ở giây 0, 2, 30, 60; lượt "long": nhiều hơn trần 2000 điểm
sql "INSERT INTO robot_pose (time, site, device_id, run_id, map_id, x, y, yaw)
     SELECT date_trunc('second', now()) - interval '10 min' + s * interval '1 s', 'home', 'sim-t', 'air', 'm', i, 0, 0
     FROM unnest(ARRAY[0, 2, 30, 60]) WITH ORDINALITY AS v(s, i);
     INSERT INTO robot_pose (time, site, device_id, run_id, map_id, x, y, yaw)
     SELECT date_trunc('second', now()) - interval '5 min' + i * interval '10 ms', 'home', 'sim-t', 'long', 'm', i, 0, 0
     FROM generate_series(1, 4500) i;
     INSERT INTO telemetry (time, site, device_id, temp_c, aqi, tvoc_ppb, eco2_ppm, ens_valid, sens)
     SELECT date_trunc('second', now()) - interval '10 min' + s * interval '1 s', 'home', d, 28, aqi, tvoc, eco2, valid, 3
     FROM (VALUES (-2.0, 'sim-t', 2, 100, 500, 0), (0.5, 'sim-t', 4, 900, 700, 0), (2.0, 'sim-t', 1, 10, 450, 0),
                  (0.0, 'node-01', 5, 3000, 2000, 0), (60.0, 'sim-t', 3, 400, 900, 1)) AS v(s, d, aqi, tvoc, eco2, valid)"

# Heatmap: waypoint A = 3 lần count 2 (lượt 1) + 1 lần count 4 (lượt 2) + 1 lần count 7 cách đây 3 ngày; B = 3 lần count 0; C = 1 lần count 1;
# (-3, 3) không gần waypoint nào
sql "INSERT INTO robot_detection (time, site, device_id, run_id, map_id, x, y, yaw, count, conf_max, frames, window_s, model)
     SELECT date_trunc('second', now()) + s * interval '1 s', 'home', 'sim-t', run, map, x, y, 0, cnt, CASE WHEN cnt > 0 THEN 0.7 END, 20, w, model
     FROM (VALUES (-600, 'test-heat-1', 'm', -7.4, 8.5, 2, 'm1', 5), (-595, 'test-heat-1', 'm', -7.4, 8.5, 2, 'm1', 5),
                  (-590, 'test-heat-1', 'm', -7.4, 8.5, 2, 'm1', 5), (-580, 'test-heat-1', 'm', 7.1, -2.3, 0, 'm1', 5),
                  (-575, 'test-heat-1', 'm', 7.1, -2.3, 0, 'm1', 5), (-570, 'test-heat-1', 'm', 7.1, -2.3, 0, 'm1', 5),
                  (-560, 'test-heat-1', 'm', 0.2, 0.4, 1, 'm1', 5), (-550, 'test-heat-1', 'm', -3, 3, 3, 'm1', 5), (-540, 'test-heat-1', 'zzz', -7.4, 8.5, 9, 'm1', 5),
                  (-300, 'test-heat-2', 'm', -7.4, 8.5, 4, 'm2', 10), (-259200, 'test-heat-old', 'm', -7.4, 8.5, 7, 'm1', 5))
          AS v(s, run, map, x, y, cnt, model, w)"

API=episense-posetest-api
trap 'docker stop $API $ING $DB $MQ >/dev/null 2>&1 || true' EXIT
docker run -d --rm --name $API --network container:$MQ \
  -e DB_HOST=127.0.0.1 -e DB_NAME=episense -e API_DB_USER=api_ro -e API_DB_PASS=test -e API_RW_DB_PASS=test \
  -e SESSION_SECRET=test-only-khong-dung-that-0123456789 -e MAPS_DIR=/tmp/maps \
  -e LLM_API_KEY=test-key -e LLM_BASE_URL=http://127.0.0.1:9911 -e CHAT_PER_HOUR=5 -e CHAT_PER_DAY=6 episense-api-test >/dev/null
timeout 60 bash -c "until docker exec $API python -c \"import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz')\" 2>/dev/null; do sleep 2; done" \
  || { docker logs --tail 40 $API; exit 1; }
docker exec -i $API python - < api/test_patrol_http.py || { docker logs --tail 40 $API; exit 1; }
docker exec -i $API python - < api/test_heatmap_http.py || { docker logs --tail 40 $API; exit 1; }
echo "--- 2.6b: chatbot (LLM giả)"
docker exec -i $API python - < api/test_chat_http.py || { docker logs --tail 40 $API; exit 1; }
check "audit_log ghi cả câu hỏi lỗi, đúng trạng thái" "SELECT string_agg(detail->>'status', ',' ORDER BY id) FROM audit_log WHERE action = 'chat.ask'" "ok,ok,llm_error,too_many_rounds,ok,ok"
check "audit_log không chứa khóa API" "SELECT count(*) FROM audit_log WHERE detail::text LIKE '%test-key%'" "0"
docker exec -i $API python - < api/test_sql.py

echo "--- ingestor khi thiếu bảng"
sql "DROP TABLE robot_pose"
sql "DROP TABLE robot_detection"   # hypertable: mỗi lệnh chỉ xóa một bảng
telemetry_before=$(sql "SELECT count(*) FROM telemetry")
pub robot-01-ros pose "$(pose "$now.8" nodb home-f1 1)"
pub robot-01-ros detection "$(det "$now.8" 1 0.5 5.0 m1)"
pub robot-01     telemetry '{"v":2,"ts":'"$((now + 1))"',"temp_c":28.5,"hum_pct":60}'
sleep 3
check "thiếu bảng không làm sập ingestor" "SELECT count(*) FROM telemetry" "$((telemetry_before + 1))"
echo "ĐẠT"

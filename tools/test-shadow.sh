#!/usr/bin/env bash
# Thử shadow mode end-to-end: phát telemetry GIẢ của thiết bị "test-01" qua MQTT thật.
# Chạy trên server, tại thư mục dự án:  bash tools/test-shadow.sh
# Cần: thiết bị test-01 đã tạo bằng tools/add-device.sh (mật khẩu hỏi lúc chạy, không lưu vào history).
set -euo pipefail

DEV="${DEV:-test-01}"
SITE="${SITE:-home}"
STEP="${STEP:-5}"            # giây giữa hai mẫu (phải < 120 s, nếu không engine coi là mất dữ liệu)
TOPIC="iot/v1/${SITE}/${DEV}/telemetry"

read -rsp "Mật khẩu MQTT của ${DEV}: " PASS; echo
SEQ=0

# send <giây> <ens_valid> <aqi> <tvoc> <eco2> <mô tả>
send() {
  local dur=$1 valid=$2 aqi=$3 tvoc=$4 eco2=$5 label=$6 end=$((SECONDS + $1))
  echo ">>> ${label} (${dur}s): valid=${valid} aqi=${aqi} tvoc=${tvoc} eco2=${eco2}"
  while (( SECONDS < end )); do
    SEQ=$((SEQ + 1))
    local msg
    msg=$(printf '{"v":2,"device_id":"%s","ts":%s,"seq":%s,"temp_c":28.5,"hum_pct":60.0,"aqi":%s,"tvoc_ppb":%s,"eco2_ppm":%s,"ens_valid":%s,"sens":3,"rssi":-60,"fw":"shadow-test"}' \
      "$DEV" "$(date +%s)" "$SEQ" "$aqi" "$tvoc" "$eco2" "$valid")
    docker compose exec -T mosquitto mosquitto_pub -h localhost -p 1883 \
      -u "$DEV" -P "$PASS" -t "$TOPIC" -q 0 -m "$msg"
    sleep "$STEP"
  done
}

send 30 1 5 3000 1800 "A: cảm biến warm-up (valid=1), số rất cao -> KHÔNG được có cảnh báo"
send 20 0 4  800 1100 "B: hợp lệ, vượt ngưỡng Chú ý -> mong đợi OPEN warn"
send 20 0 5 2500 1600 "C: hợp lệ, vượt ngưỡng Nguy hại -> mong đợi OPEN critical"
send 35 0 1  100  500 "D: không khí sạch -> mong đợi CLOSE critical và warn"
echo "Xong. Xem log: docker compose logs --since 5m alerter2 | grep SHADOW"
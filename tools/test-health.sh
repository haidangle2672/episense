#!/usr/bin/env bash
# Thử cảnh báo offline + lỗi cảm biến bằng thiết bị giả "test-01" (phải có trong bảng devices).
# Chạy trên server:   bash tools/test-health.sh
# Trước đó khởi động alerter2 với ngưỡng ngắn:
#   OFFLINE_AFTER_S=30 SENSOR_BAD_S=15 SENSOR_OK_S=10 docker compose up -d alerter2
set -euo pipefail
DEV="${DEV:-test-01}"; SITE="${SITE:-home}"; STEP="${STEP:-5}"
TOPIC="iot/v1/${SITE}/${DEV}/telemetry"
read -rsp "Mật khẩu MQTT của ${DEV}: " PASS; echo
SEQ=0

# send <giây> <sens> <ens_valid> <mô tả>   (sens=3 đủ 2 cảm biến; sens=1 chỉ có AHT21 -> số ENS160 là null)
send() {
  local dur=$1 sens=$2 valid=$3 label=$4 end=$((SECONDS + $1)) aqi=1 tvoc=100 eco2=500
  if [ "$sens" = "1" ]; then aqi=null; tvoc=null; eco2=null; fi
  echo ">>> ${label} (${dur}s): sens=${sens} ens_valid=${valid}"
  while (( SECONDS < end )); do
    SEQ=$((SEQ + 1))
    local msg
    msg=$(printf '{"v":2,"device_id":"%s","ts":%s,"seq":%s,"temp_c":28.5,"hum_pct":60.0,"aqi":%s,"tvoc_ppb":%s,"eco2_ppm":%s,"ens_valid":%s,"sens":%s,"rssi":-60,"fw":"health-test"}' \
      "$DEV" "$(date +%s)" "$SEQ" "$aqi" "$tvoc" "$eco2" "$valid" "$sens")
    docker compose exec -T mosquitto mosquitto_pub -h localhost -p 1883 -u "$DEV" -P "$PASS" -t "$TOPIC" -q 0 -m "$msg"
    sleep "$STEP"
  done
}

send 15 3 0 "A: bình thường -> không có cảnh báo"
send 25 1 3 "B: mất ENS160 -> mong đợi OPEN sensor sau ~15 s"
send 20 3 0 "C: ENS160 trở lại -> mong đợi CLOSE sensor sau ~10 s"
echo ">>> D: NGỪNG gửi 50 s -> mong đợi OPEN offline sau ~30-40 s"; sleep 50
send 10 3 0 "E: gửi lại -> mong đợi CLOSE offline ngay mẫu đầu tiên"
echo "Xong. Xem: docker compose logs --since 5m alerter2 | grep -E 'SHADOW|LIVE'"

#!/usr/bin/env bash
# Giả lập một lượt tuần tra: đi quanh hình chữ nhật 4 m x 3 m, gửi cả vị trí và số đo (bậc 1 đến 5).
# Dùng thiết bị giả "sim-01" nên không lẫn vào dữ liệu robot thật. Nên chạy trên máy dev.
# Đoạn bậc 4-5 ngắn hơn thời gian xác nhận của alerter2 nên không sinh cảnh báo.
# Chạy: bash tools/sim-patrol.sh      (Windows: & "C:\Program Files\Git\bin\bash.exe" tools/sim-patrol.sh)
set -euo pipefail
cd "$(dirname "$0")/.."
DEV="${DEV:-sim-01}"; SITE="${SITE:-home}"; MAP="${MAP:-sim}"; MQTT_SIM_USER="${MQTT_SIM_USER:-admin}"
RUN="$(date +%Y%m%d-%H%M%S)"
read -rsp "Mật khẩu MQTT của ${MQTT_SIM_USER}: " PASS; echo

# pub <telemetry|pose> <qos> <payload>
pub() {
  docker compose exec -T mosquitto mosquitto_pub -h localhost -p 1883 -u "$MQTT_SIM_USER" -P "$PASS" \
    -t "iot/v1/${SITE}/${DEV}/$1" -q "$2" -m "$3"
}
m() { printf '%d.%02d' $(($1 / 100)) $(($1 % 100)); }   # cm -> m

echo "Lượt $RUN: 56 điểm, khoảng 1-2 phút"
for ((i = 0; i < 56; i++)); do
  d=$((i * 25))   # quãng đường đã đi (cm)
  if   ((d < 400));  then x=$d;                 y=0;                   yaw=0
  elif ((d < 700));  then x=400;                y=$((d - 400));        yaw=1.57
  elif ((d < 1100)); then x=$((400 - d + 700)); y=300;                 yaw=3.14
  else                    x=0;                  y=$((300 - d + 1100)); yaw=-1.57
  fi
  pub pose 1 "{\"v\":1,\"ts\":$(date +%s),\"seq\":$i,\"device_id\":\"$DEV\",\"run_id\":\"$RUN\",\"map_id\":\"$MAP\",\"x\":$(m $x),\"y\":$(m $y),\"yaw\":$yaw}"

  if ((i % 2 == 0)); then
    if   ((i < 14)); then aqi=1; tvoc=40;   eco2=450
    elif ((i < 28)); then aqi=2; tvoc=150;  eco2=700
    elif ((i < 36)); then aqi=3; tvoc=400;  eco2=900
    elif ((i < 44)); then aqi=4; tvoc=900;  eco2=1200
    elif ((i < 48)); then aqi=5; tvoc=2500; eco2=1600
    else                  aqi=2; tvoc=150;  eco2=700
    fi
    pub telemetry 0 "{\"v\":2,\"device_id\":\"$DEV\",\"ts\":$(date +%s),\"seq\":$i,\"temp_c\":28.5,\"hum_pct\":60.0,\"aqi\":$aqi,\"tvoc_ppb\":$tvoc,\"eco2_ppm\":$eco2,\"ens_valid\":0,\"sens\":3,\"rssi\":-60,\"fw\":\"sim\"}"
  fi
  printf '.'
  sleep 1
done
echo
echo "Xong lượt $RUN. Xem:"
echo "  docker compose exec db psql -U episense -d episense -c \"SELECT run_id, count(*), min(time), max(time) FROM robot_pose WHERE device_id='$DEV' GROUP BY run_id\""

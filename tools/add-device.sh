#!/usr/bin/env bash
# Tạo hoặc cấp lại mật khẩu MQTT cho một thiết bị. ACL dùng mẫu %u nên không phải sửa file acl.
# Cách dùng: bash tools/add-device.sh node-01          (thiết bị mới)
#            RESET=1 bash tools/add-device.sh node-01  (cấp lại mật khẩu cho thiết bị đã có)
set -euo pipefail
cd "$(dirname "$0")/.."

id="${1:?cách dùng: bash tools/add-device.sh <device_id>}"
[[ "$id" =~ ^[a-z0-9][a-z0-9-]{1,30}$ ]] || { echo "device_id chỉ gồm chữ thường, số, dấu gạch ngang (2 đến 31 ký tự)" >&2; exit 1; }

PASSWD=mosquitto/config/passwd
if sudo cut -d: -f1 "$PASSWD" | grep -qx "$id" && [ "${RESET:-0}" != "1" ]; then
  echo "Thiết bị $id đã tồn tại. Dùng RESET=1 để cấp mật khẩu mới." >&2
  exit 1
fi

pw="$(openssl rand -hex 24)"
export MQTT_PW="$pw"
# mosquitto_passwd chạy trong container; mật khẩu đi qua biến môi trường, không nằm trong dòng lệnh
docker run --rm -v "$PWD/mosquitto/config:/work" -e MQTT_PW eclipse-mosquitto:2.0.18 \
  sh -c 'mosquitto_passwd -b /work/passwd "$0" "$MQTT_PW"' "$id"
unset MQTT_PW

# File do container (root) ghi lại: trả quyền cho user mosquitto (uid 1883)
sudo chown 1883:1883 "$PASSWD"
sudo chmod 600 "$PASSWD"
docker compose kill -s HUP mosquitto >/dev/null   # nạp lại file mật khẩu, không ngắt các thiết bị khác

echo "Đã tạo tài khoản MQTT cho $id. Dán vào secrets.h của thiết bị rồi xóa màn hình:"
echo "  #define DEVICE_ID \"$id\""
echo "  #define MQTT_PASS \"$pw\""
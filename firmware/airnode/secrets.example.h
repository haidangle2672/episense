// Sao chép thành secrets.h rồi điền giá trị. secrets.h KHÔNG được đưa lên Git.
#pragma once
#define WIFI_SSID "ten-wifi-2.4GHz"
#define WIFI_PASS "mat-khau-wifi"
#define MQTT_HOST "mqtt.episense.io.vn"
#define MQTT_PORT 8883
#define SITE "home"
#define DEVICE_ID "node-01" // node-01..03 (cố định), robot-01 (di động)
#define MQTT_PASS "mat-khau-tu-add-device.sh"
#define DEVICE_KIND 0 // 0 = nút cố định (gửi mỗi 15 giây), 1 = robot di động (mỗi 2 giây)
// #define WIFI_LOW_TX_POWER  // bật nếu bo Super Mini không bắt được Wi-Fi
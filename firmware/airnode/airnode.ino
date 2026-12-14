// Nút đo chất lượng không khí EpiSense
// Phần cứng: ESP32-C3 Super Mini + module ENS160/AHT21 (I2C: SDA=GPIO8,
// SCL=GPIO9, 3,3 V) Arduino IDE: bo "ESP32C3 Dev Module", USB CDC On Boot =
// Enabled Thư viện: ArduinoJson 7.x, PubSubClient, Adafruit AHTX0, ScioSense
// ENS160
#include "ca_cert.h"
#include "secrets.h" // WIFI_SSID, WIFI_PASS, MQTT_HOST, MQTT_PORT, MQTT_PASS, SITE, DEVICE_ID, DEVICE_KIND
#include <Adafruit_AHTX0.h>
#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <ScioSense_ENS160.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>
#include <esp_system.h>
#include <esp_task_wdt.h>
#include <time.h>

// ---- Cấu hình ----
constexpr char FW_VERSION[] = "0.2.0";
constexpr uint8_t SDA_PIN = 8; // Super Mini: GPIO8 cũng nối đèn LED trên bo
                               // (nhấp nháy theo I2C là bình thường)
constexpr uint8_t SCL_PIN = 9; // GPIO9 cũng là nút BOOT
constexpr uint8_t ENS_ADDR = 0x52;

constexpr uint32_t SAMPLE_MS = 2000; // chu kỳ đọc cảm biến
constexpr uint32_t PUBLISH_MS =
    (DEVICE_KIND == 1) ? 2000 : 15000;      // robot 2 giây, nút cố định 15 giây
constexpr uint32_t SENSOR_STALE_MS = 10000; // số đo cũ hơn mức này thì gửi null
constexpr uint32_t SENSOR_REINIT_MS = 30000;
constexpr uint32_t WIFI_RETRY_MS = 15000;
constexpr uint32_t MQTT_RETRY_MIN_MS = 2000;
constexpr uint32_t MQTT_RETRY_MAX_MS = 30000;
constexpr uint32_t NO_PUBLISH_RESTART_MS =
    15UL * 60UL * 1000UL; // 15 phút không gửi được thì khởi động lại
constexpr uint32_t WDT_TIMEOUT_S = 30;
constexpr time_t TIME_VALID_AFTER = 1700000000; // epoch hợp lệ (sau 11/2023)

Adafruit_AHTX0 aht;
ScioSense_ENS160 ens160(ENS160_I2CADDR_0); // 0x52
WiFiClientSecure net;
PubSubClient mqtt(net);

char topicTelemetry[80], topicStatus[80], topicCmd[80], topicAck[80],
    clientId[40];
char lastCmdId[40] = ""; // chống thực hiện lặp lệnh

uint32_t lastSample = 0, lastPublish = 0, lastPublishOk = 0;
uint32_t lastWifiTry = 0, lastMqttTry = 0, lastSensorInit = 0, lastModeKick = 0;
uint32_t mqttRetryDelay = MQTT_RETRY_MIN_MS;
uint32_t seq = 0;       // số thứ tự bản tin, dùng phát hiện mất gói
uint8_t sensorMask = 0; // bit0: AHT21 khởi tạo được, bit1: ENS160 khởi tạo được
uint8_t i2cFails = 0;

struct Sample {
  bool ahtOk = false;
  bool ensOk = false;
  float t = NAN;
  float rh = NAN;
  uint8_t aqi = 0;
  uint16_t tvoc = 0;
  uint16_t eco2 = 0;
  uint8_t validity =
      3; // 0 bình thường, 1 khởi động, 2 khởi động lần đầu, 3 không hợp lệ
  uint32_t ahtAt = 0;
  uint32_t ensAt = 0;
} S;

bool timeSynced() { return time(nullptr) > TIME_VALID_AFTER; }

// ---- I2C ----
bool i2cWrite(uint8_t addr, uint8_t reg, const uint8_t *data, size_t n) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  for (size_t i = 0; i < n; i++)
    Wire.write(data[i]);
  return Wire.endTransmission() == 0;
}

bool i2cReadReg8(uint8_t addr, uint8_t reg, uint8_t &out) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0)
    return false;
  if (Wire.requestFrom(addr, (uint8_t)1) != 1)
    return false;
  out = Wire.read();
  return true;
}

// Bù nhiệt độ và độ ẩm cho ENS160. Datasheet: TEMP_IN (0x13) = Kelvin x 64,
// RH_IN (0x15) = %RH x 512, mỗi giá trị 16 bit, byte thấp trước.
void ensSetEnv(float tC, float rh) {
  if (isnan(tC) || isnan(rh) || tC < -40 || tC > 85)
    return;
  rh = constrain(rh, 0.0f, 100.0f);
  uint16_t t = (uint16_t)((tC + 273.15f) * 64.0f);
  uint16_t h = (uint16_t)(rh * 512.0f);
  uint8_t b[4] = {(uint8_t)(t & 0xFF), (uint8_t)(t >> 8), (uint8_t)(h & 0xFF),
                  (uint8_t)(h >> 8)};
  i2cWrite(ENS_ADDR, 0x13, b, 4);
}

// DEVICE_STATUS (0x20): bit 3:2 là Validity Flag, bit 1 là NEWDAT. Trả 0xFF nếu
// lỗi bus.
uint8_t ensStatus() {
  uint8_t s;
  return i2cReadReg8(ENS_ADDR, 0x20, s) ? s : 0xFF;
}

// Đọc liền một khối từ DEVICE_STATUS (0x20): trạng thái, AQI (0x21), TVOC (0x22-0x23), eCO2 (0x24-0x25).
// Một lần đọc duy nhất nên không mất cờ NEWDAT giữa hai lần đọc. Trả false nếu lỗi bus.
bool ensReadBlock(uint8_t &status, uint8_t &aqi, uint16_t &tvoc, uint16_t &eco2) {
  Wire.beginTransmission(ENS_ADDR);
  Wire.write((uint8_t)0x20);
  if (Wire.endTransmission(false) != 0)
    return false;
  if (Wire.requestFrom(ENS_ADDR, (uint8_t)6) != 6)
    return false;
  status = Wire.read();
  aqi = Wire.read() & 0x07; // AQI-UBA nằm ở bit 2:0
  uint8_t tl = Wire.read(), th = Wire.read();
  uint8_t el = Wire.read(), eh = Wire.read();
  tvoc = (uint16_t)(tl | (th << 8));
  eco2 = (uint16_t)(el | (eh << 8));
  return true;
}

void initSensors() {
  lastSensorInit = millis();
  Wire.setPins(SDA_PIN, SCL_PIN); // đặt chân trước rồi mới begin
  Wire.begin();
  Wire.setClock(100000);
  Wire.setTimeOut(50);
  uint8_t mask = 0;
  if (aht.begin(&Wire))
    mask |= 1;
  if (ens160.begin()) {
    ens160.setMode(ENS160_OPMODE_STD);
    uint8_t pid = 0, mode = 0;
    i2cReadReg8(ENS_ADDR, 0x00, pid);  // PART_ID, byte thấp
    i2cReadReg8(ENS_ADDR, 0x10, mode); // OPMODE
    Serial.printf("[ENS] PART_ID=0x%02X (ky vong 0x60), OPMODE=0x%02X (ky vong 0x02)\n", pid, mode);
    mask |= 2;
  }
  sensorMask = mask;
  i2cFails = 0;
  Serial.printf("[SENS] khoi tao: AHT21=%s ENS160=%s\n",
                (mask & 1) ? "ok" : "LOI", (mask & 2) ? "ok" : "LOI");
}

void recoverBus() {
  Serial.println("[SENS] bus I2C loi lien tiep, khoi dong lai bus");
  Wire.end();
  delay(50);
  initSensors();
}

void sampleSensors() {
  // Thiếu cảm biến thì thử khởi tạo lại định kỳ (không treo như bản mẫu)
  if (sensorMask != 3 && millis() - lastSensorInit >= SENSOR_REINIT_MS)
    initSensors();

  bool failed = false;

  if (sensorMask & 1) {
    sensors_event_t hum, temp;
    if (aht.getEvent(&hum, &temp)) {
      S.t = temp.temperature;
      S.rh = hum.relative_humidity;
      S.ahtAt = millis();
      S.ahtOk = true;
    } else {
      S.ahtOk = false;
      failed = true;
    }
  } else {
    S.ahtOk = false;
  }

  if (sensorMask & 2) {
    if (S.ahtOk)
      ensSetEnv(S.t, S.rh);
    uint8_t st = 0, aqi = 0;
    uint16_t tvoc = 0, eco2 = 0;
    if (!ensReadBlock(st, aqi, tvoc, eco2)) {
      S.ensOk = false;
      failed = true;
    } else {
      S.ensOk = true;
      S.validity = (st >> 2) & 0x03;
      if ((st & 0x02) && aqi >= 1 && aqi <= 5) { // có số đo mới và AQI hợp lệ (0 nghĩa là chưa có số đo)
        S.aqi = aqi;
        S.tvoc = tvoc;
        S.eco2 = eco2;
        S.ensAt = millis();
      }
      Serial.printf("[ENS] status=0x%02X raw: aqi=%u tvoc=%u eco2=%u\n", st, aqi, tvoc, eco2); // tạm thời
      // Im lặng quá lâu (có thể cảm biến vừa mất nguồn và về chế độ nghỉ): đặt lại chế độ đo
      uint32_t ref = S.ensAt ? S.ensAt : lastSensorInit;
      if (millis() - ref > 15000 && millis() - lastModeKick > 15000) {
        lastModeKick = millis();
        ens160.setMode(ENS160_OPMODE_STD);
        Serial.println("[ENS] khong co so do moi, dat lai che do STD");
      }
    }
  } else {
    S.ensOk = false;
  }

  if (failed) {
    if (++i2cFails >= 5)
      recoverBus();
  } else {
    i2cFails = 0;
  }

  Serial.printf("[SENS] AHT=%s T=%.1f RH=%.1f | ENS=%s valid=%u",
                S.ahtOk ? "ok" : "--", S.t, S.rh, S.ensOk ? "ok" : "--",
                (unsigned)S.validity);
  if (S.ensAt != 0)
    Serial.printf(" AQI=%u TVOC=%u eCO2=%u\n", (unsigned)S.aqi,
                  (unsigned)S.tvoc, (unsigned)S.eco2);
  else
    Serial.println(" (chua co so do ENS160)");
}

// ---- Wi-Fi và MQTT ----
void ensureWifi() {
  if (WiFi.status() == WL_CONNECTED)
    return;
  if (millis() - lastWifiTry < WIFI_RETRY_MS && lastWifiTry != 0)
    return;
  lastWifiTry = millis();
  Serial.println("[WiFi] connecting...");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
#ifdef WIFI_LOW_TX_POWER
  WiFi.setTxPower(WIFI_POWER_8_5dBm); // một số bo Super Mini chỉ bắt được Wi-Fi
                                      // khi giảm công suất phát
#endif
}

void ensureMqtt() {
  if (!timeSynced())
    return; // TLS cần giờ đúng để kiểm tra hạn chứng chỉ
  if (WiFi.status() != WL_CONNECTED || mqtt.connected())
    return;
  if (millis() - lastMqttTry < mqttRetryDelay && lastMqttTry != 0)
    return;
  lastMqttTry = millis();

  Serial.printf("[MQTT] connecting to %s:%d ...\n", MQTT_HOST, MQTT_PORT);
  const char *willMsg = "{\"v\":1,\"state\":\"offline\"}";
  if (mqtt.connect(clientId, DEVICE_ID, MQTT_PASS, topicStatus, 1, true,
                   willMsg)) {
    Serial.println("[MQTT] connected");
    mqtt.publish(topicStatus, "{\"v\":1,\"state\":\"online\"}",
                 true);          // retained
    mqtt.subscribe(topicCmd, 1); // QoS 1
    mqttRetryDelay = MQTT_RETRY_MIN_MS;
  } else {
    Serial.printf("[MQTT] failed, rc=%d\n", mqtt.state());
    mqttRetryDelay = min(mqttRetryDelay * 2, MQTT_RETRY_MAX_MS); // backoff
  }
}

// ---- cmd / ack (giữ nguyên giao thức của bản DHT22) ----
void publishAck(const char *cmdId, const char *status, const char *reason) {
  JsonDocument doc;
  doc["v"] = 1;
  doc["device_id"] = DEVICE_ID;
  doc["cmd_id"] = cmdId;
  doc["status"] = status; // ok | error | expired
  if (reason)
    doc["reason"] = reason;
  doc["ts"] = (uint32_t)time(nullptr);
  char buf[200];
  size_t n = serializeJson(doc, buf, sizeof(buf));
  mqtt.publish(topicAck, (const uint8_t *)buf, n, false);
}

// Điểm mở rộng cho thiết bị chấp hành. Kit hiện tại không có; chỉ hỗ trợ "ping"
// để thử đường cmd/ack.
bool executeAction(const char *action, const char *value, const char **reason) {
  (void)value;
  if (strcmp(action, "ping") == 0)
    return true;
  *reason = "unsupported";
  return false;
}

void onMqttMessage(char *topic, byte *payload, unsigned int len) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, len)) {
    publishAck("", "error", "bad_json");
    return;
  }
  // Copy hết ra biến cục bộ TRƯỚC khi publish (publish dùng chung bộ đệm với
  // callback)
  char cmdId[40], action[16], value[8];
  strlcpy(cmdId, doc["cmd_id"] | "", sizeof(cmdId));
  strlcpy(action, doc["action"] | "", sizeof(action));
  strlcpy(value, doc["value"] | "", sizeof(value));
  int ver = doc["v"] | 0;
  uint32_t ts = doc["ts"] | 0;
  uint32_t ttl = doc["ttl_s"] | 30;

  if (ver != 1 || cmdId[0] == '\0') {
    publishAck(cmdId, "error", "bad_cmd");
    return;
  }
  if (strcmp(cmdId, lastCmdId) == 0) {
    publishAck(cmdId, "ok", "duplicate");
    return;
  }
  if (ts > 0 && timeSynced() && (uint32_t)time(nullptr) > ts + ttl) {
    publishAck(cmdId, "expired", nullptr);
    return;
  }
  const char *reason = nullptr;
  if (!executeAction(action, value, &reason)) {
    publishAck(cmdId, "error", reason);
    return;
  }
  strlcpy(lastCmdId, cmdId, sizeof(lastCmdId));
  publishAck(cmdId, "ok", nullptr);
}

// ---- Telemetry v2 ----
bool publishTelemetry() {
  uint32_t now = millis();
  bool tOk = S.ahtOk && (now - S.ahtAt) <= SENSOR_STALE_MS;
  bool eOk = S.ensOk && S.ensAt != 0 && (now - S.ensAt) <= SENSOR_STALE_MS &&
             S.validity != 3;

  JsonDocument doc; // ArduinoJson 7.x
  doc["v"] = 2;
  doc["device_id"] = DEVICE_ID;
  doc["ts"] = (uint32_t)time(nullptr); // epoch giây, UTC
  doc["seq"] = seq++;
  if (tOk) {
    doc["temp_c"] = round(S.t * 10) / 10.0;
    doc["hum_pct"] = round(S.rh * 10) / 10.0;
  } else {
    doc["temp_c"] = nullptr; // null = không có số đo (khác với 0)
    doc["hum_pct"] = nullptr;
  }
  if (eOk) {
    doc["aqi"] = S.aqi;
    doc["tvoc_ppb"] = S.tvoc;
    doc["eco2_ppm"] = S.eco2;
  } else {
    doc["aqi"] = nullptr;
    doc["tvoc_ppb"] = nullptr;
    doc["eco2_ppm"] = nullptr;
  }
  doc["ens_valid"] = (sensorMask & 2) ? S.validity : 3;
  doc["sens"] = sensorMask;
  doc["rssi"] = WiFi.RSSI();
  doc["fw"] = FW_VERSION;

  char buf[320];
  size_t n = serializeJson(doc, buf, sizeof(buf));
  if (n >= sizeof(buf)) {
    Serial.println("[PUB] goi tin qua lon");
    return false;
  }
  bool ok = mqtt.publish(topicTelemetry, (const uint8_t *)buf, n, false);
  Serial.printf("[PUB] %s -> %s\n", ok ? "ok" : "FAIL", buf);
  return ok;
}

// ---- Watchdog ----
void startWatchdog() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t cfg = {};
  cfg.timeout_ms = WDT_TIMEOUT_S * 1000;
  cfg.idle_core_mask = 0;
  cfg.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&cfg) != ESP_OK)
    esp_task_wdt_init(&cfg);
#else
  esp_task_wdt_init(WDT_TIMEOUT_S, true);
#endif
  esp_task_wdt_add(NULL); // theo dõi chính vòng loop()
}

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(
      0); // không chặn khi không cắm máy tính (ví dụ lúc gắn trên robot)
#endif
  delay(500);
    Serial.printf("[BOOT] fw %s, user %s, do dai mat khau=%d, ly do reset=%d\n", FW_VERSION, DEVICE_ID,
                (int)strlen(MQTT_PASS), (int)esp_reset_reason());

  snprintf(topicTelemetry, sizeof(topicTelemetry), "iot/v1/%s/%s/telemetry",
           SITE, DEVICE_ID);
  snprintf(topicStatus, sizeof(topicStatus), "iot/v1/%s/%s/status", SITE,
           DEVICE_ID);
  snprintf(topicCmd, sizeof(topicCmd), "iot/v1/%s/%s/cmd", SITE, DEVICE_ID);
  snprintf(topicAck, sizeof(topicAck), "iot/v1/%s/%s/ack", SITE, DEVICE_ID);
  snprintf(clientId, sizeof(clientId), "episense-%s", DEVICE_ID);

  initSensors();

  WiFi.mode(WIFI_STA);
  WiFi.persistent(false);
  WiFi.setAutoReconnect(true);
#ifdef WIFI_LOW_TX_POWER
  WiFi.setTxPower(WIFI_POWER_8_5dBm);
#endif
  configTime(0, 0, "pool.ntp.org", "time.google.com"); // UTC
  net.setCACert(CA_CERT);
  net.setHandshakeTimeout(10); // giây; mặc định rất dài, dễ chạm watchdog
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setKeepAlive(15);
  mqtt.setSocketTimeout(5);
  mqtt.setCallback(onMqttMessage);
  mqtt.setBufferSize(512);

  lastPublishOk = millis();
  startWatchdog();
}

void loop() {
  esp_task_wdt_reset();
  ensureWifi();
  ensureMqtt();
  mqtt.loop(); // giữ keep-alive, bắt buộc gọi thường xuyên

  uint32_t now = millis();
  if (now - lastSample >= SAMPLE_MS) {
    lastSample = now;
    sampleSensors();
  }

  now = millis(); // lấy lại: sampleSensors() có thể mất thời gian
  if (mqtt.connected() && timeSynced() && now - lastPublish >= PUBLISH_MS) {
    lastPublish = now;
    if (publishTelemetry())
      lastPublishOk = millis();
  }

  // Luôn tính từ millis() mới nhất. KHÔNG dùng biến `now` cũ: lastPublishOk có thể mới hơn `now`,
  // và phép trừ số không dấu sẽ tràn thành số rất lớn, gây khởi động lại ngay.
  if (millis() - lastPublishOk > NO_PUBLISH_RESTART_MS) {
    Serial.println("[WDT] 15 phut khong gui duoc du lieu, khoi dong lai");
    delay(100);
    ESP.restart();
  }
}
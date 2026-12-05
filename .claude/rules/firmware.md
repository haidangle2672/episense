---
paths:
  - "firmware/**"
---

# Quy tắc firmware (ESP32)

- Arduino IDE trên Windows. Mỗi lần đưa code: ghi **board** (vd. "ESP32C3 Dev Module", USB CDC On Boot: Enabled), **port COM**, và **thư viện + phiên bản** cần cài qua Library Manager.
- Thư viện đang dùng: PubSubClient, ArduinoJson 7, Adafruit_AHTX0, "ENS160 - Adafruit Fork" (header `ScioSense_ENS160.h`).
- Non-blocking: dùng `millis()`, không `delay()` dài trong `loop()`. Tự reconnect Wi-Fi/MQTT có backoff. Đồng bộ NTP trước khi gửi timestamp.
- TLS: `WiFiClientSecure` + pin CA trong `ca_cert.h`; host là `mqtt.episense.io.vn` (trùng SAN của chứng chỉ). Không dùng `setInsecure()`.
- Secrets nằm trong `secrets.h` (gitignored); mẫu ở `secrets.example.h`. Không đọc hay in `secrets.h`.
- Phần cứng: ESP32-C3 Super Mini, ENS160/AHT21 3.3 V, I2C SDA=GPIO8, SCL=GPIO9. Cảnh báo nếu tôi đấu 5 V vào chân GPIO hoặc dùng chân strapping sai.
- Chú thích ngắn trong code; ước lượng RAM/flash khi thêm buffer lớn.

-- 005_air_quality.sql: số liệu chất lượng không khí và bảng thiết bị.
-- Chỉ THÊM, chạy lại nhiều lần an toàn.

ALTER TABLE telemetry
    ADD COLUMN IF NOT EXISTS aqi       smallint,   -- AQI-UBA 1..5 (ENS160)
    ADD COLUMN IF NOT EXISTS tvoc_ppb  integer,
    ADD COLUMN IF NOT EXISTS eco2_ppm  integer,    -- eCO2 là giá trị ước tính từ VOC
    ADD COLUMN IF NOT EXISTS ens_valid smallint,   -- 0 bình thường, 1 khởi động, 2 khởi động lần đầu, 3 không hợp lệ
    ADD COLUMN IF NOT EXISTS sens      smallint,   -- mặt nạ bit: 1 = AHT21, 2 = ENS160 khởi tạo được
    ADD COLUMN IF NOT EXISTS rssi      smallint,   -- cường độ Wi-Fi (dBm)
    ADD COLUMN IF NOT EXISTS fw        text;       -- phiên bản firmware

CREATE TABLE IF NOT EXISTS devices (
    device_id         text PRIMARY KEY CHECK (device_id ~ '^[a-z0-9][a-z0-9-]{1,30}$'),
    display_name      text        NOT NULL,
    kind              text        NOT NULL DEFAULT 'fixed' CHECK (kind IN ('fixed', 'mobile')),
    site              text        NOT NULL DEFAULT 'home',
    location_label    text,
    calibration       jsonb       NOT NULL DEFAULT '{}',  -- ví dụ {"temp_offset_c": -2.5}
    maintenance_until timestamptz,
    retired_at        timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now()
);

INSERT INTO devices (device_id, display_name, kind) VALUES
    ('dev01',    'dev01 (cảm biến cũ DHT22)', 'fixed'),
    ('node-01',  'Phòng 1',                   'fixed'),
    ('node-02',  'Phòng 2',                   'fixed'),
    ('node-03',  'Phòng 3',                   'fixed'),
    ('robot-01', 'Robot tuần tra',            'mobile')
ON CONFLICT (device_id) DO NOTHING;

GRANT SELECT ON devices TO api_ro, grafana_ro, alerter;
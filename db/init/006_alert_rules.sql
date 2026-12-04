-- 006: luật cảnh báo chất lượng không khí (sửa được từ DB/web) + nhật ký sự kiện mới.
-- Chạy được nhiều lần (IF NOT EXISTS / ON CONFLICT DO NOTHING).

CREATE TABLE IF NOT EXISTS alert_rules (
    id           serial PRIMARY KEY,
    scope        text NOT NULL DEFAULT '*',          -- '*' = mọi thiết bị, hoặc một device_id (ghi đè riêng)
    metric       text NOT NULL CHECK (metric IN ('aqi', 'tvoc_ppb', 'eco2_ppm')),
    severity     text NOT NULL CHECK (severity IN ('warn', 'critical')),
    open_at      double precision NOT NULL,          -- mở khi giá trị >= open_at
    clear_below  double precision NOT NULL,          -- coi là "sạch" khi giá trị < clear_below
    open_for_s   integer NOT NULL CHECK (open_for_s >= 0),
    close_for_s  integer NOT NULL CHECK (close_for_s >= 0),
    notify       boolean NOT NULL DEFAULT true,
    enabled      boolean NOT NULL DEFAULT true,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    updated_by   text,
    UNIQUE (scope, metric, severity),
    CHECK (clear_below <= open_at)                   -- hysteresis: ngưỡng đóng không được cao hơn ngưỡng mở
);

INSERT INTO alert_rules (scope, metric, severity, open_at, clear_below, open_for_s, close_for_s) VALUES
    ('*', 'aqi',      'warn',     4,    4,    120, 300),
    ('*', 'aqi',      'critical', 5,    5,     60, 300),
    ('*', 'tvoc_ppb', 'warn',     650,  550,  120, 300),
    ('*', 'tvoc_ppb', 'critical', 2200, 1900,  60, 300),
    ('*', 'eco2_ppm', 'warn',     1000, 900,  120, 300),
    ('*', 'eco2_ppm', 'critical', 1500, 1350,  60, 300)
ON CONFLICT (scope, metric, severity) DO NOTHING;

-- Nhật ký sự kiện cảnh báo không khí. Tách khỏi alert_events (cũ, theo nhiệt độ) để chạy song song được.
CREATE TABLE IF NOT EXISTS air_alert_events (
    id        bigserial PRIMARY KEY,
    time      timestamptz NOT NULL DEFAULT now(),
    device_id text NOT NULL,
    severity  text NOT NULL CHECK (severity IN ('warn', 'critical')),
    kind      text NOT NULL CHECK (kind IN ('open', 'close')),
    notified  boolean NOT NULL DEFAULT false,        -- true = sự kiện này có (hoặc sẽ có, nếu shadow) tin Telegram
    shadow    boolean NOT NULL DEFAULT false,        -- true = chạy thử, không gửi tin thật
    detail    jsonb NOT NULL DEFAULT '{}'::jsonb,
    text      text
);
CREATE INDEX IF NOT EXISTS air_alert_events_dev_time ON air_alert_events (device_id, severity, time DESC);
CREATE INDEX IF NOT EXISTS air_alert_events_time ON air_alert_events (time DESC);

GRANT SELECT ON alert_rules TO alerter, api_ro, grafana_ro;
GRANT SELECT, INSERT ON air_alert_events TO alerter;
GRANT SELECT ON air_alert_events TO api_ro, grafana_ro;
GRANT USAGE ON SEQUENCE air_alert_events_id_seq TO alerter;

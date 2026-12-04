-- 007: cho phép air_alert_events ghi thêm cảnh báo 'offline' (mất kết nối) và 'sensor' (lỗi cảm biến).
-- Cột severity giờ là "loại cảnh báo". Chạy được nhiều lần.
ALTER TABLE air_alert_events DROP CONSTRAINT IF EXISTS air_alert_events_severity_check;
ALTER TABLE air_alert_events ADD CONSTRAINT air_alert_events_severity_check
    CHECK (severity IN ('warn', 'critical', 'offline', 'sensor'));
COMMENT ON COLUMN air_alert_events.severity IS 'Loại: warn|critical (không khí), offline (mất kết nối), sensor (lỗi cảm biến)';

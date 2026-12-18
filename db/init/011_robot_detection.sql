-- 011_robot_detection.sql: số muỗi robot đếm được kèm vị trí (topic `detection`, docs/MQTT_CONTRACT.md mục 4.5).
-- Chỉ THÊM, chạy lại nhiều lần an toàn. Cần role `ingestor` (010) đã có.
-- DB đang chạy: docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1' < db/init/011_robot_detection.sql

CREATE TABLE IF NOT EXISTS robot_detection (
    time        timestamptz NOT NULL,                 -- cuối cửa sổ đếm (đồng hồ thật của máy ROS, UTC)
    site        text        NOT NULL,
    device_id   text        NOT NULL,
    run_id      text        NOT NULL,                 -- cùng run_id với robot_pose của lượt đó
    map_id      text        NOT NULL,
    x           real        NOT NULL,                 -- vị trí ROBOT (không phải vị trí con muỗi), mét, hệ "map"
    y           real        NOT NULL,
    yaw         real        NOT NULL,
    seq         bigint,
    count       integer     NOT NULL,                 -- số muỗi lớn nhất thấy trong MỘT khung của cửa sổ; 0 = đã quan sát, không có muỗi
    conf_max    real,                                 -- NULL khi count = 0
    frames      integer     NOT NULL,                 -- số khung detector đã xử lý (độ phủ quan sát)
    window_s    real        NOT NULL,                 -- độ dài thật của cửa sổ, giây
    model       text        NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (device_id, time)                     -- QoS1 có thể gửi trùng
);

SELECT create_hypertable('robot_detection', 'time', if_not_exists => TRUE);
SELECT add_retention_policy('robot_detection', INTERVAL '90 days', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS robot_detection_run_idx ON robot_detection (device_id, run_id, time);

GRANT SELECT ON robot_detection TO api_ro, grafana_ro;
GRANT INSERT ON robot_detection TO ingestor;

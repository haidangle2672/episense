-- 009_robot_pose.sql: vị trí robot theo thời gian (bước 3.8). Chỉ THÊM, chạy lại nhiều lần an toàn.
-- Không có bảng patrol_runs: một lượt tuần tra = các dòng cùng run_id.

CREATE TABLE IF NOT EXISTS robot_pose (
    time        timestamptz NOT NULL,                 -- thời điểm đo (đồng hồ thật của máy ROS, UTC)
    site        text        NOT NULL,
    device_id   text        NOT NULL,
    run_id      text        NOT NULL,                 -- mỗi lần chạy node gửi vị trí là một lượt
    map_id      text        NOT NULL,                 -- bản đồ mà x, y tham chiếu tới
    x           real        NOT NULL,                 -- mét, hệ tọa độ "map" của ROS
    y           real        NOT NULL,
    yaw         real        NOT NULL,                 -- radian, ngược chiều kim đồng hồ
    seq         bigint,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (device_id, time)                     -- QoS1 có thể gửi trùng
);

SELECT create_hypertable('robot_pose', 'time', if_not_exists => TRUE);
SELECT add_retention_policy('robot_pose', INTERVAL '90 days', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS robot_pose_run_idx ON robot_pose (device_id, run_id, time);

GRANT SELECT ON robot_pose TO api_ro, grafana_ro;

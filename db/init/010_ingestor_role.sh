#!/bin/bash
# db/init/010_ingestor_role.sh: role riêng cho ingestor, thay cho tài khoản chủ DB (bước 3.9f).
# DB mới: entrypoint tự chạy. DB đang chạy thì chạy tay (chạy lại nhiều lần vẫn an toàn):
#   docker compose up -d db    # để container nhận INGESTOR_DB_PASSWORD
#   docker compose exec db bash /docker-entrypoint-initdb.d/010_ingestor_role.sh
: "${INGESTOR_DB_PASSWORD:?thiếu INGESTOR_DB_PASSWORD trong .env}"

psql -v ON_ERROR_STOP=1 -v pw="$INGESTOR_DB_PASSWORD" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
BEGIN;

SELECT 'CREATE ROLE ingestor LOGIN CONNECTION LIMIT 5'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ingestor') \gexec
ALTER ROLE ingestor PASSWORD :'pw';
GRANT CONNECT ON DATABASE episense TO ingestor;
GRANT USAGE ON SCHEMA public TO ingestor;

-- Số đo và vị trí: chỉ thêm, không đọc lịch sử, không sửa, không xóa
GRANT INSERT ON telemetry, robot_pose TO ingestor;
-- Trạng thái online/offline: upsert theo device_id nên cần thêm SELECT, UPDATE
GRANT SELECT, INSERT, UPDATE ON device_status TO ingestor;

COMMIT;
SQL

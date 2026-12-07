#!/bin/bash
# db/init/008_user_admin.sh: quản lý user (bước 3.6). Là .sh vì cần đặt mật khẩu role từ biến môi trường.
# DB mới: entrypoint tự chạy. DB đang chạy thì chạy tay (chạy lại nhiều lần vẫn an toàn):
#   docker compose up -d db    # để container nhận API_RW_DB_PASS
#   docker compose exec db bash /docker-entrypoint-initdb.d/008_user_admin.sh
: "${API_RW_DB_PASS:?thiếu API_RW_DB_PASS trong .env}"

psql -v ON_ERROR_STOP=1 -v rw_pw="$API_RW_DB_PASS" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
BEGIN;

ALTER TABLE app_users DROP CONSTRAINT IF EXISTS app_users_role_check;
ALTER TABLE app_users ADD CONSTRAINT app_users_role_check CHECK (role IN ('admin', 'operator', 'viewer'));

-- Phiên đăng nhập mang theo số này; lệch với DB là bị từ chối. Lấy từ sequence chung nên không bao giờ lặp:
-- xóa user rồi tạo lại cùng tên cũng không làm cookie cũ sống lại.
CREATE SEQUENCE IF NOT EXISTS app_session_seq;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS session_version bigint NOT NULL DEFAULT nextval('app_session_seq');

-- Nhật ký thao tác quản trị: chỉ thêm, không sửa, không xóa (không role ứng dụng nào được UPDATE/DELETE)
CREATE TABLE IF NOT EXISTS audit_log (
    id     bigserial PRIMARY KEY,
    time   timestamptz NOT NULL DEFAULT now(),
    actor  text  NOT NULL,
    action text  NOT NULL,
    target text  NOT NULL,
    detail jsonb NOT NULL DEFAULT '{}'::jsonb,
    ip     text
);

-- api_rw: role ghi duy nhất của API, quyền tối thiểu
SELECT 'CREATE ROLE api_rw LOGIN CONNECTION LIMIT 5'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'api_rw') \gexec
ALTER ROLE api_rw PASSWORD :'rw_pw';
ALTER ROLE api_rw SET statement_timeout = '5s';
GRANT CONNECT ON DATABASE episense TO api_rw;
GRANT USAGE ON SCHEMA public TO api_rw;
GRANT SELECT, INSERT, UPDATE, DELETE ON app_users TO api_rw;
GRANT SELECT ON alert_rules TO api_rw;
GRANT UPDATE (open_at, clear_below, open_for_s, close_for_s, notify, enabled, updated_at, updated_by) ON alert_rules TO api_rw;
GRANT INSERT ON audit_log TO api_rw;
GRANT USAGE ON SEQUENCE app_session_seq, audit_log_id_seq TO api_rw;

GRANT SELECT ON audit_log TO api_ro;

COMMIT;
SQL

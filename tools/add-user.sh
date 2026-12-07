#!/usr/bin/env bash
# Tạo hoặc đổi mật khẩu người dùng: tools/add-user.sh <username> [admin|operator|viewer]
# Đổi user đã có thì mọi phiên đăng nhập cũ của user đó hết hiệu lực. Cần migration 008.
set -euo pipefail
cd "$(dirname "$0")/.."

user="${1:?usage: tools/add-user.sh <username> [admin|operator|viewer]}"
user="${user,,}"                      # chữ thường
role="${2:-viewer}"
case "$role" in admin|operator|viewer) ;; *) echo "role phai la admin, operator hoac viewer"; exit 1 ;; esac

read -rsp "Mat khau cho $user (toi thieu 12 ky tu): " pw; echo
read -rsp "Nhap lai: " pw2; echo
[ "$pw" = "$pw2" ] || { echo "Khong khop"; exit 1; }
[ "${#pw}" -ge 12 ] || { echo "Qua ngan"; exit 1; }

# Mật khẩu đi qua stdin, không nằm trong dòng lệnh
hash=$(printf '%s' "$pw" | docker compose exec -T api python -c "import sys; from argon2 import PasswordHasher; print(PasswordHasher().hash(sys.stdin.read()))")

docker compose exec -T db psql -U episense -d episense -v ON_ERROR_STOP=1 \
  -v u="$user" -v r="$role" -v h="$hash" <<'SQL'
BEGIN;
INSERT INTO app_users (username, password_hash, role) VALUES (:'u', :'h', :'r')
ON CONFLICT (username) DO UPDATE SET password_hash = EXCLUDED.password_hash, role = EXCLUDED.role,
    session_version = nextval('app_session_seq');
INSERT INTO audit_log (actor, action, target, detail) VALUES ('cli', 'user.upsert', :'u', jsonb_build_object('role', :'r'));
COMMIT;
SQL
echo "Da luu $user ($role)"
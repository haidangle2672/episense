#!/usr/bin/env bash
# Sao lưu logic toàn bộ DB EpiSense (định dạng custom, đã nén). Chạy trước mỗi lần migrate.
# File chứa dữ liệu và băm mật khẩu: quyền 600, không đưa lên Git.
# Chạy tự động mỗi đêm (2.7a), thêm bằng `crontab -e` trên server (giờ theo múi giờ của server):
#   15 3 * * * KEEP=14 bash "$HOME/episense/tools/backup-db.sh" >> "$HOME/episense/backups/backup.log" 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."

KEEP="${KEEP:-10}"                      # số bản mới nhất được giữ lại
umask 077
mkdir -p backups
out="backups/episense-$(date +%Y%m%d-%H%M%S).dump"
trap 'rm -f "$out"' ERR                 # lỗi giữa chừng thì xóa file dở

# pg_dump chạy trong container nên đọc biến POSTGRES_* của chính container
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$out"

[ -s "$out" ] || { echo "Bản sao lưu rỗng, dừng lại" >&2; exit 1; }
entries=$(docker compose exec -T db pg_restore --list < "$out" | wc -l)
trap - ERR
echo "OK: $out ($(du -h "$out" | cut -f1), $entries dòng mục lục, sha256 $(sha256sum "$out" | cut -c1-16)...)"

# Giữ $KEEP bản mới nhất, xóa bản cũ hơn
ls -1t backups/episense-*.dump | tail -n +"$((KEEP + 1))" | xargs -r rm -f --
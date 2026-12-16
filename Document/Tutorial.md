# Mở cổng 1883 cho mạng LAN:
    New-NetFirewallRule -DisplayName "MQTT 1883 (LAN)" -Direction Inbound -Protocol TCP -LocalPort 1883 -Action Allow -Profile Private## Gửi tin nhắn MQTT test

    docker exec episense-mosquitto mosquitto_pub -u esp32_dev -P "MAT_KHAU" -t "iot/v1/home/sim01/telemetry" -f /mosquitto/data/sim_hot.json

    docker exec episense-mosquitto mosquitto_pub -u esp32_dev -P "MAT_KHAU" -t "iot/v1/home/dev01/cmd" -f /mosquitto/data/cmd_on.json

# Hướng dẫn chạy renew-broker-cert.ps1 (Cấp lại chứng chỉ cho server khi đổi IP)
    powershell -ExecutionPolicy Bypass -File .\tools\renew-broker-cert.ps1

# Đối chiếu với kết nối không mã hoá
    - Cổng 1883: docker run --rm -it --net container:episense-mosquitto alpine sh -c "apk add --no-cache tcpdump > /dev/null && tcpdump -i any -nn -A -s0 -c 40 'tcp port 1883'"
    - Cổng 8883: docker run --rm -it --net container:episense-mosquitto alpine sh -c "apk add --no-cache tcpdump > /dev/null && tcpdump -i any -nn -A -s0 -c 20 'tcp port 8883'"

    docker compose ps --services          # tìm tên service DB (vd: timesled# b, db)
    Select-String -Path .env -Pattern "POSTGRES_(USER|DB)"   # lấy user và tên database

# Sao lưu (Docker Desktop phải đang chạy và container episense-db đang lên)
    powershell -ExecutionPolicy Bypass -File .\tools\backup-db.ps1
# Thử khôi phục (không đụng tới database thật)
    powershell -ExecutionPolicy Bypass -File .\tools\restore-test.ps1

# Hướng dẫn chạy issue-vps-cert.ps1 (Cấp chứng chỉ mới cho VPS)
    .\tools\issue-vps-cert.ps1 -Ip 160.250.5.157
# Chép lên VPS bằng scp
    scp pki\vps\server.crt pki\vps\server.key episense:~/episense/mosquitto/certs/

# Xem dữ liệu gửi lên
    curl -N -s --max-time 10 http://127.0.0.1:8000/api/v1/stream

# Tạo người dùng
    bash tools/add-user.sh <tên_đăng_nhập_bạn_chọn> admin
    docker compose exec db psql -U episense -d episense -c "SELECT username, role, left(password_hash, 9) AS hash_prefix FROM app_users;"

# Kiểm tra và xóa người dùng
    docker compose exec db psql -U episense -d episense -c "SELECT username, role, created_at FROM app_users;"
    docker compose exec db psql -U episense -d episense -c "DELETE FROM app_users WHERE username = 'xem01';"
    
#  Chạy web trên Windows
    docker run --rm -it -v "${PWD}/web:/app" -w /app -p 4321:4321 node:lts-slim npm run dev -- --host

# Thêm thiết bị mới
    bash tools/add-device.sh tên-thiết-bị
# Cấp lại mật khẩu cho thiết bị đã có
    RESET=1 bash tools/add-device.sh tên-thiết-bị

# Theo dõi log
    docker compose logs -f alerter2
# Chạy script Test
    OFFLINE_AFTER_S=30 SENSOR_BAD_S=15 SENSOR_OK_S=10 docker compose up -d alerter2
    bash tools/test-health.sh
# Xem lại trong DB
    docker compose exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "DELETE FROM air_alert_events WHERE device_id='"'"'test-01'"'"'; DELETE FROM telemetry WHERE device_id='"'"'test-01'"'"'; DELETE FROM devices WHERE device_id='"'"'test-01'"'"';"'

# Chuyển file với PSCP
    pscp -i "C:\đường\dẫn\khóa.ppk" -P 22 D:\episense-backups\episense-20261201-075716.dump <USER>@35.212.192.159:episense/backups/

# Xem  các divice đã được tạo
    docker compose exec mosquitto cut -d: -f1 /mosquitto/config/passwd | grep -E '^(dev|node|robot)'
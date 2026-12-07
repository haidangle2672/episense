# Smoke test: chạy mọi câu SQL đọc dữ liệu của API trên DB thật (chỉ đọc, role api_ro).
# Chạy trong container api đang chạy:
#   PowerShell: Get-Content -Raw api/test_sql.py | docker compose exec -T api python -
#   bash:       docker compose exec -T api python - < api/test_sql.py
import asyncio

from app import main


async def run():
    await main.pool.open()
    try:
        await main.devices(include_retired=True)
        await main.overview()
        await main.config_rules()
        await main.telemetry(device_id="node-01", hours=1, bucket_s=60)
        await main.air_alerts(device_id=None, hours=1, limit=1)
        await main.air_alerts(device_id="node-01", hours=720, limit=100)
        await main.alerts(device_id=None, limit=1)
        try:
            await main.latest(device_id="node-01")
        except main.HTTPException:
            pass  # DB chưa có số đo của node-01: câu SQL vẫn chạy được
        print("SQL OK")
    finally:
        await main.pool.close()


asyncio.run(run())

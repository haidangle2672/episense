# Smoke test: chạy mọi câu SQL đọc dữ liệu của API trên DB thật (không ghi gì), và thử đăng nhập DB bằng api_rw.
# Chạy trong container api đang chạy:
#   PowerShell: Get-Content -Raw api/test_sql.py | docker compose exec -T api python -
#   bash:       docker compose exec -T api python - < api/test_sql.py
import asyncio

from datetime import datetime, timedelta, timezone

from app import admin, chat_tools, heatmap, main, patrol


async def run():
    await main.pool.open()
    await main.rw_pool.open()
    try:
        await main.devices(include_retired=True)
        await main.overview()
        await main.config_rules()
        await main.telemetry(device_id="node-01", hours=1, bucket_s=60)
        await main.air_alerts(device_id=None, hours=1, limit=1)
        await main.air_alerts(device_id="node-01", hours=720, limit=100)
        try:
            await main.latest(device_id="node-01")
        except main.HTTPException:
            pass  # DB chưa có số đo của node-01: câu SQL vẫn chạy được
        await patrol.patrols(device_id=None, limit=1)
        await patrol.patrols(device_id="robot-01", limit=1)
        try:
            await patrol.patrol(device_id="robot-01", run_id="none")
        except main.HTTPException:
            pass
        now = datetime.now(timezone.utc)
        await heatmap.by_waypoint([], "none", now - timedelta(days=1), now, None, None)
        await heatmap.by_waypoint([{"name": "a", "x": 0, "y": 1.5}], "none", now - timedelta(days=1), now, "run", "model")
        await heatmap.runs(map_id="none")
        for name, args in (("get_overview", {}), ("get_history", {"device_id": "node-01", "hours": 168}),
                           ("list_alerts", {}), ("get_thresholds", {}), ("list_patrols", {"limit": 3})):
            await chat_tools.run_tool(name, args)  # tool chatbot: cùng câu SQL, qua api_ro
        await admin.list_users()
        await admin.list_rules()
        await admin.list_audit(limit=1)
        await main.query("SELECT session_version FROM app_users LIMIT 1", ())
        async with main.rw_pool.connection(timeout=5) as conn:
            await conn.execute("SELECT 1 FROM app_users LIMIT 1")
        print("SQL OK")
    finally:
        await main.pool.close()
        await main.rw_pool.close()


asyncio.run(run())

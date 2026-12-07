# api/test_realtime.py — chạy: python api/test_realtime.py
import asyncio
import json
import unittest

from app import realtime


def parse(msg):
    event, data = msg.strip().split("\n")
    return event.removeprefix("event: "), json.loads(data.removeprefix("data: "))


class PollLoop(unittest.IsolatedAsyncioTestCase):
    async def test_events(self):
        async def query(sql, params):
            if "FROM telemetry" in sql:
                return [dict(device_id="node-01", site="home", time="t0", last_seen="t1", temp_c=30.0,
                             hum_pct=60.0, aqi=4, tvoc_ppb=900, eco2_ppm=1100, ens_valid=1, sens=3)]
            if "device_status" in sql:
                return []
            if "max(id)" in sql:
                return [{"m": 5}]
            if "air_alert_events" in sql and params == (5,):
                return [dict(id=6, time="t2", device_id="node-01", type="warn", kind="open")]
            return []

        realtime.INTERVAL_S = 0
        hub = realtime.Hub()
        q = hub.subscribe()
        task = asyncio.create_task(realtime.poll_loop(query, hub))
        got = [parse(await asyncio.wait_for(q.get(), 1)) for _ in range(2)]
        await asyncio.sleep(0.01)  # thêm vài vòng: không được phát lại
        task.cancel()

        self.assertTrue(q.empty())
        (e1, tele), (e2, alert) = got
        self.assertEqual((e1, e2), ("telemetry", "air_alert"))
        self.assertEqual((tele["aqi"], tele["worst_level"], tele["temp_c"]), (None, None, 30.0))
        self.assertEqual((tele["device_id"], tele["last_seen"]), ("node-01", "t1"))
        self.assertEqual((alert["id"], alert["type"], alert["kind"]), (6, "warn", "open"))


if __name__ == "__main__":
    unittest.main()

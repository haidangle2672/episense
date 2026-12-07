# api/test_levels.py — chạy: python api/test_levels.py
import sys
import unittest
from pathlib import Path

from app import levels  # phải đứng trước: alerter2/app.py sẽ che mất package app/

sys.path.append(str(Path(__file__).resolve().parent.parent / "alerter2"))
import rules  # nguồn sự thật của thang bậc


def row(**kw):
    base = dict(device_id="node-01", display_name="Phòng 1", kind="fixed", site="home", state="online",
                last_seen="t1", maintenance_until=None, time="t0", temp_c=30.0, hum_pct=60.0,
                aqi=2, tvoc_ppb=180, eco2_ppm=850, ens_valid=0, sens=3)
    return {**base, **kw}


class LevelsMatchAlerter(unittest.TestCase):
    def test_edges(self):
        self.assertEqual(levels.EDGES, rules.EDGES)
        self.assertEqual(levels.LEVEL_NAME, rules.LEVEL_NAME)
        self.assertEqual(set(levels.ENS_METRICS), set(rules.METRICS))

    def test_level_of(self):
        values = {m: [0] + [e + d for e in edges for d in (-1, 0, 1)] for m, edges in rules.EDGES.items()}
        values["aqi"] = range(0, 7)
        for metric, xs in values.items():
            for x in xs:
                self.assertEqual(levels.level_of(metric, x), rules.level_of(metric, x), (metric, x))


class Overview(unittest.TestCase):
    def test_valid_reading(self):
        r = levels.build_reading(row())
        self.assertEqual(r["levels"], {"aqi": 2, "tvoc_ppb": 2, "eco2_ppm": 3})
        self.assertEqual(r["worst_level"], 3)

    def test_ens_not_valid_hides_values(self):
        for valid in (1, 2, 3, None):
            r = levels.build_reading(row(ens_valid=valid))
            self.assertEqual([r[m] for m in levels.ENS_METRICS], [None] * 3, valid)
            self.assertIsNone(r["worst_level"])
            self.assertEqual(r["temp_c"], 30.0)

    def test_missing_metric(self):
        r = levels.build_reading(row(tvoc_ppb=None))
        self.assertIsNone(r["levels"]["tvoc_ppb"])
        self.assertEqual(r["worst_level"], 3)

    def test_never_seen_and_alerts_per_device(self):
        devs = [row(), row(device_id="node-02", time=None)]
        alerts = [{"device_id": "node-02", "type": "offline", "opened_at": "t2"}]
        a, b = levels.build_overview(devs, alerts)
        self.assertEqual(a["open_alerts"], [])
        self.assertIsNone(b["reading"])
        self.assertEqual(b["open_alerts"], [{"type": "offline", "opened_at": "t2"}])


if __name__ == "__main__":
    unittest.main()

import unittest

from messages import close_text, open_text
from rules import MAX_GAP_S, Rule, RuleEngine, level_of

DEFAULT = [
    Rule(1, "*", "aqi", "warn", 4, 4, 120, 300),
    Rule(2, "*", "aqi", "critical", 5, 5, 60, 300),
    Rule(3, "*", "tvoc_ppb", "warn", 650, 550, 120, 300),
    Rule(4, "*", "tvoc_ppb", "critical", 2200, 1900, 60, 300),
    Rule(5, "*", "eco2_ppm", "warn", 1000, 900, 120, 300),
    Rule(6, "*", "eco2_ppm", "critical", 1500, 1350, 60, 300),
]


def sample(tvoc=100, eco2=500, aqi=1, valid=0):
    return {"tvoc_ppb": tvoc, "eco2_ppm": eco2, "aqi": aqi, "ens_valid": valid}


def feed(engine, dev, start, seconds, step=15, **kw):
    """Cấp mẫu đều đặn từ `start` tới `start + seconds`; trả về (danh sách sự kiện, thời điểm cuối)."""
    events, t = [], start
    while t <= start + seconds:
        for ev in engine.evaluate(dev, sample(**kw), t):
            events.append((t, ev))
        t += step
    return events, t - step


def new_engine(rules=DEFAULT, cooldown=600):
    e = RuleEngine(notify_cooldown_s=cooldown)
    e.set_rules(rules)
    return e


class LevelTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(level_of("tvoc_ppb", 0), 1)
        self.assertEqual(level_of("tvoc_ppb", 64), 1)
        self.assertEqual(level_of("tvoc_ppb", 65), 2)
        self.assertEqual(level_of("tvoc_ppb", 650), 4)
        self.assertEqual(level_of("tvoc_ppb", 2200), 5)
        self.assertEqual(level_of("eco2_ppm", 450), 1)
        self.assertEqual(level_of("eco2_ppm", 999), 3)
        self.assertEqual(level_of("eco2_ppm", 1000), 4)
        self.assertEqual(level_of("eco2_ppm", 1500), 5)
        self.assertEqual(level_of("aqi", 3), 3)
        self.assertEqual(level_of("aqi", 9), 5)


class OpenTests(unittest.TestCase):
    def test_below_threshold_no_event(self):
        ev, _ = feed(new_engine(), "n1", 0, 3600)
        self.assertEqual(ev, [])

    def test_opens_only_after_persistence(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 105, tvoc=700)
        self.assertEqual(ev, [])  # mới 105 giây
        out = e.evaluate("n1", sample(tvoc=700), 120)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].kind, "open")
        self.assertEqual(out[0].severity, "warn")
        self.assertTrue(out[0].notify)
        self.assertEqual(out[0].metrics, {"tvoc_ppb": 700.0})

    def test_short_spike_does_not_open(self):
        e = new_engine()
        ev1, t = feed(e, "n1", 0, 60, tvoc=900)
        ev2, _ = feed(e, "n1", t + 15, 600, tvoc=100)
        self.assertEqual(ev1 + ev2, [])

    def test_two_metrics_reported_together(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 120, tvoc=800, eco2=1200, aqi=4)
        self.assertEqual(len(ev), 1)
        self.assertEqual(set(ev[0][1].metrics), {"tvoc_ppb", "eco2_ppm", "aqi"})

    def test_aqi_rule(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 120, aqi=4)
        self.assertEqual([x[1].severity for x in ev], ["warn"])

    def test_invalid_data_ignored(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 3600, tvoc=5000, eco2=3000, aqi=5, valid=1)
        self.assertEqual(ev, [])
        ev, _ = feed(e, "n1", 4000, 100, tvoc=5000, valid=3)
        self.assertEqual(ev, [])

    def test_null_values_ignored(self):
        e = new_engine()
        out = []
        for t in range(0, 300, 15):
            out += e.evaluate("n1", {"tvoc_ppb": None, "eco2_ppm": None, "aqi": None, "ens_valid": 0}, t)
        self.assertEqual(out, [])

    def test_gap_resets_persistence(self):
        e = new_engine()
        e.evaluate("n1", sample(tvoc=900), 0)
        self.assertEqual(e.evaluate("n1", sample(tvoc=900), 60), [])
        # mất dữ liệu 200 giây rồi vượt ngưỡng trở lại: phải đếm lại từ đầu
        self.assertEqual(e.evaluate("n1", sample(tvoc=900), 260), [])
        self.assertEqual(e.evaluate("n1", sample(tvoc=900), 260 + 119), [])
        self.assertEqual(len(e.evaluate("n1", sample(tvoc=900), 260 + 120)), 1)
        self.assertGreater(260 - 60, MAX_GAP_S)

    def test_devices_are_independent(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 120, tvoc=900)
        self.assertEqual(len(ev), 1)
        ev2, _ = feed(e, "n2", 0, 120, tvoc=100)
        self.assertEqual(ev2, [])

    def test_device_override(self):
        rules = DEFAULT + [Rule(9, "robot-01", "tvoc_ppb", "warn", 650, 550, 10, 10)]
        e = new_engine(rules)
        out = []
        for t in (0, 5, 10):
            out += e.evaluate("robot-01", sample(tvoc=900), t)
        self.assertEqual(len(out), 1)
        out = []
        for t in (0, 5, 10):  # thiết bị khác vẫn dùng quy tắc toàn cục (120 giây)
            out += e.evaluate("n1", sample(tvoc=900), t)
        self.assertEqual(out, [])


class CloseTests(unittest.TestCase):
    def open_warn(self, e, dev="n1", tvoc=800):
        ev, t = feed(e, dev, 0, 120, tvoc=tvoc)
        self.assertEqual(len(ev), 1)
        return t

    def test_hysteresis_keeps_alert_open(self):
        e = new_engine()
        t = self.open_warn(e)
        ev, _ = feed(e, "n1", t + 15, 1800, tvoc=600)  # giữa 550 và 650
        self.assertEqual(ev, [])
        self.assertTrue(e.is_open("n1", "warn"))

    def test_closes_after_clear_period(self):
        e = new_engine()
        t = self.open_warn(e)
        ev, _ = feed(e, "n1", t + 15, 300, tvoc=100, eco2=500)
        self.assertEqual(len(ev), 1)
        close = ev[0][1]
        self.assertEqual(close.kind, "close")
        self.assertTrue(close.notify)
        self.assertIsNotNone(close.detail["duration_s"])
        self.assertFalse(e.is_open("n1", "warn"))

    def test_not_closed_if_one_metric_still_high(self):
        e = new_engine()
        t = self.open_warn(e, tvoc=800)
        ev, _ = feed(e, "n1", t + 15, 900, tvoc=100, eco2=1100)  # eCO2 vẫn cao
        kinds = [x[1].kind for x in ev]
        self.assertNotIn("close", kinds)

    def test_closing_timer_restarts_if_value_rises(self):
        e = new_engine()
        t = self.open_warn(e)
        feed(e, "n1", t + 15, 150, tvoc=100)  # sạch 150 giây
        ev, _ = feed(e, "n1", t + 200, 0, tvoc=600)  # nhích lên vùng đệm: bộ đếm sạch hủy
        self.assertEqual(ev, [])
        ev, _ = feed(e, "n1", t + 230, 285, tvoc=100)  # sạch trở lại, chưa đủ 300 giây
        self.assertEqual(ev, [])

    def test_restore_open_then_close(self):
        e = new_engine()
        e.restore_open("n1", "warn", opened_at=0)
        self.assertTrue(e.is_open("n1", "warn"))
        ev, _ = feed(e, "n1", 1000, 300, tvoc=100)
        self.assertEqual([x[1].kind for x in ev], ["close"])
        self.assertTrue(ev[0][1].notify)  # đã khôi phục với notified=True


class NotifyTests(unittest.TestCase):
    def test_critical_suppresses_warn_notification(self):
        e = new_engine()
        ev, _ = feed(e, "n1", 0, 120, tvoc=3000, eco2=2000, aqi=5)
        by_sev = {x[1].severity: x[1] for x in ev}
        self.assertEqual(set(by_sev), {"warn", "critical"})
        self.assertTrue(by_sev["critical"].notify)
        self.assertFalse(by_sev["warn"].notify)

    def test_cooldown_suppresses_renotify(self):
        e = new_engine(cooldown=600)
        ev, t = feed(e, "n1", 0, 120, tvoc=800)
        self.assertTrue(ev[0][1].notify)
        ev, t = feed(e, "n1", t + 15, 300, tvoc=100)
        self.assertEqual(ev[0][1].kind, "close")
        close_at = ev[0][0]
        # mở lại ngay sau khi đóng: vẫn ghi sự kiện nhưng không gửi tin
        ev, t = feed(e, "n1", t + 15, 120, tvoc=800)
        self.assertEqual(ev[0][1].kind, "open")
        self.assertFalse(ev[0][1].notify)
        # đóng và mở lại sau khi hết thời gian chờ: gửi tin
        ev, t = feed(e, "n1", t + 15, 300, tvoc=100)
        self.assertEqual(ev[0][1].kind, "close")
        self.assertFalse(ev[0][1].notify)  # lần mở trước không gửi nên không gửi tin đóng
        close2_at = ev[0][0]
        self.assertGreater(close2_at, close_at)
        ev, _ = feed(e, "n1", close2_at + 700, 120, tvoc=800)
        self.assertEqual(ev[0][1].kind, "open")
        self.assertTrue(ev[0][1].notify)

    def test_rule_with_notify_false(self):
        rules = [Rule(1, "*", "tvoc_ppb", "warn", 650, 550, 10, 10, notify=False)]
        e = new_engine(rules)
        out = []
        for t in (0, 5, 10):
            out += e.evaluate("n1", sample(tvoc=900), t)
        self.assertEqual(len(out), 1)
        self.assertFalse(out[0].notify)


class MessageTests(unittest.TestCase):
    def test_texts(self):
        txt = open_text("Phòng 1", "warn", {"tvoc_ppb": 812.0, "eco2_ppm": 1180.0}, "09:12:05 04/12/2026")
        self.assertIn("[Phòng 1]", txt)
        self.assertIn("Chú ý", txt)
        self.assertIn("TVOC 812 ppb (bậc 4: Kém)", txt)
        crit = open_text("Phòng 2", "critical", {"tvoc_ppb": 2500.0}, "09:12:05 04/12/2026")
        self.assertIn("không lành mạnh", crit)
        closed = close_text("Phòng 1", "warn", {"tvoc_ppb": 210.0, "eco2_ppm": 780.0}, 2040, "09:46:00 04/12/2026")
        self.assertIn("34 phút", closed)
        self.assertIn("TVOC 210 ppb", closed)


if __name__ == "__main__":
    unittest.main()

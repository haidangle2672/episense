import unittest

from health import HealthEngine, sensor_problems
from messages import render

GOOD = {"sens": 3, "ens_valid": 0}
NO_ENS = {"sens": 1, "ens_valid": 3}


def engine(after_s=180, notify=True, **kw):
    e = HealthEngine(cooldown_s=600, sensor_bad_s=300, sensor_ok_s=120, **kw)
    e.track("n1", after_s, notify, now=0)
    return e


def kinds(events):
    return [(ev.kind, ev.severity, ev.notify) for ev in events]


class SensorProblemTests(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(sensor_problems(GOOD), [])

    def test_warmup_is_not_a_fault(self):
        self.assertEqual(sensor_problems({"sens": 3, "ens_valid": 1}), [])
        self.assertEqual(sensor_problems({"sens": 3, "ens_valid": 2}), [])

    def test_missing_sensors(self):
        self.assertEqual(len(sensor_problems({"sens": 1, "ens_valid": 0})), 1)
        self.assertIn("ENS160", sensor_problems(NO_ENS)[0])
        self.assertEqual(len(sensor_problems({"sens": 0, "ens_valid": 0})), 2)

    def test_invalid_data_with_sensor_present(self):
        self.assertEqual(sensor_problems({"sens": 3, "ens_valid": 3}), ["ENS160 báo dữ liệu không hợp lệ"])

    def test_missing_fields_are_ignored(self):
        self.assertEqual(sensor_problems({}), [])


class OfflineTests(unittest.TestCase):
    def test_no_alert_while_reporting(self):
        e = engine()
        for t in range(15, 1000, 15):
            self.assertEqual(e.on_sample("n1", GOOD, t), [])
            self.assertEqual(e.tick(t), [])

    def test_offline_after_threshold(self):
        e = engine(after_s=180)
        e.on_sample("n1", GOOD, 100)
        self.assertEqual(e.tick(279), [])
        out = e.tick(280)
        self.assertEqual(kinds(out), [("open", "offline", True)])
        self.assertEqual(out[0].detail["silent_s"], 180)
        self.assertEqual(e.tick(900), [])  # không lặp lại

    def test_back_online_closes(self):
        e = engine()
        e.on_sample("n1", GOOD, 100)
        e.tick(300)
        out = e.on_sample("n1", GOOD, 400)
        self.assertEqual(kinds(out), [("close", "offline", True)])
        self.assertEqual(out[0].detail["duration_s"], 300)  # tính từ lần cuối thấy dữ liệu (100)

    def test_never_reporting_device_alerts_after_grace(self):
        e = engine(after_s=180)  # track lúc now=0, chưa từng gửi gì
        self.assertEqual(e.tick(179), [])
        self.assertEqual(kinds(e.tick(180)), [("open", "offline", True)])

    def test_unknown_device_ignored(self):
        e = engine()
        self.assertEqual(e.on_sample("lạ", NO_ENS, 1000), [])

    def test_notify_false_still_logs_event(self):
        e = engine(notify=False)
        self.assertEqual(kinds(e.tick(200)), [("open", "offline", False)])
        self.assertEqual(kinds(e.on_sample("n1", GOOD, 300)), [("close", "offline", False)])

    def test_cooldown_suppresses_flapping(self):
        e = engine(after_s=60)
        self.assertEqual(kinds(e.tick(60)), [("open", "offline", True)])
        self.assertEqual(kinds(e.on_sample("n1", GOOD, 100)), [("close", "offline", True)])
        out = e.tick(200)  # mất lại sau 100 s < cooldown 600 s
        self.assertEqual(kinds(out), [("open", "offline", False)])
        self.assertEqual(kinds(e.on_sample("n1", GOOD, 210)), [("close", "offline", False)])
        # mất lại sau khi hết cooldown: báo
        self.assertEqual(kinds(e.tick(210 + 600 + 60)), [("open", "offline", True)])

    def test_touch_prevents_offline_during_maintenance(self):
        e = engine(after_s=60)
        for t in range(10, 600, 10):
            e.touch("n1", t)
            self.assertEqual(e.tick(t), [])
        self.assertEqual(kinds(e.tick(600 + 60)), [("open", "offline", True)])

    def test_restore_open_offline(self):
        e = engine()
        e.restore_open("n1", "offline", opened_at=0, notified=True)
        self.assertEqual(e.tick(5000), [])  # đã mở sẵn, không mở lại
        self.assertEqual(kinds(e.on_sample("n1", GOOD, 6000)), [("close", "offline", True)])


class SensorFaultTests(unittest.TestCase):
    def feed(self, e, sample, start, end, step=15):
        out = []
        for t in range(start, end + 1, step):
            out += [(t, ev) for ev in e.on_sample("n1", sample, t)]
        return out

    def test_opens_after_persistence(self):
        e = engine()
        out = self.feed(e, NO_ENS, 0, 285)
        self.assertEqual(out, [])
        out = self.feed(e, NO_ENS, 300, 300)
        self.assertEqual(kinds([x[1] for x in out]), [("open", "sensor", True)])
        self.assertIn("ENS160", out[0][1].detail["problems"][0])

    def test_short_glitch_is_ignored(self):
        e = engine()
        self.assertEqual(self.feed(e, NO_ENS, 0, 120), [])
        self.assertEqual(self.feed(e, GOOD, 135, 1000), [])

    def test_closes_after_recovery_period(self):
        e = engine()
        self.feed(e, NO_ENS, 0, 300)
        self.assertTrue(e.is_open("n1", "sensor"))
        out = self.feed(e, GOOD, 315, 315 + 105)
        self.assertEqual(out, [])
        out = self.feed(e, GOOD, 315 + 120, 315 + 120)
        self.assertEqual(kinds([x[1] for x in out]), [("close", "sensor", True)])

    def test_flapping_sensor_does_not_close_early(self):
        e = engine()
        self.feed(e, NO_ENS, 0, 300)
        self.feed(e, GOOD, 315, 400)  # tốt 85 s
        self.assertEqual(self.feed(e, NO_ENS, 415, 430), [])  # lỗi lại: hủy bộ đếm hồi phục
        self.assertTrue(e.is_open("n1", "sensor"))
        self.assertEqual(self.feed(e, GOOD, 445, 445 + 105), [])  # phải đủ 120 s kể từ lần tốt mới

    def test_offline_mute_does_not_mute_sensor_fault(self):  # robot-01: tắt báo offline, lỗi cảm biến vẫn báo
        out = self.feed(engine(notify=False), NO_ENS, 0, 300)
        self.assertEqual(kinds([x[1] for x in out]), [("open", "sensor", True)])

    def test_gap_restarts_persistence(self):  # hai mẫu lỗi cách nhau 1 giờ không phải lỗi liên tục
        e = engine()
        self.feed(e, NO_ENS, 0, 0)
        self.assertEqual(self.feed(e, NO_ENS, 3600, 3600), [])

    def test_warmup_never_alerts(self):
        e = engine()
        self.assertEqual(self.feed(e, {"sens": 3, "ens_valid": 1}, 0, 5000), [])


class RenderTests(unittest.TestCase):
    def test_texts(self):
        e = engine(after_s=180)
        ev = e.tick(200)[0]
        self.assertIn("Mất kết nối", render(ev, "Phòng 1", "10:00:00 04/12/2026"))
        self.assertIn("3 phút", render(ev, "Phòng 1", "t"))
        cl = e.on_sample("n1", GOOD, 500)[0]
        self.assertIn("Đã kết nối lại", render(cl, "Phòng 1", "t"))


if __name__ == "__main__":
    unittest.main()

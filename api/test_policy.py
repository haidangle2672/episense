# Chạy: python api/test_policy.py
import unittest

from app.policy import allowed, rule_error

RULE = {"metric": "eco2_ppm", "open_at": 1000, "clear_below": 900, "open_for_s": 120, "close_for_s": 300}


class Perms(unittest.TestCase):
    def test_matrix(self):
        perms = ("rules:write", "users:manage", "audit:read")
        got = {role: [allowed(role, p) for p in perms] for role in ("viewer", "operator", "admin", "root", None)}
        self.assertEqual(got, {
            "viewer": [False, False, False],
            "operator": [True, False, False],
            "admin": [True, True, True],
            "root": [False, False, False],  # role lạ: cấm hết
            None: [False, False, False],
        })


class Rules(unittest.TestCase):
    def check(self, **change):
        return rule_error({**RULE, **change})

    def test_valid(self):
        self.assertIsNone(self.check())
        self.assertIsNone(self.check(metric="aqi", open_at=4, clear_below=4))

    def test_invalid(self):
        for change in (
            {"clear_below": 1001},                      # mất hysteresis
            {"clear_below": 400},                       # không bao giờ đóng được
            {"open_at": 70000},
            {"open_at": float("nan")},
            {"open_for_s": 0},                          # mất debounce
            {"close_for_s": 7200},
            {"metric": "aqi", "open_at": 4.5, "clear_below": 4},
            {"metric": "aqi", "open_at": 6, "clear_below": 4},
        ):
            with self.subTest(change):
                self.assertIsNotNone(self.check(**change))


if __name__ == "__main__":
    unittest.main()

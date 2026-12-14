"""Sức khỏe thiết bị: mất kết nối (offline) và lỗi cảm biến (sensor).

Logic thuần như rules.py: không I/O, `now` truyền từ ngoài. Chỉ theo dõi thiết bị đã được `track()`
(tức là có trong bảng devices); dữ liệu từ thiết bị lạ bị bỏ qua để thiết bị thử không gây cảnh báo ma.
"""
from rules import MAX_GAP_S, Event

OFFLINE = "offline"
SENSOR = "sensor"
SENSOR_BITS = {1: "AHT21 (nhiệt độ/độ ẩm)", 2: "ENS160 (chất lượng không khí)"}


def sensor_problems(sample):
    """Danh sách mô tả lỗi cảm biến trong một mẫu (rỗng = ổn)."""
    out = []
    sens = sample.get("sens")
    missing_ens = False
    if type(sens) is int:
        for bit, name in SENSOR_BITS.items():
            if not sens & bit:
                out.append(f"không thấy {name}")
                missing_ens = missing_ens or bit == 2
    # ens_valid: 1 = warm-up, 2 = lần chạy đầu: bình thường. Chỉ 3 mới là lỗi.
    if sample.get("ens_valid") == 3 and not missing_ens:
        out.append("ENS160 báo dữ liệu không hợp lệ")
    return out


class _Alert:
    def __init__(self):
        self.open = False
        self.opened_at = None
        self.since = None  # mốc bắt đầu sự cố thật (offline: lần cuối nhận được dữ liệu)
        self.notified = False
        self.last_close_at = None


class _Dev:
    def __init__(self, now, after_s, notify):
        self.last_seen = now
        self.after_s = after_s
        self.notify = notify  # chỉ áp cho cảnh báo offline; lỗi cảm biến luôn báo
        self.bad_since = None
        self.ok_since = None


class HealthEngine:
    def __init__(self, cooldown_s=600, sensor_bad_s=300, sensor_ok_s=120):
        self.cooldown = cooldown_s
        self.sensor_bad_s = sensor_bad_s
        self.sensor_ok_s = sensor_ok_s
        self.dev = {}
        self.alerts = {}

    # --- quản lý danh sách thiết bị ---
    def track(self, device_id, after_s, notify, now):
        d = self.dev.get(device_id)
        if d is None:
            self.dev[device_id] = _Dev(now, after_s, notify)  # thời gian ân hạn tính từ lúc bắt đầu theo dõi
        else:
            d.after_s, d.notify = after_s, notify

    def forget(self, device_id):
        self.dev.pop(device_id, None)

    def touch(self, device_id, now):
        """Thiết bị đang bảo trì: coi như vừa thấy để không báo offline."""
        d = self.dev.get(device_id)
        if d is not None:
            d.last_seen = now

    def restore_open(self, device_id, category, opened_at, notified=True):
        a = self._alert(device_id, category)
        a.open, a.opened_at, a.notified = True, opened_at, notified

    def is_open(self, device_id, category):
        a = self.alerts.get((device_id, category))
        return bool(a and a.open)

    # --- nội bộ ---
    def _alert(self, device_id, category):
        return self.alerts.setdefault((device_id, category), _Alert())

    def _open(self, device_id, category, a, now, detail, wants_notify, since=None):
        a.open, a.opened_at, a.since = True, now, since
        last = a.last_close_at
        a.notified = bool(wants_notify and (last is None or now - last >= self.cooldown))
        return Event("open", device_id, category, a.notified, {}, dict(detail, severity=category))

    def _close(self, device_id, category, a, now):
        start = a.since if a.since is not None else a.opened_at
        duration = round(now - start) if start is not None else None
        notify = a.notified
        a.open, a.notified, a.last_close_at = False, False, now
        return Event("close", device_id, category, notify, {}, {"severity": category, "duration_s": duration})

    # --- đầu vào ---
    def on_sample(self, device_id, sample, now):
        d = self.dev.get(device_id)
        if d is None:
            return []
        if now - d.last_seen > MAX_GAP_S:  # im lặng lâu (robot tắt rồi bật lại): đếm thời gian duy trì từ đầu
            d.bad_since = d.ok_since = None
        d.last_seen = now
        events = []
        off = self._alert(device_id, OFFLINE)
        if off.open:
            events.append(self._close(device_id, OFFLINE, off, now))

        problems = sensor_problems(sample)
        st = self._alert(device_id, SENSOR)
        if problems:
            d.ok_since = None
            if d.bad_since is None:
                d.bad_since = now
            if not st.open and now - d.bad_since >= self.sensor_bad_s:
                events.append(self._open(device_id, SENSOR, st, now, {"problems": problems}, True, since=d.bad_since))
        else:
            d.bad_since = None
            if d.ok_since is None:
                d.ok_since = now
            if st.open and now - d.ok_since >= self.sensor_ok_s:
                events.append(self._close(device_id, SENSOR, st, now))
        return events

    def tick(self, now):
        """Gọi định kỳ: phát hiện thiết bị im lặng quá lâu."""
        events = []
        for device_id, d in self.dev.items():
            off = self._alert(device_id, OFFLINE)
            if not off.open and now - d.last_seen >= d.after_s:
                detail = {"silent_s": round(now - d.last_seen), "last_seen_ts": d.last_seen}
                events.append(self._open(device_id, OFFLINE, off, now, detail, d.notify, since=d.last_seen))
        return events

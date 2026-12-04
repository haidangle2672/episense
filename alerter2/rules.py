"""Bộ quy tắc cảnh báo chất lượng không khí.

Logic thuần: không đọc DB, không gửi tin. `now` được truyền từ bên ngoài nên kiểm thử và phát lại
dữ liệu cũ được. Mỗi thiết bị có hai trạng thái độc lập: "warn" (Chú ý, bậc 4) và "critical"
(Nguy hại, bậc 5).
"""
from dataclasses import dataclass

METRICS = ("aqi", "tvoc_ppb", "eco2_ppm")
SEVERITIES = ("warn", "critical")
MAX_GAP_S = 120  # mất số đo lâu hơn mức này thì tính lại thời gian duy trì từ đầu

# Cận dưới của bậc 2, 3, 4, 5 theo bảng UBA (TVOC, ppb) và bảng eCO2 của ENS160 (ppm)
EDGES = {
    "tvoc_ppb": (65, 220, 650, 2200),
    "eco2_ppm": (600, 800, 1000, 1500),
}
LEVEL_NAME = {1: "Rất tốt", 2: "Tốt", 3: "Trung bình", 4: "Kém", 5: "Không lành mạnh"}


def level_of(metric, value):
    """Quy một giá trị về bậc 1..5. Giá trị đúng bằng cận dưới thuộc bậc cao hơn (>=)."""
    if metric == "aqi":
        return max(1, min(5, int(value)))
    return 1 + sum(1 for edge in EDGES[metric] if value >= edge)


@dataclass(frozen=True)
class Rule:
    id: int
    scope: str  # "*" (toàn cục) hoặc device_id (ghi đè riêng cho thiết bị đó)
    metric: str
    severity: str
    open_at: float  # mở khi giá trị >= open_at
    clear_below: float  # coi là "sạch" khi giá trị < clear_below
    open_for_s: float  # phải vượt ngưỡng liên tục ngần này giây mới mở
    close_for_s: float  # phải sạch liên tục ngần này giây mới đóng
    notify: bool = True


@dataclass
class Event:
    kind: str  # "open" | "close"
    device_id: str
    severity: str
    notify: bool
    metrics: dict
    detail: dict


class _Track:
    """Theo dõi một chỉ số của một thiết bị theo một quy tắc."""

    def __init__(self):
        self.hot_since = None
        self.clear_since = None
        self.last_seen = None
        self.value = None


class _Sev:
    """Trạng thái cảnh báo của một thiết bị theo một mức."""

    def __init__(self):
        self.open = False
        self.opened_at = None
        self.notified = False
        self.last_close_at = None


class RuleEngine:
    def __init__(self, notify_cooldown_s=600):
        self.cooldown = notify_cooldown_s
        self.rules = []
        self._tracks = {}  # (device_id, metric, severity) -> _Track
        self._sev = {}  # (device_id, severity) -> _Sev

    def set_rules(self, rules):
        self.rules = list(rules)

    def restore_open(self, device_id, severity, opened_at, notified=True):
        """Khôi phục một cảnh báo đang mở từ trước khi khởi động lại."""
        s = self._sev_state(device_id, severity)
        s.open, s.opened_at, s.notified = True, opened_at, notified

    def is_open(self, device_id, severity):
        s = self._sev.get((device_id, severity))
        return bool(s and s.open)

    def _sev_state(self, device_id, severity):
        return self._sev.setdefault((device_id, severity), _Sev())

    def _track(self, device_id, metric, severity):
        return self._tracks.setdefault((device_id, metric, severity), _Track())

    def _effective(self, device_id):
        """Quy tắc áp dụng cho một thiết bị: quy tắc riêng ghi đè quy tắc toàn cục."""
        eff = {}
        for r in self.rules:
            if r.scope == "*":
                eff[(r.metric, r.severity)] = r
        for r in self.rules:
            if r.scope == device_id:
                eff[(r.metric, r.severity)] = r
        return eff

    def evaluate(self, device_id, sample, now):
        """Xử lý một mẫu đo. `sample` có aqi, tvoc_ppb, eco2_ppm, ens_valid (giá trị có thể thiếu hoặc None).

        Trả về danh sách Event (rỗng nếu không có gì thay đổi).
        """
        if sample.get("ens_valid") != 0:
            return []  # cảm biến đang khởi động hoặc không hợp lệ: bỏ qua, không đổi trạng thái nào
        eff = self._effective(device_id)
        for (metric, sev), rule in eff.items():
            v = sample.get(metric)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue  # thiếu số đo của chỉ số này
            t = self._track(device_id, metric, sev)
            if t.last_seen is not None and now - t.last_seen > MAX_GAP_S:
                t.hot_since = t.clear_since = None
            t.last_seen, t.value = now, float(v)
            if v >= rule.open_at:
                if t.hot_since is None:
                    t.hot_since = now
                t.clear_since = None
            else:
                t.hot_since = None
                if v < rule.clear_below:
                    if t.clear_since is None:
                        t.clear_since = now
                else:
                    t.clear_since = None  # vùng đệm: chưa tính là vượt, cũng chưa tính là sạch
        events = []
        # critical đi trước để khi cả hai cùng mở, tin "Chú ý" bị nén lại
        for sev in ("critical", "warn"):
            ev = self._decide(device_id, sev, eff, now)
            if ev is not None:
                events.append(ev)
        return events

    def _may_notify(self, device_id, sev, now):
        if sev == "warn" and self.is_open(device_id, "critical"):
            return False  # đã báo Nguy hại, không báo thêm Chú ý
        last = self._sev_state(device_id, sev).last_close_at
        return last is None or now - last >= self.cooldown

    def _decide(self, device_id, sev, eff, now):
        st = self._sev_state(device_id, sev)
        pairs = []
        for (metric, s), rule in eff.items():
            if s != sev:
                continue
            t = self._tracks.get((device_id, metric, sev))
            if t is not None:
                pairs.append((rule, t))

        if not st.open:
            trig = [(r, t) for r, t in pairs if t.hot_since is not None and now - t.hot_since >= r.open_for_s]
            if not trig:
                return None
            st.open, st.opened_at = True, now
            wants = any(r.notify for r, _ in trig)
            st.notified = wants and self._may_notify(device_id, sev, now)
            metrics = {r.metric: t.value for r, t in trig}
            return Event(
                "open", device_id, sev, st.notified, metrics,
                {
                    "severity": sev,
                    "metrics": metrics,
                    "levels": {m: level_of(m, v) for m, v in metrics.items()},
                    "rules": [r.id for r, _ in trig],
                },
            )

        # Đang mở: chỉ đóng khi MỌI chỉ số có số đo gần đây đã sạch đủ lâu
        live = [(r, t) for r, t in pairs if t.last_seen is not None and now - t.last_seen <= MAX_GAP_S]
        if not live:
            return None
        if all(t.clear_since is not None and now - t.clear_since >= r.close_for_s for r, t in live):
            st.open = False
            st.last_close_at = now
            duration = round(now - st.opened_at) if st.opened_at is not None else None
            notify = st.notified
            st.notified = False
            metrics = {r.metric: t.value for r, t in live}
            return Event(
                "close", device_id, sev, notify, metrics,
                {"severity": sev, "metrics": metrics, "duration_s": duration},
            )
        return None

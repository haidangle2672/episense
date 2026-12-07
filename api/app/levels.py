# api/app/levels.py
"""Thang bậc 1..5 và dựng JSON cho /overview. Python thuần để test không cần FastAPI/DB."""

# Bản sao của alerter2/rules.py (image api không import được alerter2/); test_levels.py giữ hai bản khớp nhau
EDGES = {
    "tvoc_ppb": (65, 220, 650, 2200),
    "eco2_ppm": (600, 800, 1000, 1500),
}
LEVEL_NAME = {1: "Rất tốt", 2: "Tốt", 3: "Trung bình", 4: "Kém", 5: "Không lành mạnh"}
ENS_METRICS = ("aqi", "tvoc_ppb", "eco2_ppm")


def level_of(metric, value):
    if metric == "aqi":
        return max(1, min(5, int(value)))
    return 1 + sum(1 for edge in EDGES[metric] if value >= edge)


def build_reading(row):
    """Số đo mới nhất; None nếu thiết bị chưa từng gửi."""
    if row["time"] is None:
        return None
    valid = row["ens_valid"] == 0  # khác 0 (kể cả NULL): số ENS160 chưa dùng được, không trả ra
    ens = {m: row[m] if valid else None for m in ENS_METRICS}
    levels = {m: None if v is None else level_of(m, v) for m, v in ens.items()}
    return {
        **{k: row[k] for k in ("time", "temp_c", "hum_pct", "ens_valid", "sens")},
        **ens,
        "levels": levels,
        "worst_level": max((x for x in levels.values() if x is not None), default=None),
    }


def build_overview(device_rows, alert_rows):
    alerts = {}
    for a in alert_rows:
        alerts.setdefault(a["device_id"], []).append({"type": a["type"], "opened_at": a["opened_at"]})
    keys = ("device_id", "display_name", "kind", "site", "state", "last_seen", "maintenance_until")
    return [
        {**{k: d[k] for k in keys}, "reading": build_reading(d), "open_alerts": alerts.get(d["device_id"], [])}
        for d in device_rows
    ]

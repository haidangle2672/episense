# api/app/policy.py
"""Ai được làm gì, và luật cảnh báo nào hợp lệ. Python thuần để test không cần FastAPI/DB."""

# Cấm mặc định: role không có trong bảng, hoặc quyền không liệt kê, đều bị từ chối.
# Mọi role đăng nhập đều đọc được dữ liệu đo, nên không có quyền "đọc" ở đây.
PERMS = {
    "viewer": frozenset(),
    "operator": frozenset({"rules:write"}),
    "admin": frozenset({"rules:write", "users:manage", "audit:read"}),
}

# Khớp RANGES của alerter2/app.py: số đo ngoài khoảng này bị bỏ qua
LIMITS = {"aqi": (1, 5), "tvoc_ppb": (0, 65000), "eco2_ppm": (400, 65000)}
MIN_HOLD_S, MAX_HOLD_S = 30, 3600  # cảnh báo luôn phải có thời gian xác nhận (debounce)


def allowed(role, perm) -> bool:
    return perm in PERMS.get(role, ())


def rule_error(rule):
    """Lý do luật không hợp lệ, hoặc None."""
    low, high = LIMITS[rule["metric"]]
    for key in ("open_at", "clear_below"):
        value = rule[key]
        if not low <= value <= high:
            return f"{key} phải trong khoảng {low}..{high}"
        if rule["metric"] == "aqi" and value != int(value):
            return "ngưỡng AQI phải là số nguyên"
    if rule["clear_below"] <= low:
        return f"clear_below phải lớn hơn {low}, nếu không cảnh báo không bao giờ đóng được"
    if rule["clear_below"] > rule["open_at"]:
        return "clear_below không được lớn hơn open_at (hysteresis)"
    for key in ("open_for_s", "close_for_s"):
        if not MIN_HOLD_S <= rule[key] <= MAX_HOLD_S:
            return f"{key} phải trong khoảng {MIN_HOLD_S}..{MAX_HOLD_S} giây"
    return None

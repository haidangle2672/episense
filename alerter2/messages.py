"""Nội dung tin nhắn Telegram (tiếng Việt). Thuần chuỗi, không I/O."""
from rules import LEVEL_NAME, level_of

TITLE = {"warn": "Chú ý", "critical": "Nguy hại"}
ICON = {"warn": "⚠️", "critical": "🚨"}
LABEL = {"aqi": "AQI", "tvoc_ppb": "TVOC", "eco2_ppm": "eCO₂ (ước tính)"}
UNIT = {"aqi": "", "tvoc_ppb": " ppb", "eco2_ppm": " ppm"}
ADVICE = {
    "warn": "Khuyến nghị: tăng cường thông gió, tìm nguồn phát thải.",
    "critical": "Khuyến nghị: chỉ sử dụng nếu không thể tránh, tăng cường thông gió.",
}


def _lines(metrics):
    out = []
    for m in ("aqi", "tvoc_ppb", "eco2_ppm"):
        if m in metrics:
            v = metrics[m]
            lv = level_of(m, v)
            out.append(f"• {LABEL[m]} {v:.0f}{UNIT[m]} (bậc {lv}: {LEVEL_NAME[lv]})")
    return out


def fmt_duration(seconds):
    if seconds is None:
        return "không rõ thời lượng"
    s = int(seconds)
    if s < 60:
        return f"{s} giây"
    m = s // 60
    if m < 60:
        return f"{m} phút"
    h, rm = divmod(m, 60)
    return f"{h} giờ {rm} phút" if rm else f"{h} giờ"


def open_text(name, severity, metrics, when):
    worst = max(level_of(m, v) for m, v in metrics.items())
    head = f"{ICON[severity]} [{name}] {TITLE[severity]}: chất lượng không khí {LEVEL_NAME[worst].lower()}"
    return "\n".join([head, *_lines(metrics), ADVICE[severity], f"Lúc {when}"])


def close_text(name, severity, metrics, duration_s, when):
    body = ", ".join(f"{LABEL[m]} {v:.0f}{UNIT[m]}" for m, v in metrics.items() if m != "aqi")
    aqi = f"AQI {metrics['aqi']:.0f}" if "aqi" in metrics else ""
    detail = ", ".join(x for x in (aqi, body) if x)
    return f"✅ [{name}] Mức {TITLE[severity]} đã đóng sau {fmt_duration(duration_s)}. {detail}. Lúc {when}"


def render(ev, name, when):
    """Tin nhắn cho một Event bất kể loại (không khí / offline / sensor)."""
    sev = ev.severity
    if sev in ("warn", "critical"):
        if ev.kind == "open":
            return open_text(name, sev, ev.metrics, when)
        return close_text(name, sev, ev.metrics, ev.detail.get("duration_s"), when)
    if sev == "offline":
        if ev.kind == "open":
            return f"📡 [{name}] Mất kết nối: không nhận được dữ liệu trong {fmt_duration(ev.detail.get('silent_s'))}. Lúc {when}"
        return f"✅ [{name}] Đã kết nối lại sau {fmt_duration(ev.detail.get('duration_s'))} mất kết nối. Lúc {when}"
    if sev == "sensor":
        if ev.kind == "open":
            return f"🔧 [{name}] Lỗi cảm biến: {'; '.join(ev.detail.get('problems', []))}. Lúc {when}"
        return f"✅ [{name}] Cảm biến đã hoạt động lại sau {fmt_duration(ev.detail.get('duration_s'))}. Lúc {when}"
    return f"[{name}] {sev} {ev.kind}. Lúc {when}"

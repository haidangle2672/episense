# api/app/chat_tools.py
"""Bộ tool CHỈ ĐỌC cho chatbot (2.6a). Model chỉ gọi được các hàm cố định dưới đây, không có SQL tự do,
không có shell, không đụng app_users / audit_log. Mọi tool đi qua các hàm truy vấn sẵn có của API (api_ro),
nên quy tắc như "ens_valid != 0 thì AQI/TVOC/eCO2 là null" giữ nguyên.
Python thuần ở đầu file (không import FastAPI/DB) để test_chat_tools.py chạy không cần DB."""
import json
import math
import re

DEVICE_PATTERN = r"^[A-Za-z0-9_-]{1,32}$"
MAX_RESULT_CHARS = 12000   # trần kích thước kết quả một lần gọi tool (đỡ tốn token, đỡ lộ dữ liệu thừa)
MAX_HISTORY_POINTS = 48    # số điểm tối đa gửi cho model; phần còn lại đã nằm trong summary


class ToolError(Exception):
    """Tham số sai hoặc kết quả quá lớn; thông điệp này được trả cho model để nó tự sửa lại lời gọi."""


def _schema(properties=None, required=()):
    return {"type": "object", "properties": properties or {}, "required": list(required),
            "additionalProperties": False}


_DEVICE = {"type": "string", "pattern": DEVICE_PATTERN, "description": "Mã thiết bị, ví dụ node-01, robot-01"}

TOOLS = [
    {"name": "get_overview",
     "description": "Tình trạng hiện tại của mọi thiết bị: online/offline, số đo mới nhất (nhiệt độ, độ ẩm, AQI, TVOC, "
                    "eCO2), bậc chất lượng 1-5 và các cảnh báo đang mở. Dùng đầu tiên cho câu hỏi 'bây giờ thế nào'.",
     "input_schema": _schema()},
    {"name": "get_history",
     "description": "Lịch sử số đo của MỘT thiết bị: bảng tóm tắt (min/trung bình/max) và tối đa 48 điểm theo thời gian. "
                    "AQI/TVOC/eCO2 chỉ tính trên số đo hợp lệ của cảm biến ENS160.",
     "input_schema": _schema({
         "device_id": _DEVICE,
         "hours": {"type": "integer", "minimum": 1, "maximum": 168, "default": 24,
                   "description": "Xem lại bao nhiêu giờ gần đây (tối đa 168 = 7 ngày)"}}, ["device_id"])},
    {"name": "list_alerts",
     "description": "Các đợt cảnh báo chất lượng không khí và sức khỏe thiết bị (offline, lỗi cảm biến): thời điểm mở, "
                    "thời điểm đóng (null nếu còn mở), chi tiết.",
     "input_schema": _schema({
         "device_id": {**_DEVICE, "description": "Bỏ trống để lấy mọi thiết bị"},
         "hours": {"type": "integer", "minimum": 1, "maximum": 720, "default": 168,
                   "description": "Chỉ lấy đợt đã đóng trong khoảng này; đợt còn mở luôn có"}})},
    {"name": "get_thresholds",
     "description": "Ngưỡng đang dùng: bảng cạnh bậc 1-5 của AQI/TVOC/eCO2 và các luật cảnh báo (ngưỡng mở/đóng, thời gian duy trì).",
     "input_schema": _schema()},
    {"name": "list_patrols",
     "description": "Các lượt tuần tra gần đây của robot: thiết bị, bản đồ, thời gian bắt đầu/kết thúc, số điểm, còn đang chạy không.",
     "input_schema": _schema({
         "device_id": {**_DEVICE, "description": "Bỏ trống để lấy mọi robot"},
         "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5}})},
]
_BY_NAME = {t["name"]: t["input_schema"] for t in TOOLS}


def validate(schema, args):
    """Kiểm tra args theo input_schema của chính tool (một nguồn sự thật cho cả model lẫn server); điền giá trị mặc định."""
    if not isinstance(args, dict):
        raise ToolError("tham số phải là một object JSON")
    props = schema["properties"]
    for key in args:
        if key not in props:
            raise ToolError(f"không có tham số '{key}'; chỉ có: {', '.join(props) or '(không tham số)'}")
    for key in schema["required"]:
        if args.get(key) is None:
            raise ToolError(f"thiếu tham số '{key}'")
    out = {}
    for key, spec in props.items():
        value = args.get(key)
        if value is None:
            out[key] = spec.get("default")
        elif spec["type"] == "integer":
            if isinstance(value, bool) or not isinstance(value, int) or not spec["minimum"] <= value <= spec["maximum"]:
                raise ToolError(f"'{key}' phải là số nguyên trong khoảng {spec['minimum']}..{spec['maximum']}")
            out[key] = value
        else:
            if not isinstance(value, str) or not re.fullmatch(spec["pattern"], value):
                raise ToolError(f"'{key}' không hợp lệ")
            out[key] = value
    return out


def _stat(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {"min": round(min(values), 1), "avg": round(sum(values) / len(values), 1), "max": round(max(values), 1)}


def summarize(rows):
    """Rút gọn các bucket của /telemetry thành bảng tóm tắt + tối đa MAX_HISTORY_POINTS điểm thưa đều."""
    if not rows:
        return {"points": [], "note": "Không có số đo trong khoảng này"}
    col = lambda k: [r[k] for r in rows]
    summary = {k: _stat(col(k)) for k in ("temp_c", "hum_pct", "aqi", "tvoc_ppb", "eco2_ppm")}
    for metric, peak_col in (("tvoc_ppb", "tvoc_max"), ("eco2_ppm", "eco2_max")):  # max thật, không phải max của các trung bình
        peaks = [v for v in col(peak_col) if v is not None]
        if summary[metric] and peaks:
            summary[metric]["max"] = max(peaks)
    step = math.ceil(len(rows) / MAX_HISTORY_POINTS)
    keep = ("t", "temp_c", "hum_pct", "aqi", "tvoc_ppb", "eco2_ppm")
    points = [{k: (round(r[k], 1) if isinstance(r[k], float) else r[k]) for k in keep} for r in rows[::step]]
    return {"buckets": len(rows), "summary": summary,
            "buckets_without_valid_ens160": sum(1 for r in rows if r["aqi"] is None), "points": points}


async def _overview(a):
    from app import main
    return await main.overview()


async def _history(a):
    from app import main
    bucket_s = min(3600, max(60, math.ceil(a["hours"] * 3600 / 200)))  # <= 200 bucket mỗi lần gọi
    return summarize(await main.telemetry(device_id=a["device_id"], hours=a["hours"], bucket_s=bucket_s))


async def _alerts(a):
    from app import main
    return await main.air_alerts(device_id=a["device_id"], hours=a["hours"], limit=30)


async def _thresholds(a):
    from app import main
    return await main.config_rules()


async def _patrols(a):
    from app import patrol
    return await patrol.patrols(device_id=a["device_id"], limit=a["limit"])


HANDLERS = {"get_overview": _overview, "get_history": _history, "list_alerts": _alerts,
            "get_thresholds": _thresholds, "list_patrols": _patrols}


async def run_tool(name, args):
    """Chạy một tool theo tên model gọi; trả chuỗi JSON. Lỗi người-đọc-được => ToolError."""
    if name not in HANDLERS:
        raise ToolError(f"không có tool '{name}'; có: {', '.join(HANDLERS)}")
    result = await HANDLERS[name](validate(_BY_NAME[name], args))
    text = json.dumps(result, ensure_ascii=False, default=str)
    if len(text) > MAX_RESULT_CHARS:
        raise ToolError("kết quả quá dài; hãy hỏi khoảng thời gian ngắn hơn hoặc một thiết bị cụ thể")
    return text

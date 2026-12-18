# api/app/maps.py
"""Đọc bản đồ ROS: <map_id>.png + <map_id>.yaml (của map_server). Python thuần để test không cần FastAPI."""
import json
import math
import re
import struct
from pathlib import Path

# Giống ID_RE của ingestor. map_id là tên file nên không được chứa dấu chấm hay gạch chéo.
ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"


def load_map(directory, map_id):
    """Thông tin để đặt tọa độ lên ảnh. None nếu thiếu file; ValueError nếu file không dùng được.

    Dòng "image:" trong YAML (đường dẫn trên máy ROS) bị bỏ qua: ảnh luôn là <map_id>.png.
    """
    yaml_file, png_file = Path(directory) / f"{map_id}.yaml", Path(directory) / f"{map_id}.png"
    if not (yaml_file.is_file() and png_file.is_file()):
        return None
    fields = dict(line.split(":", 1) for line in yaml_file.read_text("utf-8").splitlines() if ":" in line)
    try:
        resolution = float(fields["resolution"])
        x, y, yaw = (float(v) for v in fields["origin"].strip(" []").split(","))
    except KeyError as e:
        raise ValueError(f"thiếu trường {e} trong YAML") from None
    if not resolution > 0:
        raise ValueError("resolution phải lớn hơn 0")
    if yaw != 0:  # shortcut: chưa xoay ảnh, làm khi có bản đồ mà origin yaw khác 0
        raise ValueError("chưa hỗ trợ bản đồ có origin yaw khác 0")
    with png_file.open("rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("ảnh không phải PNG")
    width, height = struct.unpack(">II", head[16:24])
    return {"map_id": map_id, "resolution": resolution, "origin": [x, y], "width": width, "height": height}


def load_waypoints(directory, map_id):
    """Điểm dừng đo của robot từ <map_id>.waypoints.json: [{"name", "label", "x", "y"}], mét, hệ "map".

    None nếu thiếu file; ValueError nếu sai. Tọa độ phải khớp danh sách waypoint phía robot.
    """
    file = Path(directory) / f"{map_id}.waypoints.json"
    if not file.is_file():
        return None
    items = json.loads(file.read_text("utf-8-sig"))     # JSONDecodeError là ValueError; -sig: Notepad có thể thêm BOM
    if not isinstance(items, list) or not all(isinstance(w, dict) for w in items):
        raise ValueError("waypoint phải là danh sách các object")
    out = []
    for w in items:
        name, x, y = w.get("name"), w.get("x"), w.get("y")
        if not isinstance(name, str) or not re.fullmatch(ID_PATTERN, name) or any(name == p["name"] for p in out):
            raise ValueError(f"tên waypoint sai hoặc trùng: {name!r}")
        if not all(type(v) in (int, float) and math.isfinite(v) for v in (x, y)):
            raise ValueError(f"tọa độ waypoint {name} không hợp lệ")
        out.append({"name": name, "label": str(w.get("label") or name), "x": float(x), "y": float(y)})
    return out

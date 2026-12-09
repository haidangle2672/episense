# api/app/maps.py
"""Đọc bản đồ ROS: <map_id>.png + <map_id>.yaml (của map_server). Python thuần để test không cần FastAPI."""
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

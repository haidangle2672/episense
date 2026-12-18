# api/test_maps.py: python api/test_maps.py  (không cần FastAPI/DB)
import re
import struct
import tempfile
from pathlib import Path

from app.maps import ID_PATTERN, load_map, load_waypoints

PNG = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 672, 576)
YAML = """image: /home/someone/maps/x.pgm
resolution: 0.050000
origin: [-17.000000, -12.200000, 0.000000]
negate: 0
"""


def write(d, yaml=YAML, png=PNG):
    (d / "m.yaml").write_text(yaml, "utf-8")
    (d / "m.png").write_bytes(png)


def bad(d, **kw):
    write(d, **kw)
    try:
        load_map(d, "m")
    except ValueError:
        return True
    return False


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    assert load_map(d, "m") is None
    write(d)
    assert load_map(d, "m") == {"map_id": "m", "resolution": 0.05, "origin": [-17.0, -12.2],
                                "width": 672, "height": 576}
    assert bad(d, yaml=YAML.replace("resolution: 0.050000", ""))
    assert bad(d, yaml=YAML.replace("0.050000", "0"))
    assert bad(d, yaml=YAML.replace("0.000000]", "1.57]"))
    assert bad(d, yaml=YAML.replace("[-17.000000, ", "["))
    assert bad(d, png=b"P5\n672 576\n255\n")  # đổi đuôi PGM thành PNG

    assert load_waypoints(d, "m") is None
    wp = d / "m.waypoints.json"
    wp.write_text('[{"name": "a", "label": "Phòng A", "x": 1, "y": -2.5}, {"name": "b", "x": 0, "y": 0}]', "utf-8-sig")
    assert load_waypoints(d, "m") == [{"name": "a", "label": "Phòng A", "x": 1, "y": -2.5},
                                      {"name": "b", "label": "b", "x": 0, "y": 0}]
    for broken in ("khong phai json", "{}", "[1]", '[{"x": 0, "y": 0}]', '[{"name": "a", "x": "0", "y": 0}]',
                   '[{"name": "a", "x": NaN, "y": 0}]', '[{"name": "a", "x": 0, "y": 0}, {"name": "a", "x": 1, "y": 1}]'):
        wp.write_text(broken, "utf-8")
        try:
            load_waypoints(d, "m")
        except ValueError:
            continue
        raise AssertionError(f"phải từ chối: {broken}")

for ok in ("hospital", "home-f1", "gazebo_2"):
    assert re.fullmatch(ID_PATTERN, ok)
for evil in ("..", "../etc", "a/b", "a.png", "", "-x", "a" * 65):
    assert not re.search(ID_PATTERN, evil), evil
print("OK")

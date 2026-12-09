# Test tích hợp bước 3.8b qua HTTP, trên DB tạm đã có dữ liệu mẫu: bash tools/test-pose.sh
import json
import os
import struct
import urllib.error
import urllib.request as u

BASE = "http://127.0.0.1:8000/api/v1/"
cookie = ""


def get(path, auth=True):
    """Trả (mã HTTP, content-type, thân)."""
    req = u.Request(BASE + path, headers={"Cookie": cookie} if auth else {})
    try:
        with u.urlopen(req, timeout=10) as r:
            return r.status, r.headers["Content-Type"], r.read()
    except urllib.error.HTTPError as e:
        return e.code, None, b""


def expect(code, path, **kw):
    status, _, body = get(path, **kw)
    assert status == code, f"{path}: mong {code}, nhận {status}"
    return json.loads(body) if code == 200 else None


req = u.Request(BASE + "auth/login", data=json.dumps({"username": "view", "password": "test-password-123"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
with u.urlopen(req, timeout=10) as r:
    cookie = r.headers["Set-Cookie"].split(";")[0]

for path in ("patrols", "patrols/sim-t/air", "maps/m", "maps/m/image"):
    expect(401, path, auth=False)
print("OK  chưa đăng nhập thì bị từ chối")

os.makedirs(os.environ["MAPS_DIR"], exist_ok=True)
png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 672, 576)
for name, data in (("m.png", png), ("m.yaml", b"resolution: 0.05\norigin: [-17, -12.2, 0]\n"),
                   ("hong.png", b"khong phai png"), ("hong.yaml", b"resolution: 0.05\norigin: [0, 0, 0]\n")):
    with open(os.path.join(os.environ["MAPS_DIR"], name), "wb") as f:
        f.write(data)
assert expect(200, "maps/m")["width"] == 672
assert get("maps/m/image") == (200, "image/png", png)
expect(404, "maps/khong-co")
expect(404, "maps/khong-co/image")
expect(500, "maps/hong")
expect(422, "maps/..%5C..%5Cetc")
assert get("maps/..%2F..%2Fetc%2Fpasswd/image")[0] in (404, 422)
print("OK  bản đồ")

runs = expect(200, "patrols?device_id=sim-t")
assert [(r["run_id"], r["points"], r["active"]) for r in runs] == [("long", 4500, True), ("air", 4, True)], runs
assert {r["device_id"] for r in expect(200, "patrols")} == {"sim-t", "robot-01"}
assert len(expect(200, "patrols?limit=1")) == 1
expect(422, "patrols?limit=0")
print("OK  danh sách lượt")

run = expect(200, "patrols/sim-t/air")
assert run["map_id"] == "m" and [p["x"] for p in run["points"]] == [1, 2, 3, 4]
a, b, c, d = (p["reading"] for p in run["points"])
# điểm 1: lấy mẫu gần nhất (lệch 0,5 s), không lấy mẫu lệch 2 s và không lấy của thiết bị khác
assert (a["aqi"], a["levels"]["tvoc_ppb"], a["levels"]["eco2_ppm"], a["worst_level"]) == (4, 4, 2, 4), a
assert b["aqi"] == 1, b                                   # điểm 2: mẫu thứ hai
assert c is None                                          # không có số đo trong ±3 s
assert d["aqi"] is None and d["worst_level"] is None and d["temp_c"] == 28, d  # ENS160 đang khởi động
long = expect(200, "patrols/sim-t/long")["points"]
assert 1000 < len(long) <= 2000 and long[0]["x"] == 1, len(long)
expect(404, "patrols/sim-t/khong-co")
expect(404, "patrols/node-01/air")
expect(422, "patrols/sim-t/a.b")
print("OK  điểm kèm số đo")

# Test tích hợp heatmap qua HTTP, trên DB tạm đã có robot_detection mẫu và bản đồ "m" (test_patrol_http.py tạo):
#   bash tools/test-pose.sh
import json
import urllib.error
import urllib.parse
import urllib.request as u
from datetime import datetime, timedelta, timezone

BASE = "http://127.0.0.1:8000/api/v1/robot/"
cookie = ""


def get(path, auth=True):
    req = u.Request(BASE + path, headers={"Cookie": cookie} if auth else {})
    try:
        with u.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


def expect(code, path, **kw):
    status, body = get(path, **kw)
    assert status == code, f"{path}: mong {code}, nhận {status}"
    return body


def cells(path):
    body = expect(200, path)
    return body, {(c["ix"], c["iy"]): c for c in body["cells"]}


req = u.Request(BASE.replace("robot/", "auth/login"), data=json.dumps({"username": "view", "password": "test-password-123"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
with u.urlopen(req, timeout=10) as r:
    cookie = r.headers["Set-Cookie"].split(";")[0]

expect(401, "heatmap?map_id=m", auth=False)
expect(401, "runs?map_id=m", auth=False)
print("OK  chưa đăng nhập thì bị từ chối")

# Gốc bản đồ (-17, -12.2), ô 0,5 m. Dữ liệu mẫu (tools/test-pose.sh):
#   A (19,41): lượt 1 có 3 lần count=2 (model m1), lượt 2 có 1 lần count=4 (m2), lượt cũ 3 ngày trước có 1 lần count=7
#   B (48,19): 3 lần count=0     C (34,25): 1 lần count=1     bản đồ "zzz" có 1 lần count=9 (không được lẫn vào "m")
A, B, C = (19, 41), (48, 19), (34, 25)
body, c = cells("heatmap?map_id=m")
assert body["origin"] == [-17, -12.2] and body["resolution"] == 0.05 and body["cell"] == 0.5 and body["min_obs"] == 3, body
assert set(c) == {A, B, C}, set(c)
assert (c[A]["n"], c[A]["mean"], c[A]["max"], c[A]["enough"]) == (4, 2.5, 4, True), c[A]
assert (c[B]["n"], c[B]["mean"], c[B]["enough"]) == (3, 0.0, True), c[B]    # đã quan sát, không có muỗi: vẫn có ô
assert (c[C]["n"], c[C]["enough"]) == (1, False), c[C]                      # chưa đủ min_obs: trả kèm cờ
assert body["total_obs"] == 8 and c[A]["frames"] == 80, body
# thời gian đã quan sát = tổng window_s của từng tin (lượt 2 dùng cửa sổ 10 s), khoảng cửa sổ trả riêng
assert (c[A]["seconds"], c[B]["seconds"], c[C]["seconds"]) == (25, 15, 5), [c[k]["seconds"] for k in (A, B, C)]
assert body["window_s"] == {"min": 5, "max": 10} and "wmin" not in c[A], body
print("OK  gom ô, trung bình, cờ enough, không lẫn bản đồ khác và lượt quá 24 giờ")

body, c = cells("heatmap?map_id=m&run_id=test-heat-1")
assert body["total_obs"] == 7 and (c[A]["n"], c[A]["mean"]) == (3, 2.0), c[A]
assert body["window_s"] == {"min": 5, "max": 5}, body
body, c = cells("heatmap?map_id=m&model=m2")
assert set(c) == {A} and (c[A]["n"], c[A]["mean"], c[A]["enough"]) == (1, 4.0, False), c
empty = expect(200, "heatmap?map_id=m&model=khong-co")
assert empty["cells"] == [] and empty["total_obs"] == 0 and empty["window_s"] is None, empty
_, c = cells("heatmap?map_id=m&min_obs=1")
assert all(x["enough"] for x in c.values())
_, c = cells("heatmap?map_id=m&min_obs=5")
assert not any(x["enough"] for x in c.values())
_, c = cells("heatmap?map_id=m&cell=0.25")
assert (38, 82) in c, set(c)                                                # (-7,4+17)/0,25 = 38,4 và (8,5+12,2)/0,25 = 82,8
print("OK  lọc theo lượt, model; min_obs; đổi cạnh ô")

since = urllib.parse.quote((datetime.now(timezone.utc) - timedelta(days=5)).isoformat(), safe="")
_, c = cells(f"heatmap?map_id=m&from={since}")
assert (c[A]["n"], c[A]["mean"], c[A]["max"]) == (5, 3.4, 7), c[A]
print("OK  khoảng thời gian")

for path, code in (("heatmap?map_id=khong-co", 404), ("heatmap?map_id=m&cell=0.1", 422), ("heatmap?map_id=m&cell=6", 422),
                   ("heatmap?map_id=m&min_obs=0", 422), ("heatmap?map_id=m&run_id=a.b", 422), ("heatmap?map_id=m&model=..", 422),
                   ("heatmap", 422), ("heatmap?map_id=m&from=2030-01-02&to=2030-01-01", 422), ("heatmap?map_id=..%2Fm", 422)):
    expect(code, path)
print("OK  tham số sai bị từ chối")

runs = expect(200, "runs?map_id=m")
assert [r["run_id"] for r in runs] == ["test-heat-2", "test-heat-1", "test-heat-old"], runs
r1 = runs[1]
assert (r1["obs"], r1["positive"], r1["max_count"], r1["models"]) == (7, 4, 2, ["m1"]), r1
assert (runs[0]["obs"], runs[0]["max_count"], runs[0]["models"]) == (1, 4, ["m2"]), runs[0]
assert expect(200, "runs?map_id=chua-co-gi") == []
expect(422, "runs")
print("OK  danh sách lượt")

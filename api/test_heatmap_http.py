# Test tích hợp heatmap qua HTTP, trên DB tạm đã có robot_detection mẫu và bản đồ "m" (test_patrol_http.py tạo):
#   bash tools/test-pose.sh
import json
import os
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


def points(path):
    body = expect(200, path)
    return body, {w["name"]: w for w in body["waypoints"]}


req = u.Request(BASE.replace("robot/", "auth/login"), data=json.dumps({"username": "view", "password": "test-password-123"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
with u.urlopen(req, timeout=10) as r:
    cookie = r.headers["Set-Cookie"].split(";")[0]

expect(401, "heatmap?map_id=m", auth=False)
expect(401, "runs?map_id=m", auth=False)
print("OK  chưa đăng nhập thì bị từ chối")

body = expect(200, "heatmap?map_id=m")
assert body["waypoints"] is None and body["total_obs"] == 0 and body["outside_obs"] == 9, body
print("OK  chưa có file waypoint thì trả null")

# Dữ liệu mẫu ở tools/test-pose.sh. "canh_a" cách các điểm của A 0,6 m (cũng trong bán kính) nhưng A gần hơn nên được tính cho A.
file = os.path.join(os.environ["MAPS_DIR"], "m.waypoints.json")
with open(file, "w", encoding="utf-8") as f:
    json.dump([{"name": "canh_a", "x": -8.0, "y": 8.5}, {"name": "a", "label": "Phòng A", "x": -7.5, "y": 8.5},
               {"name": "b", "x": 7.0, "y": -2.3}, {"name": "c", "x": 0, "y": 0}], f)
body, w = points("heatmap?map_id=m")
assert list(w) == ["canh_a", "a", "b", "c"] and body["radius"] == 1 and body["min_obs"] == 3, body
assert (w["a"]["label"], w["a"]["x"], w["a"]["n"], w["a"]["mean"], w["a"]["max"], w["a"]["enough"]) == ("Phòng A", -7.5, 4, 2.5, 4, True), w
assert (w["b"]["n"], w["b"]["mean"], w["b"]["enough"]) == (3, 0.0, True), w["b"]      # đã quan sát, không có muỗi
assert (w["c"]["n"], w["c"]["enough"]) == (1, False), w["c"]                          # chưa đủ min_obs
assert (w["canh_a"]["n"], w["canh_a"]["mean"], w["canh_a"]["enough"]) == (0, None, False), w["canh_a"]
assert (body["total_obs"], body["outside_obs"]) == (8, 1), body                       # (-3, 3) không thuộc waypoint nào
# thời gian đã quan sát = tổng window_s của từng tin (lượt 2 dùng cửa sổ 10 s)
assert [w[k]["seconds"] for k in ("a", "b", "c")] == [25, 15, 5] and w["a"]["frames"] == 80, w
assert body["window_s"] == {"min": 5, "max": 10} and "wmin" not in w["a"], body
print("OK  gộp vào waypoint gần nhất, trung bình, cờ enough, không lẫn bản đồ khác và lượt quá 24 giờ")

body, w = points("heatmap?map_id=m&run_id=test-heat-1")
assert body["total_obs"] == 7 and (w["a"]["n"], w["a"]["mean"]) == (3, 2.0), w["a"]
assert body["window_s"] == {"min": 5, "max": 5}, body
body, w = points("heatmap?map_id=m&model=m2")
assert body["total_obs"] == 1 and (w["a"]["n"], w["a"]["mean"], w["a"]["enough"]) == (1, 4.0, False), w
body, w = points("heatmap?map_id=m&model=khong-co")
assert body["total_obs"] == 0 and body["window_s"] is None and all(x["n"] == 0 for x in w.values()), body
_, w = points("heatmap?map_id=m&min_obs=1")
assert [k for k, x in w.items() if x["enough"]] == ["a", "b", "c"], w
print("OK  lọc theo lượt, model; min_obs")

since = urllib.parse.quote((datetime.now(timezone.utc) - timedelta(days=5)).isoformat(), safe="")
_, w = points(f"heatmap?map_id=m&from={since}")
assert (w["a"]["n"], w["a"]["mean"], w["a"]["max"]) == (5, 3.4, 7), w["a"]
print("OK  khoảng thời gian")

for path, code in (("heatmap?map_id=khong-co", 404), ("heatmap?map_id=m&min_obs=0", 422), ("heatmap?map_id=m&run_id=a.b", 422),
                   ("heatmap?map_id=m&model=..", 422), ("heatmap", 422), ("heatmap?map_id=m&from=2030-01-02&to=2030-01-01", 422),
                   ("heatmap?map_id=..%2Fm", 422)):
    expect(code, path)
with open(file, "w", encoding="utf-8") as f:
    f.write("hong")
expect(500, "heatmap?map_id=m")
print("OK  tham số sai, file waypoint hỏng")

runs = expect(200, "runs?map_id=m")
assert [r["run_id"] for r in runs] == ["test-heat-2", "test-heat-1", "test-heat-old"], runs
r1 = runs[1]
assert (r1["obs"], r1["positive"], r1["max_count"], r1["models"]) == (8, 5, 3, ["m1"]), r1
assert (runs[0]["obs"], runs[0]["max_count"], runs[0]["models"]) == (1, 4, ["m2"]), runs[0]
assert expect(200, "runs?map_id=chua-co-gi") == []
expect(422, "runs")
print("OK  danh sách lượt")

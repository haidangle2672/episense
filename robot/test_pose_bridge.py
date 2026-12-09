# robot/test_pose_bridge.py: python robot/test_pose_bridge.py  (chỉ cần Python, không cần ROS/MQTT)
import json
import math
import os
import re
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pose_bridge import ID_RE, config, pose_message, yaw_of  # noqa: E402


def quat(yaw):  # quay quanh trục z
    return NS(x=0.0, y=0.0, z=math.sin(yaw / 2), w=math.cos(yaw / 2))


for yaw in (0, 0.5, 1.57, 3.0, -0.5, -3.0):
    assert abs(yaw_of(quat(yaw)) - yaw) < 1e-9, yaw
assert abs(yaw_of(quat(4.0)) - (4.0 - 2 * math.pi)) < 1e-9   # luôn nằm trong (-pi, pi], ingestor nhận -6.3..6.3

msg = json.loads(pose_message("robot-01", "20261209-1030", "hospital", 7, 1796033180.123456, 1.23456, -0.4, 1.57079))
assert msg == {"v": 1, "ts": 1796033180.123, "seq": 7, "device_id": "robot-01", "run_id": "20261209-1030",
               "map_id": "hospital", "x": 1.235, "y": -0.4, "yaw": 1.5708}, msg
assert pose_message("r", "a", "m", 0, 1.0, float("nan"), 0, 0) is None
assert pose_message("r", "a", "m", 0, 1.0, 0, float("inf"), 0) is None

ok = {"MQTT_PASS": "x", "MAP_ID": "hospital"}
cfg = config(ok)
assert (cfg["host"], cfg["port"], cfg["user"], cfg["device_id"], cfg["ca"]) == ("mqtt.episense.io.vn", 8883, "robot-01-ros", "robot-01", None)
for bad in ({}, {"MQTT_PASS": "x"}, {"MQTT_PASS": "x", "MAP_ID": "../etc"}, {"MQTT_PASS": "x", "MAP_ID": "a.b"},
            {**ok, "PERIOD_S": "0"}, {"MAP_ID": "hospital"}):
    try:
        config(bad)
    except ValueError:
        continue
    raise AssertionError(f"chấp nhận cấu hình sai: {bad}")

# ID_RE phải khớp ingestor/app.py (nếu đổi một bên mà quên bên kia thì node gửi những tin bị bỏ)
ingestor = open(os.path.join(os.path.dirname(__file__), "..", "ingestor", "app.py"), encoding="utf-8").read()
assert re.search(r'ID_RE = re\.compile\(r"' + re.escape(ID_RE.pattern) + r'"\)', ingestor), "ID_RE lệch ingestor"
print("OK")

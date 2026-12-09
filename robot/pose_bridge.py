#!/usr/bin/env python3
"""Gửi vị trí robot (TF map -> base_footprint) lên MQTT mỗi giây (EpiSense 3.8d).

Chạy trên máy ROS (Noetic, Python 3.8) khi Gazebo/robot và định vị (AMCL hoặc SLAM) đã chạy:
    pip3 install --user "paho-mqtt>=2,<3"
    cp robot/robot.env.example ~/episense-robot.env && chmod 600 ~/episense-robot.env   # rồi điền MQTT_PASS
    source /opt/ros/noetic/setup.bash
    set -a; . ~/episense-robot.env; set +a; python3 -u robot/pose_bridge.py   # -u: thấy log ngay cả khi chuyển hướng ra file
Mỗi lần chạy là MỘT lượt tuần tra (run_id = giờ bắt đầu); dừng bằng Ctrl+C.

Truyền tải: Wi-Fi/Ethernet -> IP -> TCP 8883 -> TLS (kiểm tra chứng chỉ bằng CA riêng) -> MQTT 3.1.1, QoS1.
"""
import json
import math
import os
import re
import socket
import ssl
import sys
import time

ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")  # khớp ID_RE của ingestor/app.py
MAX_QUEUED = 3600     # khoảng 1 giờ vị trí khi mất mạng; đầy thì bỏ tin mới
MAX_TF_AGE_S = 5.0    # TF cũ hơn mức này (định vị chết) thì không gửi, kẻo vẽ sai chỗ


def yaw_of(q):
    """Góc quay quanh trục z (radian, ngược chiều kim đồng hồ) từ quaternion."""
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def pose_message(device_id, run_id, map_id, seq, ts, x, y, yaw):
    """Chuỗi JSON theo hợp đồng `pose` v1; None nếu có số không hữu hạn (ingestor sẽ từ chối)."""
    if not all(math.isfinite(v) for v in (x, y, yaw)):
        return None
    return json.dumps(
        {"v": 1, "ts": round(ts, 3), "seq": seq, "device_id": device_id, "run_id": run_id, "map_id": map_id,
         "x": round(x, 3), "y": round(y, 3), "yaw": round(yaw, 4)},
        separators=(",", ":"))


def config(env):
    """Cấu hình từ biến môi trường; ValueError kèm câu giải thích nếu thiếu hoặc sai."""
    cfg = {
        "host": env.get("MQTT_HOST", "mqtt.episense.io.vn"),
        "port": int(env.get("MQTT_PORT", "8883")),
        "user": env.get("MQTT_USER", "robot-01-ros"),
        "password": env.get("MQTT_PASS", ""),
        "ca": env.get("MQTT_CA") or None,   # None: dùng CA của hệ điều hành
        "site": env.get("SITE", "home"),
        "device_id": env.get("DEVICE_ID", "robot-01"),
        "map_id": env.get("MAP_ID", ""),
        "frame": env.get("BASE_FRAME", "base_footprint"),
        "period_s": float(env.get("PERIOD_S", "1")),
    }
    if not cfg["password"]:
        raise ValueError("thiếu MQTT_PASS (mật khẩu của tài khoản robot-01-ros)")
    if not ID_RE.fullmatch(cfg["map_id"]):
        raise ValueError("MAP_ID phải là tên bản đồ trong thư mục maps/ của server, ví dụ hospital")
    if not cfg["period_s"] > 0:
        raise ValueError("PERIOD_S phải lớn hơn 0")
    return cfg


def check_tls(cfg):
    """Thử bắt tay TLS một lần để có lỗi dễ hiểu: paho nuốt lỗi chứng chỉ rồi tự nối lại mãi, không báo gì.

    Chứng chỉ sai CA hoặc sai tên máy chủ -> ssl.SSLError (lỗi cấu hình). Chưa có mạng -> OSError (chỉ cảnh báo).
    """
    ctx = ssl.create_default_context(cafile=cfg["ca"])   # cùng mức kiểm tra với client.tls_set của paho
    with socket.create_connection((cfg["host"], cfg["port"]), timeout=5) as s:
        ctx.wrap_socket(s, server_hostname=cfg["host"]).close()


def main():
    try:
        cfg = config(os.environ)
    except ValueError as e:
        sys.exit(f"Lỗi cấu hình: {e}")

    import paho.mqtt.client as mqtt
    import rospy
    import tf2_ros

    rospy.init_node("episense_pose_bridge", anonymous=True)
    try:
        check_tls(cfg)
    except ssl.SSLError as e:
        sys.exit(f"TLS bị từ chối ({e}). Kiểm tra MQTT_CA (đúng ca.crt của EpiSense?) và MQTT_HOST "
                 f"(phải là tên hoặc IP có trong chứng chỉ của broker, hiện là {cfg['host']}).")
    except OSError as e:
        rospy.logwarn("chưa nối được %s:%s (%s); vẫn chạy, vị trí được giữ lại để gửi khi có mạng", cfg["host"], cfg["port"], e)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    topic = f"iot/v1/{cfg['site']}/{cfg['device_id']}/pose"

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{cfg['device_id']}-ros-pose")
    client.username_pw_set(cfg["user"], cfg["password"])
    client.tls_set(ca_certs=cfg["ca"])      # mặc định bắt buộc chứng chỉ hợp lệ và đúng tên máy chủ
    client.max_queued_messages_set(MAX_QUEUED)
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.on_connect = lambda c, u, f, rc, p: rospy.loginfo("MQTT %s", "đã kết nối" if not rc.is_failure else f"bị từ chối: {rc}")
    client.on_disconnect = lambda c, u, f, rc, p: rospy.logwarn("MQTT mất kết nối (%s), vị trí được giữ lại để gửi bù", rc)
    client.on_connect_fail = lambda c, u: rospy.logwarn_throttle(10, "chưa nối được broker, đang thử lại")
    # Tin QoS1 gửi khi đang mất kết nối nằm trong hàng đợi của paho và được gửi bù khi nối lại
    client.connect_async(cfg["host"], cfg["port"], keepalive=30)
    client.loop_start()

    buf = tf2_ros.Buffer()
    tf2_ros.TransformListener(buf)
    rospy.loginfo("Gửi vị trí %s -> %s, lượt %s, bản đồ %s", cfg["frame"], topic, run_id, cfg["map_id"])
    sent = 0
    try:
        while not rospy.is_shutdown():
            started = time.time()
            try:
                tf = buf.lookup_transform("map", cfg["frame"], rospy.Time(0))   # mới nhất; không chờ, kẻo kẹt khi giờ mô phỏng dừng
            except (tf2_ros.LookupException, tf2_ros.ConnectivityException, tf2_ros.ExtrapolationException) as e:
                rospy.logwarn_throttle(10, "chưa có TF map -> %s: %s", cfg["frame"], e)
            else:
                # stamp = 0 là chuỗi TF tĩnh (luôn hợp lệ). Hai vế cùng là giờ ROS nên đúng cả khi chạy giờ mô phỏng.
                stamp = tf.header.stamp.to_sec()
                age = (rospy.Time.now() - tf.header.stamp).to_sec()
                t, q = tf.transform.translation, tf.transform.rotation
                # ts luôn là giờ thật của máy: giờ mô phỏng Gazebo bắt đầu từ 0 và ingestor sẽ loại
                msg = None if stamp > 0 and age > MAX_TF_AGE_S else pose_message(
                    cfg["device_id"], run_id, cfg["map_id"], sent, time.time(), t.x, t.y, yaw_of(q))
                if msg is None:
                    rospy.logwarn_throttle(10, "bỏ qua: TF cũ %.0f s hoặc có số không hợp lệ", age)
                else:
                    client.publish(topic, msg, qos=1)
                    sent += 1
                    rospy.loginfo_throttle(60, "%d vị trí đã đưa vào hàng gửi (%s)", sent,
                                           "đã kết nối" if client.is_connected() else "CHƯA kết nối, đang giữ lại")
            time.sleep(max(0.0, cfg["period_s"] - (time.time() - started)))
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()

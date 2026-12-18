import json
import logging
import os
import re
import signal
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ingestor")

MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_USER = os.environ["MQTT_USER"]
MQTT_PASS = os.environ["MQTT_PASS"]

DB_KW = dict(
    host=os.environ.get("POSTGRES_HOST", "db"),
    dbname=os.environ["POSTGRES_DB"],
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    connect_timeout=5,
)

# iot/v1/{site}/{device_id}/{telemetry|status|pose}
TOPIC_RE = re.compile(r"^iot/v1/([\w-]+)/([\w-]+)/(telemetry|status|pose|detection)$")
# run_id, map_id; map_id còn dùng làm tên file bản đồ nên cấm dấu chấm và gạch chéo
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")

SUPPORTED_VERSIONS = (1, 2)
CLOCK_SKEW_WARN_S = 120
_last_skew_warn = {}   # device_id -> lần cảnh báo lệch giờ gần nhất (giới hạn tần suất log)
_seen = set()          # thiết bị đã thấy từ lúc ingestor khởi động


class Db:
    """Giữ 1 kết nối, tự nối lại khi DB mất kết nối."""

    def __init__(self):
        self.conn = None

    def execute(self, sql, params):
        for _ in range(2):
            try:
                if self.conn is None or self.conn.closed:
                    self.conn = psycopg.connect(autocommit=True, **DB_KW)
                self.conn.execute(sql, params)
                return True
            except psycopg.OperationalError as e:
                log.warning("DB error: %s", e)
                self.conn = None
                time.sleep(1)
        return False


db = Db()


def num(data, key, lo, hi, as_int=False, required=False):
    """Đọc một trường số. None nếu vắng hoặc null; ValueError nếu sai kiểu hoặc ngoài khoảng."""
    v = data.get(key)
    if v is None:
        if required:
            raise ValueError(f"missing {key}")
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{key} is not a number")
    if not (lo <= v <= hi):          # NaN cũng không qua được phép so sánh này
        raise ValueError(f"{key} out of range: {v}")
    if as_int:
        if float(v) != int(v):
            raise ValueError(f"{key} is not an integer: {v}")
        return int(v)
    return float(v)


def handle_telemetry(site, device_id, data):
    ver = data.get("v")
    if ver not in SUPPORTED_VERSIONS:
        raise ValueError(f"unsupported payload version: {ver}")

    ts = num(data, "ts", 0, 4102444800, as_int=True, required=True)
    now = time.time()
    skew = ts - now
    if abs(skew) > 86400:
        raise ValueError("timestamp too far from server time")
    if abs(skew) > CLOCK_SKEW_WARN_S and now - _last_skew_warn.get(device_id, 0) > 300:
        _last_skew_warn[device_id] = now
        log.warning("clock skew %s: %+.0f s", device_id, skew)

    # v1 bắt buộc có nhiệt độ và độ ẩm; v2 cho phép null (cảm biến lỗi hoặc chưa sẵn sàng)
    need = ver == 1
    temp = num(data, "temp_c", -40, 80, required=need)
    hum = num(data, "hum_pct", 0, 100, required=need)
    aqi = num(data, "aqi", 1, 5, as_int=True)
    tvoc = num(data, "tvoc_ppb", 0, 65535, as_int=True)
    eco2 = num(data, "eco2_ppm", 0, 65535, as_int=True)
    ens_valid = num(data, "ens_valid", 0, 3, as_int=True)
    sens = num(data, "sens", 0, 3, as_int=True)
    rssi = num(data, "rssi", -127, 0, as_int=True)
    seq = num(data, "seq", 0, 2**63 - 1, as_int=True)
    fw = data.get("fw")
    if fw is not None and (not isinstance(fw, str) or len(fw) > 32):
        raise ValueError("invalid fw")

    if device_id not in _seen:
        _seen.add(device_id)
        log.info("first telemetry from %s (v%s)", device_id, ver)

    ok = db.execute(
        """INSERT INTO telemetry
               (time, site, device_id, temp_c, hum_pct, seq,
                aqi, tvoc_ppb, eco2_ppm, ens_valid, sens, rssi, fw)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT DO NOTHING""",
        (datetime.fromtimestamp(ts, tz=timezone.utc), site, device_id, temp, hum, seq,
         aqi, tvoc, eco2, ens_valid, sens, rssi, fw),
    )
    if not ok:
        log.error("DROPPED telemetry from %s (DB unavailable)", device_id)


def handle_status(site, device_id, data):
    state = data.get("state")
    if state not in ("online", "offline"):
        raise ValueError(f"invalid state: {state}")
    db.execute(
        """INSERT INTO device_status (device_id, site, state, updated_at)
           VALUES (%s, %s, %s, now())
           ON CONFLICT (device_id) DO UPDATE
           SET site = EXCLUDED.site, state = EXCLUDED.state, updated_at = now()""",
        (device_id, site, state),
    )
    log.info("status %s -> %s", device_id, state)


def ident(data, key):
    v = data.get(key)
    if not isinstance(v, str) or not ID_RE.fullmatch(v):
        raise ValueError(f"invalid {key}")
    return v


def pose_fields(data):
    """Phần chung của pose và detection: giờ, lượt, bản đồ, vị trí robot. ValueError nếu sai."""
    ts = num(data, "ts", 0, 4102444800, required=True)
    # Cho phép đến muộn (robot gửi bù sau khi mất Wi-Fi); giờ mô phỏng Gazebo (từ 0) bị loại ở đây
    if abs(ts - time.time()) > 86400:
        raise ValueError("timestamp too far from server time")
    run_id, map_id = ident(data, "run_id"), ident(data, "map_id")
    x = num(data, "x", -10000, 10000, required=True)
    y = num(data, "y", -10000, 10000, required=True)
    yaw = num(data, "yaw", -6.3, 6.3, required=True)
    seq = num(data, "seq", 0, 2**63 - 1, as_int=True)
    return ts, run_id, map_id, x, y, yaw, seq


def handle_pose(site, device_id, data):
    if data.get("v") != 1:
        raise ValueError(f"unsupported payload version: {data.get('v')}")
    ts, run_id, map_id, x, y, yaw, seq = pose_fields(data)

    if (device_id, run_id) not in _seen:
        _seen.add((device_id, run_id))
        log.info("pose from %s: run %s, map %s", device_id, run_id, map_id)

    ok = db.execute(
        """INSERT INTO robot_pose (time, site, device_id, run_id, map_id, x, y, yaw, seq)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT DO NOTHING""",
        (datetime.fromtimestamp(ts, tz=timezone.utc), site, device_id, run_id, map_id, x, y, yaw, seq),
    )
    if not ok:
        log.error("DROPPED pose from %s (DB unavailable)", device_id)


def handle_detection(site, device_id, data):
    if data.get("v") != 1:
        raise ValueError(f"unsupported payload version: {data.get('v')}")
    ts, run_id, map_id, x, y, yaw, seq = pose_fields(data)
    count = num(data, "count", 0, 100, as_int=True, required=True)
    conf_max = num(data, "conf_max", 0, 1)   # null khi count = 0
    frames = num(data, "frames", 1, 10000, as_int=True, required=True)
    window_s = num(data, "window_s", 0, 600, required=True)
    if window_s <= 0:
        raise ValueError("window_s must be > 0")
    model = ident(data, "model")

    if (device_id, run_id, "detection") not in _seen:
        _seen.add((device_id, run_id, "detection"))
        log.info("detection from %s: run %s, map %s, model %s", device_id, run_id, map_id, model)

    ok = db.execute(
        """INSERT INTO robot_detection
               (time, site, device_id, run_id, map_id, x, y, yaw, seq, count, conf_max, frames, window_s, model)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT DO NOTHING""",
        (datetime.fromtimestamp(ts, tz=timezone.utc), site, device_id, run_id, map_id, x, y, yaw, seq,
         count, conf_max, frames, window_s, model),
    )
    if not ok:
        log.error("DROPPED detection from %s (DB unavailable)", device_id)


HANDLERS = {"telemetry": handle_telemetry, "status": handle_status, "pose": handle_pose,
            "detection": handle_detection}


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        log.error("MQTT connect failed: %s", reason_code)
        return
    log.info("MQTT connected")
    # Subscribe trong on_connect để tự subscribe lại sau mỗi lần reconnect
    client.subscribe([(f"iot/v1/+/+/{kind}", 1) for kind in HANDLERS])


def on_message(client, userdata, msg):
    m = TOPIC_RE.match(msg.topic)
    if not m:
        log.warning("ignored topic %s", msg.topic)
        return
    site, device_id, kind = m.groups()   # tin topic, không tin payload
    try:
        data = json.loads(msg.payload)
        if not isinstance(data, dict):
            raise ValueError("payload is not a JSON object")
        HANDLERS[kind](site, device_id, data)
    except (ValueError, KeyError, TypeError) as e:
        log.warning("bad message on %s: %s | %r", msg.topic, e, msg.payload[:200])
    except psycopg.Error as e:  # vd. chưa chạy migration: không để một tin làm sập cả ingestor
        log.error("DB rejected message on %s: %s", msg.topic, e)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="episense-ingestor")
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.on_connect = on_connect
client.on_message = on_message
client.reconnect_delay_set(min_delay=1, max_delay=30)

signal.signal(signal.SIGTERM, lambda *_: client.disconnect())  # docker stop thoát êm

client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
client.loop_forever()
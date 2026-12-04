"""Alerter v2: cảnh báo chất lượng không khí (AQI / TVOC / eCO2) theo luật trong DB,
cộng với cảnh báo mất kết nối (offline) và lỗi cảm biến (sensor).

SHADOW=1 (mặc định): chỉ ghi sự kiện vào DB và log, KHÔNG gửi Telegram.
SHADOW=0: gửi Telegram thật.
Logic quyết định nằm ở rules.py và health.py (thuần, có unit test); file này chỉ lo I/O.
"""
import json
import logging
import os
import re
import signal
import threading
import time
from datetime import datetime, timedelta, timezone

import paho.mqtt.client as mqtt
import psycopg
from psycopg.types.json import Jsonb

from health import HealthEngine
from messages import render
from notifier import notify
from rules import Rule, RuleEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("alerter2")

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

SHADOW = os.environ.get("SHADOW", "1") != "0"
REFRESH_S = int(os.environ.get("RULES_REFRESH_S", "30"))
TICK_S = int(os.environ.get("TICK_S", "10"))
NOTIFY_COOLDOWN_S = int(os.environ.get("NOTIFY_COOLDOWN_S", "600"))
# Sức khỏe thiết bị
OFFLINE_AFTER_S = int(os.environ.get("OFFLINE_AFTER_S", "180"))  # node cố định gửi mỗi 15 s
ROBOT_OFFLINE_AFTER_S = int(os.environ.get("ROBOT_OFFLINE_AFTER_S", "120"))
ROBOT_OFFLINE_NOTIFY = os.environ.get("ROBOT_OFFLINE_NOTIFY", "0") != "0"  # robot hay ra khỏi vùng Wi-Fi: mặc định chỉ ghi log
SENSOR_BAD_S = int(os.environ.get("SENSOR_BAD_S", "300"))
SENSOR_OK_S = int(os.environ.get("SENSOR_OK_S", "120"))

VN = timezone(timedelta(hours=7))  # Việt Nam không có giờ mùa hè, khỏi cần gói tzdata

TOPIC_RE = re.compile(r"^iot/v1/([\w-]+)/([\w-]+)/telemetry$")
RANGES = {"aqi": (1, 5), "tvoc_ppb": (0, 65000), "eco2_ppm": (400, 65000)}  # ngoài khoảng = coi như không có số đo
AIR_SEVERITIES = ("warn", "critical")

lock = threading.Lock()  # callback MQTT và vòng lặp chính chạy ở hai thread khác nhau
engine = RuleEngine(notify_cooldown_s=NOTIFY_COOLDOWN_S)
health = HealthEngine(cooldown_s=NOTIFY_COOLDOWN_S, sensor_bad_s=SENSOR_BAD_S, sensor_ok_s=SENSOR_OK_S)
names = {}  # device_id -> tên hiển thị
skipped = {}  # device_id -> (retired_at, maintenance_until)


class Db:
    def __init__(self):
        self.conn = None

    def run(self, sql, params=(), fetch=False):
        for _ in range(2):
            try:
                if self.conn is None or self.conn.closed:
                    self.conn = psycopg.connect(autocommit=True, **DB_KW)
                cur = self.conn.execute(sql, params)
                return cur.fetchall() if fetch else True
            except psycopg.OperationalError as e:
                log.warning("DB error: %s", type(e).__name__)
                self.conn = None
                time.sleep(1)
            except psycopg.Error as e:  # lỗi SQL (thiếu bảng, thiếu quyền...): ghi log, không làm sập dịch vụ
                log.error("SQL error: %s", e)
                return None
        return None


db = Db()


def refresh():
    """Nạp lại luật và thông tin thiết bị từ DB. Lỗi DB thì giữ nguyên trạng thái đang dùng."""
    rows = db.run(
        "SELECT id, scope, metric, severity, open_at, clear_below, open_for_s, close_for_s, notify "
        "FROM alert_rules WHERE enabled",
        fetch=True,
    )
    if rows is not None:
        rules = [Rule(r[0], r[1], r[2], r[3], float(r[4]), float(r[5]), float(r[6]), float(r[7]), bool(r[8])) for r in rows]
        with lock:
            changed = rules != engine.rules
            engine.set_rules(rules)
        if changed:
            log.info("Đã nạp %d luật", len(rules))
    devs = db.run("SELECT device_id, display_name, retired_at, maintenance_until, kind FROM devices", fetch=True)
    if devs is not None:
        now = time.time()
        with lock:
            names.clear()
            skipped.clear()
            for d_id, disp, retired, maint, kind in devs:
                names[d_id] = disp or d_id
                skipped[d_id] = (retired, maint)
                if retired is not None:
                    health.forget(d_id)
                elif kind == "mobile":
                    health.track(d_id, ROBOT_OFFLINE_AFTER_S, ROBOT_OFFLINE_NOTIFY, now)
                else:
                    health.track(d_id, OFFLINE_AFTER_S, True, now)


def under_skip(device_id):
    """Thiết bị đã loại bỏ hoặc đang bảo trì thì không đánh giá."""
    retired, maint = skipped.get(device_id, (None, None))
    if retired is not None:
        return True
    return maint is not None and maint > datetime.now(timezone.utc)


def restore_state():
    """Khôi phục cảnh báo đang mở sau khi restart: sự kiện cuối của mỗi (thiết bị, loại) là 'open'."""
    rows = db.run(
        "SELECT DISTINCT ON (device_id, severity) device_id, severity, kind, notified, time "
        "FROM air_alert_events WHERE shadow = %s ORDER BY device_id, severity, time DESC",
        (SHADOW,),
        fetch=True,
    )
    restored = []
    for device_id, sev, kind, notified, t in rows or []:
        if kind == "open":
            target = engine if sev in AIR_SEVERITIES else health
            target.restore_open(device_id, sev, opened_at=t.timestamp(), notified=notified)
            restored.append(f"{device_id}/{sev}")
    log.info("Cảnh báo đang mở từ trước: %s", restored or "không có")


def clean(data):
    """Chỉ lấy số đo hợp lệ; thiếu hoặc ngoài khoảng thì bỏ."""
    v = data.get("ens_valid")
    s = data.get("sens")
    out = {"ens_valid": v if type(v) is int else -1, "sens": s if type(s) is int else None}
    for metric, (lo, hi) in RANGES.items():
        x = data.get(metric)
        if isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi:
            out[metric] = float(x)
    return out


def emit(ev):
    name = names.get(ev.device_id, ev.device_id)
    when = datetime.now(VN).strftime("%H:%M:%S %d/%m/%Y")
    text = render(ev, name, when)
    db.run(
        "INSERT INTO air_alert_events (device_id, severity, kind, notified, shadow, detail, text) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (ev.device_id, ev.severity, ev.kind, ev.notify, SHADOW, Jsonb(ev.detail), text),
    )
    tag = "SHADOW" if SHADOW else "LIVE"
    log.warning("[%s] %s %s/%s notify=%s | %s", tag, ev.kind.upper(), ev.device_id, ev.severity, ev.notify,
                text.replace("\n", " | "))
    if ev.notify and not SHADOW:
        try:
            notify(text)
        except Exception as e:  # lỗi Telegram không được làm sập vòng xử lý
            log.error("Gửi Telegram lỗi: %s", type(e).__name__)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        log.error("MQTT connect failed: %s", reason_code)
        return
    log.info("MQTT connected (SHADOW=%s)", SHADOW)
    client.subscribe([("iot/v1/+/+/telemetry", 0)])


def on_message(client, userdata, msg):
    m = TOPIC_RE.match(msg.topic)
    if not m:
        return
    device_id = m.group(2)
    try:
        data = json.loads(msg.payload)
        if not isinstance(data, dict) or data.get("v") != 2:
            return  # chỉ xử lý payload v2 (có aqi/tvoc/eco2)
        sample = clean(data)
        now = time.time()
        with lock:
            if under_skip(device_id):
                return
            events = engine.evaluate(device_id, sample, now) + health.on_sample(device_id, sample, now)
        for ev in events:
            emit(ev)
    except (ValueError, TypeError) as e:
        log.warning("bad message on %s: %s", msg.topic, e)


stop = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stop.set())

refresh()
restore_state()
log.info("Cấu hình: OFFLINE_AFTER_S=%s ROBOT_OFFLINE_AFTER_S=%s SENSOR_BAD_S=%s SENSOR_OK_S=%s",
         OFFLINE_AFTER_S, ROBOT_OFFLINE_AFTER_S, SENSOR_BAD_S, SENSOR_OK_S)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="episense-alerter-air")
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.on_connect = on_connect
client.on_message = on_message
client.reconnect_delay_set(min_delay=1, max_delay=30)
client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
client.loop_start()

last_refresh = time.time()
while not stop.is_set():
    stop.wait(TICK_S)
    if stop.is_set():
        break
    now = time.time()
    with lock:
        for d_id in list(skipped):
            if under_skip(d_id):
                health.touch(d_id, now)  # bảo trì/loại bỏ: không báo offline
        events = health.tick(now)
    for ev in events:
        emit(ev)
    if now - last_refresh >= REFRESH_S:
        refresh()
        last_refresh = now

client.loop_stop()
client.disconnect()

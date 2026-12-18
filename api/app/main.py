# api/app/main.py
import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Path, Query, Request, Depends, Response
from fastapi.responses import StreamingResponse
from app.realtime import Hub, poll_loop
from pydantic import BaseModel, Field
from app import admin, auth, chat, heatmap, patrol
from app.db import pool, query, rw_pool
from app.levels import EDGES, LEVEL_NAME, build_overview
from app.policy import PERMS

hub = Hub()

DEVICE_ID = Path(pattern=r"^[A-Za-z0-9_-]{1,32}$")  # whitelist ký tự
MAX_POINTS = 2000                                    # trần số điểm mỗi lần trả về

@asynccontextmanager
async def lifespan(app: FastAPI):
    await pool.open()
    await rw_pool.open()
    task = asyncio.create_task(poll_loop(query, hub))   # 1 vòng poll chung
    yield
    task.cancel()
    await pool.close()
    await rw_pool.close()


app = FastAPI(
    title="EpiSense API", version="1", lifespan=lifespan,
    dependencies=[Depends(auth.require_user)],        # mọi route đều phải đăng nhập
    docs_url=None, redoc_url=None, openapi_url=None,  # tắt tài liệu tự sinh
)


app.state.query = query          # auth.require_user dùng để đối chiếu phiên với DB
app.include_router(admin.router)
app.include_router(patrol.router)
app.include_router(heatmap.router)
app.include_router(chat.router)


@app.get("/healthz")
async def healthz():
    await query("SELECT 1", ())          # kiểm tra cả đường tới DB
    return {"ok": True}


@app.get("/api/v1/devices")
async def devices(include_retired: bool = False):
    return await query(
        """SELECT COALESCE(d.device_id, s.device_id)      AS device_id,
                  COALESCE(d.display_name, s.device_id)   AS display_name,
                  COALESCE(d.kind, 'fixed')               AS kind,
                  COALESCE(d.site, s.site)                AS site,
                  d.location_label,
                  d.retired_at,
                  COALESCE(s.state, 'unknown')            AS state,
                  s.updated_at
           FROM devices d
           FULL JOIN device_status s ON s.device_id = d.device_id
           WHERE d.retired_at IS NULL OR %s
           ORDER BY (d.retired_at IS NOT NULL), COALESCE(d.device_id, s.device_id)""",
        (include_retired,))


@app.get("/api/v1/overview")
async def overview():
    devs = await query(
        """SELECT d.device_id, d.display_name, d.kind, d.site,
                  COALESCE(s.state, 'unknown') AS state,
                  CASE WHEN d.maintenance_until > now() THEN d.maintenance_until END AS maintenance_until,
                  t.received_at AS last_seen,
                  t.time, t.temp_c, t.hum_pct, t.aqi, t.tvoc_ppb, t.eco2_ppm, t.ens_valid, t.sens
           FROM devices d
           LEFT JOIN device_status s ON s.device_id = d.device_id
           LEFT JOIN LATERAL (
               SELECT * FROM telemetry WHERE device_id = d.device_id ORDER BY time DESC LIMIT 1
           ) t ON true
           WHERE d.retired_at IS NULL
           ORDER BY d.device_id""", ())
    # Đang mở = sự kiện thật (không shadow) cuối cùng của mỗi (thiết bị, loại) là 'open'
    open_alerts = await query(
        """SELECT device_id, severity AS type, time AS opened_at
           FROM (SELECT DISTINCT ON (device_id, severity) device_id, severity, kind, time
                 FROM air_alert_events
                 WHERE shadow = false
                 ORDER BY device_id, severity, time DESC, id DESC) e
           WHERE kind = 'open'
           ORDER BY device_id, severity""", ())
    return build_overview(devs, open_alerts)


@app.get("/api/v1/config/rules")
async def config_rules():
    # Trả luật thô: web tự áp "luật theo device_id ghi đè luật '*'" như alerter2
    rules = await query(
        """SELECT scope, metric, severity, open_at, clear_below, open_for_s, close_for_s
           FROM alert_rules
           WHERE enabled
           ORDER BY scope, metric, open_at""", ())
    return {"levels": {"names": LEVEL_NAME, "edges": EDGES}, "rules": rules}


@app.get("/api/v1/devices/{device_id}/latest")
async def latest(device_id: str = DEVICE_ID):
    rows = await query(
        "SELECT time, site, temp_c, hum_pct, aqi, tvoc_ppb, eco2_ppm, ens_valid, sens, rssi "
        "FROM telemetry WHERE device_id = %s ORDER BY time DESC LIMIT 1", (device_id,))
    if not rows:
        raise HTTPException(404, "device not found")
    return rows[0]


@app.get("/api/v1/devices/{device_id}/telemetry")
async def telemetry(
    device_id: str = DEVICE_ID,
    hours: int = Query(1, ge=1, le=168),
    bucket_s: int = Query(60, ge=10, le=3600),
):
    if hours * 3600 // bucket_s > MAX_POINTS:
        raise HTTPException(422, f"quá nhiều điểm (>{MAX_POINTS}), hãy tăng bucket_s")
    # Chỉ tính các chỉ số khí trên số đo hợp lệ (ens_valid = 0); ens_valid trả về là mức xấu nhất trong khoảng
    return await query(
        """SELECT time_bucket(%s * interval '1 second', time) AS t,
                  avg(temp_c)::float8 AS temp_c,
                  avg(hum_pct)::float8 AS hum_pct,
                  max(aqi)       FILTER (WHERE ens_valid = 0) AS aqi,
                  (avg(tvoc_ppb) FILTER (WHERE ens_valid = 0))::float8 AS tvoc_ppb,
                  max(tvoc_ppb)  FILTER (WHERE ens_valid = 0) AS tvoc_max,
                  (avg(eco2_ppm) FILTER (WHERE ens_valid = 0))::float8 AS eco2_ppm,
                  max(eco2_ppm)  FILTER (WHERE ens_valid = 0) AS eco2_max,
                  max(ens_valid) AS ens_valid
           FROM telemetry
           WHERE device_id = %s AND time > now() - %s * interval '1 hour'
           GROUP BY t ORDER BY t""",
        (bucket_s, device_id, hours))


@app.get("/api/v1/air-alerts")
async def air_alerts(device_id: str | None = Query(None, pattern=r"^[A-Za-z0-9_-]{1,32}$"),
                     hours: int = Query(168, ge=1, le=2160),
                     limit: int = Query(100, ge=1, le=500)):
    # Một đợt = từ 'open' đầu tiên tới 'close' kế tiếp của cùng (thiết bị, loại); sự kiện lặp bị bỏ.
    # Trả đợt còn mở, và đợt đã đóng trong khoảng `hours`.
    # shortcut: quét cả bảng air_alert_events, thêm retention hoặc lọc theo thời gian khi bảng lớn
    return await query(
        """SELECT id, device_id, severity AS type, time AS opened_at, closed_at, detail
           FROM (SELECT *, lead(time) OVER (PARTITION BY device_id, severity ORDER BY time, id) AS closed_at
                 FROM (SELECT id, time, device_id, severity, kind, detail,
                              lag(kind) OVER (PARTITION BY device_id, severity ORDER BY time, id) AS prev_kind
                       FROM air_alert_events
                       WHERE shadow = false AND (%s::text IS NULL OR device_id = %s)) e
                 WHERE kind IS DISTINCT FROM prev_kind) p
           WHERE kind = 'open' AND (closed_at IS NULL OR closed_at > now() - %s * interval '1 hour')
           ORDER BY (closed_at IS NOT NULL), time DESC
           LIMIT %s""", (device_id, device_id, hours, limit))


@app.get("/api/v1/stream")
async def stream(request: Request):
    q = hub.subscribe()
    if q is None:
        raise HTTPException(503, "quá nhiều client")

    async def gen():
        checked = time.monotonic()
        try:
            yield "retry: 3000\n\n"              # trình duyệt tự nối lại sau 3 giây
            for msg in hub.snapshot_messages():  # client mới vào có số liệu ngay
                yield msg
            while True:
                if time.monotonic() - checked >= 30:  # phiên bị thu hồi hoặc hết hạn thì cắt luồng
                    checked = time.monotonic()
                    if await auth.current_user(auth.read_session(request), query) is None:
                        break
                try:
                    yield await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    if q not in hub.clients:     # đã bị loại vì quá chậm
                        break
                    yield "event: ping\ndata: {}\n\n"   # heartbeat: là sự kiện thật để trình duyệt thấy
        finally:
            hub.unsubscribe(q)                   # luôn dọn khi client ngắt

    return StreamingResponse(
        gen(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        

class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

@app.post("/api/v1/auth/login")
async def login(body: LoginIn, request: Request, response: Response):
    ip = request.client.host if request.client else "unknown"
    username = body.username.strip().lower()
    if auth.is_blocked(ip, username):
        raise HTTPException(429, "thu lai sau")
    rows = await query(
        "SELECT username, password_hash, role, session_version FROM app_users WHERE username = %s", (username,))
    row = rows[0] if rows else None
    ok = await asyncio.to_thread(
        auth.verify_password, row["password_hash"] if row else None, body.password)
    if not ok:
        auth.record_failure(ip, username)
        raise HTTPException(401, "sai ten dang nhap hoac mat khau")   # thông báo chung, không lộ user có tồn tại
    auth.record_success(ip, username)
    response.set_cookie(
        auth.COOKIE, auth.make_token(row["username"], row["session_version"]),
        max_age=auth.TTL_S, httponly=True, secure=True, samesite="lax", path="/")
    return {"user": row["username"], "role": row["role"]}

@app.post("/api/v1/auth/logout")
async def logout(request: Request, response: Response):
    # session_version mới: cookie này, kể cả bản bị chép đi, hết hiệu lực; thiết bị khác của user cũng bị đăng xuất
    async with rw_pool.connection() as conn:
        await conn.execute("UPDATE app_users SET session_version = nextval('app_session_seq') WHERE username = %s",
                           (request.state.user["u"],))
    response.delete_cookie(auth.COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return {"ok": True}

@app.get("/api/v1/auth/me")
async def me(request: Request):
    user = request.state.user
    return {"user": user["u"], "role": user["r"], "perms": sorted(PERMS.get(user["r"], ())), "csrf": user["c"]}
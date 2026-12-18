# api/app/heatmap.py
"""Mật độ muỗi tại từng waypoint, từ robot_detection (chỉ đọc). Đăng nhập đã được kiểm ở dependency toàn cục."""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from app.db import query
from app.maps import ID_PATTERN, load_waypoints
from app.patrol import MAPS_DIR, _map_or_error

log = logging.getLogger("heatmap")
router = APIRouter(prefix="/api/v1/robot")

DEFAULT_WINDOW = timedelta(hours=24)
MAX_RUNS = 100
RADIUS_M = 1.0             # đủ cho sai số định vị; các waypoint phải cách nhau hơn 2 m để không chồng nhau
EMPTY = {"n": 0, "mean": None, "max": None, "frames": 0, "seconds": 0}


async def by_waypoint(points, map_id, t_from, t_to, run_id, model):
    """Gộp mỗi lần quan sát vào waypoint gần nhất trong RADIUS_M; name NULL là các lần ở ngoài mọi waypoint."""
    return await query(
        """SELECT w.name,
                  count(*)          AS n,
                  avg(d.count)::float AS mean,
                  max(d.count)      AS max,
                  sum(d.frames)::int AS frames,
                  sum(d.window_s)::float AS seconds,
                  min(d.window_s)::float AS wmin,
                  max(d.window_s)::float AS wmax
           FROM robot_detection d
           LEFT JOIN LATERAL (
               SELECT p.name
               FROM unnest(%s::text[], %s::float8[], %s::float8[]) AS p(name, x, y)
               WHERE (d.x - p.x) ^ 2 + (d.y - p.y) ^ 2 <= %s::float8 ^ 2
               ORDER BY (d.x - p.x) ^ 2 + (d.y - p.y) ^ 2
               LIMIT 1
           ) w ON true
           WHERE d.map_id = %s AND d.time >= %s AND d.time < %s
             AND (%s::text IS NULL OR d.run_id = %s)
             AND (%s::text IS NULL OR d.model = %s)
           GROUP BY w.name""",
        ([p["name"] for p in points], [p["x"] for p in points], [p["y"] for p in points], RADIUS_M,
         map_id, t_from, t_to, run_id, run_id, model, model))


@router.get("/heatmap")
async def heatmap(
    map_id: str = Query(pattern=ID_PATTERN),
    t_from: datetime | None = Query(None, alias="from"),
    t_to: datetime | None = Query(None, alias="to"),
    run_id: str | None = Query(None, pattern=ID_PATTERN),
    model: str | None = Query(None, pattern=ID_PATTERN),
    min_obs: int = Query(3, ge=1, le=100),
):
    _map_or_error(map_id)
    try:
        points = load_waypoints(MAPS_DIR, map_id)
    except (ValueError, OSError) as e:
        log.error("waypoint của bản đồ %s lỗi: %s", map_id, e)
        raise HTTPException(500, "danh sách waypoint trên server không đọc được") from None
    t_to = (t_to or datetime.now(timezone.utc))
    t_from = t_from or t_to - DEFAULT_WINDOW
    # giờ không ghi múi giờ coi như UTC (cột time là timestamptz)
    t_from, t_to = (t if t.tzinfo else t.replace(tzinfo=timezone.utc) for t in (t_from, t_to))
    if t_from >= t_to:
        raise HTTPException(422, "khoảng thời gian không hợp lệ")
    rows = {r["name"]: r for r in await by_waypoint(points or [], map_id, t_from, t_to, run_id, model)}
    outside = rows.pop(None, EMPTY)["n"]
    # độ dài cửa sổ do robot đặt, đo bằng window_s trong từng tin: trả khoảng thật để giao diện không phải đoán
    window_s = {"min": min(r["wmin"] for r in rows.values()), "max": max(r["wmax"] for r in rows.values())} if rows else None
    waypoints = None           # null = server chưa có danh sách waypoint của bản đồ này
    if points is not None:
        # waypoint chưa có lần quan sát nào vẫn trả (n = 0), để biết chỗ nào thiếu dữ liệu
        waypoints = [{**p, **{k: rows.get(p["name"], EMPTY)[k] for k in EMPTY}} for p in points]
        for w in waypoints:
            w["enough"] = w["n"] >= min_obs
    return {
        "map_id": map_id, "radius": RADIUS_M, "min_obs": min_obs, "from": t_from, "to": t_to,
        "total_obs": sum(r["n"] for r in rows.values()), "outside_obs": outside, "window_s": window_s,
        "waypoints": waypoints,
    }


@router.get("/runs")
async def runs(map_id: str = Query(pattern=ID_PATTERN)):
    """Các lượt có số liệu phát hiện muỗi trên bản đồ này, mới nhất trước."""
    return await query(
        """SELECT d.run_id, min(d.time) AS started_at, max(d.time) AS ended_at,
                  count(*) AS obs,
                  count(*) FILTER (WHERE d.count > 0) AS positive,
                  max(d.count) AS max_count,
                  array_agg(DISTINCT d.model ORDER BY d.model) AS models
           FROM robot_detection d
           WHERE d.map_id = %s
           GROUP BY d.run_id
           ORDER BY started_at DESC
           LIMIT %s""", (map_id, MAX_RUNS))

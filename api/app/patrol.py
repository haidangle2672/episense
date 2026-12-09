# api/app/patrol.py
"""Bản đồ và lượt tuần tra của robot (chỉ đọc). Đăng nhập đã được kiểm ở dependency toàn cục."""
import logging
import os

from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import FileResponse

from app.db import query
from app.levels import build_reading
from app.maps import ID_PATTERN, load_map

log = logging.getLogger("patrol")
router = APIRouter(prefix="/api/v1")

MAPS_DIR = os.environ.get("MAPS_DIR", "/maps")
MAX_POINTS = 2000          # lượt dài hơn thì lấy thưa đều
AIR_WINDOW_S = 3           # robot gửi số đo mỗi 2 giây: xa hơn mức này coi như không có số đo
DEVICE_PATTERN = r"^[A-Za-z0-9_-]{1,32}$"


def _map_or_error(map_id: str):
    try:
        info = load_map(MAPS_DIR, map_id)
    except (ValueError, OSError) as e:
        log.error("bản đồ %s lỗi: %s", map_id, e)
        raise HTTPException(500, "bản đồ trên server không đọc được") from None
    if info is None:
        raise HTTPException(404, "chưa có bản đồ này")
    return info


@router.get("/maps/{map_id}")
async def map_info(map_id: str = Path(pattern=ID_PATTERN)):
    return _map_or_error(map_id)


@router.get("/maps/{map_id}/image")
async def map_image(map_id: str = Path(pattern=ID_PATTERN)):
    _map_or_error(map_id)
    return FileResponse(os.path.join(MAPS_DIR, f"{map_id}.png"), media_type="image/png",
                        headers={"Cache-Control": "private, no-cache"})


@router.get("/patrols")
async def patrols(device_id: str | None = Query(None, pattern=DEVICE_PATTERN), limit: int = Query(50, ge=1, le=200)):
    return await query(
        """SELECT device_id, run_id, max(map_id) AS map_id,
                  min(time) AS started_at, max(time) AS ended_at, count(*) AS points,
                  max(received_at) > now() - interval '30 seconds' AS active
           FROM robot_pose
           WHERE %s::text IS NULL OR device_id = %s
           GROUP BY device_id, run_id
           ORDER BY started_at DESC
           LIMIT %s""", (device_id, device_id, limit))


@router.get("/patrols/{device_id}/{run_id}")
async def patrol(device_id: str = Path(pattern=DEVICE_PATTERN), run_id: str = Path(pattern=ID_PATTERN)):
    # Ghép mỗi điểm vị trí với số đo gần nhất về thời gian của cùng thiết bị
    rows = await query(
        """WITH p AS (
               SELECT time, device_id, map_id, x, y, yaw,
                      count(*) OVER () AS n, row_number() OVER (ORDER BY time) - 1 AS i
               FROM robot_pose
               WHERE device_id = %s AND run_id = %s
           )
           SELECT p.time AS pose_time, p.map_id, p.x, p.y, p.yaw,
                  a.time, a.temp_c, a.hum_pct, a.aqi, a.tvoc_ppb, a.eco2_ppm, a.ens_valid, a.sens
           FROM p
           LEFT JOIN LATERAL (
               SELECT t.time, t.temp_c, t.hum_pct, t.aqi, t.tvoc_ppb, t.eco2_ppm, t.ens_valid, t.sens
               FROM telemetry t
               WHERE t.device_id = p.device_id
                 AND t.time BETWEEN p.time - make_interval(secs => %s) AND p.time + make_interval(secs => %s)
               ORDER BY abs(extract(epoch FROM t.time - p.time))
               LIMIT 1
           ) a ON true
           WHERE mod(p.i, greatest(1, (p.n + %s - 1) / %s)) = 0
           ORDER BY p.time""",
        (device_id, run_id, AIR_WINDOW_S, AIR_WINDOW_S, MAX_POINTS, MAX_POINTS))
    if not rows:
        raise HTTPException(404, "không có lượt này")
    return {
        "device_id": device_id, "run_id": run_id, "map_id": rows[0]["map_id"],
        "points": [{"time": r["pose_time"], "x": r["x"], "y": r["y"], "yaw": r["yaw"], "reading": build_reading(r)}
                   for r in rows],
    }

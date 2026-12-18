# api/app/heatmap.py
"""Heatmap mật độ muỗi từ robot_detection (chỉ đọc). Đăng nhập đã được kiểm ở dependency toàn cục."""
import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from app.db import query
from app.maps import ID_PATTERN
from app.patrol import _map_or_error

router = APIRouter(prefix="/api/v1/robot")

DEFAULT_WINDOW = timedelta(hours=24)
MAX_RUNS = 100


async def heatmap_cells(map_id, ox, oy, cell, t_from, t_to, run_id, model):
    """Gom các lần quan sát vào ô vuông `cell` mét, gióng theo gốc bản đồ (ox, oy)."""
    return await query(
        """SELECT floor((d.x - %s::float8) / %s::float8)::int AS ix,
                  floor((d.y - %s::float8) / %s::float8)::int AS iy,
                  count(*)          AS n,
                  avg(d.count)::float AS mean,
                  max(d.count)      AS max,
                  sum(d.frames)::int AS frames,
                  sum(d.window_s)::float AS seconds,
                  min(d.window_s)::float AS wmin,
                  max(d.window_s)::float AS wmax
           FROM robot_detection d
           WHERE d.map_id = %s AND d.time >= %s AND d.time < %s
             AND (%s::text IS NULL OR d.run_id = %s)
             AND (%s::text IS NULL OR d.model = %s)
           GROUP BY 1, 2
           ORDER BY 1, 2""",
        (ox, cell, oy, cell, map_id, t_from, t_to, run_id, run_id, model, model))


@router.get("/heatmap")
async def heatmap(
    map_id: str = Query(pattern=ID_PATTERN),
    t_from: datetime | None = Query(None, alias="from"),
    t_to: datetime | None = Query(None, alias="to"),
    run_id: str | None = Query(None, pattern=ID_PATTERN),
    model: str | None = Query(None, pattern=ID_PATTERN),
    cell: float = Query(0.5, ge=0.25, le=5),
    min_obs: int = Query(3, ge=1, le=100),
):
    info = _map_or_error(map_id)
    t_to = (t_to or datetime.now(timezone.utc))
    t_from = t_from or t_to - DEFAULT_WINDOW
    # giờ không ghi múi giờ coi như UTC (cột time là timestamptz)
    t_from, t_to = (t if t.tzinfo else t.replace(tzinfo=timezone.utc) for t in (t_from, t_to))
    if not (math.isfinite(cell) and t_from < t_to):
        raise HTTPException(422, "khoảng thời gian không hợp lệ")
    ox, oy = info["origin"]
    rows = await heatmap_cells(map_id, ox, oy, cell, t_from, t_to, run_id, model)
    cells = [{**{k: v for k, v in r.items() if k not in ("wmin", "wmax")}, "enough": r["n"] >= min_obs} for r in rows]
    # độ dài cửa sổ do robot đặt, đo bằng window_s trong từng tin: trả khoảng thật để giao diện không phải đoán
    window_s = {"min": min(r["wmin"] for r in rows), "max": max(r["wmax"] for r in rows)} if rows else None
    return {
        "map_id": map_id, "cell": cell, "origin": info["origin"], "resolution": info["resolution"],
        "min_obs": min_obs, "from": t_from, "to": t_to, "total_obs": sum(r["n"] for r in rows), "window_s": window_s,
        "cells": cells,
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

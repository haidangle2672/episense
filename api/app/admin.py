# api/app/admin.py
"""Quản trị user, luật cảnh báo, nhật ký. Mỗi thao tác ghi đi cùng một dòng audit_log trong CÙNG transaction.

Đăng nhập và CSRF đã được kiểm ở dependency toàn cục (auth.require_user); ở đây chỉ kiểm quyền.
"""
import asyncio
from typing import Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from app import auth
from app.db import query, rw_pool
from app.policy import rule_error

router = APIRouter(prefix="/api/v1/admin")

Role = Literal["admin", "operator", "viewer"]
USERNAME = Path(min_length=1, max_length=64)
RULE_COLUMNS = "id, scope, metric, severity, open_at, clear_below, open_for_s, close_for_s, notify, enabled"


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")  # gõ sai tên trường thì báo lỗi, không im lặng bỏ qua


class UserCreate(_Body):
    username: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{1,31}$")
    password: str = Field(min_length=12, max_length=256)
    role: Role = "viewer"


class UserUpdate(_Body):
    role: Role | None = None
    password: str | None = Field(None, min_length=12, max_length=256)


class RuleUpdate(_Body):
    open_at: float | None = Field(None, allow_inf_nan=False)
    clear_below: float | None = Field(None, allow_inf_nan=False)
    open_for_s: int | None = None
    close_for_s: int | None = None
    notify: bool | None = None
    enabled: bool | None = None


async def audit(conn, request: Request, action: str, target: str, detail: dict):
    await conn.execute(
        "INSERT INTO audit_log (actor, action, target, detail, ip) VALUES (%s, %s, %s, %s, %s)",
        (request.state.user["u"], action, target, Jsonb(detail), request.client.host if request.client else None))


async def one(conn, sql: str, params: tuple):
    return await (await conn.execute(sql, params)).fetchone()


# ---- Người dùng ----

@router.get("/users", dependencies=[auth.require("users:manage")])
async def list_users():
    return await query("SELECT username, role, created_at FROM app_users ORDER BY username", ())


@router.post("/users", status_code=201, dependencies=[auth.require("users:manage")])
async def create_user(body: UserCreate, request: Request):
    password_hash = await asyncio.to_thread(auth.hash_password, body.password)
    async with rw_pool.connection() as conn:
        row = await one(
            conn,
            "INSERT INTO app_users (username, password_hash, role) VALUES (%s, %s, %s) "
            "ON CONFLICT (username) DO NOTHING RETURNING username, role",
            (body.username, password_hash, body.role))
        if row is None:
            raise HTTPException(409, "tên đăng nhập đã tồn tại")
        await audit(conn, request, "user.create", body.username, {"role": body.role})
    return row


@router.patch("/users/{username}", dependencies=[auth.require("users:manage")])
async def update_user(body: UserUpdate, request: Request, username: str = USERNAME):
    if body.role is None and body.password is None:
        raise HTTPException(422, "không có gì để đổi")
    # Không tự đổi role (và không tự xóa) thì hệ thống luôn còn ít nhất admin đang thao tác
    if body.role is not None and username == request.state.user["u"]:
        raise HTTPException(400, "không thể tự đổi role của chính mình")
    password_hash = await asyncio.to_thread(auth.hash_password, body.password) if body.password else None
    async with rw_pool.connection() as conn:
        # session_version mới: mọi phiên cũ của user này hết hiệu lực ngay
        row = await one(
            conn,
            "UPDATE app_users SET role = COALESCE(%s, role), password_hash = COALESCE(%s, password_hash), "
            "session_version = nextval('app_session_seq') WHERE username = %s RETURNING username, role",
            (body.role, password_hash, username))
        if row is None:
            raise HTTPException(404, "không có user này")
        await audit(conn, request, "user.update", username,
                    {"role": row["role"], "password_changed": body.password is not None})
    return row


@router.delete("/users/{username}", dependencies=[auth.require("users:manage")])
async def delete_user(request: Request, username: str = USERNAME):
    if username == request.state.user["u"]:
        raise HTTPException(400, "không thể tự xóa chính mình")
    async with rw_pool.connection() as conn:
        row = await one(conn, "DELETE FROM app_users WHERE username = %s RETURNING role", (username,))
        if row is None:
            raise HTTPException(404, "không có user này")
        await audit(conn, request, "user.delete", username, {"role": row["role"]})
    return {"ok": True}


# ---- Luật cảnh báo (alerter2 nạp lại mỗi 30 giây) ----

@router.get("/rules", dependencies=[auth.require("rules:write")])
async def list_rules():
    return await query(
        f"SELECT {RULE_COLUMNS}, updated_at, updated_by FROM alert_rules ORDER BY scope, metric, open_at", ())


@router.patch("/rules/{rule_id}", dependencies=[auth.require("rules:write")])
async def update_rule(body: RuleUpdate, request: Request, rule_id: int = Path(ge=1, le=2**31 - 1)):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "không có gì để đổi")
    async with rw_pool.connection() as conn:
        old = await one(conn, f"SELECT {RULE_COLUMNS} FROM alert_rules WHERE id = %s FOR UPDATE", (rule_id,))
        if old is None:
            raise HTTPException(404, "không có luật này")
        new = {**old, **changes}
        error = rule_error(new)
        if error:
            raise HTTPException(422, error)
        # alerter2 không đóng được cảnh báo đang mở nếu mức đó không còn luật nào
        if old["scope"] == "*" and old["enabled"] and not new["enabled"]:
            other = await one(
                conn, "SELECT 1 FROM alert_rules WHERE scope = '*' AND severity = %s AND enabled AND id <> %s LIMIT 1",
                (old["severity"], rule_id))
            if other is None:
                raise HTTPException(409, "phải còn ít nhất một luật bật cho mức này; muốn im lặng thì tắt notify")
        await conn.execute(
            "UPDATE alert_rules SET open_at = %s, clear_below = %s, open_for_s = %s, close_for_s = %s, "
            "notify = %s, enabled = %s, updated_at = now(), updated_by = %s WHERE id = %s",
            (new["open_at"], new["clear_below"], new["open_for_s"], new["close_for_s"],
             new["notify"], new["enabled"], request.state.user["u"], rule_id))
        await audit(conn, request, "rule.update", f"{old['scope']}/{old['metric']}/{old['severity']}",
                    {"before": {k: old[k] for k in changes}, "after": changes})
    return new


# ---- Nhật ký ----

@router.get("/audit", dependencies=[auth.require("audit:read")])
async def list_audit(limit: int = Query(100, ge=1, le=500)):
    return await query(
        "SELECT id, time, actor, action, target, detail, ip FROM audit_log ORDER BY id DESC LIMIT %s", (limit,))

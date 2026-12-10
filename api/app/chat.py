# api/app/chat.py
"""POST /api/v1/chat (2.6b): chatbot hỏi đáp dữ liệu. Đăng nhập + CSRF đã kiểm ở dependency toàn cục.

Mọi người đăng nhập đều dùng được vì tool chỉ trả dữ liệu mà viewer vốn đã đọc được (chat_tools.py).
Giới hạn số câu hỏi đếm từ audit_log nên không mất khi api khởi động lại."""
import asyncio
import json
import logging
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app import chat_loop, chat_tools
from app.admin import audit
from app.db import query, rw_pool

log = logging.getLogger("chat")
router = APIRouter(prefix="/api/v1")

API_KEY = os.environ.get("LLM_API_KEY", "")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.anthropic.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "claude-haiku-5-5")
MAX_TOKENS = 800
TIMEOUT_S = 45
PER_HOUR = int(os.environ.get("CHAT_PER_HOUR", 20))   # mỗi người
PER_DAY = int(os.environ.get("CHAT_PER_DAY", 200))    # cả hệ thống: trần chi phí
# Khóa API không bao giờ được đi qua kênh không mã hóa (trừ vòng lặp nội bộ khi test)
if API_KEY and not BASE_URL.startswith(("https://", "http://127.0.0.1", "http://localhost")):
    raise RuntimeError("LLM_BASE_URL phai bat dau bang https://")

_SLOTS = asyncio.Semaphore(2)   # tối đa 2 câu hỏi chạy cùng lúc, đỡ vượt hạn mức khi bị bấm dồn


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Turn(_Body):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=chat_loop.MAX_ASSISTANT_CHARS)


class ChatIn(_Body):
    messages: list[Turn] = Field(max_length=chat_loop.MAX_TURNS)


def _post(payload):
    req = urllib.request.Request(
        f"{BASE_URL}/v1/messages", data=json.dumps(payload).encode(), method="POST",
        headers={"x-api-key": API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise chat_loop.LLMError(f"HTTP {e.code}: {e.read(300).decode('utf-8', 'replace')}")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise chat_loop.LLMError(type(e).__name__)


async def _call(payload):
    # shortcut: urllib chạy trong thread (không thêm thư viện HTTP), đủ cho tối đa 2 câu hỏi đồng thời
    return await asyncio.to_thread(_post, payload)


@router.post("/chat")
async def chat(body: ChatIn, request: Request):
    if not API_KEY:
        raise HTTPException(503, "chatbot chưa được cấu hình")
    turns = [t.model_dump() for t in body.messages]
    problem = chat_loop.check_turns(turns)
    if problem:
        raise HTTPException(422, problem)
    if _SLOTS.locked():
        raise HTTPException(429, "chatbot đang bận, thử lại sau ít giây")
    user = request.state.user["u"]
    async with _SLOTS:
        rows = await query(
            """SELECT count(*) FILTER (WHERE actor = %s AND time > now() - interval '1 hour') AS mine, count(*) AS today
               FROM audit_log WHERE action = 'chat.ask' AND time > now() - interval '24 hours'""", (user,))
        mine, today = rows[0]["mine"], rows[0]["today"]
        if mine >= PER_HOUR:
            raise HTTPException(429, f"Bạn đã hỏi {PER_HOUR} câu trong 1 giờ qua, hãy thử lại sau")
        if today >= PER_DAY:
            raise HTTPException(429, "Hệ thống đã đạt giới hạn số câu hỏi hôm nay, hãy thử lại vào ngày mai")
        result, error = None, None
        try:
            result = await chat_loop.converse(
                turns, _call, chat_tools.run_tool, chat_tools.TOOLS,
                chat_loop.system_prompt(datetime.now(timezone.utc)), MODEL, MAX_TOKENS)
        except chat_loop.LLMError as e:
            log.warning("LLM lỗi: %s", e)
            error = "llm_error"
        except chat_loop.TooManyRounds:
            error = "too_many_rounds"
        # Ghi cả khi lỗi: lượt hỏi lỗi giữa chừng vẫn có thể đã tốn tiền
        detail = {"q": turns[-1]["content"][:500], "status": error or "ok"}
        if result:
            detail |= {"tools": [t["name"] for t in result["tools"]], **result["usage"]}
        async with rw_pool.connection() as conn:
            await audit(conn, request, "chat.ask", "chat", detail)
    if error:
        raise HTTPException(502, "Chatbot tạm thời không trả lời được, hãy thử lại sau")
    return {**result, "remaining": PER_HOUR - mine - 1}

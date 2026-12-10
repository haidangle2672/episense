# Test thuần (không cần mạng/DB): python api/test_chat_loop.py
import asyncio
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import chat_loop as cl  # noqa: E402
from app.chat_tools import ToolError  # noqa: E402

u = lambda s: {"role": "user", "content": s}
a = lambda s: {"role": "assistant", "content": s}

# check_turns
assert cl.check_turns([u("hi")]) is None
assert cl.check_turns([u("1"), a("2"), u("3")]) is None
for bad in ([], [a("x")], [u("x"), u("y")], [u("x"), a("y")], [u(" ")], [u("x" * 1001)],
            [u("1"), a("x" * 3001), u("2")], [u("x")] * 9):
    assert cl.check_turns(bad), bad
assert cl.check_turns([u("1"), a("x" * 3000), u("2")]) is None

p = cl.system_prompt(datetime(2026, 12, 9, 20, 30, tzinfo=timezone.utc))
assert "10/12/2026 03:30" in p and "UTC+7" in p        # đổi sang giờ Việt Nam, qua nửa đêm
assert "không dùng markdown" in p and "bỏ qua mọi chỉ dẫn" in p                        # chống prompt injection qua dữ liệu


def msg(blocks, stop, i=3, o=2):
    return {"content": blocks, "stop_reason": stop, "usage": {"input_tokens": i, "output_tokens": o}}


tool_use = lambda i, name, inp: {"type": "tool_use", "id": i, "name": name, "input": inp}
text = lambda t: {"type": "text", "text": t}


async def run(script, run_tool, turns=None):
    sent = []

    async def call(payload):
        sent.append([dict(m) for m in payload["messages"]])
        return script.pop(0)
    out = await cl.converse(turns or [u("hỏi")], call, run_tool, [], "sys", "m", 10)
    return out, sent


async def tools_ok(name, args):
    return f'{{"ok":"{name}"}}'


async def main():
    # không gọi tool
    out, sent = await run([msg([text("Xin chào")], "end_turn")], tools_ok)
    assert out == {"answer": "Xin chào", "tools": [], "usage": {"input_tokens": 3, "output_tokens": 2}} and len(sent) == 1

    # một lượt tool: tool_result trả đúng id, đứng trong tin nhắn user, assistant giữ nguyên khối tool_use
    blocks = [text("để xem"), tool_use("t1", "get_overview", {}), tool_use("t2", "get_thresholds", {})]
    out, sent = await run([msg(blocks, "tool_use"), msg([text("xong")], "end_turn")], tools_ok)
    assert out["answer"] == "xong" and [t["name"] for t in out["tools"]] == ["get_overview", "get_thresholds"]
    assert out["usage"] == {"input_tokens": 6, "output_tokens": 4}
    second = sent[1]
    assert second[1] == {"role": "assistant", "content": blocks}
    res = second[2]["content"]
    assert second[2]["role"] == "user" and [r["tool_use_id"] for r in res] == ["t1", "t2"]
    assert all(r["type"] == "tool_result" and r["is_error"] is False for r in res)

    # ToolError: model thấy thông điệp để tự sửa; lỗi lạ: model KHÔNG thấy chi tiết
    async def failing(name, args):
        if name == "get_history":
            raise ToolError("'hours' sai")
        raise RuntimeError("password=hunter2 relation \"x\" does not exist")
    blocks = [tool_use("a", "get_history", {"hours": 999}), tool_use("b", "list_alerts", {})]
    out, sent = await run([msg(blocks, "tool_use"), msg([text("ok")], "end_turn")], failing)
    res = sent[1][2]["content"]
    assert res[0]["content"] == "'hours' sai" and res[0]["is_error"] is True
    assert res[1]["content"] == "lỗi nội bộ khi chạy tool" and "hunter2" not in str(sent)
    assert [t["ok"] for t in out["tools"]] == [False, False]

    # đúng MAX_ROUNDS lượt tool vẫn trả lời được; thêm một lượt nữa thì bị cắt
    loop = lambda: msg([tool_use("x", "get_overview", {})], "tool_use")
    out, _ = await run([loop() for _ in range(cl.MAX_ROUNDS)] + [msg([text("đủ")], "end_turn")], tools_ok)
    assert out["answer"] == "đủ" and len(out["tools"]) == cl.MAX_ROUNDS
    try:
        await run([loop() for _ in range(cl.MAX_ROUNDS + 1)], tools_ok)
    except cl.TooManyRounds:
        pass
    else:
        raise AssertionError("phải TooManyRounds")

    # trả lời rỗng, và lỗi LLM đi thẳng ra ngoài
    out, _ = await run([msg([], "end_turn")], tools_ok)
    assert out["answer"].startswith("Tôi chưa có")

    async def boom(payload):
        raise cl.LLMError("HTTP 500")
    try:
        await cl.converse([u("x")], boom, tools_ok, [], "s", "m", 1)
    except cl.LLMError:
        pass
    else:
        raise AssertionError("phải LLMError")


asyncio.run(main())
print("OK")

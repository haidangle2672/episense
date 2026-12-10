# Test tích hợp 2.6b qua HTTP, LLM là máy chủ giả trong chính script này: bash tools/test-pose.sh
# (api chạy với LLM_API_KEY=test-key, LLM_BASE_URL=http://127.0.0.1:9911, CHAT_PER_HOUR=5, CHAT_PER_DAY=6)
import json
import threading
import urllib.error
import urllib.request as u
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = "http://127.0.0.1:8000/api/v1/"
REQUESTS = []   # các request api đã gửi sang "LLM"


class FakeLLM(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        REQUESTS.append((self.headers.get("x-api-key"), self.headers.get("anthropic-version"), body))
        last = body["messages"][-1]
        question = body["messages"][0]["content"]
        has_result = isinstance(last["content"], list)
        status, reply = 200, {"content": [{"type": "text", "text": "Trả lời thử"}], "stop_reason": "end_turn",
                              "usage": {"input_tokens": 10, "output_tokens": 5}}
        if question == "llm-error":
            status, reply = 500, {"type": "error", "error": {"type": "api_error", "message": "boom"}}
        elif question == "loop" or (question in ("tool", "bad") and not has_result):
            call = {"tool": ("get_overview", {}), "bad": ("get_history", {"device_id": "node-01", "hours": 999})}.get(
                question, ("get_thresholds", {}))
            reply = {"content": [{"type": "tool_use", "id": "toolu_1", "name": call[0], "input": call[1]}],
                     "stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 5}}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


server = ThreadingHTTPServer(("127.0.0.1", 9911), FakeLLM)
threading.Thread(target=server.serve_forever, daemon=True).start()


def login(name):
    req = u.Request(BASE + "auth/login", data=json.dumps({"username": name, "password": "test-password-123"}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
    with u.urlopen(req, timeout=10) as r:
        cookie = r.headers["Set-Cookie"].split(";")[0]
    with u.urlopen(u.Request(BASE + "auth/me", headers={"Cookie": cookie}), timeout=10) as r:
        return cookie, json.load(r)["csrf"]


def ask(session, messages, csrf=True, raw=None):
    """Trả (mã HTTP, JSON)."""
    headers = {"Content-Type": "application/json"}
    if session:
        headers["Cookie"] = session[0]
        if csrf:
            headers["X-CSRF-Token"] = session[1]
    data = raw if raw is not None else json.dumps({"messages": messages}).encode()
    try:
        with u.urlopen(u.Request(BASE + "chat", data=data, headers=headers, method="POST"), timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


q = lambda s: [{"role": "user", "content": s}]
view, view2 = login("view"), login("view2")

# Chưa đăng nhập / thiếu CSRF / sai dạng: bị chặn TRƯỚC khi gọi LLM
assert ask(None, q("x"))[0] == 401
assert ask(view, q("x"), csrf=False)[0] == 403
for bad in (q(""), q("x" * 1001), [{"role": "assistant", "content": "x"}], q("x") * 2,
            [{"role": "user", "content": "x", "extra": 1}]):
    assert ask(view, bad)[0] == 422, bad
assert ask(view, None, raw=b"khong phai json")[0] == 422
assert not REQUESTS
print("OK  chặn trước khi gọi LLM")

# Một lượt có gọi tool (get_overview chạy thật trên DB bằng api_ro)
code, body = ask(view, q("tool"))
assert code == 200 and body["answer"] == "Trả lời thử" and body["remaining"] == 4, (code, body)
assert body["tools"] == [{"name": "get_overview", "input": {}, "ok": True}]
assert body["usage"] == {"input_tokens": 20, "output_tokens": 10}
key, version, first = REQUESTS[0]
assert key == "test-key" and version == "2023-06-01" and first["model"] == "claude-haiku-5-5" and first["max_tokens"] == 800
assert [t["name"] for t in first["tools"]] == ["get_overview", "get_history", "list_alerts", "get_thresholds", "list_patrols"]
assert "Bạn là trợ lý của hệ thống EpiSense" in first["system"]
result = REQUESTS[1][2]["messages"][-1]["content"][0]
assert result["type"] == "tool_result" and result["tool_use_id"] == "toolu_1" and not result["is_error"]
assert "node-01" in result["content"] and "password" not in result["content"].lower()   # dữ liệu thiết bị, không có thông tin tài khoản
print("OK  vòng gọi tool")

# Tool bị model gọi sai: lỗi được trả cho model (is_error), người dùng vẫn nhận câu trả lời
code, body = ask(view, q("bad"))
assert code == 200 and body["tools"][0]["ok"] is False
assert REQUESTS[-1][2]["messages"][-1]["content"][0]["is_error"] is True
# LLM lỗi 500 -> 502, không lộ chi tiết; model gọi tool mãi -> 502
code, body = ask(view, q("llm-error"))
assert code == 502 and "boom" not in json.dumps(body) and "test-key" not in json.dumps(body)
assert ask(view, q("loop"))[0] == 502
assert ask(view, q("hỏi thường"))[0] == 200          # lượt thứ 5 của "view"
print("OK  tool sai, LLM lỗi, vòng lặp bị cắt")

# Giới hạn: người thứ nhất hết 5 câu/giờ (kể cả câu lỗi), người thứ hai vẫn hỏi được tới trần 6 câu/ngày của cả hệ thống
calls = len(REQUESTS)
code, body = ask(view, q("thêm"))
assert code == 429 and "1 giờ" in body["detail"] and len(REQUESTS) == calls
assert ask(view2, q("hỏi thường"))[0] == 200
code, body = ask(view2, q("thêm"))
assert code == 429 and "hôm nay" in body["detail"] and len(REQUESTS) == calls + 1
print("OK  giới hạn theo giờ và theo ngày")

# Test thuần (không cần DB): python api/test_chat_tools.py
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
from app import chat_tools as ct  # noqa: E402


def raises(fn, *a):
    try:
        fn(*a)
    except ct.ToolError as e:
        return str(e)
    raise AssertionError(f"phải ToolError: {a}")


S = ct._BY_NAME["get_history"]
# validate: mặc định, biên, kiểu, khóa lạ, thiếu bắt buộc, device_id có ký tự lạ
assert ct.validate(S, {"device_id": "node-01"}) == {"device_id": "node-01", "hours": 24}
assert ct.validate(S, {"device_id": "node-01", "hours": 168})["hours"] == 168
for bad in ({"device_id": "node-01", "hours": 169}, {"device_id": "node-01", "hours": 0},
            {"device_id": "node-01", "hours": "24"}, {"device_id": "node-01", "hours": True},
            {"device_id": "node-01", "hours": 1.5}, {"device_id": "x'; DROP TABLE telemetry;--"},
            {"device_id": "a" * 33}, {"device_id": 5}, {"hours": 5}, {"device_id": "node-01", "sql": "1"}):
    raises(ct.validate, S, bad)
raises(ct.validate, S, "node-01")
assert ct.validate(ct._BY_NAME["list_alerts"], {}) == {"device_id": None, "hours": 168}
assert ct.validate(ct._BY_NAME["list_patrols"], {"limit": 10})["limit"] == 10
raises(ct.validate, ct._BY_NAME["list_patrols"], {"limit": 11})
raises(ct.validate, ct._BY_NAME["get_overview"], {"device_id": "node-01"})

# Danh mục tool: tên chỉ-đọc, schema đóng, mọi tool có handler
assert [t["name"] for t in ct.TOOLS] == list(ct.HANDLERS)
for t in ct.TOOLS:
    assert t["input_schema"]["additionalProperties"] is False and t["description"]
    assert not any(w in t["name"] for w in ("set", "update", "delete", "create", "exec", "run", "write", "sql"))


# summarize
def row(i, aqi=2, tvoc=100.0, eco2=500.0):
    return {"t": f"2026-12-09T{i // 60:02d}:{i % 60:02d}:00", "temp_c": 25.0 + i / 100, "hum_pct": 60.0, "aqi": aqi,
            "tvoc_ppb": tvoc, "tvoc_max": tvoc + 50 if tvoc is not None else None,
            "eco2_ppm": eco2, "eco2_max": eco2 + 100 if eco2 is not None else None, "ens_valid": 0 if aqi else 2}


assert ct.summarize([])["points"] == []
out = ct.summarize([row(i) for i in range(200)])
assert len(out["points"]) <= ct.MAX_HISTORY_POINTS and out["buckets"] == 200
assert out["summary"]["tvoc_ppb"] == {"min": 100.0, "avg": 100.0, "max": 150.0}   # max lấy từ tvoc_max
assert out["summary"]["aqi"]["max"] == 2 and out["buckets_without_valid_ens160"] == 0
bad = ct.summarize([row(0, aqi=None, tvoc=None, eco2=None), row(1)])
assert bad["buckets_without_valid_ens160"] == 1 and bad["summary"]["aqi"]["min"] == 2   # null không thành số 0
only_bad = ct.summarize([row(0, aqi=None, tvoc=None, eco2=None)])
assert only_bad["summary"]["aqi"] is None and only_bad["summary"]["tvoc_ppb"] is None


# run_tool: tên lạ, tham số sai, kết quả quá dài, kết quả bình thường (handler giả)
async def fake(a):
    return {"hours": a["hours"], "ten": "Phòng 1"}


async def huge(a):
    return {"x": "y" * ct.MAX_RESULT_CHARS}


async def main():
    ct.HANDLERS["get_history"] = fake
    assert '"Phòng 1"' in await ct.run_tool("get_history", {"device_id": "node-01"})   # giữ tiếng Việt, không \uXXXX
    ct.HANDLERS["get_overview"] = huge
    for name, args in (("drop_table", {}), ("get_history", {"device_id": "node-01", "hours": 999}), ("get_overview", {})):
        try:
            await ct.run_tool(name, args)
        except ct.ToolError:
            continue
        raise AssertionError(name)


asyncio.run(main())
print("OK")

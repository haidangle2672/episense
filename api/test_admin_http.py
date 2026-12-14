# Test tích hợp bước 3.6 qua HTTP. GHI vào DB, chỉ chạy trên DB tạm: bash tools/test-admin.sh
# Cần sẵn user boss (admin), op (operator), view (viewer) cùng mật khẩu PASSWORD.
import json
import time
import urllib.error
import urllib.request as u

from app import auth

BASE = "http://127.0.0.1:8000/api/v1/"
PASSWORD = "test-password-123"


def call(method, path, session=None, body=None, csrf=True):
    """session = (cookie, csrf_token). Trả (mã HTTP, JSON)."""
    headers = {"Content-Type": "application/json"}
    if session:
        headers["Cookie"] = session[0]
        if csrf:
            headers["X-CSRF-Token"] = session[1] if csrf is True else csrf
    data = None if body is None else json.dumps(body).encode()
    try:
        with u.urlopen(u.Request(BASE + path, data=data, headers=headers, method=method), timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, None


def login(user, password=PASSWORD):
    req = u.Request(BASE + "auth/login", data=json.dumps({"username": user, "password": password}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
    with u.urlopen(req, timeout=10) as r:
        cookie = r.headers["Set-Cookie"].split(";")[0]
    status, me = call("GET", "auth/me", (cookie, ""))
    assert status == 200, status
    return (cookie, me["csrf"])


def expect(code, method, path, session=None, **kw):
    status, data = call(method, path, session, **kw)
    assert status == code, f"{method} {path}: mong {code}, nhận {status}"
    return data


boss, op, view = login("boss"), login("op"), login("view")
assert call("POST", "auth/login", body={"username": "boss", "password": "sai-mat-khau"})[0] == 401
assert expect(200, "GET", "auth/me", op)["perms"] == ["rules:write"]
assert expect(200, "GET", "auth/me", view)["perms"] == []

# Chưa đăng nhập và cookie kiểu cũ (có role, không có version) đều bị từ chối
expect(401, "GET", "admin/users")
old = (auth.COOKIE + "=" + auth._ser.dumps({"u": "boss", "r": "admin"}), "x")
expect(401, "GET", "overview", old)
print("OK  đăng nhập")

# Ma trận quyền
for path in ("admin/users", "admin/rules", "admin/audit"):
    expect(403, "GET", path, view)
expect(200, "GET", "overview", view)
expect(200, "GET", "admin/rules", op)
expect(403, "GET", "admin/users", op)
expect(403, "GET", "admin/audit", op)
expect(403, "POST", "admin/users", op, body={"username": "xx1", "password": PASSWORD})
expect(403, "DELETE", "admin/users/view", op)
rules = {(r["metric"], r["severity"]): r["id"] for r in expect(200, "GET", "admin/rules", boss)}
expect(403, "PATCH", f"admin/rules/{rules['eco2_ppm', 'warn']}", view, body={"open_at": 1100})
print("OK  phân quyền")

# CSRF
eco = f"admin/rules/{rules['eco2_ppm', 'warn']}"
expect(403, "PATCH", eco, op, body={"open_at": 1100}, csrf=False)
expect(403, "PATCH", eco, op, body={"open_at": 1100}, csrf="sai")
expect(403, "PATCH", eco, op, body={"open_at": 1100}, csrf=boss[1])  # token của phiên khác
print("OK  CSRF")

# Luật cảnh báo
assert expect(200, "PATCH", eco, op, body={"open_at": 1100})["open_at"] == 1100
row = next(r for r in expect(200, "GET", "admin/rules", op) if r["id"] == rules["eco2_ppm", "warn"])
assert (row["open_at"], row["clear_below"], row["updated_by"]) == (1100, 900, "op"), row
for bad in ({"clear_below": 1200}, {"open_for_s": 0}, {"open_at": 99999}, {"opne_at": 1}, {}, {"severity": "critical"}):
    expect(422, "PATCH", eco, op, body=bad)
expect(422, "PATCH", f"admin/rules/{rules['aqi', 'warn']}", op, body={"open_at": 3.5, "clear_below": 3})
expect(404, "PATCH", "admin/rules/99999", op, body={"notify": False})
expect(200, "PATCH", f"admin/rules/{rules['aqi', 'warn']}", op, body={"enabled": False})
expect(200, "PATCH", f"admin/rules/{rules['tvoc_ppb', 'warn']}", op, body={"enabled": False})
expect(409, "PATCH", eco, op, body={"enabled": False})  # luật 'warn' cuối cùng
print("OK  luật cảnh báo")

# Quản lý user
new = {"username": "tam01", "password": PASSWORD, "role": "viewer"}
expect(201, "POST", "admin/users", boss, body=new)
expect(409, "POST", "admin/users", boss, body=new)
for bad in ({**new, "username": "A b"}, {**new, "username": "tam02", "password": "ngan"}, {**new, "username": "tam02", "role": "root"}):
    expect(422, "POST", "admin/users", boss, body=bad)
expect(400, "PATCH", "admin/users/boss", boss, body={"role": "viewer"})
expect(400, "DELETE", "admin/users/boss", boss)
expect(422, "PATCH", "admin/users/tam01", boss, body={})
expect(404, "PATCH", "admin/users/khong-co", boss, body={"role": "viewer"})
expect(404, "DELETE", "admin/users/khong-co", boss)
assert all("password_hash" not in x for x in expect(200, "GET", "admin/users", boss))
print("OK  quản lý user")

# Thu hồi phiên
tam = login("tam01")
expect(403, "GET", "admin/rules", tam)
expect(200, "PATCH", "admin/users/tam01", boss, body={"role": "operator"})
expect(401, "GET", "overview", tam)                      # đổi role: phiên cũ chết ngay
tam = login("tam01")
expect(200, "GET", "admin/rules", tam)
expect(200, "PATCH", "admin/users/tam01", boss, body={"password": "mat-khau-moi-456"})
expect(401, "GET", "overview", tam)                      # đổi mật khẩu
tam = login("tam01", "mat-khau-moi-456")
expect(200, "DELETE", "admin/users/tam01", boss)
expect(401, "GET", "overview", tam)                      # xóa
expect(201, "POST", "admin/users", boss, body=new)
expect(401, "GET", "overview", tam)                      # tạo lại cùng tên: cookie cũ không sống lại
tam, other = login("tam01"), login("tam01")
expect(403, "POST", "auth/logout", tam, csrf=False)        # trang khác không ép đăng xuất được
expect(200, "GET", "overview", tam)
expect(200, "POST", "auth/logout", tam)
expect(401, "GET", "overview", tam)                      # cookie bị chép lại cũng vô dụng
expect(401, "GET", "overview", other)                    # mọi thiết bị của user đó
expect(200, "GET", "overview", boss)                     # user khác không bị ảnh hưởng
print("OK  thu hồi phiên")

# SSE đang mở cũng phải bị cắt (API kiểm lại phiên mỗi 30 giây)
tam = login("tam01")
stream = u.urlopen(u.Request(BASE + "stream", headers={"Cookie": tam[0]}), timeout=60)
expect(200, "DELETE", "admin/users/tam01", boss)
start = time.time()
while stream.readline():
    assert time.time() - start < 70, "SSE không bị cắt"
print(f"OK  SSE bị cắt sau {time.time() - start:.0f} s")

# Nhật ký
log = expect(200, "GET", "admin/audit", boss)
actions = [(x["actor"], x["action"], x["target"]) for x in log]
assert ("op", "rule.update", "*/eco2_ppm/warn") in actions
assert ("boss", "user.create", "tam01") in actions and ("boss", "user.delete", "tam01") in actions
text = json.dumps(log)
assert PASSWORD not in text and "mat-khau-moi" not in text and "argon2" not in text, "lộ bí mật trong audit"
change = next(x for x in log if x["action"] == "rule.update" and "open_at" in x["detail"]["after"])
assert change["detail"] == {"before": {"open_at": 1000}, "after": {"open_at": 1100}}, change
# Thao tác bị từ chối không để lại dòng nào
assert sum(x["action"] == "rule.update" for x in log) == 3, actions
print(f"OK  audit ({len(log)} dòng)")
print("TẤT CẢ ĐẠT")

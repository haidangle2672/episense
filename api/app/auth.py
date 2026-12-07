# api/app/auth.py
import os
import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.policy import allowed

SECRET = os.environ["SESSION_SECRET"]
# Khóa rỗng/ngắn vẫn ký được cookie mà không báo lỗi gì, nên phải tự chặn: thà không khởi động
if len(SECRET) < 32:
    raise RuntimeError("SESSION_SECRET phai dai it nhat 32 ky tu (tao bang secrets.token_hex(32))")
TTL_S = int(os.environ.get("SESSION_TTL_S", 12 * 3600))   # phiên sống 12 giờ
COOKIE = "__Host-episense_session"    # tiền tố __Host-: bắt buộc Secure + Path=/ + không Domain

# Chỉ những đường dẫn này không cần đăng nhập
PUBLIC_PATHS = {"/healthz", "/api/v1/auth/login", "/api/v1/auth/logout"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

_ph = PasswordHasher()
_ser = URLSafeTimedSerializer(SECRET, salt="episense-session-v1")
_DUMMY_HASH = _ph.hash("dummy-password-for-constant-time")


def verify_password(stored_hash, password) -> bool:
    """Chạy trong thread. Tốn thời gian như nhau dù user có tồn tại hay không."""
    try:
        _ph.verify(stored_hash or _DUMMY_HASH, password)
        return stored_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def hash_password(password: str) -> str:
    """Chạy trong thread."""
    return _ph.hash(password)


def make_token(username: str, version: int) -> str:
    # Không ghi role vào cookie: role đọc từ DB mỗi request. "c" là CSRF token của riêng phiên này.
    return _ser.dumps({"u": username, "v": version, "c": secrets.token_urlsafe(24)})


def read_session(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    try:
        data = _ser.loads(token, max_age=TTL_S)   # sai chữ ký hoặc hết hạn thì BadSignature
    except BadSignature:
        return None
    return data if isinstance(data, dict) and {"u", "v", "c"} <= data.keys() else None


async def current_user(session, query):
    """Đối chiếu phiên với DB: user bị xóa, đổi role hoặc đổi mật khẩu thì phiên cũ hết hiệu lực ngay."""
    if session is None:
        return None
    rows = await query("SELECT role, session_version FROM app_users WHERE username = %s", (session["u"],))
    if not rows or rows[0]["session_version"] != session["v"]:
        return None
    return {**session, "r": rows[0]["role"]}


async def require_user(request: Request):
    """Dependency toàn cục: deny by default. Mọi request thay đổi dữ liệu phải kèm CSRF token."""
    if request.url.path in PUBLIC_PATHS:
        return
    user = await current_user(read_session(request), request.app.state.query)
    if user is None:
        raise HTTPException(status_code=401, detail="not authenticated")
    if request.method not in SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent.encode(), user["c"].encode()):
            raise HTTPException(status_code=403, detail="csrf")
    request.state.user = user


def require(perm: str):
    """Dependency cho từng route: kiểm quyền theo role (chạy sau require_user)."""
    async def check(request: Request):
        if not allowed(request.state.user["r"], perm):
            raise HTTPException(status_code=403, detail="forbidden")
    return Depends(check)


# ---- Giới hạn đăng nhập sai (trong RAM, 1 worker) ----
_FAILS: dict = {}
LIMIT_IP, LIMIT_IP_USER, WINDOW_S = 20, 5, 900


def _recent(key: str) -> list:
    now = time.time()
    xs = [t for t in _FAILS.get(key, []) if now - t < WINDOW_S]
    if xs:
        _FAILS[key] = xs
    else:
        _FAILS.pop(key, None)
    return xs


def is_blocked(ip: str, username: str) -> bool:
    return (len(_recent(f"ip:{ip}")) >= LIMIT_IP
            or len(_recent(f"ipuser:{ip}|{username}")) >= LIMIT_IP_USER)


def record_failure(ip: str, username: str) -> None:
    if len(_FAILS) > 10000:      # trần bộ nhớ
        _FAILS.clear()
    for key in (f"ip:{ip}", f"ipuser:{ip}|{username}"):
        _FAILS.setdefault(key, []).append(time.time())


def record_success(ip: str, username: str) -> None:
    _FAILS.pop(f"ipuser:{ip}|{username}", None)
# api/app/db.py
"""Hai pool tách quyền: đọc bằng api_ro; chỉ thao tác quản trị mới dùng api_rw."""
import os

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


def _pool(user: str, password: str, max_size: int) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo="",
        kwargs=dict(
            host=os.environ.get("DB_HOST", "db"),
            dbname=os.environ["DB_NAME"],
            user=user,
            password=password,
            row_factory=dict_row,
        ),
        min_size=1, max_size=max_size, open=False,
    )


pool = _pool(os.environ["API_DB_USER"], os.environ["API_DB_PASS"], 5)
# connection() của pool là một transaction: lỗi giữa chừng thì cả thao tác lẫn dòng audit cùng bị hủy
rw_pool = _pool(os.environ.get("API_RW_DB_USER", "api_rw"), os.environ["API_RW_DB_PASS"], 2)


async def query(sql: str, params: tuple):
    async with pool.connection() as conn:
        cur = await conn.execute(sql, params)
        return await cur.fetchall()

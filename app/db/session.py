"""数据库 Engine、SessionLocal 与 FastAPI Session 依赖。"""

from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_connect_args: dict[str, Any] = {}
if settings.database_url.startswith("sqlite"):
    # FastAPI 的同步路由在线程池中执行，连接可能跨线程使用，因此关闭该检查。
    _connect_args["check_same_thread"] = False

engine = create_engine(settings.database_url, connect_args=_connect_args)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
        """SQLite 连接建立时启用外键、WAL 与忙等待超时。"""
        cursor = dbapi_connection.cursor()
        try:
            # SQLite 默认不启用外键；必须逐连接开启，唯一/外键约束才真正生效。
            cursor.execute("PRAGMA foreign_keys=ON")
            # WAL 提升读写并发；busy_timeout 避免瞬时写锁冲突直接报错。
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()


# autoflush=False 由 Service 显式控制刷新时机；commit 后仍可读取对象属性用于响应。
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """每个请求创建独立 Session，请求结束后关闭。"""
    # 这里只负责创建/关闭；commit/rollback 由 Service 的事务边界负责。
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

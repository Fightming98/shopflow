"""TASK-103：测试数据库使用独立内存 SQLite 且启用外键。"""

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core.config import settings


@pytest.mark.integration
def test_test_database_is_isolated_memory_sqlite(db_engine: Engine) -> None:
    # 测试库必须是纯内存 SQLite，且不能与开发配置指向同一个数据库。
    assert str(db_engine.url) == "sqlite://"
    assert str(db_engine.url) != settings.database_url


@pytest.mark.integration
def test_test_database_has_foreign_keys_enabled(db_session: Session) -> None:
    # SQLite 默认关闭外键，测试引擎必须主动开启，否则 TEST-064 会失去意义。
    assert db_session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
    assert db_session.execute(text("SELECT 1")).scalar_one() == 1

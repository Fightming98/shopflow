"""TEST-062：Alembic 初始迁移可升级、回退并包含约束与索引。"""

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from alembic.config import Config

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_TABLES = {
    "users",
    "categories",
    "products",
    "cart_items",
    "orders",
    "order_items",
}


def _make_config(db_path: Path) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    return config


def _table_names(db_path: Path) -> set[str]:
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


@pytest.mark.integration
def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "migration.db"
    config = _make_config(db_path)

    command.upgrade(config, "head")
    tables = _table_names(db_path)
    assert tables >= EXPECTED_TABLES
    assert "alembic_version" in tables

    # 直接检查迁移生成的真实 Schema，避免只验证 ORM 元数据而遗漏迁移文件。
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        with engine.connect() as connection:
            index_names = set(
                connection.execute(
                    text(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='index' AND name NOT LIKE 'sqlite_%'"
                    )
                )
                .scalars()
                .all()
            )
            assert {
                "ix_products_category_active",
                "ix_products_name",
                "ix_orders_user_created",
                "ix_orders_status_created",
                "ix_order_items_order",
                "ix_order_items_product",
            } <= index_names

            order_index_sql = (
                connection.execute(
                    text(
                        "SELECT sql FROM sqlite_master "
                        "WHERE type='index' AND name LIKE 'ix_orders_%'"
                    )
                )
                .scalars()
                .all()
            )
            assert any("created_at DESC" in sql for sql in order_index_sql)

            # 迁移必须包含 CHECK 约束：非正价格应被数据库拒绝。
            # 该 INSERT 不依赖外键（SQLite 未开启 PRAGMA），专门验证价格 CHECK。
            with pytest.raises(IntegrityError):
                connection.execute(
                    text(
                        "INSERT INTO products "
                        "(category_id, name, description, price_cents, stock, is_active, "
                        "created_at, updated_at) VALUES "
                        "(1, 'bad-price', NULL, 0, 0, 1, "
                        "'2026-01-01 00:00:00', '2026-01-01 00:00:00')"
                    )
                )
            connection.rollback()
    finally:
        engine.dispose()

    # 回退到 base 后业务表必须全部消失，再升级验证迁移可重复执行。
    command.downgrade(config, "base")
    remaining = _table_names(db_path)
    assert not EXPECTED_TABLES & remaining

    command.upgrade(config, "head")
    assert _table_names(db_path) >= EXPECTED_TABLES

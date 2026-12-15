"""TEST-027/028 并发补充：多个线程并发调减库存不得出现负库存。"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import StockInsufficientError
from app.db.base import Base
from app.models.category import Category
from app.models.product import Product
from app.schemas.product import StockAdjustRequest
from app.services.product_service import ProductService


@pytest.mark.integration
def test_concurrent_stock_decrements_never_go_negative(tmp_path: Path) -> None:
    """库存 5，10 个并发请求各减 1：恰好 5 个成功、5 个 409，最终库存为 0。"""
    # 并发用例必须使用临时文件库：内存 SQLite 无法让多个线程各自持连接共享同一份数据。
    db_path = tmp_path / "stock_concurrency.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 5},
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection: object, _connection_record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            # WAL + busy_timeout 让并发写在同一 SQLite 文件上排队而不是立即报锁错误。
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with session_factory() as setup_session:
        category = Category(name="并发分类", description=None, sort_order=0)
        setup_session.add(category)
        setup_session.flush()
        product = Product(
            category_id=category.id,
            name="并发库存商品",
            price_cents=1000,
            stock=5,
        )
        setup_session.add(product)
        setup_session.commit()
        product_id = product.id

    worker_count = 10
    barrier = Barrier(worker_count)

    def worker() -> str:
        # 每个线程独立 Session，模拟并发请求各自使用自己的数据库连接。
        session: Session = session_factory()
        try:
            barrier.wait(timeout=5)
            ProductService(session).adjust_stock(
                product_id,
                StockAdjustRequest(delta=-1),
                admin_id=1,
            )
            return "ok"
        except StockInsufficientError:
            return "insufficient"
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(worker) for _ in range(worker_count)]
            results = [future.result(timeout=30) for future in futures]

        with session_factory() as check_session:
            stored = check_session.scalar(select(Product).where(Product.id == product_id))
            assert stored is not None
            final_stock = stored.stock
    finally:
        engine.dispose()

    # 条件更新由数据库原子执行：成功次数必须等于初始库存，库存不得为负。
    assert results.count("ok") == 5
    assert results.count("insufficient") == 5
    assert final_stock == 0

"""TEST-043：真实多线程并发下单不得超卖。"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import Engine, create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import StockInsufficientError
from app.db.base import Base
from app.models.cart_item import CartItem
from app.models.category import Category
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService


def _create_file_engine(db_path: Path) -> Engine:
    """创建临时文件 SQLite Engine，启用外键、WAL 与忙等待超时以支持真实并发。"""
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 5},
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection: object, _connection_record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()

    return engine


@pytest.mark.integration
def test_concurrent_order_creation_never_oversells(tmp_path: Path) -> None:
    """TEST-043：库存 1，5 个用户并发下单：仅 1 单成功，失败 4 单，库存 0。"""
    engine = _create_file_engine(tmp_path / "order_concurrency.db")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    user_ids: list[int] = []
    with session_factory() as setup_session:
        category = Category(name="并发下单分类", description=None, sort_order=0)
        setup_session.add(category)
        setup_session.flush()
        product = Product(
            category_id=category.id,
            name="限量商品",
            price_cents=1000,
            stock=1,
        )
        setup_session.add(product)
        setup_session.flush()
        for index in range(5):
            user = User(
                email=f"buyer{index}@example.com",
                password_hash="not-used-in-concurrency-test",
                nickname=f"并发买家{index}",
            )
            setup_session.add(user)
            setup_session.flush()
            setup_session.add(CartItem(user_id=user.id, product_id=product.id, quantity=1))
            user_ids.append(user.id)
        setup_session.commit()
        product_id = product.id

    worker_count = len(user_ids)
    barrier = Barrier(worker_count)

    def worker(user_id: int) -> tuple[str, object]:
        # 每个线程持有独立 Session 与连接，模拟多个请求同时竞争最后一件库存。
        session: Session = session_factory()
        try:
            barrier.wait(timeout=10)
            order = OrderService(session).create_order(
                user_id,
                OrderCreate(shipping_address="并发下单地址"),
            )
            return ("ok", user_id, order.id)
        except StockInsufficientError:
            return ("insufficient", user_id)
        except Exception as exc:  # noqa: BLE001 - 交由测试断言显式失败，禁止静默忽略
            return ("error", type(exc).__name__, str(exc))
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(worker, user_id) for user_id in user_ids]
            results = [future.result(timeout=30) for future in futures]

        errors = [result for result in results if result[0] == "error"]
        assert errors == [], f"并发过程中出现非业务异常: {errors}"
        successes = [result for result in results if result[0] == "ok"]
        failures = [result for result in results if result[0] == "insufficient"]
        assert len(successes) == 1
        assert len(failures) == worker_count - 1

        successful_user_id = int(successes[0][1])
        with session_factory() as check_session:
            stored_product = check_session.get(Product, product_id)
            assert stored_product is not None
            final_stock = stored_product.stock
            order_count = check_session.scalar(select(func.count(Order.id)))
            item_count = check_session.scalar(select(func.count(OrderItem.id)))
            successful_cart_count = check_session.scalar(
                select(func.count(CartItem.id)).where(CartItem.user_id == successful_user_id)
            )
            total_cart_count = check_session.scalar(select(func.count(CartItem.id)))
    finally:
        engine.dispose()

    # 成功订单数、失败订单数、剩余库存和订单记录数量必须完全一致。
    assert final_stock == 0
    assert order_count == 1
    assert item_count == 1
    # 成功用户的购物车被清空；失败用户的购物车保持原样（事务回滚）。
    assert successful_cart_count == 0
    assert total_cart_count == worker_count - 1

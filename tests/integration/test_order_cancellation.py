"""TEST-049、TEST-051 ~ TEST-053：取消订单的幂等、并发、下架恢复与回滚。"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from sqlalchemy import Engine, create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import InvalidOrderStatusError
from app.db.base import Base
from app.models.cart_item import CartItem
from app.models.category import Category
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.models.user import User
from app.repositories.product_repository import ProductRepository
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService


def _setup_order(db_session: Session, user: User, make_product) -> tuple[int, int]:
    """创建商品、加入购物车并下单，返回 (product_id, order_id)。"""
    product = make_product(name="取消测试商品", price_cents=1000, stock=10)
    db_session.add(CartItem(user_id=user.id, product_id=product.id, quantity=3))
    db_session.commit()
    order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="取消订单地址"),
    )
    return product.id, order.id


def _create_file_engine(db_path: Path) -> Engine:
    """临时文件 SQLite + WAL + 忙等待，支持多线程各自独立连接真实并发。"""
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
def test_repeat_cancel_returns_conflict_and_restores_stock_once(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-049：重复取消返回 409 语义异常，库存只恢复一次。"""
    product_id, order_id = _setup_order(db_session, user, make_product)
    product = db_session.get(Product, product_id)
    assert product is not None and product.stock == 7

    service = OrderService(db_session)
    first = service.cancel_order(user.id, order_id)
    first_cancelled_at = first.cancelled_at
    assert first.status == OrderStatus.CANCELLED.value
    assert first_cancelled_at is not None

    with pytest.raises(InvalidOrderStatusError):
        service.cancel_order(user.id, order_id)

    db_session.expire_all()
    stored_product = db_session.get(Product, product_id)
    stored_order = db_session.get(Order, order_id)
    assert stored_product is not None and stored_product.stock == 10
    assert stored_order is not None
    assert stored_order.status == OrderStatus.CANCELLED.value
    assert stored_order.cancelled_at == first_cancelled_at
    # 订单明细保留，未被取消动作删除。
    assert db_session.scalar(select(func.count(OrderItem.id))) == 1


@pytest.mark.integration
def test_concurrent_cancel_succeeds_once_and_restores_stock_once(tmp_path: Path) -> None:
    """TEST-051：5 个并发取消请求只有 1 个成功，库存只恢复一次。"""
    engine = _create_file_engine(tmp_path / "cancel_concurrency.db")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with session_factory() as setup_session:
        category = Category(name="并发取消分类", description=None, sort_order=0)
        setup_session.add(category)
        setup_session.flush()
        product = Product(
            category_id=category.id,
            name="并发取消商品",
            price_cents=1000,
            stock=10,
        )
        setup_session.add(product)
        setup_session.flush()
        user = User(
            email="cancel-concurrent@example.com",
            password_hash="not-used-in-concurrency-test",
            nickname="并发取消用户",
        )
        setup_session.add(user)
        setup_session.flush()
        setup_session.add(CartItem(user_id=user.id, product_id=product.id, quantity=3))
        setup_session.commit()
        user_id = user.id
        product_id = product.id

    setup_session = session_factory()
    try:
        order = OrderService(setup_session).create_order(
            user_id,
            OrderCreate(shipping_address="并发取消地址"),
        )
        order_id = order.id
    finally:
        setup_session.close()

    worker_count = 5
    barrier = Barrier(worker_count)

    def worker() -> tuple[str, object]:
        session: Session = session_factory()
        try:
            barrier.wait(timeout=10)
            OrderService(session).cancel_order(user_id, order_id)
            return ("ok", None)
        except InvalidOrderStatusError:
            return ("invalid_status", None)
        except Exception as exc:  # noqa: BLE001 - 非预期异常必须让测试失败
            return ("error", f"{type(exc).__name__}: {exc}")
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(worker) for _ in range(worker_count)]
            results = [future.result(timeout=30) for future in futures]

        errors = [result for result in results if result[0] == "error"]
        assert errors == [], f"并发取消出现非业务异常: {errors}"
        assert sum(1 for result in results if result[0] == "ok") == 1
        assert sum(1 for result in results if result[0] == "invalid_status") == worker_count - 1

        with session_factory() as check_session:
            stored_product = check_session.get(Product, product_id)
            stored_order = check_session.get(Order, order_id)
            assert stored_product is not None
            assert stored_order is not None
            final_stock = stored_product.stock
            final_status = stored_order.status
            cancelled_at = stored_order.cancelled_at
            order_count = check_session.scalar(select(func.count(Order.id)))
    finally:
        engine.dispose()

    assert final_stock == 10
    assert final_status == OrderStatus.CANCELLED.value
    assert cancelled_at is not None
    assert order_count == 1


@pytest.mark.integration
def test_cancel_order_restores_stock_even_when_product_is_soft_deleted(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-052：商品软删除后取消订单，库存仍按明细恢复。"""
    product_id, order_id = _setup_order(db_session, user, make_product)

    # 管理员软删除商品（is_active=false），之后用户取消订单。
    product = db_session.get(Product, product_id)
    assert product is not None
    product.is_active = False
    db_session.commit()

    cancelled = OrderService(db_session).cancel_order(user.id, order_id)
    assert cancelled.status == OrderStatus.CANCELLED.value

    db_session.expire_all()
    stored_product = db_session.get(Product, product_id)
    assert stored_product is not None
    assert stored_product.is_active is False
    assert stored_product.stock == 10


@pytest.mark.integration
def test_cancel_rolls_back_status_when_restore_raises(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TEST-053：恢复库存步骤抛异常时，订单状态更新一并回滚。"""
    product_id, order_id = _setup_order(db_session, user, make_product)

    def failing_restore(
        self: ProductRepository,
        target_product_id: int,
        quantity: int,
        now: object,
    ) -> int:
        raise RuntimeError("模拟恢复库存失败")

    monkeypatch.setattr(ProductRepository, "restore_stock", failing_restore)

    with pytest.raises(RuntimeError, match="模拟恢复库存失败"):
        OrderService(db_session).cancel_order(user.id, order_id)

    db_session.expire_all()
    stored_order = db_session.get(Order, order_id)
    stored_product = db_session.get(Product, product_id)
    assert stored_order is not None
    assert stored_order.status == OrderStatus.PENDING.value
    assert stored_order.cancelled_at is None
    assert stored_product is not None and stored_product.stock == 7


@pytest.mark.integration
def test_cancel_rolls_back_when_restore_affected_zero(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TEST-053（分支）：恢复库存影响 0 行视为失败，取消整体回滚。"""
    product_id, order_id = _setup_order(db_session, user, make_product)
    monkeypatch.setattr(
        ProductRepository,
        "restore_stock",
        lambda self, product_id, quantity, now: 0,
    )

    with pytest.raises(RuntimeError, match="恢复商品"):
        OrderService(db_session).cancel_order(user.id, order_id)

    db_session.expire_all()
    stored_order = db_session.get(Order, order_id)
    stored_product = db_session.get(Product, product_id)
    assert stored_order is not None
    assert stored_order.status == OrderStatus.PENDING.value
    assert stored_order.cancelled_at is None
    assert stored_product is not None and stored_product.stock == 7

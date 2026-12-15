"""订单 Service 并发竞争与防御分支：条件更新影响 0 行时的 404/409 映射。"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    InvalidOrderStatusError,
    OrderNotFoundError,
)
from app.models.cart_item import CartItem
from app.models.order import Order, OrderStatus
from app.models.product import Product
from app.models.user import User
from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderCreate
from app.services.order_service import MAX_ORDER_NO_ATTEMPTS, OrderService


def _create_pending_order(db_session: Session, user: User, make_product) -> tuple[int, int]:
    """准备一笔 PENDING 订单，返回 (product_id, order_id)。"""
    product = make_product(name="竞争分支商品", price_cents=1000, stock=5)
    db_session.add(CartItem(user_id=user.id, product_id=product.id, quantity=1))
    db_session.commit()
    order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="竞争分支地址"),
    )
    return product.id, order.id


@pytest.mark.integration
def test_order_no_conflicts_exhausted_reraises_and_rolls_back(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """订单号唯一冲突持续发生：重试上限后抛出原 IntegrityError，库存与购物车回滚。"""
    product = make_product(name="订单号持续冲突商品", price_cents=500, stock=5)
    db_session.add(CartItem(user_id=user.id, product_id=product.id, quantity=2))
    db_session.commit()

    attempts = {"count": 0}

    def always_conflict(self: OrderRepository, **kwargs: object) -> Order:
        attempts["count"] += 1
        raise IntegrityError(
            "INSERT",
            {},
            Exception("UNIQUE constraint failed: orders.order_no"),
        )

    monkeypatch.setattr(OrderRepository, "add", always_conflict)

    with pytest.raises(IntegrityError):
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="编号冲突地址"),
        )

    assert attempts["count"] == MAX_ORDER_NO_ATTEMPTS
    db_session.expire_all()
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None and stored_product.stock == 5
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(CartItem.id))) == 1


@pytest.mark.integration
def test_admin_update_pending_target_missing_order_raises_not_found(
    db_session: Session,
) -> None:
    """管理员试图把不存在的订单改为 PENDING：应返回 404 而非 409。"""
    with pytest.raises(OrderNotFoundError):
        OrderService(db_session).update_order_status(
            999999,
            OrderStatus.PENDING,
            admin_id=1,
        )


@pytest.mark.integration
def test_admin_status_update_race_returns_invalid_status(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟读取状态后被并发修改：条件更新影响 0 行，返回 409 且订单保持原状态。"""
    _product_id, order_id = _create_pending_order(db_session, user, make_product)
    monkeypatch.setattr(
        OrderRepository,
        "update_status_conditional",
        lambda self, *args, **kwargs: 0,
    )

    with pytest.raises(InvalidOrderStatusError):
        OrderService(db_session).update_order_status(
            order_id,
            OrderStatus.PAID,
            admin_id=1,
        )

    db_session.expire_all()
    stored = db_session.get(Order, order_id)
    assert stored is not None
    assert stored.status == OrderStatus.PENDING.value


@pytest.mark.integration
def test_admin_status_update_race_order_missing_returns_not_found(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """并发状态更新失败后复查发现订单不存在：返回 404。"""
    _product_id, order_id = _create_pending_order(db_session, user, make_product)
    monkeypatch.setattr(
        OrderRepository,
        "update_status_conditional",
        lambda self, *args, **kwargs: 0,
    )
    original_get_by_id = OrderRepository.get_by_id
    calls = {"count": 0}

    def disappearing_get_by_id(
        self: OrderRepository,
        target_order_id: int,
        *,
        with_items: bool = True,
    ) -> Order | None:
        calls["count"] += 1
        if calls["count"] == 1:
            return original_get_by_id(self, target_order_id, with_items=with_items)
        return None

    monkeypatch.setattr(OrderRepository, "get_by_id", disappearing_get_by_id)

    with pytest.raises(OrderNotFoundError):
        OrderService(db_session).update_order_status(
            order_id,
            OrderStatus.PAID,
            admin_id=1,
        )
    assert calls["count"] == 2


@pytest.mark.integration
def test_admin_cancel_race_returns_invalid_status(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """管理员取消时订单被并发推进：条件更新影响 0 行，返回 409 且库存不变。"""
    product_id, order_id = _create_pending_order(db_session, user, make_product)
    monkeypatch.setattr(
        OrderRepository,
        "update_status_conditional",
        lambda self, *args, **kwargs: 0,
    )

    with pytest.raises(InvalidOrderStatusError):
        OrderService(db_session).update_order_status(
            order_id,
            OrderStatus.CANCELLED,
            admin_id=1,
        )

    db_session.expire_all()
    stored_order = db_session.get(Order, order_id)
    stored_product = db_session.get(Product, product_id)
    assert stored_order is not None and stored_order.status == OrderStatus.PENDING.value
    assert stored_product is not None and stored_product.stock == 4


@pytest.mark.integration
def test_admin_cancel_race_order_missing_returns_not_found(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """管理员取消条件更新失败后复查发现订单不存在：返回 404。"""
    _product_id, order_id = _create_pending_order(db_session, user, make_product)
    monkeypatch.setattr(
        OrderRepository,
        "update_status_conditional",
        lambda self, *args, **kwargs: 0,
    )
    original_get_by_id = OrderRepository.get_by_id
    calls = {"count": 0}

    def disappearing_get_by_id(
        self: OrderRepository,
        target_order_id: int,
        *,
        with_items: bool = True,
    ) -> Order | None:
        calls["count"] += 1
        if calls["count"] == 1:
            return original_get_by_id(self, target_order_id, with_items=with_items)
        return None

    monkeypatch.setattr(OrderRepository, "get_by_id", disappearing_get_by_id)

    with pytest.raises(OrderNotFoundError):
        OrderService(db_session).update_order_status(
            order_id,
            OrderStatus.CANCELLED,
            admin_id=1,
        )
    assert calls["count"] == 2


@pytest.mark.integration
def test_admin_get_missing_order_raises_not_found(db_session: Session) -> None:
    """管理员查看不存在的订单详情返回 ORDER_NOT_FOUND。"""
    with pytest.raises(OrderNotFoundError) as exc_info:
        OrderService(db_session).get_order_for_admin(999999)
    assert exc_info.value.code == "ORDER_NOT_FOUND"

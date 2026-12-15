"""TEST-038 ~ TEST-042、TEST-044：下单事务、回滚、快照与金额一致性。"""

import re
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CartEmptyError,
    ProductUnavailableError,
    StockInsufficientError,
)
from app.core.money import multiply_cents, sum_cents
from app.models.cart_item import CartItem
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.models.user import User
from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderCreate
from app.services import order_service as order_service_module
from app.services.order_service import OrderService

ORDER_NO_PATTERN = re.compile(r"^SF\d{20}$")


def _add_cart(db_session: Session, user_id: int, product_id: int, quantity: int) -> None:
    db_session.add(CartItem(user_id=user_id, product_id=product_id, quantity=quantity))
    db_session.commit()


def _reload(db_session: Session) -> None:
    db_session.expire_all()


@pytest.mark.integration
def test_create_order_success_persists_order_items_and_clears_cart(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-038：下单成功时订单、明细、库存扣减、购物车清空在同一事务内完成。"""
    product = make_product(name="无线耳机", price_cents=19900, stock=5)
    _add_cart(db_session, user.id, product.id, 2)

    order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="上海市浦东新区示例地址"),
    )

    assert order.status == OrderStatus.PENDING.value
    assert ORDER_NO_PATTERN.match(order.order_no)
    assert order.user_id == user.id
    assert order.total_amount_cents == 39800
    assert type(order.total_amount_cents) is int
    assert order.shipping_address == "上海市浦东新区示例地址"
    assert order.cancelled_at is None
    assert len(order.items) == 1
    item = order.items[0]
    assert item.product_id == product.id
    assert item.product_name_snapshot == "无线耳机"
    assert item.unit_price_cents_snapshot == 19900
    assert item.quantity == 2
    assert item.subtotal_cents == 39800

    # 库存扣减、购物车清空与订单数据都已提交一致。
    _reload(db_session)
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None
    assert stored_product.stock == 3
    assert db_session.scalar(select(func.count(CartItem.id))) == 0
    stored_order = db_session.scalar(select(Order).where(Order.id == order.id))
    assert stored_order is not None
    stored_items = list(db_session.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
    assert len(stored_items) == 1
    assert stored_items[0].subtotal_cents == 39800
    # 快照名称与价格保持为下单时数据。
    assert stored_items[0].product_name_snapshot == "无线耳机"


@pytest.mark.integration
def test_create_order_empty_cart_raises_cart_empty(
    db_session: Session,
    user: User,
) -> None:
    """TEST-039（服务层）：空购物车下单返回 CART_EMPTY，且不产生任何订单。"""
    with pytest.raises(CartEmptyError):
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="空购物车地址"),
        )

    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(OrderItem.id))) == 0


@pytest.mark.integration
def test_create_order_insufficient_stock_rolls_back_everything(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-040：库存不足返回 409 语义异常，订单/明细/库存/购物车保持原样。"""
    product = make_product(name="库存不足商品", price_cents=1000, stock=2)
    _add_cart(db_session, user.id, product.id, 3)

    with pytest.raises(StockInsufficientError) as exc_info:
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="库存不足地址"),
        )

    assert exc_info.value.details == [{"product_id": product.id, "requested": 3, "available": 2}]
    _reload(db_session)
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None
    assert stored_product.stock == 2
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(OrderItem.id))) == 0
    cart_rows = list(db_session.scalars(select(CartItem).where(CartItem.user_id == user.id)))
    assert len(cart_rows) == 1
    assert cart_rows[0].quantity == 3


@pytest.mark.integration
def test_create_order_second_item_fails_rolls_back_first_item_stock(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-041：多商品下单第二项失败时，第一项已扣库存必须被回滚。"""
    first = make_product(name="充足商品", price_cents=500, stock=5)
    second = make_product(name="不足商品", price_cents=800, stock=1)
    assert first.id < second.id  # 处理顺序按 product_id 升序：先扣第一项再处理第二项
    _add_cart(db_session, user.id, first.id, 2)
    _add_cart(db_session, user.id, second.id, 3)

    with pytest.raises(StockInsufficientError) as exc_info:
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="部分不足地址"),
        )

    assert exc_info.value.details == [{"product_id": second.id, "requested": 3, "available": 1}]
    _reload(db_session)
    first_after = db_session.get(Product, first.id)
    second_after = db_session.get(Product, second.id)
    assert first_after is not None and first_after.stock == 5
    assert second_after is not None and second_after.stock == 1
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(OrderItem.id))) == 0
    cart_product_ids = {
        row.product_id
        for row in db_session.scalars(select(CartItem).where(CartItem.user_id == user.id))
    }
    assert cart_product_ids == {first.id, second.id}


@pytest.mark.integration
def test_create_order_snapshot_not_affected_by_product_change_or_soft_delete(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """TEST-042（持久化层）：下单后改名/改价/软删除，订单明细快照保持不变。"""
    product = make_product(name="原名商品", price_cents=1000, stock=5)
    _add_cart(db_session, user.id, product.id, 2)
    order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="快照地址"),
    )
    order_id = order.id
    item_id = order.items[0].id

    # 模拟管理员之后修改商品名称、价格并软删除商品。
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None
    stored_product.name = "改名后的商品"
    stored_product.price_cents = 9999
    stored_product.is_active = False
    db_session.commit()

    _reload(db_session)
    stored_item = db_session.get(OrderItem, item_id)
    assert stored_item is not None
    assert stored_item.order_id == order_id
    assert stored_item.product_name_snapshot == "原名商品"
    assert stored_item.unit_price_cents_snapshot == 1000
    assert stored_item.subtotal_cents == 2000
    # 订单总额不会因商品现价变化而改变。
    stored_order = db_session.get(Order, order_id)
    assert stored_order is not None
    assert stored_order.total_amount_cents == 2000


@pytest.mark.integration
def test_create_order_product_unavailable_rolls_back(
    db_session: Session,
    user: User,
    make_product,
) -> None:
    """购物车中商品已下架/软删除时下单失败为 PRODUCT_UNAVAILABLE 并整体回滚。"""
    active_product = make_product(name="在售商品", price_cents=500, stock=5)
    deleted_product = make_product(name="已下架商品", price_cents=600, stock=5)
    _add_cart(db_session, user.id, active_product.id, 1)
    _add_cart(db_session, user.id, deleted_product.id, 1)
    deleted_product.is_active = False
    db_session.commit()

    with pytest.raises(ProductUnavailableError) as exc_info:
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="下架商品地址"),
        )

    assert exc_info.value.details == [{"product_id": deleted_product.id}]
    _reload(db_session)
    active_after = db_session.get(Product, active_product.id)
    assert active_after is not None and active_after.stock == 5
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(CartItem.id))) == 2


@pytest.mark.integration
def test_create_order_rolls_back_when_order_item_write_fails(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """场景 G：订单明细写入中途抛异常时，已扣库存、订单主记录与购物车全部回滚。"""
    first = make_product(name="事务商品甲", price_cents=500, stock=5)
    second = make_product(name="事务商品乙", price_cents=700, stock=5)
    _add_cart(db_session, user.id, first.id, 1)
    _add_cart(db_session, user.id, second.id, 2)

    original_add_item = OrderRepository.add_item
    calls = {"count": 0}

    def failing_add_item(self: OrderRepository, **kwargs: object) -> OrderItem:
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("模拟订单明细写入失败")
        return original_add_item(self, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(OrderRepository, "add_item", failing_add_item)

    with pytest.raises(RuntimeError, match="模拟订单明细写入失败"):
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="事务回滚地址"),
        )

    _reload(db_session)
    first_after = db_session.get(Product, first.id)
    second_after = db_session.get(Product, second.id)
    assert first_after is not None and first_after.stock == 5
    assert second_after is not None and second_after.stock == 5
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(OrderItem.id))) == 0
    assert db_session.scalar(select(func.count(CartItem.id))) == 2


@pytest.mark.integration
def test_order_no_collision_retries_with_new_number(
    db_session: Session,
    user: User,
    make_user,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """订单号预检发现重复时重新生成，不覆盖已有订单。"""
    existing_product = make_product(name="已有订单商品", price_cents=500, stock=5)
    existing_user = make_user(email="existing-order@example.com")
    _add_cart(db_session, existing_user.id, existing_product.id, 1)
    existing_order = OrderService(db_session).create_order(
        existing_user.id,
        OrderCreate(shipping_address="已有订单地址"),
    )

    product = make_product(name="重试订单商品", price_cents=800, stock=5)
    _add_cart(db_session, user.id, product.id, 1)
    generated = iter([existing_order.order_no, "SF20261231235959123456"])
    monkeypatch.setattr(order_service_module, "generate_order_no", lambda _now: next(generated))

    new_order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="重试订单地址"),
    )

    assert new_order.order_no == "SF20261231235959123456"
    assert new_order.id != existing_order.id
    # 原订单保持不变，新订单使用新编号。
    assert db_session.scalar(select(func.count(Order.id))) == 2


@pytest.mark.integration
def test_order_no_db_conflict_retries_whole_transaction(
    db_session: Session,
    user: User,
    make_user,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """数据库唯一约束兜底：插入冲突时回滚并重试，前一次扣减不残留。"""
    existing_product = make_product(name="冲突订单商品", price_cents=500, stock=5)
    existing_user = make_user(email="conflict-order@example.com")
    _add_cart(db_session, existing_user.id, existing_product.id, 1)
    existing_order = OrderService(db_session).create_order(
        existing_user.id,
        OrderCreate(shipping_address="冲突已有地址"),
    )

    product = make_product(name="重试事务商品", price_cents=900, stock=3)
    _add_cart(db_session, user.id, product.id, 2)
    generated = iter([existing_order.order_no, "SF20261231235959999999"])
    monkeypatch.setattr(order_service_module, "generate_order_no", lambda _now: next(generated))
    # 模拟并发场景：预检查未发现重复，随后 INSERT 触发数据库唯一约束。
    monkeypatch.setattr(OrderRepository, "order_no_exists", lambda self, _no: False)

    new_order = OrderService(db_session).create_order(
        user.id,
        OrderCreate(shipping_address="冲突重试地址"),
    )

    assert new_order.order_no == "SF20261231235959999999"
    _reload(db_session)
    product_after = db_session.get(Product, product.id)
    assert product_after is not None and product_after.stock == 1
    assert db_session.scalar(select(func.count(Order.id))) == 2


@pytest.mark.integration
def test_order_no_generation_exhausted_rolls_back_stock(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """候选订单号持续冲突时抛出内部异常且库存/购物车回滚。"""
    product = make_product(name="编号耗尽商品", price_cents=500, stock=5)
    _add_cart(db_session, user.id, product.id, 2)
    monkeypatch.setattr(
        order_service_module, "generate_order_no", lambda _now: "SF00000000000000000000"
    )
    # 让预检查始终认为编号已存在，触发重试耗尽。
    monkeypatch.setattr(OrderRepository, "order_no_exists", lambda self, _no: True)

    with pytest.raises(RuntimeError, match="无法生成唯一订单编号"):
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="编号耗尽地址"),
        )

    _reload(db_session)
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None and stored_product.stock == 5
    assert db_session.scalar(select(func.count(Order.id))) == 0
    assert db_session.scalar(select(func.count(CartItem.id))) == 1


@pytest.mark.integration
def test_create_order_non_order_no_integrity_error_is_not_retried(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """非订单号唯一冲突的 IntegrityError 直接抛出，不会被误当作编号冲突重试。"""
    product = make_product(name="其他约束商品", price_cents=500, stock=5)
    _add_cart(db_session, user.id, product.id, 1)

    from sqlalchemy.exc import IntegrityError

    attempts = {"count": 0}

    def failing_add(self: OrderRepository, **kwargs: object) -> Order:
        attempts["count"] += 1
        raise IntegrityError("INSERT", {}, Exception("CHECK constraint failed: other"))

    monkeypatch.setattr(OrderRepository, "add", failing_add)

    with pytest.raises(IntegrityError):
        OrderService(db_session).create_order(
            user.id,
            OrderCreate(shipping_address="非编号冲突地址"),
        )

    assert attempts["count"] == 1
    _reload(db_session)
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None and stored_product.stock == 5
    assert db_session.scalar(select(func.count(Order.id))) == 0


@pytest.mark.unit
def test_order_amounts_are_integer_sum_of_line_subtotals() -> None:
    """TEST-044：订单总额等于明细小计之和，小计等于单价乘数量，全程整数分。"""
    lines = [(19900, 2), (3500, 1), (990, 3)]
    snapshots = [
        (multiply_cents(unit_price_cents, quantity), quantity)
        for unit_price_cents, quantity in lines
    ]
    subtotals = [subtotal for subtotal, _quantity in snapshots]
    total = sum_cents(subtotals)

    assert subtotals == [39800, 3500, 2970]
    assert total == 46270
    assert type(total) is int
    assert all(type(subtotal) is int for subtotal in subtotals)
    # 任何浮点/Decimal 金额都会被金额工具拒绝，不能混入订单计算。
    for bad in (19.9, Decimal("19.9"), True):
        with pytest.raises(TypeError):
            multiply_cents(bad, 1)  # type: ignore[arg-type]

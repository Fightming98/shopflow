"""TEST-063 / TEST-064：数据库 CHECK 约束与外键约束。"""

from collections.abc import Callable

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.cart_item import CartItem
from app.models.category import Category
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.models.user import User


def _make_user(db_session: Session, email: str) -> User:
    # 约束测试只关心外键与 CHECK，不校验密码，因此使用占位哈希。
    user = User(email=email, password_hash="not-used-in-constraint-tests", nickname="约束测试")
    db_session.add(user)
    db_session.flush()
    return user


def _make_category(db_session: Session, name: str) -> Category:
    category = Category(name=name, description=None, sort_order=0)
    db_session.add(category)
    db_session.flush()
    return category


@pytest.mark.integration
@pytest.mark.parametrize("stock", [-1, -99])
def test_products_stock_check_rejects_negative(db_session: Session, stock: int) -> None:
    category = _make_category(db_session, f"负库存分类{stock}")
    product = Product(
        category_id=category.id,
        name="负库存商品",
        price_cents=100,
        stock=stock,
    )
    db_session.add(product)

    # flush 会真正发送 INSERT，从而触发数据库 CHECK；回滚保证后续断言可用。
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
@pytest.mark.parametrize("price_cents", [0, -100])
def test_products_price_check_rejects_non_positive(db_session: Session, price_cents: int) -> None:
    category = _make_category(db_session, f"价格分类{price_cents}")
    product = Product(
        category_id=category.id,
        name="非法价格商品",
        price_cents=price_cents,
        stock=0,
    )
    db_session.add(product)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_users_role_check_rejects_unknown_role(db_session: Session) -> None:
    user = User(
        email="invalid-role@example.com",
        password_hash="not-used",
        nickname="非法角色",
        role="superuser",
    )
    db_session.add(user)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_orders_status_check_rejects_unknown_status(db_session: Session) -> None:
    user = _make_user(db_session, "invalid-status@example.com")
    order = Order(
        order_no="SF20260101000000000001",
        user_id=user.id,
        status="UNKNOWN",
        total_amount_cents=0,
        shipping_address="测试地址",
    )
    db_session.add(order)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_orders_total_check_rejects_negative(db_session: Session) -> None:
    user = _make_user(db_session, "negative-total@example.com")
    order = Order(
        order_no="SF20260101000000000002",
        user_id=user.id,
        status=OrderStatus.PENDING.value,
        total_amount_cents=-1,
        shipping_address="测试地址",
    )
    db_session.add(order)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
@pytest.mark.parametrize("quantity", [0, 100, -1])
def test_cart_quantity_check_rejects_out_of_range(
    db_session: Session,
    make_product: Callable[..., Product],
    quantity: int,
) -> None:
    product = make_product()
    user = _make_user(db_session, f"cart-quantity-{quantity}@example.com")
    item = CartItem(user_id=user.id, product_id=product.id, quantity=quantity)
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_order_item_subtotal_check_rejects_mismatch(
    db_session: Session,
    make_product: Callable[..., Product],
) -> None:
    product = make_product(price_cents=100)
    user = _make_user(db_session, "subtotal@example.com")
    order = Order(
        order_no="SF20260101000000000003",
        user_id=user.id,
        status=OrderStatus.PENDING.value,
        total_amount_cents=100,
        shipping_address="测试地址",
    )
    db_session.add(order)
    db_session.flush()

    item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        product_name_snapshot="测试商品",
        unit_price_cents_snapshot=100,
        quantity=1,
        subtotal_cents=99,
    )
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_cart_item_rejects_missing_user(
    db_session: Session,
    make_product: Callable[..., Product],
) -> None:
    product = make_product()
    # user_id 指向不存在的用户；外键 PRAGMA 已开启，flush 必须失败。
    item = CartItem(user_id=999_999, product_id=product.id, quantity=1)
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_cart_item_rejects_missing_product(db_session: Session) -> None:
    user = _make_user(db_session, "missing-product@example.com")
    item = CartItem(user_id=user.id, product_id=999_999, quantity=1)
    db_session.add(item)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_order_rejects_missing_user(db_session: Session) -> None:
    order = Order(
        order_no="SF20260101000000000004",
        user_id=999_999,
        status=OrderStatus.PENDING.value,
        total_amount_cents=0,
        shipping_address="测试地址",
    )
    db_session.add(order)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

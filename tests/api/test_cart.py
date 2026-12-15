"""TEST-029 ~ TEST-037：购物车 CRUD、数量规则与用户数据隔离。"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models.cart_item import CartItem
from app.models.product import Product
from app.models.user import User

CART_ITEM_KEYS = {
    "id",
    "product_id",
    "product_name",
    "unit_price_cents",
    "quantity",
    "subtotal_cents",
    "available",
}


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_error(response: Response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    return body["error"]


def _add_item(
    client: TestClient,
    token: str,
    product_id: int,
    quantity: int,
) -> Response:
    return client.post(
        "/api/v1/cart/items",
        headers=_auth_header(token),
        json={"product_id": product_id, "quantity": quantity},
    )


@pytest.mark.api
def test_add_cart_item_returns_201(
    client: TestClient,
    user: User,
    user_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-029：加购成功返回 201 与完整购物车行，并返回购物车汇总。"""
    product = make_product(name="无线耳机", price_cents=19900, stock=50)

    response = _add_item(client, user_token, product.id, 2)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == CART_ITEM_KEYS
    assert body["product_id"] == product.id
    assert body["product_name"] == "无线耳机"
    assert body["unit_price_cents"] == 19900
    assert body["quantity"] == 2
    assert body["subtotal_cents"] == 39800
    assert type(body["subtotal_cents"]) is int
    assert body["available"] is True

    # 数据库只保存一行，归属为当前登录用户。
    stored = db_session.scalar(select(CartItem).where(CartItem.id == body["id"]))
    assert stored is not None
    assert stored.user_id == user.id
    assert stored.product_id == product.id
    assert stored.quantity == 2

    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart.status_code == 200
    assert cart.json() == {
        "items": [body],
        "total_quantity": 2,
        "total_amount_cents": 39800,
    }


@pytest.mark.api
def test_duplicate_add_accumulates_until_99(
    client: TestClient,
    user: User,
    user_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-030：重复加购累加数量；累加超过 99 返回 422 且不改变原数量。"""
    product = make_product(name="累加商品", price_cents=500)

    first = _add_item(client, user_token, product.id, 60)
    assert first.status_code == 201
    item_id = first.json()["id"]

    second = _add_item(client, user_token, product.id, 30)
    assert second.status_code == 201
    assert second.json()["id"] == item_id
    assert second.json()["quantity"] == 90
    assert second.json()["subtotal_cents"] == 45000

    # 90 + 10 = 100 > 99，返回 422 且数据库中的数量保持 90。
    overflow = _add_item(client, user_token, product.id, 10)
    error = _assert_error(overflow, 422, "VALIDATION_ERROR")
    assert any(detail["field"] == "quantity" for detail in error["details"])
    assert (
        client.get("/api/v1/cart", headers=_auth_header(user_token)).json()["items"][0]["quantity"]
        == 90
    )

    # 90 + 9 = 99 恰好到达上限。
    boundary = _add_item(client, user_token, product.id, 9)
    assert boundary.status_code == 201
    assert boundary.json()["quantity"] == 99

    over_boundary = _add_item(client, user_token, product.id, 1)
    _assert_error(over_boundary, 422, "VALIDATION_ERROR")

    # (user_id, product_id) 唯一约束保证同商品只有一行。
    row_count = db_session.scalar(
        select(func.count())
        .select_from(CartItem)
        .where(CartItem.user_id == user.id, CartItem.product_id == product.id)
    )
    assert row_count == 1


@pytest.mark.api
def test_add_unavailable_or_missing_product(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-031：加购下架商品 409 PRODUCT_UNAVAILABLE，不存在商品 404。"""
    inactive = make_product(name="下架商品", is_active=False)
    unavailable = _add_item(client, user_token, inactive.id, 1)
    _assert_error(unavailable, 409, "PRODUCT_UNAVAILABLE")

    missing = _add_item(client, user_token, 999999, 1)
    _assert_error(missing, 404, "PRODUCT_NOT_FOUND")

    # 失败请求不能写入任何购物车行。
    assert db_session.scalar(select(func.count()).select_from(CartItem)) == 0


@pytest.mark.api
def test_add_soft_deleted_product_is_unavailable(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """商品被软删除后加购返回 409 PRODUCT_UNAVAILABLE（不等同于不存在）。"""
    product = make_product(name="已删除商品")
    stored = db_session.get(Product, product.id)
    assert stored is not None
    stored.is_active = False
    db_session.commit()

    response = _add_item(client, user_token, product.id, 1)
    _assert_error(response, 409, "PRODUCT_UNAVAILABLE")


@pytest.mark.api
@pytest.mark.parametrize("quantity", [0, -1, 100, 1.5, "2", True, None])
def test_add_cart_item_invalid_quantity_returns_422(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
    quantity: Any,
) -> None:
    """TEST-032：加购数量为 0/负数/超过 99/非整数返回 422。"""
    product = make_product()
    response = _add_item(client, user_token, product.id, quantity)
    _assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.api
@pytest.mark.parametrize("quantity", [0, -1, 100, 1.5, "2", True, None])
def test_update_cart_item_invalid_quantity_returns_422(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
    quantity: Any,
) -> None:
    """TEST-032：修改数量为非法值返回 422，原数量保持不变。"""
    product = make_product(price_cents=1000)
    created = _add_item(client, user_token, product.id, 2)
    assert created.status_code == 201
    item_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(user_token),
        json={"quantity": quantity},
    )
    _assert_error(response, 422, "VALIDATION_ERROR")

    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart.json()["items"][0]["quantity"] == 2


@pytest.mark.api
def test_update_cart_item_quantity(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
) -> None:
    """TEST-033：修改购物车项数量并返回更新后的购物车行。"""
    product = make_product(name="改数量商品", price_cents=1250)
    created = _add_item(client, user_token, product.id, 1)
    item_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(user_token),
        json={"quantity": 3},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == CART_ITEM_KEYS
    assert body["id"] == item_id
    assert body["quantity"] == 3
    assert body["subtotal_cents"] == 3750
    assert type(body["subtotal_cents"]) is int

    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart.json()["total_quantity"] == 3
    assert cart.json()["total_amount_cents"] == 3750

    # 上限 99 允许修改成功。
    upper = client.patch(
        f"/api/v1/cart/items/{item_id}",
        headers=_auth_header(user_token),
        json={"quantity": 99},
    )
    assert upper.status_code == 200
    assert upper.json()["quantity"] == 99


@pytest.mark.api
def test_delete_cart_item_and_clear_cart(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
) -> None:
    """TEST-034：删除单项、清空购物车；空车清空幂等返回 204。"""
    first_product = make_product(name="商品一", price_cents=1000)
    second_product = make_product(name="商品二", price_cents=2000)
    first = _add_item(client, user_token, first_product.id, 1).json()
    second = _add_item(client, user_token, second_product.id, 2).json()

    delete_one = client.delete(
        f"/api/v1/cart/items/{first['id']}",
        headers=_auth_header(user_token),
    )
    assert delete_one.status_code == 204
    assert delete_one.content == b""

    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert [item["id"] for item in cart.json()["items"]] == [second["id"]]
    assert cart.json()["total_quantity"] == 2
    assert cart.json()["total_amount_cents"] == 4000

    # 删除不存在（或已删除）的购物车项返回 404。
    delete_again = client.delete(
        f"/api/v1/cart/items/{first['id']}",
        headers=_auth_header(user_token),
    )
    _assert_error(delete_again, 404, "CART_ITEM_NOT_FOUND")
    missing = client.delete(
        "/api/v1/cart/items/999999",
        headers=_auth_header(user_token),
    )
    _assert_error(missing, 404, "CART_ITEM_NOT_FOUND")

    clear = client.delete("/api/v1/cart", headers=_auth_header(user_token))
    assert clear.status_code == 204
    assert clear.content == b""

    empty_cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert empty_cart.status_code == 200
    assert empty_cart.json() == {
        "items": [],
        "total_quantity": 0,
        "total_amount_cents": 0,
    }

    # 空购物车再次清空同样返回 204（幂等）。
    clear_again = client.delete("/api/v1/cart", headers=_auth_header(user_token))
    assert clear_again.status_code == 204


@pytest.mark.api
def test_cart_totals_and_unavailable_marking(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-035：购物车返回整数分小计与合计，下架商品 available=false 且不计入合计。"""
    active_product = make_product(name="在售商品", price_cents=1000)
    other_product = make_product(name="即将下架商品", price_cents=2500)
    _add_item(client, user_token, active_product.id, 2)
    _add_item(client, user_token, other_product.id, 3)

    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart.status_code == 200
    body = cart.json()
    assert [item["subtotal_cents"] for item in body["items"]] == [2000, 7500]
    assert all(type(item["subtotal_cents"]) is int for item in body["items"])
    assert body["total_quantity"] == 5
    assert body["total_amount_cents"] == 9500
    assert all(item["available"] is True for item in body["items"])

    # 商品下架（软删除）后：购物车行仍在，标记 available=false，不计入数量与金额合计。
    stored_other = db_session.get(Product, other_product.id)
    assert stored_other is not None
    stored_other.is_active = False
    db_session.commit()
    db_session.expire_all()

    cart_after_delete = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart_after_delete.status_code == 200
    after_body = cart_after_delete.json()
    assert len(after_body["items"]) == 2
    by_product = {item["product_id"]: item for item in after_body["items"]}
    assert by_product[other_product.id]["available"] is False
    assert by_product[active_product.id]["available"] is True
    assert after_body["total_quantity"] == 2
    assert after_body["total_amount_cents"] == 2000

    # 购物车展示当前商品价格：改价后立即反映并重新计算整数分小计。
    stored_active = db_session.get(Product, active_product.id)
    assert stored_active is not None
    stored_active.price_cents = 1200
    db_session.commit()
    db_session.expire_all()

    cart_after_price_change = client.get("/api/v1/cart", headers=_auth_header(user_token))
    by_product_after = {
        item["product_id"]: item for item in cart_after_price_change.json()["items"]
    }
    assert by_product_after[active_product.id]["unit_price_cents"] == 1200
    assert by_product_after[active_product.id]["subtotal_cents"] == 2400
    assert cart_after_price_change.json()["total_amount_cents"] == 2400


@pytest.mark.api
def test_cart_user_isolation(
    client: TestClient,
    user: User,
    user_token: str,
    make_user: Callable[..., User],
    make_product: Callable[..., Product],
) -> None:
    """TEST-036：用户 A 无法读取/修改/删除用户 B 的购物车项（统一 404）。"""
    other_user = make_user(email="user-b@example.com", nickname="用户B")
    other_token = create_access_token(other_user.id)
    product = make_product(name="隔离商品", price_cents=1000)

    # 用户 B 添加购物车项。
    b_item_response = _add_item(client, other_token, product.id, 2)
    assert b_item_response.status_code == 201
    b_item_id = b_item_response.json()["id"]

    # 用户 A 查询自己的购物车为空，即使显式传入 user_id 参数也无效。
    a_cart = client.get(
        "/api/v1/cart",
        headers=_auth_header(user_token),
        params={"user_id": other_user.id},
    )
    assert a_cart.status_code == 200
    assert a_cart.json() == {"items": [], "total_quantity": 0, "total_amount_cents": 0}

    # 用户 A 尝试修改 B 的购物车项：404 且 B 的数据不变。
    a_update = client.patch(
        f"/api/v1/cart/items/{b_item_id}",
        headers=_auth_header(user_token),
        json={"quantity": 5},
    )
    _assert_error(a_update, 404, "CART_ITEM_NOT_FOUND")

    # 用户 A 尝试删除 B 的购物车项：404 且 B 的数据仍然存在。
    a_delete = client.delete(
        f"/api/v1/cart/items/{b_item_id}",
        headers=_auth_header(user_token),
    )
    _assert_error(a_delete, 404, "CART_ITEM_NOT_FOUND")

    b_cart = client.get("/api/v1/cart", headers=_auth_header(other_token))
    assert len(b_cart.json()["items"]) == 1
    assert b_cart.json()["items"][0]["id"] == b_item_id
    assert b_cart.json()["items"][0]["quantity"] == 2

    # 用户 A 添加同一商品后得到独立的一行，互不覆盖。
    a_item_response = _add_item(client, user_token, product.id, 1)
    assert a_item_response.status_code == 201
    a_item_id = a_item_response.json()["id"]
    assert a_item_id != b_item_id

    a_cart_after = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert [item["id"] for item in a_cart_after.json()["items"]] == [a_item_id]
    assert a_cart_after.json()["items"][0]["quantity"] == 1

    b_cart_after = client.get("/api/v1/cart", headers=_auth_header(other_token))
    assert b_cart_after.json()["items"][0]["id"] == b_item_id
    assert b_cart_after.json()["items"][0]["quantity"] == 2

    # 用户 B 删除自己的项不影响用户 A 的项。
    b_delete_own = client.delete(
        f"/api/v1/cart/items/{b_item_id}",
        headers=_auth_header(other_token),
    )
    assert b_delete_own.status_code == 204
    a_cart_final = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert len(a_cart_final.json()["items"]) == 1
    assert a_cart_final.json()["items"][0]["id"] == a_item_id


@pytest.mark.api
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/v1/cart", None),
        ("POST", "/api/v1/cart/items", {"product_id": 1, "quantity": 1}),
        ("PATCH", "/api/v1/cart/items/1", {"quantity": 1}),
        ("DELETE", "/api/v1/cart/items/1", None),
        ("DELETE", "/api/v1/cart", None),
    ],
)
def test_cart_requires_authentication(
    client: TestClient,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
) -> None:
    """TEST-037：未登录访问购物车接口返回 401 NOT_AUTHENTICATED。"""
    kwargs: dict[str, Any] = {}
    if payload is not None:
        kwargs["json"] = payload
    response = client.request(method, path, **kwargs)
    _assert_error(response, 401, "NOT_AUTHENTICATED")

"""订单接口测试：API-020 ~ API-026。

按任务逐步补充：
- TASK-301：创建订单（API-020）成功、空购物车、库存不足、商品不可用与参数校验。
- TASK-302 起追加订单查询、取消与管理员订单管理用例。
"""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

ORDER_NO_PATTERN = re.compile(r"^SF\d{20}$")
ORDER_DETAIL_KEYS = {
    "id",
    "order_no",
    "status",
    "total_amount_cents",
    "shipping_address",
    "items",
    "created_at",
    "updated_at",
    "cancelled_at",
}
ORDER_ITEM_KEYS = {
    "id",
    "product_id",
    "product_name",
    "unit_price_cents",
    "quantity",
    "subtotal_cents",
}


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_error(response: Response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]
    return body["error"]


def _register_and_login(
    client: TestClient,
    *,
    email: str = "order-buyer@example.com",
    password: str = "Passw0rd123",
    nickname: str = "订单买家",
) -> tuple[int, str]:
    """通过真实注册与登录接口创建用户并取得 access token。"""
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "nickname": nickname},
    )
    assert register.status_code == 201, register.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return int(register.json()["id"]), str(login.json()["access_token"])


def _create_product(
    client: TestClient,
    admin_token: str,
    *,
    name: str = "下单测试商品",
    price_cents: int = 1000,
    stock: int = 10,
    category_name: str | None = None,
) -> dict[str, Any]:
    """管理员通过接口创建分类与商品，返回商品响应字典。"""
    category_response = client.post(
        "/api/v1/categories",
        headers=_auth_header(admin_token),
        json={"name": category_name or f"{name}分类"},
    )
    assert category_response.status_code == 201, category_response.text
    product_response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json={
            "category_id": category_response.json()["id"],
            "name": name,
            "price_cents": price_cents,
            "stock": stock,
        },
    )
    assert product_response.status_code == 201, product_response.text
    return product_response.json()


def _add_to_cart(
    client: TestClient,
    token: str,
    product_id: int,
    quantity: int = 1,
) -> Response:
    return client.post(
        "/api/v1/cart/items",
        headers=_auth_header(token),
        json={"product_id": product_id, "quantity": quantity},
    )


def _create_order(
    client: TestClient,
    token: str,
    *,
    shipping_address: str = "上海市浦东新区示例地址",
) -> Response:
    return client.post(
        "/api/v1/orders",
        headers=_auth_header(token),
        json={"shipping_address": shipping_address},
    )


@pytest.mark.api
def test_create_order_success_returns_201(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """API-020：正常下单返回 201 与订单详情，库存扣减且购物车清空。"""
    product = _create_product(client, admin_token, name="无线耳机", price_cents=19900, stock=5)
    added = _add_to_cart(client, user_token, product["id"], 2)
    assert added.status_code == 201

    response = _create_order(client, user_token, shipping_address="上海市浦东新区世纪大道1号")

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == ORDER_DETAIL_KEYS
    assert body["status"] == "PENDING"
    assert ORDER_NO_PATTERN.match(body["order_no"])
    assert body["total_amount_cents"] == 39800
    assert type(body["total_amount_cents"]) is int
    assert body["shipping_address"] == "上海市浦东新区世纪大道1号"
    assert body["cancelled_at"] is None
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert set(item) == ORDER_ITEM_KEYS
    assert item["product_id"] == product["id"]
    assert item["product_name"] == "无线耳机"
    assert item["unit_price_cents"] == 19900
    assert item["quantity"] == 2
    assert item["subtotal_cents"] == 39800

    # 商品库存已扣减，购物车已清空。
    product_after = client.get(f"/api/v1/products/{product['id']}")
    assert product_after.status_code == 200
    assert product_after.json()["stock"] == 3
    cart_after = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart_after.status_code == 200
    assert cart_after.json() == {
        "items": [],
        "total_quantity": 0,
        "total_amount_cents": 0,
    }


@pytest.mark.api
def test_create_order_empty_cart_returns_409_cart_empty(
    client: TestClient,
    user_token: str,
) -> None:
    """TEST-039：空购物车下单返回 409 CART_EMPTY 统一错误结构。"""
    response = _create_order(client, user_token)

    error = _assert_error(response, 409, "CART_EMPTY")
    assert "details" not in error


@pytest.mark.api
def test_create_order_requires_authentication(client: TestClient) -> None:
    """未登录访问 API-020 返回 401 NOT_AUTHENTICATED。"""
    response = client.post(
        "/api/v1/orders",
        json={"shipping_address": "地址"},
    )

    _assert_error(response, 401, "NOT_AUTHENTICATED")


@pytest.mark.api
def test_create_order_insufficient_stock_returns_409_details(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """库存不足返回 409 STOCK_INSUFFICIENT，details 列出商品与可用库存。"""
    product = _create_product(client, admin_token, name="限量商品", price_cents=500, stock=1)
    assert _add_to_cart(client, user_token, product["id"], 3).status_code == 201

    response = _create_order(client, user_token)

    error = _assert_error(response, 409, "STOCK_INSUFFICIENT")
    assert error["details"] == [{"product_id": product["id"], "requested": 3, "available": 1}]
    # 失败时库存与购物车保持原样。
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 1
    cart = client.get("/api/v1/cart", headers=_auth_header(user_token)).json()
    assert cart["items"][0]["quantity"] == 3


@pytest.mark.api
def test_create_order_unavailable_product_returns_409(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """购物车商品被软删除后下单返回 409 PRODUCT_UNAVAILABLE。"""
    product = _create_product(client, admin_token, name="即将下架商品", price_cents=500, stock=5)
    assert _add_to_cart(client, user_token, product["id"], 1).status_code == 201
    delete_response = client.delete(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
    )
    assert delete_response.status_code == 204

    response = _create_order(client, user_token)

    error = _assert_error(response, 409, "PRODUCT_UNAVAILABLE")
    assert error["details"] == [{"product_id": product["id"]}]


@pytest.mark.api
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"shipping_address": ""},
        {"shipping_address": "地" * 256},
        {"shipping_address": "地址", "unexpected": "x"},
    ],
)
def test_create_order_invalid_payload_returns_422(
    client: TestClient,
    user_token: str,
    payload: dict[str, Any],
) -> None:
    """API-020 请求体校验失败返回统一 422 VALIDATION_ERROR。"""
    response = client.post(
        "/api/v1/orders",
        headers=_auth_header(user_token),
        json=payload,
    )

    error = _assert_error(response, 422, "VALIDATION_ERROR")
    assert isinstance(error["details"], list)

"""TEST-084、TEST-085 与阶段 1 完整业务闭环：全部通过真实 HTTP 接口完成。"""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.user import User

ORDER_NO_PATTERN = re.compile(r"^SF\d{20}$")
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "Passw0rd123"
USER_PASSWORD = "Passw0rd123"


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str, password: str) -> str:
    """调用登录接口获取 access token。"""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    return str(body["access_token"])


def _register_and_login(
    client: TestClient,
    *,
    email: str = "e2e-buyer@example.com",
    nickname: str = "E2E买家",
) -> tuple[int, str]:
    """通过注册与登录接口创建普通用户并取得 token。"""
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": USER_PASSWORD, "nickname": nickname},
    )
    assert register.status_code == 201, register.text
    assert "password_hash" not in register.text
    token = _login(client, email, USER_PASSWORD)
    return int(register.json()["id"]), token


def _create_catalog(
    client: TestClient,
    admin_token: str,
    *,
    name: str,
    price_cents: int,
    stock: int,
) -> dict[str, Any]:
    """管理员通过接口创建分类与商品。"""
    headers = _auth_header(admin_token)
    category = client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": f"{name}分类", "description": "E2E 分类", "sort_order": 0},
    )
    assert category.status_code == 201, category.text
    product = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "category_id": category.json()["id"],
            "name": name,
            "description": "E2E 商品",
            "price_cents": price_cents,
            "stock": stock,
        },
    )
    assert product.status_code == 201, product.text
    return product.json()


def _add_cart(client: TestClient, token: str, product_id: int, quantity: int) -> dict[str, Any]:
    response = client.post(
        "/api/v1/cart/items",
        headers=_auth_header(token),
        json={"product_id": product_id, "quantity": quantity},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_order(
    client: TestClient,
    token: str,
    address: str = "上海市浦东新区示范路1号",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/orders",
        headers=_auth_header(token),
        json={"shipping_address": address},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _get_product(client: TestClient, product_id: int) -> dict[str, Any]:
    response = client.get(f"/api/v1/products/{product_id}")
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.e2e
def test_e2e_084_register_login_browse_cart_order_view(
    client: TestClient,
    admin: User,
) -> None:
    """TEST-084：注册→登录→浏览→加购→下单→查看订单。"""
    admin_token = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    product = _create_catalog(
        client,
        admin_token,
        name="E2E无线耳机",
        price_cents=19900,
        stock=5,
    )

    _user_id, user_token = _register_and_login(client, email="e2e-084@example.com")

    # 浏览商品列表与详情。
    products = client.get("/api/v1/products")
    assert products.status_code == 200
    assert products.json()["total"] == 1
    assert products.json()["items"][0]["id"] == product["id"]
    detail_product = _get_product(client, product["id"])
    assert detail_product["name"] == "E2E无线耳机"
    assert detail_product["stock"] == 5

    # 加入购物车并查看购物车。
    cart_item = _add_cart(client, user_token, product["id"], 2)
    assert cart_item["subtotal_cents"] == 39800
    cart = client.get("/api/v1/cart", headers=_auth_header(user_token))
    assert cart.status_code == 200
    assert cart.json()["total_quantity"] == 2
    assert cart.json()["total_amount_cents"] == 39800

    # 下单。
    order = _create_order(client, user_token)
    assert order["status"] == "PENDING"
    assert ORDER_NO_PATTERN.match(order["order_no"])
    assert order["total_amount_cents"] == 39800
    assert order["items"][0]["product_name"] == "E2E无线耳机"
    assert order["items"][0]["unit_price_cents"] == 19900
    assert order["items"][0]["quantity"] == 2
    assert _get_product(client, product["id"])["stock"] == 3
    assert client.get("/api/v1/cart", headers=_auth_header(user_token)).json()["items"] == []

    # 查看订单列表与详情。
    orders = client.get("/api/v1/orders", headers=_auth_header(user_token))
    assert orders.status_code == 200
    assert orders.json()["total"] == 1
    assert orders.json()["items"][0]["id"] == order["id"]
    assert orders.json()["items"][0]["item_count"] == 1
    order_detail = client.get(
        f"/api/v1/orders/{order['id']}",
        headers=_auth_header(user_token),
    )
    assert order_detail.status_code == 200
    assert order_detail.json()["order_no"] == order["order_no"]
    assert order_detail.json()["items"] == order["items"]


@pytest.mark.e2e
def test_e2e_085_order_cancel_restock_and_reorder(
    client: TestClient,
    admin: User,
) -> None:
    """TEST-085：下单→取消→库存恢复→再次下单成功。"""
    admin_token = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    product = _create_catalog(
        client,
        admin_token,
        name="E2E可取消商品",
        price_cents=1000,
        stock=5,
    )
    _user_id, user_token = _register_and_login(client, email="e2e-085@example.com")

    # 第一次下单：库存 5 → 3。
    _add_cart(client, user_token, product["id"], 2)
    first_order = _create_order(client, user_token)
    assert _get_product(client, product["id"])["stock"] == 3

    # 取消订单：库存 3 → 5。
    cancel = client.post(
        f"/api/v1/orders/{first_order['id']}/cancel",
        headers=_auth_header(user_token),
    )
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "CANCELLED"
    assert cancel.json()["cancelled_at"] is not None
    assert _get_product(client, product["id"])["stock"] == 5

    # 再次下单成功，使用新订单号，库存再次扣减。
    _add_cart(client, user_token, product["id"], 2)
    second_order = _create_order(client, user_token)
    assert second_order["id"] != first_order["id"]
    assert second_order["order_no"] != first_order["order_no"]
    assert second_order["status"] == "PENDING"
    assert _get_product(client, product["id"])["stock"] == 3

    orders = client.get("/api/v1/orders", headers=_auth_header(user_token))
    assert orders.status_code == 200
    assert orders.json()["total"] == 2
    statuses = {item["id"]: item["status"] for item in orders.json()["items"]}
    assert statuses == {first_order["id"]: "CANCELLED", second_order["id"]: "PENDING"}


@pytest.mark.e2e
def test_e2e_full_stage1_business_loop_with_admin(
    client: TestClient,
    admin: User,
) -> None:
    """阶段 1 完整业务闭环：管理员准备目录、用户购买/取消、管理员查看并推进状态。"""
    # 1. 管理员登录。
    admin_token = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    admin_headers = _auth_header(admin_token)

    # 2-3. 管理员创建分类与商品。
    product = _create_catalog(
        client,
        admin_token,
        name="E2E闭环商品",
        price_cents=2500,
        stock=6,
    )

    # 4-5. 普通用户注册并登录。
    user_id, user_token = _register_and_login(client, email="e2e-loop@example.com")
    user_headers = _auth_header(user_token)

    # 6. 浏览商品。
    assert _get_product(client, product["id"])["price_cents"] == 2500

    # 7-8. 加入购物车并查看购物车。
    _add_cart(client, user_token, product["id"], 2)
    cart = client.get("/api/v1/cart", headers=user_headers)
    assert cart.status_code == 200
    assert cart.json()["total_amount_cents"] == 5000

    # 9-11. 创建订单：库存扣减、保存订单与快照。
    first_order = _create_order(client, user_token)
    assert _get_product(client, product["id"])["stock"] == 4
    assert first_order["status"] == "PENDING"
    assert first_order["total_amount_cents"] == 5000
    assert first_order["items"][0]["product_name"] == "E2E闭环商品"
    assert first_order["items"][0]["unit_price_cents"] == 2500

    # 12-13. 查询用户订单列表与详情。
    user_orders = client.get("/api/v1/orders", headers=user_headers)
    assert user_orders.json()["total"] == 1
    user_detail = client.get(f"/api/v1/orders/{first_order['id']}", headers=user_headers)
    assert user_detail.status_code == 200
    assert user_detail.json()["items"][0]["subtotal_cents"] == 5000

    # 14-15. 取消订单并验证库存恢复。
    cancelled = client.post(
        f"/api/v1/orders/{first_order['id']}/cancel",
        headers=user_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert _get_product(client, product["id"])["stock"] == 6

    # 16. 管理员查看订单列表与详情。
    admin_orders = client.get("/api/v1/admin/orders", headers=admin_headers)
    assert admin_orders.status_code == 200
    listed = {item["id"]: item for item in admin_orders.json()["items"]}
    assert first_order["id"] in listed
    assert listed[first_order["id"]]["user_id"] == user_id
    assert listed[first_order["id"]]["status"] == "CANCELLED"
    admin_detail = client.get(
        f"/api/v1/admin/orders/{first_order['id']}",
        headers=admin_headers,
    )
    assert admin_detail.status_code == 200
    assert admin_detail.json()["user_id"] == user_id
    assert admin_detail.json()["items"][0]["product_name"] == "E2E闭环商品"

    # 17. 用户再次下单，管理员按状态机推进 PENDING→PAID→SHIPPED→COMPLETED。
    _add_cart(client, user_token, product["id"], 3)
    second_order = _create_order(client, user_token)
    assert _get_product(client, product["id"])["stock"] == 3
    for target in ("PAID", "SHIPPED", "COMPLETED"):
        advanced = client.patch(
            f"/api/v1/admin/orders/{second_order['id']}/status",
            headers=admin_headers,
            json={"status": target},
        )
        assert advanced.status_code == 200, advanced.text
        assert advanced.json()["status"] == target
        assert advanced.json()["user_id"] == user_id
        assert advanced.json()["items"][0]["unit_price_cents"] == 2500

    final_user_detail = client.get(
        f"/api/v1/orders/{second_order['id']}",
        headers=user_headers,
    )
    assert final_user_detail.status_code == 200
    assert final_user_detail.json()["status"] == "COMPLETED"
    assert _get_product(client, product["id"])["stock"] == 3

    completed_filter = client.get(
        "/api/v1/admin/orders",
        headers=admin_headers,
        params={"status": "COMPLETED", "user_id": user_id},
    )
    assert completed_filter.status_code == 200
    assert completed_filter.json()["total"] == 1
    assert completed_filter.json()["items"][0]["id"] == second_order["id"]

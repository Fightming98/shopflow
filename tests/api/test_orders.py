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
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order, OrderStatus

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


ORDER_LIST_ITEM_KEYS = {
    "id",
    "order_no",
    "status",
    "total_amount_cents",
    "item_count",
    "created_at",
}


@pytest.mark.api
def test_list_my_orders_only_own_orders_with_filter_and_pagination(
    client: TestClient,
    admin_token: str,
    db_session: Session,
) -> None:
    """TEST-045：订单列表仅含本人订单，支持状态过滤、分页与稳定排序。"""
    user_a_id, token_a = _register_and_login(client, email="list-a@example.com")
    _user_b_id, token_b = _register_and_login(client, email="list-b@example.com")
    product_one = _create_product(
        client,
        admin_token,
        name="列表商品一",
        price_cents=1000,
        stock=20,
    )
    product_two = _create_product(
        client,
        admin_token,
        name="列表商品二",
        price_cents=2000,
        stock=20,
    )

    # 用户 A 创建 3 个订单：第 2 单含两个明细行。
    assert _add_to_cart(client, token_a, product_one["id"], 1).status_code == 201
    order_1_id = _create_order(client, token_a).json()["id"]

    assert _add_to_cart(client, token_a, product_one["id"], 2).status_code == 201
    assert _add_to_cart(client, token_a, product_two["id"], 1).status_code == 201
    order_2 = _create_order(client, token_a).json()
    assert order_2["total_amount_cents"] == 4000
    assert len(order_2["items"]) == 2

    assert _add_to_cart(client, token_a, product_two["id"], 1).status_code == 201
    order_3_id = _create_order(client, token_a).json()["id"]

    # 用户 B 创建订单，用于验证数据隔离。
    assert _add_to_cart(client, token_b, product_one["id"], 1).status_code == 201
    order_b = _create_order(client, token_b).json()

    # 把 A 的第 1 单改为 PAID（管理员状态接口在 TASK-304 覆盖，这里直接准备筛选数据）。
    stored_order = db_session.get(Order, order_1_id)
    assert stored_order is not None
    stored_order.status = OrderStatus.PAID.value
    db_session.commit()
    db_session.expire_all()

    first_page = client.get(
        "/api/v1/orders",
        headers=_auth_header(token_a),
        params={"page": 1, "page_size": 2},
    )
    assert first_page.status_code == 200, first_page.text
    body = first_page.json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["page_size"] == 2
    assert len(body["items"]) == 2
    for item in body["items"]:
        assert set(item) == ORDER_LIST_ITEM_KEYS
        assert type(item["total_amount_cents"]) is int
        assert type(item["item_count"]) is int
        assert ORDER_NO_PATTERN.match(item["order_no"])

    expected_orders = list(
        db_session.scalars(
            select(Order)
            .where(Order.user_id == user_a_id)
            .order_by(Order.created_at.desc(), Order.id.desc())
        ).all()
    )
    expected_ids = [order.id for order in expected_orders]
    assert [item["id"] for item in body["items"]] == expected_ids[:2]

    second_page = client.get(
        "/api/v1/orders",
        headers=_auth_header(token_a),
        params={"page": 2, "page_size": 2},
    )
    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert [item["id"] for item in second_page.json()["items"]] == expected_ids[2:]

    # 明细行数 item_count 与实际明细数量一致。
    all_items = {
        item["id"]: item for page in (body["items"], second_page.json()["items"]) for item in page
    }
    assert all_items[order_2["id"]]["item_count"] == 2
    assert all_items[order_3_id]["item_count"] == 1

    # 状态筛选只返回匹配订单。
    paid = client.get(
        "/api/v1/orders",
        headers=_auth_header(token_a),
        params={"status": "PAID"},
    )
    assert paid.status_code == 200
    assert paid.json()["total"] == 1
    assert [item["id"] for item in paid.json()["items"]] == [order_1_id]
    assert paid.json()["items"][0]["status"] == "PAID"

    pending = client.get(
        "/api/v1/orders",
        headers=_auth_header(token_a),
        params={"status": "PENDING"},
    )
    assert pending.json()["total"] == 2
    cancelled = client.get(
        "/api/v1/orders",
        headers=_auth_header(token_a),
        params={"status": "CANCELLED"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}

    # 用户 B 只能看到自己的订单，看不到 A 的任何订单。
    other_list = client.get("/api/v1/orders", headers=_auth_header(token_b))
    assert other_list.status_code == 200
    assert other_list.json()["total"] == 1
    assert [item["id"] for item in other_list.json()["items"]] == [order_b["id"]]
    assert order_1_id not in [item["id"] for item in other_list.json()["items"]]


@pytest.mark.api
def test_list_my_orders_rejects_invalid_status_and_pagination(
    client: TestClient,
    user_token: str,
) -> None:
    """订单列表非法状态/分页参数返回 422 VALIDATION_ERROR。"""
    bad_status = client.get(
        "/api/v1/orders",
        headers=_auth_header(user_token),
        params={"status": "UNKNOWN"},
    )
    _assert_error(bad_status, 422, "VALIDATION_ERROR")

    bad_page = client.get(
        "/api/v1/orders",
        headers=_auth_header(user_token),
        params={"page": 0},
    )
    _assert_error(bad_page, 422, "VALIDATION_ERROR")


@pytest.mark.api
def test_get_order_detail_contains_snapshot_items(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """TEST-046：订单详情包含明细快照，金额与时间格式符合契约。"""
    product_one = _create_product(
        client,
        admin_token,
        name="快照商品甲",
        price_cents=1234,
        stock=5,
    )
    product_two = _create_product(
        client,
        admin_token,
        name="快照商品乙",
        price_cents=2500,
        stock=5,
    )
    assert _add_to_cart(client, user_token, product_one["id"], 2).status_code == 201
    assert _add_to_cart(client, user_token, product_two["id"], 3).status_code == 201
    created = _create_order(client, user_token, shipping_address="订单详情地址")
    assert created.status_code == 201
    order_id = created.json()["id"]

    detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(user_token))
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert set(body) == ORDER_DETAIL_KEYS
    assert body["status"] == "PENDING"
    assert body["shipping_address"] == "订单详情地址"
    assert body["total_amount_cents"] == 1234 * 2 + 2500 * 3
    assert type(body["total_amount_cents"]) is int
    assert body["created_at"].endswith("Z")
    assert body["updated_at"].endswith("Z")
    assert body["cancelled_at"] is None
    assert len(body["items"]) == 2
    first_item, second_item = body["items"]
    assert set(first_item) == ORDER_ITEM_KEYS
    assert set(second_item) == ORDER_ITEM_KEYS
    assert first_item["product_id"] == product_one["id"]
    assert first_item["product_name"] == "快照商品甲"
    assert first_item["unit_price_cents"] == 1234
    assert first_item["quantity"] == 2
    assert first_item["subtotal_cents"] == 2468
    assert second_item["product_id"] == product_two["id"]
    assert second_item["product_name"] == "快照商品乙"
    assert second_item["unit_price_cents"] == 2500
    assert second_item["quantity"] == 3
    assert second_item["subtotal_cents"] == 7500
    assert sum(item["subtotal_cents"] for item in body["items"]) == body["total_amount_cents"]


@pytest.mark.api
def test_get_order_detail_other_user_and_missing_returns_404(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-047（详情部分）：他人订单、不存在的订单均返回 404 ORDER_NOT_FOUND。"""
    _user_a_id, token_a = _register_and_login(client, email="detail-a@example.com")
    _user_b_id, token_b = _register_and_login(client, email="detail-b@example.com")
    product = _create_product(client, admin_token, name="隔离详情商品", price_cents=800, stock=5)
    assert _add_to_cart(client, token_a, product["id"], 1).status_code == 201
    order = _create_order(client, token_a).json()

    other_user_detail = client.get(
        f"/api/v1/orders/{order['id']}",
        headers=_auth_header(token_b),
    )
    _assert_error(other_user_detail, 404, "ORDER_NOT_FOUND")

    missing_detail = client.get(
        "/api/v1/orders/999999",
        headers=_auth_header(token_a),
    )
    _assert_error(missing_detail, 404, "ORDER_NOT_FOUND")

    anonymous = client.get(f"/api/v1/orders/{order['id']}")
    _assert_error(anonymous, 401, "NOT_AUTHENTICATED")

    anonymous_list = client.get("/api/v1/orders")
    _assert_error(anonymous_list, 401, "NOT_AUTHENTICATED")


@pytest.mark.api
def test_order_detail_snapshot_keeps_original_name_and_price_after_change(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """TEST-042：下单后管理员改商品名称/价格，订单详情仍返回下单时快照。"""
    product = _create_product(
        client,
        admin_token,
        name="原名商品",
        price_cents=1000,
        stock=5,
    )
    assert _add_to_cart(client, user_token, product["id"], 2).status_code == 201
    created = _create_order(client, user_token)
    assert created.status_code == 201
    order_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={"name": "改名后的商品", "price_cents": 9999},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "改名后的商品"
    assert updated.json()["price_cents"] == 9999

    detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(user_token))
    assert detail.status_code == 200
    item = detail.json()["items"][0]
    assert item["product_name"] == "原名商品"
    assert item["unit_price_cents"] == 1000
    assert item["subtotal_cents"] == 2000
    assert detail.json()["total_amount_cents"] == 2000


@pytest.mark.api
def test_cancel_pending_order_restores_stock(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """TEST-048：取消 PENDING 订单成功，状态变为 CANCELLED 且按明细恢复库存。"""
    product_one = _create_product(
        client,
        admin_token,
        name="取消商品甲",
        price_cents=1000,
        stock=5,
    )
    product_two = _create_product(
        client,
        admin_token,
        name="取消商品乙",
        price_cents=500,
        stock=10,
    )
    assert _add_to_cart(client, user_token, product_one["id"], 2).status_code == 201
    assert _add_to_cart(client, user_token, product_two["id"], 3).status_code == 201
    created = _create_order(client, user_token)
    assert created.status_code == 201
    order_id = created.json()["id"]
    assert client.get(f"/api/v1/products/{product_one['id']}").json()["stock"] == 3
    assert client.get(f"/api/v1/products/{product_two['id']}").json()["stock"] == 7

    cancel = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(user_token),
    )
    assert cancel.status_code == 200, cancel.text
    body = cancel.json()
    assert set(body) == ORDER_DETAIL_KEYS
    assert body["id"] == order_id
    assert body["status"] == "CANCELLED"
    assert body["cancelled_at"] is not None
    assert body["cancelled_at"].endswith("Z")
    assert body["total_amount_cents"] == 3500
    assert len(body["items"]) == 2

    # 库存按明细购买数量恢复，商品甲乙分别 +2、+3。
    assert client.get(f"/api/v1/products/{product_one['id']}").json()["stock"] == 5
    assert client.get(f"/api/v1/products/{product_two['id']}").json()["stock"] == 10
    detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(user_token))
    assert detail.status_code == 200
    assert detail.json()["status"] == "CANCELLED"
    assert detail.json()["cancelled_at"] == body["cancelled_at"]

    # 重复取消返回 409，库存不得再次增加。
    repeated = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(user_token),
    )
    _assert_error(repeated, 409, "INVALID_ORDER_STATUS")
    assert client.get(f"/api/v1/products/{product_one['id']}").json()["stock"] == 5
    assert client.get(f"/api/v1/products/{product_two['id']}").json()["stock"] == 10


@pytest.mark.api
@pytest.mark.parametrize("order_status", ["PAID", "SHIPPED", "COMPLETED"])
def test_cancel_non_pending_order_returns_409(
    client: TestClient,
    admin_token: str,
    user_token: str,
    db_session: Session,
    order_status: str,
) -> None:
    """TEST-050：PAID/SHIPPED/COMPLETED 订单用户不可取消（409），状态与库存不变。"""
    product = _create_product(
        client,
        admin_token,
        name=f"{order_status}订单商品",
        price_cents=1000,
        stock=5,
    )
    assert _add_to_cart(client, user_token, product["id"], 2).status_code == 201
    order_id = _create_order(client, user_token).json()["id"]
    stored_order = db_session.get(Order, order_id)
    assert stored_order is not None
    stored_order.status = order_status
    db_session.commit()
    db_session.expire_all()

    cancel = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(user_token),
    )
    _assert_error(cancel, 409, "INVALID_ORDER_STATUS")

    db_session.expire_all()
    stored_order = db_session.get(Order, order_id)
    assert stored_order is not None
    assert stored_order.status == order_status
    assert stored_order.cancelled_at is None
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 3


@pytest.mark.api
def test_cancel_order_isolation_and_missing(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-047（取消部分）：他人订单与不存在订单取消均返回 404，不泄露订单信息。"""
    _user_a_id, token_a = _register_and_login(client, email="cancel-a@example.com")
    _user_b_id, token_b = _register_and_login(client, email="cancel-b@example.com")
    product = _create_product(client, admin_token, name="取消隔离商品", price_cents=800, stock=5)
    assert _add_to_cart(client, token_a, product["id"], 1).status_code == 201
    order = _create_order(client, token_a).json()

    other_user_cancel = client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        headers=_auth_header(token_b),
    )
    _assert_error(other_user_cancel, 404, "ORDER_NOT_FOUND")
    # 订单仍为 PENDING，库存保持扣减后的 4。
    detail = client.get(f"/api/v1/orders/{order['id']}", headers=_auth_header(token_a))
    assert detail.status_code == 200
    assert detail.json()["status"] == "PENDING"
    assert detail.json()["cancelled_at"] is None
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 4

    missing_cancel = client.post(
        "/api/v1/orders/999999/cancel",
        headers=_auth_header(token_a),
    )
    _assert_error(missing_cancel, 404, "ORDER_NOT_FOUND")

    anonymous_cancel = client.post(f"/api/v1/orders/{order['id']}/cancel")
    _assert_error(anonymous_cancel, 401, "NOT_AUTHENTICATED")


@pytest.mark.api
def test_order_detail_snapshot_preserved_after_product_soft_delete(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """TEST-024（API-022 部分）：商品软删除后历史订单详情仍显示下单快照。"""
    product = _create_product(
        client,
        admin_token,
        name="历史快照商品",
        price_cents=1000,
        stock=5,
    )
    assert _add_to_cart(client, user_token, product["id"], 2).status_code == 201
    created = _create_order(client, user_token)
    assert created.status_code == 201
    order_id = created.json()["id"]

    deleted = client.delete(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
    )
    assert deleted.status_code == 204

    # 商品对外不可见，但历史订单详情仍按明细快照返回原名称与价格。
    _assert_error(
        client.get(f"/api/v1/products/{product['id']}"),
        404,
        "PRODUCT_NOT_FOUND",
    )
    detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(user_token))
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["total_amount_cents"] == 2000
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["product_id"] == product["id"]
    assert item["product_name"] == "历史快照商品"
    assert item["unit_price_cents"] == 1000
    assert item["quantity"] == 2
    assert item["subtotal_cents"] == 2000

    # 订单列表本身也不受商品软删除影响。
    order_list = client.get("/api/v1/orders", headers=_auth_header(user_token))
    assert order_list.status_code == 200
    assert order_list.json()["total"] == 1
    assert order_list.json()["items"][0]["id"] == order_id


@pytest.mark.api
def test_order_api_amounts_are_integers_and_sum_consistently(
    client: TestClient,
    admin_token: str,
    user_token: str,
) -> None:
    """TEST-025（订单接口部分）：订单小计与总额全程整数分且彼此一致。"""
    lines = [
        ("金额商品甲", 19900, 2),
        ("金额商品乙", 3500, 1),
        ("金额商品丙", 990, 3),
    ]
    for name, price_cents, quantity in lines:
        product = _create_product(
            client,
            admin_token,
            name=name,
            price_cents=price_cents,
            stock=10,
        )
        assert _add_to_cart(client, user_token, product["id"], quantity).status_code == 201

    created = _create_order(client, user_token)
    assert created.status_code == 201, created.text
    body = created.json()

    total = body["total_amount_cents"]
    assert type(total) is int
    assert total == 39800 + 3500 + 2970
    assert total == 46270
    assert len(body["items"]) == 3
    for item in body["items"]:
        assert type(item["unit_price_cents"]) is int
        assert type(item["quantity"]) is int
        assert type(item["subtotal_cents"]) is int
        assert item["subtotal_cents"] == item["unit_price_cents"] * item["quantity"]
    assert sum(item["subtotal_cents"] for item in body["items"]) == total
    # JSON 响应中不应出现浮点金额形式。
    assert isinstance(total, int)
    assert '"total_amount_cents":46270' in created.text

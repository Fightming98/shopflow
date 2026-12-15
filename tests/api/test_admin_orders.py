"""TEST-054 ~ TEST-057：管理员订单列表、详情、状态机与管理员取消。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order
from tests.api.test_orders import (
    ORDER_DETAIL_KEYS,
    ORDER_LIST_ITEM_KEYS,
    _add_to_cart,
    _assert_error,
    _auth_header,
    _create_order,
    _create_product,
    _register_and_login,
)

ADMIN_LIST_ITEM_KEYS = ORDER_LIST_ITEM_KEYS | {"user_id"}
ADMIN_DETAIL_KEYS = ORDER_DETAIL_KEYS | {"user_id"}


def _patch_order_status(
    client: TestClient,
    admin_token: str,
    order_id: int,
    status: str,
) -> Any:
    return client.patch(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=_auth_header(admin_token),
        json={"status": status},
    )


def _create_order_for_new_user(
    client: TestClient,
    admin_token: str,
    *,
    email: str,
    name: str = "管理员测试商品",
    price_cents: int = 1000,
    stock: int = 20,
    quantity: int = 1,
) -> tuple[int, str, dict[str, Any], dict[str, Any]]:
    """创建用户、商品、加购并下单，返回 (user_id, token, product, order)。"""
    user_id, token = _register_and_login(client, email=email)
    product = _create_product(
        client,
        admin_token,
        name=name,
        price_cents=price_cents,
        stock=stock,
    )
    assert _add_to_cart(client, token, product["id"], quantity).status_code == 201
    created = _create_order(client, token)
    assert created.status_code == 201, created.text
    return user_id, token, product, created.json()


@pytest.mark.api
def test_admin_list_all_orders_filters_and_any_order_detail(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-054：管理员查看全部订单（按用户/状态筛选）与任意订单详情。"""
    user_a_id, token_a = _register_and_login(client, email="admin-list-a@example.com")
    user_b_id, token_b = _register_and_login(client, email="admin-list-b@example.com")
    product = _create_product(
        client,
        admin_token,
        name="管理员列表商品",
        price_cents=1000,
        stock=20,
    )

    assert _add_to_cart(client, token_a, product["id"], 1).status_code == 201
    order_a_1 = _create_order(client, token_a).json()
    assert _add_to_cart(client, token_a, product["id"], 2).status_code == 201
    order_a_2 = _create_order(client, token_a).json()
    assert _add_to_cart(client, token_b, product["id"], 3).status_code == 201
    order_b = _create_order(client, token_b).json()

    # 通过管理员接口推进 A 的第一单为 PAID，用于状态筛选。
    paid_response = _patch_order_status(client, admin_token, order_a_1["id"], "PAID")
    assert paid_response.status_code == 200

    headers = _auth_header(admin_token)
    all_orders = client.get("/api/v1/admin/orders", headers=headers)
    assert all_orders.status_code == 200, all_orders.text
    body = all_orders.json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 3
    for item in body["items"]:
        assert set(item) == ADMIN_LIST_ITEM_KEYS
        assert type(item["total_amount_cents"]) is int
        assert type(item["item_count"]) is int
    assert {item["id"] for item in body["items"]} == {
        order_a_1["id"],
        order_a_2["id"],
        order_b["id"],
    }
    assert "password_hash" not in all_orders.text
    assert "email" not in body["items"][0]

    by_user = client.get(
        "/api/v1/admin/orders",
        headers=headers,
        params={"user_id": user_a_id},
    )
    assert by_user.status_code == 200
    assert by_user.json()["total"] == 2
    assert {item["id"] for item in by_user.json()["items"]} == {
        order_a_1["id"],
        order_a_2["id"],
    }
    assert all(item["user_id"] == user_a_id for item in by_user.json()["items"])

    by_status = client.get(
        "/api/v1/admin/orders",
        headers=headers,
        params={"status": "PAID"},
    )
    assert by_status.status_code == 200
    assert by_status.json()["total"] == 1
    assert by_status.json()["items"][0]["id"] == order_a_1["id"]
    assert by_status.json()["items"][0]["status"] == "PAID"

    combined = client.get(
        "/api/v1/admin/orders",
        headers=headers,
        params={"user_id": user_a_id, "status": "PENDING"},
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert combined.json()["items"][0]["id"] == order_a_2["id"]

    by_other_user = client.get(
        "/api/v1/admin/orders",
        headers=headers,
        params={"user_id": user_b_id},
    )
    assert by_other_user.json()["total"] == 1
    assert by_other_user.json()["items"][0]["id"] == order_b["id"]

    paged = client.get(
        "/api/v1/admin/orders",
        headers=headers,
        params={"page": 2, "page_size": 1},
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert len(paged.json()["items"]) == 1

    # 非法筛选参数返回统一 422。
    _assert_error(
        client.get("/api/v1/admin/orders", headers=headers, params={"status": "UNKNOWN"}),
        422,
        "VALIDATION_ERROR",
    )
    _assert_error(
        client.get("/api/v1/admin/orders", headers=headers, params={"user_id": 0}),
        422,
        "VALIDATION_ERROR",
    )

    # 管理员可查看任意用户的订单详情，响应带 user_id 与快照明细。
    detail = client.get(f"/api/v1/admin/orders/{order_a_1['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    detail_body = detail.json()
    assert set(detail_body) == ADMIN_DETAIL_KEYS
    assert detail_body["user_id"] == user_a_id
    assert detail_body["status"] == "PAID"
    assert detail_body["total_amount_cents"] == 1000
    assert detail_body["items"][0]["product_name"] == "管理员列表商品"
    assert detail_body["items"][0]["unit_price_cents"] == 1000
    assert "password_hash" not in detail.text

    other_detail = client.get(f"/api/v1/admin/orders/{order_b['id']}", headers=headers)
    assert other_detail.status_code == 200
    assert other_detail.json()["user_id"] == user_b_id

    missing = client.get("/api/v1/admin/orders/999999", headers=headers)
    _assert_error(missing, 404, "ORDER_NOT_FOUND")


@pytest.mark.api
def test_admin_can_advance_order_through_legal_state_machine(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-055：合法流转 PENDING→PAID→SHIPPED→COMPLETED，库存不再变化。"""
    user_id, token, product, order = _create_order_for_new_user(
        client,
        admin_token,
        email="state-machine@example.com",
        name="状态机商品",
        price_cents=1500,
        stock=5,
        quantity=2,
    )
    order_id = order["id"]
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 3

    for target in ("PAID", "SHIPPED", "COMPLETED"):
        response = _patch_order_status(client, admin_token, order_id, target)
        assert response.status_code == 200, response.text
        body = response.json()
        assert set(body) == ADMIN_DETAIL_KEYS
        assert body["status"] == target
        assert body["user_id"] == user_id
        assert body["order_no"] == order["order_no"]
        assert body["cancelled_at"] is None
        assert len(body["items"]) == 1
        assert body["total_amount_cents"] == 3000
        # 非取消类状态流转不影响库存。
        assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 3

    admin_detail = client.get(
        f"/api/v1/admin/orders/{order_id}",
        headers=_auth_header(admin_token),
    )
    assert admin_detail.status_code == 200
    assert admin_detail.json()["status"] == "COMPLETED"

    user_detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(token))
    assert user_detail.status_code == 200
    assert user_detail.json()["status"] == "COMPLETED"


@pytest.mark.api
@pytest.mark.parametrize(
    ("prepare_statuses", "target_status"),
    [
        ((), "SHIPPED"),
        ((), "COMPLETED"),
        ((), "PENDING"),
        (("PAID",), "COMPLETED"),
        (("PAID",), "PENDING"),
        (("PAID", "SHIPPED"), "CANCELLED"),
        (("PAID", "SHIPPED"), "PAID"),
        (("PAID", "SHIPPED", "COMPLETED"), "CANCELLED"),
        (("CANCELLED",), "PAID"),
        (("CANCELLED",), "SHIPPED"),
    ],
)
def test_admin_illegal_state_transition_returns_409(
    client: TestClient,
    admin_token: str,
    prepare_statuses: tuple[str, ...],
    target_status: str,
) -> None:
    """TEST-056：非法流转返回 409 INVALID_ORDER_STATUS，状态与库存保持不变。"""
    _user_id, token, product, order = _create_order_for_new_user(
        client,
        admin_token,
        email="illegal-transition@example.com",
        name="非法流转商品",
        price_cents=1000,
        stock=5,
        quantity=2,
    )
    order_id = order["id"]
    for prepare in prepare_statuses:
        prepared = _patch_order_status(client, admin_token, order_id, prepare)
        assert prepared.status_code == 200, prepared.text

    current_status = prepare_statuses[-1] if prepare_statuses else "PENDING"
    expected_stock = 5 if current_status == "CANCELLED" else 3

    response = _patch_order_status(client, admin_token, order_id, target_status)
    _assert_error(response, 409, "INVALID_ORDER_STATUS")

    detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(token))
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["status"] == current_status
    if current_status == "CANCELLED":
        assert detail_body["cancelled_at"] is not None
    else:
        assert detail_body["cancelled_at"] is None
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == expected_stock


@pytest.mark.api
def test_admin_update_status_validates_payload_and_missing_order(
    client: TestClient,
    admin_token: str,
) -> None:
    """API-025 请求校验失败 422，订单不存在 404，状态保持原样。"""
    _user_id, token, _product, order = _create_order_for_new_user(
        client,
        admin_token,
        email="status-payload@example.com",
        name="状态校验商品",
    )
    headers = _auth_header(admin_token)
    order_url = f"/api/v1/admin/orders/{order['id']}/status"

    for payload in (
        {"status": "UNKNOWN"},
        {"status": "PAID", "extra": "not-allowed"},
        {},
    ):
        response = client.patch(order_url, headers=headers, json=payload)
        _assert_error(response, 422, "VALIDATION_ERROR")

    detail = client.get(f"/api/v1/orders/{order['id']}", headers=_auth_header(token))
    assert detail.json()["status"] == "PENDING"

    missing = client.patch(
        "/api/v1/admin/orders/999999/status",
        headers=headers,
        json={"status": "PAID"},
    )
    _assert_error(missing, 404, "ORDER_NOT_FOUND")

    missing_cancel = client.patch(
        "/api/v1/admin/orders/999999/status",
        headers=headers,
        json={"status": "CANCELLED"},
    )
    _assert_error(missing_cancel, 404, "ORDER_NOT_FOUND")


@pytest.mark.api
def test_admin_cancel_paid_order_restores_stock(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-057：管理员取消 PAID 订单并恢复库存，重复取消不重复恢复。"""
    user_id, token, product, order = _create_order_for_new_user(
        client,
        admin_token,
        email="admin-cancel-paid@example.com",
        name="管理员取消商品",
        price_cents=1000,
        stock=8,
        quantity=3,
    )
    order_id = order["id"]
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 5
    assert _patch_order_status(client, admin_token, order_id, "PAID").status_code == 200
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 5

    cancel = _patch_order_status(client, admin_token, order_id, "CANCELLED")
    assert cancel.status_code == 200, cancel.text
    body = cancel.json()
    assert set(body) == ADMIN_DETAIL_KEYS
    assert body["status"] == "CANCELLED"
    assert body["user_id"] == user_id
    assert body["cancelled_at"] is not None
    assert body["cancelled_at"].endswith("Z")
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 8

    # 已取消订单再次取消或再推进其他状态均返回 409，库存不再变化。
    repeated = _patch_order_status(client, admin_token, order_id, "CANCELLED")
    _assert_error(repeated, 409, "INVALID_ORDER_STATUS")
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 8
    user_cancel = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_auth_header(token),
    )
    _assert_error(user_cancel, 409, "INVALID_ORDER_STATUS")
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 8


@pytest.mark.api
def test_admin_cancel_pending_order_restores_stock(
    client: TestClient,
    admin_token: str,
    db_session: Session,
) -> None:
    """管理员也可取消 PENDING 订单并恢复库存；状态与取消时间正确落库。"""
    user_id, token, product, order = _create_order_for_new_user(
        client,
        admin_token,
        email="admin-cancel-pending@example.com",
        name="管理员取消待处理商品",
        price_cents=700,
        stock=6,
        quantity=2,
    )
    order_id = order["id"]
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 4

    cancel = _patch_order_status(client, admin_token, order_id, "CANCELLED")
    assert cancel.status_code == 200, cancel.text
    body = cancel.json()
    assert body["status"] == "CANCELLED"
    assert body["user_id"] == user_id
    assert body["cancelled_at"] is not None
    assert client.get(f"/api/v1/products/{product['id']}").json()["stock"] == 6

    db_session.expire_all()
    stored = db_session.scalar(select(Order).where(Order.id == order_id))
    assert stored is not None
    assert stored.status == "CANCELLED"
    assert stored.cancelled_at is not None
    user_detail = client.get(f"/api/v1/orders/{order_id}", headers=_auth_header(token))
    assert user_detail.json()["status"] == "CANCELLED"

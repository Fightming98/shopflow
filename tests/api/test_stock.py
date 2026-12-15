"""TEST-027 / TEST-028：管理员库存调整（条件更新，库存不得为负）。"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.orm import Session

from app.models.product import Product

PRODUCT_KEYS = {
    "id",
    "category_id",
    "name",
    "description",
    "price_cents",
    "stock",
    "created_at",
    "updated_at",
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


@pytest.mark.api
def test_admin_increase_and_decrease_stock(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-027：管理员正常增加与减少库存，返回更新后的商品。"""
    product = make_product(name="库存商品", price_cents=1500, stock=10)
    expected_price = product.price_cents
    headers = _auth_header(admin_token)

    increase = client.patch(
        f"/api/v1/admin/products/{product.id}/stock",
        headers=headers,
        json={"delta": 5, "reason": "采购补货"},
    )
    assert increase.status_code == 200
    body = increase.json()
    assert set(body) == PRODUCT_KEYS
    assert body["stock"] == 15
    assert body["price_cents"] == expected_price
    assert body["name"] == "库存商品"

    # reason 为可选字段；省略时同样能正常调整。
    decrease = client.patch(
        f"/api/v1/admin/products/{product.id}/stock",
        headers=headers,
        json={"delta": -8},
    )
    assert decrease.status_code == 200
    assert decrease.json()["stock"] == 7

    # 公开详情接口读到的是已提交的最新库存。
    detail = client.get(f"/api/v1/products/{product.id}")
    assert detail.status_code == 200
    assert detail.json()["stock"] == 7

    db_session.expire_all()
    stored = db_session.get(Product, product.id)
    assert stored is not None
    assert stored.stock == 7


@pytest.mark.api
def test_reduce_stock_below_zero_is_rejected_without_change(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-028：调减后库存为负返回 409 STOCK_INSUFFICIENT，库存保持不变。"""
    product = make_product(name="有限库存商品", stock=3)
    headers = _auth_header(admin_token)
    path = f"/api/v1/admin/products/{product.id}/stock"

    too_much = client.patch(path, headers=headers, json={"delta": -4})
    _assert_error(too_much, 409, "STOCK_INSUFFICIENT")

    # 失败的调整不能改变库存。
    db_session.expire_all()
    stored = db_session.get(Product, product.id)
    assert stored is not None
    assert stored.stock == 3
    assert client.get(f"/api/v1/products/{product.id}").json()["stock"] == 3

    # 恰好减到 0 是允许的下界。
    exact = client.patch(path, headers=headers, json={"delta": -3})
    assert exact.status_code == 200
    assert exact.json()["stock"] == 0

    # 库存为 0 后继续调减仍被拒绝且保持 0。
    below_zero = client.patch(path, headers=headers, json={"delta": -1})
    _assert_error(below_zero, 409, "STOCK_INSUFFICIENT")
    db_session.expire_all()
    stored = db_session.get(Product, product.id)
    assert stored is not None
    assert stored.stock == 0


@pytest.mark.api
def test_adjust_stock_nonexistent_or_inactive_product_returns_404(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """目标商品不存在或已软删除（当前状态不允许调整）返回 404。"""
    headers = _auth_header(admin_token)

    _assert_error(
        client.patch(
            "/api/v1/admin/products/999999/stock",
            headers=headers,
            json={"delta": 1},
        ),
        404,
        "PRODUCT_NOT_FOUND",
    )

    inactive = make_product(name="已下架商品", stock=5, is_active=False)
    _assert_error(
        client.patch(
            f"/api/v1/admin/products/{inactive.id}/stock",
            headers=headers,
            json={"delta": 1},
        ),
        404,
        "PRODUCT_NOT_FOUND",
    )

    # 已下架商品库存未被修改。
    db_session.expire_all()
    stored = db_session.get(Product, inactive.id)
    assert stored is not None
    assert stored.stock == 5


@pytest.mark.api
@pytest.mark.parametrize(
    "payload",
    [
        {"delta": 0},
        {"delta": 1.5},
        {"delta": "5"},
        {"delta": True},
        {},
        {"delta": 1, "reason": "长" * 101},
        {"delta": 1, "unknown": "x"},
    ],
)
def test_adjust_stock_invalid_payload_returns_422(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    payload: dict[str, Any],
) -> None:
    """非法 delta（0/浮点/非整数/缺失）与超长 reason 返回 422。"""
    product = make_product(stock=5)
    response = client.patch(
        f"/api/v1/admin/products/{product.id}/stock",
        headers=_auth_header(admin_token),
        json=payload,
    )
    _assert_error(response, 422, "VALIDATION_ERROR")

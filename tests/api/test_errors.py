"""TEST-059：统一错误响应格式，500 不泄露堆栈。"""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.exceptions import (
    EmailAlreadyExistsError,
    NotAuthenticatedError,
    PermissionDeniedError,
)
from app.db.session import get_db
from app.main import app, create_app
from app.models.product import Product
from app.models.user import User
from app.services.order_service import OrderService
from app.services.product_service import ProductService


class _QuantityPayload(BaseModel):
    quantity: int = Field(ge=1)


@pytest.fixture()
def probe_client() -> Iterator[TestClient]:
    """构造带有各类异常触发路由的独立应用。"""
    # 复用真实应用的全局处理器，只额外挂载用于触发指定错误的路由。
    probe: FastAPI = create_app()

    @probe.get("/probe/unauthorized")
    def unauthorized() -> None:
        raise NotAuthenticatedError()

    @probe.get("/probe/forbidden")
    def forbidden() -> None:
        raise PermissionDeniedError()

    @probe.get("/probe/conflict")
    def conflict() -> None:
        raise EmailAlreadyExistsError()

    @probe.post("/probe/validation")
    def validation(payload: _QuantityPayload) -> _QuantityPayload:
        return payload

    @probe.get("/probe/internal-error")
    def internal_error() -> None:
        raise RuntimeError("stack-marker-should-not-leak")

    with TestClient(probe, raise_server_exceptions=False) as test_client:
        yield test_client


def _assert_error(response: Response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == code
    assert isinstance(error["message"], str)
    assert error["message"]
    return error


@pytest.mark.api
def test_error_401_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/unauthorized"), 401, "NOT_AUTHENTICATED")


@pytest.mark.api
def test_error_403_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/forbidden"), 403, "PERMISSION_DENIED")


@pytest.mark.api
def test_error_404_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/does-not-exist"), 404, "NOT_FOUND")


@pytest.mark.api
def test_error_409_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/conflict"), 409, "EMAIL_ALREADY_EXISTS")


@pytest.mark.api
def test_error_422_has_field_details(probe_client: TestClient) -> None:
    error = _assert_error(
        probe_client.post("/probe/validation", json={"quantity": 0}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert error["details"][0]["field"] == "quantity"
    assert isinstance(error["details"][0]["message"], str)


@pytest.mark.api
def test_error_500_hides_stack_trace(probe_client: TestClient) -> None:
    # 路由故意抛出带标记的异常；响应只能有通用文案，标记与堆栈不得出现。
    response = probe_client.get("/probe/internal-error")
    _assert_error(response, 500, "INTERNAL_ERROR")

    assert "stack-marker-should-not-leak" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text


@pytest.mark.api
def test_register_validation_error_uses_unified_format(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "weak", "nickname": ""},
    )

    error = _assert_error(response, 422, "VALIDATION_ERROR")
    assert isinstance(error["details"], list)


@pytest.mark.api
def test_duplicate_email_uses_unified_format(client: TestClient) -> None:
    payload = {
        "email": "duplicate@example.com",
        "password": "Passw0rd123",
        "nickname": "重复邮箱",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201

    _assert_error(
        client.post("/api/v1/auth/register", json=payload),
        409,
        "EMAIL_ALREADY_EXISTS",
    )


@pytest.mark.api
def test_missing_token_uses_unified_format(client: TestClient) -> None:
    _assert_error(
        client.get("/api/v1/users/me"),
        401,
        "NOT_AUTHENTICATED",
    )


@pytest.mark.api
def test_disabled_account_uses_unified_format(
    client: TestClient,
    make_user: Callable[..., User],
) -> None:
    make_user(
        email="disabled-errors@example.com",
        password="Passw0rd123",
        is_active=False,
    )

    _assert_error(
        client.post(
            "/api/v1/auth/login",
            json={"email": "disabled-errors@example.com", "password": "Passw0rd123"},
        ),
        403,
        "ACCOUNT_DISABLED",
    )


# ---------------------------------------------------------------------------
# TEST-059 补齐（第 2 周）：API-009 商品查询相关接口级异常处理。
# API-020 创建订单相关用例属第 3 周，暂缓。
# ---------------------------------------------------------------------------


@pytest.mark.api
def test_product_list_invalid_pagination_uses_unified_format(client: TestClient) -> None:
    """API-009 分页参数错误返回 422 统一格式并包含字段级 details。"""
    error = _assert_error(
        client.get("/api/v1/products", params={"page": 0}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert any(item["field"] == "page" for item in error["details"])
    assert all(isinstance(item["message"], str) for item in error["details"])


@pytest.mark.api
def test_product_list_invalid_sort_uses_unified_format(client: TestClient) -> None:
    """API-009 非法排序值返回 422 统一格式。"""
    error = _assert_error(
        client.get("/api/v1/products", params={"sort": "bad_sort"}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert any(item["field"] == "sort" for item in error["details"])


@pytest.mark.api
def test_product_list_keyword_too_long_uses_unified_format(client: TestClient) -> None:
    """API-009 关键字超过 50 字符返回 422 统一格式。"""
    error = _assert_error(
        client.get("/api/v1/products", params={"keyword": "字" * 51}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert any(item["field"] == "keyword" for item in error["details"])


@pytest.mark.api
def test_product_not_found_uses_unified_format(client: TestClient) -> None:
    """商品查询相关业务异常映射为规范的 404 PRODUCT_NOT_FOUND。"""
    _assert_error(
        client.get("/api/v1/products/999999"),
        404,
        "PRODUCT_NOT_FOUND",
    )


@pytest.mark.api
def test_product_list_500_hides_stack_trace(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """API-009 未预期异常返回 500 INTERNAL_ERROR，响应不泄露堆栈与内部信息。"""

    def _raise_unexpected(self: ProductService, **_kwargs: object) -> object:
        raise RuntimeError("product-stack-marker-should-not-leak")

    monkeypatch.setattr(ProductService, "list_products", _raise_unexpected)

    def override_get_db() -> Any:
        yield db_session

    # 需要 raise_server_exceptions=False 才能拿到全局处理器生成的 500 响应体。
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            response = test_client.get("/api/v1/products")
    finally:
        app.dependency_overrides.pop(get_db, None)

    _assert_error(response, 500, "INTERNAL_ERROR")
    assert "product-stack-marker-should-not-leak" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text


# ---------------------------------------------------------------------------
# TEST-059 补齐（第 3 周）：API-020 创建订单相关接口级异常处理。
# ---------------------------------------------------------------------------


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.api
def test_order_missing_token_uses_unified_format(client: TestClient) -> None:
    """API-020 未登录访问返回统一 401 NOT_AUTHENTICATED。"""
    _assert_error(
        client.post("/api/v1/orders", json={"shipping_address": "地址"}),
        401,
        "NOT_AUTHENTICATED",
    )


@pytest.mark.api
def test_order_empty_cart_uses_unified_format(
    client: TestClient,
    user_token: str,
) -> None:
    """API-020 空购物车下单返回统一 409 CART_EMPTY。"""
    _assert_error(
        client.post(
            "/api/v1/orders",
            headers=_auth_header(user_token),
            json={"shipping_address": "空购物车地址"},
        ),
        409,
        "CART_EMPTY",
    )


@pytest.mark.api
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"shipping_address": ""},
        {"shipping_address": "地" * 256},
    ],
)
def test_order_validation_error_uses_unified_format(
    client: TestClient,
    user_token: str,
    payload: dict[str, str],
) -> None:
    """API-020 收货地址校验失败返回统一 422 且 details 含 shipping_address 字段。"""
    error = _assert_error(
        client.post(
            "/api/v1/orders",
            headers=_auth_header(user_token),
            json=payload,
        ),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert any(detail["field"] == "shipping_address" for detail in error["details"])


@pytest.mark.api
def test_order_insufficient_stock_uses_unified_format(
    client: TestClient,
    user_token: str,
    make_product: Callable[..., Product],
) -> None:
    """API-020 库存不足返回统一 409 STOCK_INSUFFICIENT 与商品库存 details。"""
    product = make_product(name="异常库存商品", price_cents=1000, stock=1)
    add = client.post(
        "/api/v1/cart/items",
        headers=_auth_header(user_token),
        json={"product_id": product.id, "quantity": 2},
    )
    assert add.status_code == 201

    error = _assert_error(
        client.post(
            "/api/v1/orders",
            headers=_auth_header(user_token),
            json={"shipping_address": "库存不足地址"},
        ),
        409,
        "STOCK_INSUFFICIENT",
    )
    assert error["details"] == [{"product_id": product.id, "requested": 2, "available": 1}]


@pytest.mark.api
def test_order_unavailable_product_uses_unified_format(
    client: TestClient,
    user_token: str,
    admin_token: str,
    make_product: Callable[..., Product],
) -> None:
    """API-020 商品已下架/软删除返回统一 409 PRODUCT_UNAVAILABLE。"""
    product = make_product(name="异常下架商品", price_cents=1000, stock=5)
    add = client.post(
        "/api/v1/cart/items",
        headers=_auth_header(user_token),
        json={"product_id": product.id, "quantity": 1},
    )
    assert add.status_code == 201
    delete_response = client.delete(
        f"/api/v1/products/{product.id}",
        headers=_auth_header(admin_token),
    )
    assert delete_response.status_code == 204

    error = _assert_error(
        client.post(
            "/api/v1/orders",
            headers=_auth_header(user_token),
            json={"shipping_address": "下架商品地址"},
        ),
        409,
        "PRODUCT_UNAVAILABLE",
    )
    assert error["details"] == [{"product_id": product.id}]


@pytest.mark.api
def test_order_500_hides_stack_trace(
    db_session: Session,
    user_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """API-020 未预期异常返回 500 INTERNAL_ERROR，不泄露堆栈与内部信息。"""

    def _raise_unexpected(
        self: OrderService,
        user_id: int,
        payload: object,
    ) -> object:
        raise RuntimeError("order-stack-marker-should-not-leak")

    monkeypatch.setattr(OrderService, "create_order", _raise_unexpected)

    def override_get_db() -> Any:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            response = test_client.post(
                "/api/v1/orders",
                headers=_auth_header(user_token),
                json={"shipping_address": "异常订单地址"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    _assert_error(response, 500, "INTERNAL_ERROR")
    assert "order-stack-marker-should-not-leak" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text

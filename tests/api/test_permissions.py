"""TEST-011：require_admin 权限依赖。

第 1 周尚未实现 API-006~008、011~014、024~026 等管理员接口；
本测试验证这些接口将统一使用的 require_admin 依赖：普通用户 403、
管理员放行、未登录 401。接口级参数化覆盖在对应 TASK（第 2–3 周）补齐。
"""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.exceptions import register_exception_handlers
from app.db.session import get_db
from app.models.user import User


@pytest.fixture()
def admin_probe_client(db_session: Session) -> Iterator[TestClient]:
    # 用一个只包含 require_admin 依赖的最小应用，隔离验证权限逻辑本身。
    probe = FastAPI()
    register_exception_handlers(probe)

    @probe.get("/probe/admin")
    def admin_only(current_user: User = Depends(require_admin)) -> dict[str, int]:
        return {"id": current_user.id}

    def override_get_db() -> Iterator[Session]:
        yield db_session

    probe.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(probe) as test_client:
            yield test_client
    finally:
        probe.dependency_overrides.clear()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.api
def test_anonymous_is_rejected(admin_probe_client: TestClient) -> None:
    response = admin_probe_client.get("/probe/admin")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.api
def test_regular_user_gets_403(
    admin_probe_client: TestClient,
    user_token: str,
) -> None:
    response = admin_probe_client.get(
        "/probe/admin",
        headers=_auth_header(user_token),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.api
def test_admin_is_allowed(
    admin_probe_client: TestClient,
    admin: User,
    admin_token: str,
) -> None:
    response = admin_probe_client.get(
        "/probe/admin",
        headers=_auth_header(admin_token),
    )

    assert response.status_code == 200
    assert response.json() == {"id": admin.id}


# ---------------------------------------------------------------------------
# 接口级 TEST-011：覆盖全部已实现的管理员接口（API-006~008、011~014、024~026）。
# ---------------------------------------------------------------------------
_ADMIN_ENDPOINT_CASES: dict[str, tuple[str, str, dict[str, Any] | None]] = {
    "api-006": ("POST", "/api/v1/categories", {"name": "权限测试分类"}),
    "api-007": ("PUT", "/api/v1/categories/999999", {"name": "权限测试分类"}),
    "api-008": ("DELETE", "/api/v1/categories/999999", None),
    "api-011": (
        "POST",
        "/api/v1/products",
        {"category_id": 1, "name": "权限测试商品", "price_cents": 100},
    ),
    "api-012": ("PATCH", "/api/v1/products/999999", {"name": "权限测试商品"}),
    "api-013": ("DELETE", "/api/v1/products/999999", None),
    "api-014": ("PATCH", "/api/v1/admin/products/999999/stock", {"delta": 1}),
    "api-024": ("GET", "/api/v1/admin/orders", None),
    "api-025": ("PATCH", "/api/v1/admin/orders/999999/status", {"status": "PAID"}),
    "api-026": ("GET", "/api/v1/admin/orders/999999", None),
}


def _request(
    client: TestClient,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
) -> Response:
    # 统一封装请求，便于参数化覆盖不同 HTTP 方法与请求体。
    kwargs: dict[str, Any] = {}
    if headers is not None:
        kwargs["headers"] = headers
    if payload is not None:
        kwargs["json"] = payload
    return client.request(method, path, **kwargs)


def _create_order_for_permission_branch(
    client: TestClient,
    admin_headers: dict[str, str],
) -> int:
    """为管理员订单接口权限用例通过真实业务接口准备一笔订单。"""
    category = client.post(
        "/api/v1/categories",
        headers=admin_headers,
        json={"name": "管理员订单权限分类"},
    )
    assert category.status_code == 201
    product = client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "category_id": category.json()["id"],
            "name": "管理员订单权限商品",
            "price_cents": 1000,
            "stock": 5,
        },
    )
    assert product.status_code == 201
    register = client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin-permission-buyer@example.com",
            "password": "Passw0rd123",
            "nickname": "权限测试买家",
        },
    )
    assert register.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin-permission-buyer@example.com",
            "password": "Passw0rd123",
        },
    )
    assert login.status_code == 200
    user_headers = _auth_header(login.json()["access_token"])
    add = client.post(
        "/api/v1/cart/items",
        headers=user_headers,
        json={"product_id": product.json()["id"], "quantity": 1},
    )
    assert add.status_code == 201
    order = client.post(
        "/api/v1/orders",
        headers=user_headers,
        json={"shipping_address": "管理员权限订单地址"},
    )
    assert order.status_code == 201
    return int(order.json()["id"])


@pytest.mark.api
@pytest.mark.parametrize("endpoint", sorted(_ADMIN_ENDPOINT_CASES))
def test_admin_interface_anonymous_gets_401(
    client: TestClient,
    endpoint: str,
) -> None:
    """匿名访问管理员接口必须返回统一 401 NOT_AUTHENTICATED。"""
    method, path, payload = _ADMIN_ENDPOINT_CASES[endpoint]
    response = _request(client, method, path, payload=payload)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.api
@pytest.mark.parametrize("endpoint", sorted(_ADMIN_ENDPOINT_CASES))
def test_admin_interface_regular_user_gets_403(
    client: TestClient,
    user_token: str,
    endpoint: str,
) -> None:
    """普通用户访问管理员接口必须返回 403 PERMISSION_DENIED。"""
    method, path, payload = _ADMIN_ENDPOINT_CASES[endpoint]
    response = _request(
        client,
        method,
        path,
        headers=_auth_header(user_token),
        payload=payload,
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.api
@pytest.mark.parametrize("endpoint", sorted(_ADMIN_ENDPOINT_CASES))
def test_admin_interface_admin_can_pass_permission_check(
    client: TestClient,
    admin_token: str,
    endpoint: str,
) -> None:
    """管理员通过权限检查并能正常完成对应写操作。"""
    headers = _auth_header(admin_token)
    if endpoint == "api-006":
        response = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "管理员权限分类"},
        )
        assert response.status_code == 201
    elif endpoint == "api-007":
        created = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "待更新分类"},
        )
        assert created.status_code == 201
        response = client.put(
            f"/api/v1/categories/{created.json()['id']}",
            headers=headers,
            json={"name": "已更新分类", "description": "描述", "sort_order": 1},
        )
        assert response.status_code == 200
    elif endpoint == "api-008":
        created = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "待删除分类"},
        )
        assert created.status_code == 201
        response = client.delete(
            f"/api/v1/categories/{created.json()['id']}",
            headers=headers,
        )
        assert response.status_code == 204
    elif endpoint == "api-011":
        category = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "商品权限分类"},
        )
        assert category.status_code == 201
        response = client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "category_id": category.json()["id"],
                "name": "管理员创建商品",
                "price_cents": 1000,
            },
        )
        assert response.status_code == 201
    elif endpoint in {"api-012", "api-013"}:
        category = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "商品管理权限分类"},
        )
        assert category.status_code == 201
        product = client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "category_id": category.json()["id"],
                "name": "待管理商品",
                "price_cents": 1000,
            },
        )
        assert product.status_code == 201
        product_id = product.json()["id"]
        if endpoint == "api-012":
            response = client.patch(
                f"/api/v1/products/{product_id}",
                headers=headers,
                json={"name": "已更新商品"},
            )
            assert response.status_code == 200
        else:
            response = client.delete(
                f"/api/v1/products/{product_id}",
                headers=headers,
            )
            assert response.status_code == 204
    elif endpoint == "api-014":
        category = client.post(
            "/api/v1/categories",
            headers=headers,
            json={"name": "库存权限分类"},
        )
        assert category.status_code == 201
        product = client.post(
            "/api/v1/products",
            headers=headers,
            json={
                "category_id": category.json()["id"],
                "name": "库存权限商品",
                "price_cents": 1000,
                "stock": 5,
            },
        )
        assert product.status_code == 201
        response = client.patch(
            f"/api/v1/admin/products/{product.json()['id']}/stock",
            headers=headers,
            json={"delta": 2},
        )
        assert response.status_code == 200
        assert response.json()["stock"] == 7
    elif endpoint in {"api-024", "api-025", "api-026"}:
        order_id = _create_order_for_permission_branch(client, headers)
        if endpoint == "api-024":
            response = client.get("/api/v1/admin/orders", headers=headers)
            assert response.status_code == 200
            assert any(item["id"] == order_id for item in response.json()["items"])
        elif endpoint == "api-025":
            response = client.patch(
                f"/api/v1/admin/orders/{order_id}/status",
                headers=headers,
                json={"status": "PAID"},
            )
            assert response.status_code == 200
            assert response.json()["status"] == "PAID"
        else:
            response = client.get(
                f"/api/v1/admin/orders/{order_id}",
                headers=headers,
            )
            assert response.status_code == 200
            assert response.json()["id"] == order_id

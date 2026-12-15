"""TEST-012 ~ TEST-017：商品分类公开查询与管理员 CRUD。"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.product import Product


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_error(response: Response, status_code: int, code: str) -> dict[str, Any]:
    """断言统一错误响应结构并返回 error 对象。"""
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    return body["error"]


def _create_category(
    client: TestClient,
    admin_token: str,
    *,
    name: str,
    description: str | None = None,
    sort_order: int = 0,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/categories",
        headers=_auth_header(admin_token),
        json={"name": name, "description": description, "sort_order": sort_order},
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.api
def test_public_category_list_and_detail(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-012：公开查询分类列表按 sort_order、id 排序，详情返回完整字段。"""
    # 故意乱序创建，sort_order 相同时按 id 升序保持稳定。
    first = _create_category(client, admin_token, name="手机数码", sort_order=2)
    second = _create_category(
        client,
        admin_token,
        name="服饰",
        description="上衣鞋帽",
        sort_order=0,
    )
    third = _create_category(client, admin_token, name="图书", sort_order=0)

    list_response = client.get("/api/v1/categories")
    assert list_response.status_code == 200
    items = list_response.json()["items"]
    assert [item["id"] for item in items] == [second["id"], third["id"], first["id"]]
    assert [item["name"] for item in items] == ["服饰", "图书", "手机数码"]
    assert set(items[0]) == {"id", "name", "description", "sort_order"}
    assert items[0]["description"] == "上衣鞋帽"

    detail_response = client.get(f"/api/v1/categories/{first['id']}")
    assert detail_response.status_code == 200
    assert detail_response.json() == first


@pytest.mark.api
def test_admin_create_category(
    client: TestClient,
    admin_token: str,
    db_session: Session,
) -> None:
    """TEST-013：管理员创建分类返回 201 并持久化。"""
    response = client.post(
        "/api/v1/categories",
        headers=_auth_header(admin_token),
        json={"name": "家居", "description": "家具与收纳", "sort_order": 5},
    )
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "name", "description", "sort_order"}
    assert body["name"] == "家居"
    assert body["description"] == "家具与收纳"
    assert body["sort_order"] == 5

    # 直查数据库确认事务已提交且字段一致。
    stored = db_session.scalar(select(Category).where(Category.id == body["id"]))
    assert stored is not None
    assert stored.name == "家居"


@pytest.mark.api
def test_create_category_validation_errors(
    client: TestClient,
    admin_token: str,
) -> None:
    """分类名必填且不超过 50 字符；未定义字段被拒绝。"""
    headers = _auth_header(admin_token)
    empty_name = client.post("/api/v1/categories", headers=headers, json={"name": ""})
    _assert_error(empty_name, 422, "VALIDATION_ERROR")

    too_long = client.post("/api/v1/categories", headers=headers, json={"name": "名" * 51})
    _assert_error(too_long, 422, "VALIDATION_ERROR")

    extra_field = client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": "带多余字段", "unknown": 1},
    )
    _assert_error(extra_field, 422, "VALIDATION_ERROR")


@pytest.mark.api
def test_duplicate_category_name_returns_409(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-014：创建或更新为已存在名称返回 409 CATEGORY_NAME_EXISTS。"""
    headers = _auth_header(admin_token)
    created = _create_category(client, admin_token, name="电子产品")
    other = _create_category(client, admin_token, name="零食")

    duplicate_create = client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": "电子产品"},
    )
    _assert_error(duplicate_create, 409, "CATEGORY_NAME_EXISTS")

    duplicate_update = client.put(
        f"/api/v1/categories/{other['id']}",
        headers=headers,
        json={"name": "电子产品", "description": None, "sort_order": 0},
    )
    _assert_error(duplicate_update, 409, "CATEGORY_NAME_EXISTS")

    # 更新时保留自身原名允许修改其他字段。
    keep_own_name = client.put(
        f"/api/v1/categories/{created['id']}",
        headers=headers,
        json={"name": "电子产品", "description": "更新描述", "sort_order": 3},
    )
    assert keep_own_name.status_code == 200
    assert keep_own_name.json()["description"] == "更新描述"


@pytest.mark.api
def test_admin_update_category(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-015：管理员 PUT 整体更新分类。"""
    created = _create_category(
        client,
        admin_token,
        name="旧名称",
        description="旧描述",
        sort_order=1,
    )
    response = client.put(
        f"/api/v1/categories/{created['id']}",
        headers=_auth_header(admin_token),
        json={"name": "新名称", "description": "新描述", "sort_order": 9},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": created["id"],
        "name": "新名称",
        "description": "新描述",
        "sort_order": 9,
    }


@pytest.mark.api
def test_delete_empty_category_and_category_with_products(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
) -> None:
    """TEST-016：删除空分类 204；含商品（包括已下架商品）分类返回 409。"""
    headers = _auth_header(admin_token)
    empty = _create_category(client, admin_token, name="待删除空分类")

    delete_response = client.delete(f"/api/v1/categories/{empty['id']}", headers=headers)
    assert delete_response.status_code == 204
    assert delete_response.content == b""
    assert client.get(f"/api/v1/categories/{empty['id']}").status_code == 404

    # 含上架商品的分类不可删除，且商品本身不受影响。
    product = make_product(name="关联商品")
    occupied = client.delete(f"/api/v1/categories/{product.category_id}", headers=headers)
    _assert_error(occupied, 409, "CATEGORY_HAS_PRODUCTS")
    assert db_session.get(Product, product.id) is not None

    # 已下架（软删除）商品仍受外键 RESTRICT 保护，分类同样不可删除。
    inactive_product = make_product(name="已下架商品", is_active=False)
    occupied_by_inactive = client.delete(
        f"/api/v1/categories/{inactive_product.category_id}", headers=headers
    )
    _assert_error(occupied_by_inactive, 409, "CATEGORY_HAS_PRODUCTS")
    assert db_session.get(Category, inactive_product.category_id) is not None


@pytest.mark.api
def test_category_not_found_returns_404(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-017：查询/更新/删除不存在的分类均返回 404 CATEGORY_NOT_FOUND。"""
    headers = _auth_header(admin_token)

    _assert_error(client.get("/api/v1/categories/999999"), 404, "CATEGORY_NOT_FOUND")
    _assert_error(
        client.put(
            "/api/v1/categories/999999",
            headers=headers,
            json={"name": "不存在分类"},
        ),
        404,
        "CATEGORY_NOT_FOUND",
    )
    _assert_error(
        client.delete("/api/v1/categories/999999", headers=headers),
        404,
        "CATEGORY_NOT_FOUND",
    )

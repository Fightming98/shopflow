"""TEST-018 ~ TEST-024、TEST-026、TEST-088：商品查询与管理员管理。"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.models.user import User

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
    return body["error"]


def _create_category(client: TestClient, admin_token: str, name: str) -> int:
    response = client.post(
        "/api/v1/categories",
        headers=_auth_header(admin_token),
        json={"name": name},
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_product(
    client: TestClient,
    admin_token: str,
    category_id: int,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "category_id": category_id,
        "name": "测试商品",
        "price_cents": 1000,
        "stock": 10,
    }
    payload.update(overrides)
    response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.api
def test_product_list_pagination(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-018：分页返回 total/page/page_size 与正确的当前页商品。"""
    category_id = _create_category(client, admin_token, "分页分类")
    created = [
        _create_product(
            client,
            admin_token,
            category_id,
            name=f"分页商品{i:02d}",
            price_cents=100 + i,
        )
        for i in range(23)
    ]

    default_page = client.get("/api/v1/products")
    assert default_page.status_code == 200
    body = default_page.json()
    assert body["total"] == 23
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 20
    assert set(body["items"][0]) == PRODUCT_KEYS
    # 默认 created_desc：创建时间相同时按 id 降序，因此应为倒序的前 20 个。
    assert [item["id"] for item in body["items"]] == [p["id"] for p in reversed(created)][:20]

    second_page = client.get("/api/v1/products", params={"page": 2})
    assert second_page.status_code == 200
    second_body = second_page.json()
    assert second_body["total"] == 23
    assert second_body["page"] == 2
    assert len(second_body["items"]) == 3
    assert [item["id"] for item in second_body["items"]] == [p["id"] for p in created[:3]][::-1]

    beyond = client.get("/api/v1/products", params={"page": 3})
    assert beyond.status_code == 200
    assert beyond.json()["items"] == []
    assert beyond.json()["total"] == 23

    page_size_five = client.get("/api/v1/products", params={"page": 2, "page_size": 5})
    assert page_size_five.status_code == 200
    assert len(page_size_five.json()["items"]) == 5
    assert page_size_five.json()["page_size"] == 5


@pytest.mark.api
@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"page": "abc"},
        {"page_size": "abc"},
    ],
)
def test_product_list_invalid_pagination_returns_422(
    client: TestClient,
    params: dict[str, Any],
) -> None:
    """无效分页参数返回统一 422 VALIDATION_ERROR。"""
    response = client.get("/api/v1/products", params=params)
    _assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.api
def test_product_list_filters_and_sorting(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-019：按分类、关键字、价格区间筛选与三种排序。"""
    digital = _create_category(client, admin_token, "数码")
    home = _create_category(client, admin_token, "家居")

    earbuds = _create_product(client, admin_token, digital, name="无线耳机", price_cents=19900)
    speaker = _create_product(client, admin_token, digital, name="蓝牙音箱", price_cents=9900)
    wired = _create_product(client, admin_token, digital, name="有线耳机", price_cents=5000)
    keyboard = _create_product(client, admin_token, home, name="机械键盘", price_cents=29900)
    mouse = _create_product(client, admin_token, home, name="无线鼠标", price_cents=12900)

    by_category = client.get("/api/v1/products", params={"category_id": digital})
    assert by_category.status_code == 200
    assert by_category.json()["total"] == 3
    assert {item["id"] for item in by_category.json()["items"]} == {
        earbuds["id"],
        speaker["id"],
        wired["id"],
    }

    by_keyword = client.get("/api/v1/products", params={"keyword": "耳机"})
    assert by_keyword.status_code == 200
    assert by_keyword.json()["total"] == 2
    assert {item["name"] for item in by_keyword.json()["items"]} == {"无线耳机", "有线耳机"}

    combined = client.get(
        "/api/v1/products",
        params={"category_id": digital, "keyword": "无线"},
    )
    assert combined.status_code == 200
    assert [item["id"] for item in combined.json()["items"]] == [earbuds["id"]]

    by_price = client.get(
        "/api/v1/products",
        params={"min_price_cents": 9000, "max_price_cents": 20000},
    )
    assert by_price.status_code == 200
    assert by_price.json()["total"] == 3
    assert {item["id"] for item in by_price.json()["items"]} == {
        earbuds["id"],
        speaker["id"],
        mouse["id"],
    }

    price_asc = client.get("/api/v1/products", params={"sort": "price_asc"})
    assert price_asc.status_code == 200
    assert [item["price_cents"] for item in price_asc.json()["items"]] == [
        5000,
        9900,
        12900,
        19900,
        29900,
    ]
    assert price_asc.json()["items"][0]["id"] == wired["id"]
    assert price_asc.json()["items"][-1]["id"] == keyboard["id"]

    price_desc = client.get("/api/v1/products", params={"sort": "price_desc"})
    assert price_desc.status_code == 200
    assert [item["price_cents"] for item in price_desc.json()["items"]] == [
        29900,
        19900,
        12900,
        9900,
        5000,
    ]

    created_desc = client.get("/api/v1/products", params={"sort": "created_desc"})
    assert created_desc.status_code == 200
    assert [item["id"] for item in created_desc.json()["items"]] == [
        mouse["id"],
        keyboard["id"],
        wired["id"],
        speaker["id"],
        earbuds["id"],
    ]


@pytest.mark.api
@pytest.mark.parametrize(
    "params",
    [
        {"category_id": 0},
        {"min_price_cents": -1},
        {"max_price_cents": -1},
        {"keyword": "长" * 51},
        {"sort": "unknown"},
    ],
)
def test_product_list_invalid_filters_return_422(
    client: TestClient,
    params: dict[str, Any],
) -> None:
    """无效筛选条件与排序值返回 422，而不是静默忽略。"""
    response = client.get("/api/v1/products", params=params)
    _assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.api
def test_product_list_min_price_greater_than_max_returns_422(client: TestClient) -> None:
    """最低价大于最高价属于无效筛选条件，Service 返回统一 422。"""
    response = client.get(
        "/api/v1/products",
        params={"min_price_cents": 2000, "max_price_cents": 1000},
    )
    error = _assert_error(response, 422, "VALIDATION_ERROR")
    assert isinstance(error["details"], list)
    assert error["details"][0]["field"] == "min_price_cents"


@pytest.mark.api
def test_product_visibility_only_active(
    client: TestClient,
    make_product: Callable[..., Product],
) -> None:
    """TEST-020：列表与详情只含上架商品，下架商品详情返回 404。"""
    active = make_product(name="在售商品", price_cents=1000, is_active=True)
    inactive = make_product(name="下架商品", price_cents=2000, is_active=False)

    list_response = client.get("/api/v1/products")
    assert list_response.status_code == 200
    assert list_response.json()["total"] == 1
    assert [item["id"] for item in list_response.json()["items"]] == [active.id]

    # 关键字与分类筛选同样不能泄露下架商品。
    keyword_response = client.get("/api/v1/products", params={"keyword": "商品"})
    assert [item["id"] for item in keyword_response.json()["items"]] == [active.id]

    detail_active = client.get(f"/api/v1/products/{active.id}")
    assert detail_active.status_code == 200
    assert detail_active.json()["id"] == active.id

    _assert_error(
        client.get(f"/api/v1/products/{inactive.id}"),
        404,
        "PRODUCT_NOT_FOUND",
    )


@pytest.mark.api
def test_admin_create_product_with_integer_cents(
    client: TestClient,
    admin_token: str,
    db_session: Session,
) -> None:
    """TEST-021：管理员创建商品成功，price_cents 为整数分并可持久化。"""
    category_id = _create_category(client, admin_token, "音频分类")
    response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json={
            "category_id": category_id,
            "name": "无线耳机",
            "description": "主动降噪",
            "price_cents": 19900,
            "stock": 50,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == PRODUCT_KEYS
    assert body["category_id"] == category_id
    assert body["name"] == "无线耳机"
    assert body["description"] == "主动降噪"
    assert body["price_cents"] == 19900
    assert isinstance(body["price_cents"], int)
    assert body["stock"] == 50
    assert body["created_at"].endswith("Z")
    assert body["updated_at"].endswith("Z")

    stored = db_session.scalar(select(Product).where(Product.id == body["id"]))
    assert stored is not None
    assert stored.price_cents == 19900
    assert stored.is_active is True


@pytest.mark.api
def test_admin_create_product_default_stock_zero(
    client: TestClient,
    admin_token: str,
) -> None:
    """stock 字段可省略，默认值为 0。"""
    category_id = _create_category(client, admin_token, "默认库存分类")
    response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json={"category_id": category_id, "name": "无库存商品", "price_cents": 500},
    )
    assert response.status_code == 201
    assert response.json()["stock"] == 0


@pytest.mark.api
def test_create_product_requires_existing_category(
    client: TestClient,
    admin_token: str,
) -> None:
    """创建商品引用不存在的分类返回 404 CATEGORY_NOT_FOUND。"""
    response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json={"category_id": 999999, "name": "孤立商品", "price_cents": 100},
    )
    _assert_error(response, 404, "CATEGORY_NOT_FOUND")


@pytest.mark.api
@pytest.mark.parametrize(
    "overrides",
    [
        {"price_cents": 19.9},
        {"price_cents": 0},
        {"price_cents": -100},
        {"price_cents": "1990"},
        {"price_cents": True},
        {"stock": -1},
        {"stock": 1.5},
        {"name": ""},
        {"name": "名" * 101},
    ],
)
def test_create_product_invalid_fields_return_422(
    client: TestClient,
    admin_token: str,
    overrides: dict[str, Any],
) -> None:
    """TEST-022：浮点/非正金额、负库存、非法名称等返回 422。"""
    # 每个参数化用例拥有独立内存数据库，因此分类名无需额外区分。
    category_id = _create_category(client, admin_token, "校验分类")
    payload: dict[str, Any] = {
        "category_id": category_id,
        "name": "校验商品",
        "price_cents": 1000,
        "stock": 5,
    }
    payload.update(overrides)
    response = client.post(
        "/api/v1/products",
        headers=_auth_header(admin_token),
        json=payload,
    )
    _assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.api
@pytest.mark.parametrize(
    "overrides",
    [
        {"price_cents": 19.9},
        {"price_cents": 0},
        {"price_cents": -1},
        {"stock": -1},
        {"stock": 5},
        {"is_active": True},
    ],
)
def test_patch_product_invalid_fields_return_422(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
    overrides: dict[str, Any],
) -> None:
    """TEST-022：PATCH 同样拒绝非法金额，并禁止通过该接口改库存/状态。"""
    product = make_product(name="待更新商品", price_cents=1000, stock=7)
    response = client.patch(
        f"/api/v1/products/{product.id}",
        headers=_auth_header(admin_token),
        json=overrides,
    )
    _assert_error(response, 422, "VALIDATION_ERROR")

    # 校验失败后数据库中的库存与价格保持原样。
    db_session.expire_all()
    stored = db_session.get(Product, product.id)
    assert stored is not None
    assert stored.stock == 7
    assert stored.price_cents == 1000


@pytest.mark.api
def test_patch_product_partial_update(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-023：管理员部分更新商品且仅修改传入字段。"""
    first_category = _create_category(client, admin_token, "分类甲")
    second_category = _create_category(client, admin_token, "分类乙")
    product = _create_product(
        client,
        admin_token,
        first_category,
        name="原商品",
        description="原描述",
        price_cents=1000,
        stock=8,
    )

    rename = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={"name": "新商品名"},
    )
    assert rename.status_code == 200
    assert rename.json()["name"] == "新商品名"
    assert rename.json()["description"] == "原描述"
    assert rename.json()["price_cents"] == 1000
    assert rename.json()["stock"] == 8
    assert rename.json()["category_id"] == first_category

    full = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={
            "name": "改名商品",
            "description": "新描述",
            "price_cents": 2500,
            "category_id": second_category,
        },
    )
    assert full.status_code == 200
    assert full.json()["name"] == "改名商品"
    assert full.json()["description"] == "新描述"
    assert full.json()["price_cents"] == 2500
    assert full.json()["category_id"] == second_category
    assert full.json()["stock"] == 8

    # 允许显式将 description 清空为 null。
    clear_description = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={"description": None},
    )
    assert clear_description.status_code == 200
    assert clear_description.json()["description"] is None

    # 空请求体是合法的无改动 PATCH。
    empty_patch = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={},
    )
    assert empty_patch.status_code == 200
    assert empty_patch.json()["id"] == product["id"]

    # 引用不存在分类返回 404 CATEGORY_NOT_FOUND。
    bad_category = client.patch(
        f"/api/v1/products/{product['id']}",
        headers=_auth_header(admin_token),
        json={"category_id": 999999},
    )
    _assert_error(bad_category, 404, "CATEGORY_NOT_FOUND")


@pytest.mark.api
@pytest.mark.parametrize("field", ["category_id", "name", "price_cents"])
def test_patch_product_rejects_null_for_non_nullable_fields(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    field: str,
) -> None:
    """显式传入 null 不能绕过非空字段约束。"""
    product = make_product()
    response = client.patch(
        f"/api/v1/products/{product.id}",
        headers=_auth_header(admin_token),
        json={field: None},
    )
    _assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.api
def test_soft_delete_product_preserves_row_and_order_snapshot(
    client: TestClient,
    admin_token: str,
    make_product: Callable[..., Product],
    db_session: Session,
    user: User,
) -> None:
    """TEST-024：删除为软删除，列表/详情不可见，历史订单快照保持可读。"""
    product = make_product(name="历史快照商品", price_cents=19900, stock=5)

    # 直接构造一条历史订单明细（订单 API 属第 3 周，不在本周实现范围）。
    order = Order(
        order_no="SF20261215000000000001",
        user_id=user.id,
        status=OrderStatus.PENDING.value,
        total_amount_cents=39800,
        shipping_address="上海市浦东新区示例地址",
    )
    db_session.add(order)
    db_session.flush()
    order_item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        product_name_snapshot="历史快照商品",
        unit_price_cents_snapshot=19900,
        quantity=2,
        subtotal_cents=39800,
    )
    db_session.add(order_item)
    db_session.commit()

    delete_response = client.delete(
        f"/api/v1/products/{product.id}",
        headers=_auth_header(admin_token),
    )
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    # 列表中不可见；详情返回 404 PRODUCT_NOT_FOUND。
    assert client.get("/api/v1/products").json()["total"] == 0
    _assert_error(
        client.get(f"/api/v1/products/{product.id}"),
        404,
        "PRODUCT_NOT_FOUND",
    )

    # 数据库行仍在，只是 is_active=false，未执行物理 DELETE。
    db_session.expire_all()
    stored_product = db_session.get(Product, product.id)
    assert stored_product is not None
    assert stored_product.is_active is False

    # 历史订单明细引用与外键仍完整，快照数据未被破坏。
    stored_item = db_session.get(OrderItem, order_item.id)
    assert stored_item is not None
    assert stored_item.product_id == product.id
    assert stored_item.product_name_snapshot == "历史快照商品"
    assert stored_item.unit_price_cents_snapshot == 19900
    assert stored_item.subtotal_cents == 39800

    # 已软删除商品再次删除按不存在处理。
    _assert_error(
        client.delete(f"/api/v1/products/{product.id}", headers=_auth_header(admin_token)),
        404,
        "PRODUCT_NOT_FOUND",
    )


@pytest.mark.api
def test_product_not_found_for_detail_update_delete(
    client: TestClient,
    admin_token: str,
) -> None:
    """TEST-026：商品不存在时详情/PATCH/DELETE 返回 404 PRODUCT_NOT_FOUND。"""
    headers = _auth_header(admin_token)
    _assert_error(client.get("/api/v1/products/999999"), 404, "PRODUCT_NOT_FOUND")
    _assert_error(
        client.patch("/api/v1/products/999999", headers=headers, json={"name": "不存在"}),
        404,
        "PRODUCT_NOT_FOUND",
    )
    _assert_error(
        client.delete("/api/v1/products/999999", headers=headers),
        404,
        "PRODUCT_NOT_FOUND",
    )


@pytest.mark.api
def test_keyword_special_characters_are_literal(
    client: TestClient,
    make_product: Callable[..., Product],
) -> None:
    """TEST-088：关键字含 % _ ' ; \\ 等字符不报错、不改变查询语义。"""
    make_product(name="100%纯棉")
    make_product(name="A_B款")
    make_product(name="O'Brien 衬衫")
    make_product(name="分号;测试")
    make_product(name="反斜杠\\测试")
    make_product(name="普通商品")

    def names_for(keyword: str) -> list[str]:
        response = client.get("/api/v1/products", params={"keyword": keyword})
        assert response.status_code == 200
        return [item["name"] for item in response.json()["items"]]

    # % 与 _ 必须按字面量匹配，不能被当作 LIKE 通配符。
    assert names_for("%") == ["100%纯棉"]
    assert names_for("_") == ["A_B款"]
    assert names_for("\\") == ["反斜杠\\测试"]

    # 引号与分号不触发 SQL 语法错误，只作为普通关键字参与参数化查询。
    assert names_for("'") == ["O'Brien 衬衫"]
    assert names_for(";") == ["分号;测试"]
    assert names_for("'; DROP TABLE products; --") == []

    # 表结构与数据完好，证明注入尝试未生效。
    assert client.get("/api/v1/products").json()["total"] == 6

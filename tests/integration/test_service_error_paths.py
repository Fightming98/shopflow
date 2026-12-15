"""集成补充：Service 并发/约束冲突分支的异常映射与事务回滚。"""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CategoryHasProductsError,
    CategoryNameExistsError,
    CategoryNotFoundError,
    ProductNotFoundError,
)
from app.models.cart_item import CartItem
from app.models.category import Category
from app.models.product import Product
from app.models.user import User
from app.repositories.cart_repository import CartRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.cart import CartItemAdd
from app.schemas.category import CategoryCreate
from app.schemas.product import ProductCreate, ProductUpdate, StockAdjustRequest
from app.services.cart_service import CartService
from app.services.category_service import CategoryService
from app.services.product_service import ProductService


@pytest.mark.integration
def test_category_create_unique_conflict_maps_to_409(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟并发创建同名分类：预检查漏过后由数据库 UNIQUE 约束兜底为 409。"""
    db_session.add(Category(name="重复分类", description=None, sort_order=0))
    db_session.commit()

    original_get_by_name = CategoryRepository.get_by_name
    calls = {"count": 0}

    def fake_get_by_name(self: CategoryRepository, name: str) -> Category | None:
        calls["count"] += 1
        # 第一次调用模拟“检查时还没看到并发写入”，之后恢复真实查询供异常分支判断原因。
        if calls["count"] == 1:
            return None
        return original_get_by_name(self, name)

    monkeypatch.setattr(CategoryRepository, "get_by_name", fake_get_by_name)

    with pytest.raises(CategoryNameExistsError):
        CategoryService(db_session).create_category(CategoryCreate(name="重复分类"))

    # 唯一约束冲突已回滚，数据库中只有最初那条分类。
    assert db_session.scalar(select(Category).where(Category.name == "重复分类")) is not None
    assert calls["count"] == 2


@pytest.mark.integration
def test_category_update_unique_conflict_maps_to_409(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟并发改名撞唯一约束：回滚后映射为 409 且原名称保持不变。"""
    first = Category(name="分类甲", description=None, sort_order=0)
    second = Category(name="分类乙", description=None, sort_order=0)
    db_session.add_all([first, second])
    db_session.commit()
    first_id = first.id

    original_get_by_name = CategoryRepository.get_by_name
    calls = {"count": 0}

    def fake_get_by_name(self: CategoryRepository, name: str) -> Category | None:
        calls["count"] += 1
        if calls["count"] == 1:
            return None
        return original_get_by_name(self, name)

    monkeypatch.setattr(CategoryRepository, "get_by_name", fake_get_by_name)

    with pytest.raises(CategoryNameExistsError):
        CategoryService(db_session).update_category(
            first_id,
            CategoryCreate(name="分类乙"),
        )

    db_session.expire_all()
    stored = db_session.get(Category, first_id)
    assert stored is not None
    assert stored.name == "分类甲"


@pytest.mark.integration
def test_category_delete_fk_conflict_maps_to_409(
    db_session: Session,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟检查后并发插入商品：外键 RESTRICT 冲突回滚并映射为 409。"""
    product = make_product(name="阻止删除商品")
    category_id = product.category_id
    product_id = product.id

    # 绕过应用层预检查，直接让数据库外键触发 IntegrityError。
    monkeypatch.setattr(CategoryRepository, "has_products", lambda self, _cid: False)

    with pytest.raises(CategoryHasProductsError):
        CategoryService(db_session).delete_category(category_id)

    # 回滚后分类与商品都保持原样。
    db_session.expire_all()
    assert db_session.get(Category, category_id) is not None
    assert db_session.get(Product, product_id) is not None


@pytest.mark.integration
def test_product_create_race_missing_category_maps_to_404(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟分类在检查后被并发删除：外键约束失败映射为 404 并回滚商品写入。"""
    original_get_by_id = CategoryRepository.get_by_id
    calls = {"count": 0}

    def fake_get_by_id(self: CategoryRepository, category_id: int) -> object | None:
        calls["count"] += 1
        # 第一次返回占位对象让预检查通过；外键失败后的复查走真实查询得到 None。
        if calls["count"] == 1:
            return object()
        return original_get_by_id(self, category_id)

    monkeypatch.setattr(CategoryRepository, "get_by_id", fake_get_by_id)

    with pytest.raises(CategoryNotFoundError):
        ProductService(db_session).create_product(
            ProductCreate(category_id=999999, name="孤立商品", price_cents=100)
        )

    assert calls["count"] == 2
    assert db_session.scalar(select(Product).where(Product.name == "孤立商品")) is None


@pytest.mark.integration
def test_product_update_race_missing_category_maps_to_404(
    db_session: Session,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟 PATCH 时目标分类被并发删除：回滚商品分类变更并映射为 404。"""
    product = make_product(name="改分类商品")
    product_id = product.id
    original_category_id = product.category_id

    original_get_by_id = CategoryRepository.get_by_id
    calls = {"count": 0}

    def fake_get_by_id(self: CategoryRepository, category_id: int) -> object | None:
        calls["count"] += 1
        if calls["count"] == 1:
            return object()
        return original_get_by_id(self, category_id)

    monkeypatch.setattr(CategoryRepository, "get_by_id", fake_get_by_id)

    with pytest.raises(CategoryNotFoundError):
        ProductService(db_session).update_product(
            product_id,
            ProductUpdate(category_id=999999),
        )

    db_session.expire_all()
    stored = db_session.get(Product, product_id)
    assert stored is not None
    assert stored.category_id == original_category_id


@pytest.mark.integration
def test_adjust_stock_missing_product_after_update_rolls_back(
    db_session: Session,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟条件更新成功后商品被删除：回滚库存变更并返回 404。"""
    product = make_product(name="并发删除商品", stock=5)
    product_id = product.id

    # 条件更新本身成功，但随后的读取查不到商品，验证 Service 会回滚整笔调整。
    monkeypatch.setattr(ProductRepository, "get_by_id", lambda self, _pid: None)

    with pytest.raises(ProductNotFoundError):
        ProductService(db_session).adjust_stock(
            product_id,
            StockAdjustRequest(delta=-2),
            admin_id=1,
        )

    db_session.expire_all()
    stored = db_session.get(Product, product_id)
    assert stored is not None
    assert stored.stock == 5


@pytest.mark.integration
def test_cart_add_unique_conflict_retries_and_accumulates(
    db_session: Session,
    user: User,
    make_product,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟并发加购同一商品：唯一约束冲突回滚后按累加语义重试成功。"""
    product = make_product(name="并发加购商品", price_cents=1000)
    product_id = product.id
    CartRepository(db_session).add(user.id, product_id, 2)
    db_session.commit()

    original_get_by_user_product = CartRepository.get_by_user_product
    calls = {"count": 0}

    def fake_get_by_user_product(
        self: CartRepository,
        user_id: int,
        target_product_id: int,
    ) -> object | None:
        calls["count"] += 1
        # 第一次假装没有已存在行，触发 INSERT；唯一约束失败后第二次查询恢复真实结果。
        if calls["count"] == 1:
            return None
        return original_get_by_user_product(self, user_id, target_product_id)

    monkeypatch.setattr(CartRepository, "get_by_user_product", fake_get_by_user_product)

    result = CartService(db_session).add_item(
        user.id,
        CartItemAdd(product_id=product_id, quantity=3),
    )

    assert calls["count"] == 2
    assert result.quantity == 5
    assert result.subtotal_cents == 5000
    stored_rows = list(db_session.scalars(select(CartItem).where(CartItem.user_id == user.id)))
    assert len(stored_rows) == 1
    assert stored_rows[0].quantity == 5

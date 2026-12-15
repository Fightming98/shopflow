"""商品查询与管理业务逻辑。"""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CategoryNotFoundError,
    ProductNotFoundError,
    StockInsufficientError,
    ValidationFailedError,
)
from app.models.base import utc_now
from app.models.product import Product
from app.repositories.category_repository import CategoryRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate, StockAdjustRequest

logger = logging.getLogger(__name__)


class ProductService:
    """商品查询、创建、更新与软删除；事务边界在本层。"""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.categories = CategoryRepository(db)

    def list_products(
        self,
        *,
        page: int,
        page_size: int,
        category_id: int | None,
        keyword: str | None,
        min_price_cents: int | None,
        max_price_cents: int | None,
        sort: str,
    ) -> tuple[list[Product], int]:
        # 价格区间颠倒属于无效筛选条件，返回与请求校验一致的 422。
        if (
            min_price_cents is not None
            and max_price_cents is not None
            and min_price_cents > max_price_cents
        ):
            raise ValidationFailedError(
                details=[{"field": "min_price_cents", "message": "最低价格不能大于最高价格"}]
            )
        return self.products.list_active(
            page=page,
            page_size=page_size,
            category_id=category_id,
            keyword=keyword,
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
            sort=sort,
        )

    def get_product(self, product_id: int) -> Product:
        return self._get_active_or_raise(product_id)

    def create_product(self, payload: ProductCreate) -> Product:
        # 先校验分类存在，避免触发数据库外键错误暴露为 500。
        if self.categories.get_by_id(payload.category_id) is None:
            raise CategoryNotFoundError()

        try:
            product = self.products.create(
                category_id=payload.category_id,
                name=payload.name,
                description=payload.description,
                price_cents=payload.price_cents,
                stock=payload.stock,
            )
            self.db.commit()
        except IntegrityError as exc:
            # 分类在检查与写入之间被并发删除时，由外键约束兜底并映射为 404。
            self.db.rollback()
            if self.categories.get_by_id(payload.category_id) is None:
                raise CategoryNotFoundError() from exc
            raise

        self.db.refresh(product)
        logger.info(
            "product created product_id=%s category_id=%s",
            product.id,
            product.category_id,
        )
        return product

    def update_product(self, product_id: int, payload: ProductUpdate) -> Product:
        product = self._get_active_or_raise(product_id)
        # 只取客户端实际传入的字段，实现 PATCH 部分更新语义。
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return product

        category_id = updates.get("category_id")
        if category_id is not None and self.categories.get_by_id(category_id) is None:
            raise CategoryNotFoundError()

        try:
            self.products.update(product, updates)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            if category_id is not None and self.categories.get_by_id(category_id) is None:
                raise CategoryNotFoundError() from exc
            raise

        self.db.refresh(product)
        logger.info("product updated product_id=%s", product.id)
        return product

    def delete_product(self, product_id: int) -> None:
        product = self._get_active_or_raise(product_id)
        # 严禁物理 DELETE：软删除后历史订单明细与快照仍可引用该商品。
        self.products.soft_delete(product)
        self.db.commit()
        logger.info("product soft deleted product_id=%s", product_id)

    def adjust_stock(
        self,
        product_id: int,
        payload: StockAdjustRequest,
        *,
        admin_id: int,
    ) -> Product:
        """管理员按 delta 调整库存；条件更新保证库存永不为负（REQ-009）。"""
        affected = self.products.adjust_stock(product_id, payload.delta, utc_now())
        if affected == 0:
            # 影响 0 行时回滚并查库区分原因：
            # 商品不存在或已软删除 -> 404；否则是调整后库存为负 -> 409。
            self.db.rollback()
            product = self.products.get_by_id(product_id)
            if product is None or not product.is_active:
                raise ProductNotFoundError()
            raise StockInsufficientError()

        # 条件更新已成功；清空身份映射后读取最新库存返回，避免返回旧对象。
        self.db.expire_all()
        product = self.products.get_by_id(product_id)
        if product is None:
            self.db.rollback()
            raise ProductNotFoundError()
        self.db.commit()
        # reason 仅写入日志，不持久化（API_SPEC API-014）。
        logger.info(
            "inventory adjusted product_id=%s delta=%s reason=%s admin_id=%s",
            product_id,
            payload.delta,
            payload.reason,
            admin_id,
        )
        return product

    def _get_active_or_raise(self, product_id: int) -> Product:
        product = self.products.get_active_by_id(product_id)
        if product is None:
            raise ProductNotFoundError()
        return product

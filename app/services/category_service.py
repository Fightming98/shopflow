"""商品分类业务逻辑。"""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CategoryHasProductsError,
    CategoryNameExistsError,
    CategoryNotFoundError,
)
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreate

logger = logging.getLogger(__name__)


class CategoryService:
    """分类增删改查；事务边界在本层。"""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.categories = CategoryRepository(db)

    def list_categories(self) -> list[Category]:
        return self.categories.list_all()

    def get_category(self, category_id: int) -> Category:
        return self._get_or_raise(category_id)

    def create_category(self, payload: CategoryCreate) -> Category:
        # 应用层先检查重名以返回清晰错误；并发下仍由数据库 UNIQUE 约束兜底。
        if self.categories.get_by_name(payload.name) is not None:
            raise CategoryNameExistsError()

        try:
            category = self.categories.create(
                name=payload.name,
                description=payload.description,
                sort_order=payload.sort_order,
            )
            self.db.commit()
        except IntegrityError as exc:
            # 两个请求同时创建同名分类时，后提交者会触发唯一约束；回滚并映射为 409。
            self.db.rollback()
            if self.categories.get_by_name(payload.name) is not None:
                raise CategoryNameExistsError() from exc
            raise

        self.db.refresh(category)
        logger.info("category created category_id=%s", category.id)
        return category

    def update_category(self, category_id: int, payload: CategoryCreate) -> Category:
        category = self._get_or_raise(category_id)

        # 只有改到与其他分类重名时才拒绝；保持自身原名允许更新其他字段。
        existing = self.categories.get_by_name(payload.name)
        if existing is not None and existing.id != category_id:
            raise CategoryNameExistsError()

        try:
            self.categories.update(
                category,
                name=payload.name,
                description=payload.description,
                sort_order=payload.sort_order,
            )
            self.db.commit()
        except IntegrityError as exc:
            # 并发改名触发 UNIQUE 约束时同样映射为业务冲突。
            self.db.rollback()
            raise CategoryNameExistsError() from exc

        self.db.refresh(category)
        logger.info("category updated category_id=%s", category.id)
        return category

    def delete_category(self, category_id: int) -> None:
        category = self._get_or_raise(category_id)

        # 存在关联商品（含已下架）时禁止删除，避免误删商品或破坏外键引用。
        if self.categories.has_products(category_id):
            raise CategoryHasProductsError()

        try:
            self.categories.delete(category)
            self.db.commit()
        except IntegrityError as exc:
            # 检查与删除之间并发插入了商品时，由数据库外键 RESTRICT 兜底。
            self.db.rollback()
            raise CategoryHasProductsError() from exc

        logger.info("category deleted category_id=%s", category_id)

    def _get_or_raise(self, category_id: int) -> Category:
        category = self.categories.get_by_id(category_id)
        if category is None:
            raise CategoryNotFoundError()
        return category

"""商品分类数据访问。"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.product import Product


class CategoryRepository:
    """封装 categories 表的查询与写入；只 flush，不 commit。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Category]:
        # 按 sort_order 升序展示；同序号时用 id 兜底，保证排序结果稳定。
        stmt = select(Category).order_by(Category.sort_order.asc(), Category.id.asc())
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, category_id: int) -> Category | None:
        return self.db.get(Category, category_id)

    def get_by_name(self, name: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.name == name))

    def has_products(self, category_id: int) -> bool:
        # 统计该分类下的全部商品，包含已软删除（is_active=false）的商品：
        # 外键 ON DELETE RESTRICT 同样会阻止删除它们所属的分类（API-008）。
        stmt = select(func.count()).select_from(Product).where(Product.category_id == category_id)
        return bool(self.db.scalar(stmt))

    def create(self, *, name: str, description: str | None, sort_order: int) -> Category:
        category = Category(name=name, description=description, sort_order=sort_order)
        self.db.add(category)
        # 只 flush 拿到自增 id，提交由 Service 负责。
        self.db.flush()
        return category

    def update(
        self,
        category: Category,
        *,
        name: str,
        description: str | None,
        sort_order: int,
    ) -> Category:
        # PUT 为整体更新：名称、描述、排序全部覆盖为请求值。
        category.name = name
        category.description = description
        category.sort_order = sort_order
        self.db.flush()
        return category

    def delete(self, category: Category) -> None:
        self.db.delete(category)
        # 立即 flush，使外键 RESTRICT 冲突在 Service 的 try 块内抛出。
        self.db.flush()

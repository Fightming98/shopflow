"""商品分类 ORM 模型。"""

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.product import Product


class Category(TimestampMixin, Base):
    """categories 表。"""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    # 分类名全局唯一，避免运营创建重复分类。
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    # 分类下仍有商品时由数据库外键 RESTRICT 阻止删除（API-008 的 409 依据）。
    products: Mapped[list["Product"]] = relationship(
        back_populates="category",
        passive_deletes=True,
    )

"""商品 ORM 模型。"""

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.cart_item import CartItem
    from app.models.category import Category
    from app.models.order import OrderItem


class Product(TimestampMixin, Base):
    """products 表。"""

    __tablename__ = "products"
    # CHECK 作为数据库兜底：价格必须为正、库存不得为负（BR-001、NFR-002）。
    __table_args__ = (
        CheckConstraint("price_cents > 0", name="price_cents_positive"),
        CheckConstraint("stock >= 0", name="stock_non_negative"),
        # 商品列表按分类筛选在售商品时使用该复合索引。
        Index("ix_products_category_active", "category_id", "is_active"),
        Index("ix_products_name", "name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # 分类被商品引用时禁止删除，避免产生孤立商品。
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 金额一律使用整数分，禁止浮点参与计算（BR-001）。
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    # 软删除标记：下架后列表与详情不可见，但历史订单仍引用该商品。
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    category: Mapped["Category"] = relationship(back_populates="products")
    cart_items: Mapped[list["CartItem"]] = relationship(
        back_populates="product",
        passive_deletes=True,
    )
    order_items: Mapped[list["OrderItem"]] = relationship(
        back_populates="product",
        passive_deletes=True,
    )

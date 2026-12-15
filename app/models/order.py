"""订单与订单明细 ORM 模型。"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.product import Product
    from app.models.user import User


class OrderStatus(StrEnum):
    """订单状态；合法流转规则由 Service 与数据库状态条件更新共同保证。"""

    PENDING = "PENDING"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Order(TimestampMixin, Base):
    """orders 表。"""

    __tablename__ = "orders"
    # 状态枚举与金额非负由数据库兜底；订单索引服务于“我的订单”和后台筛选。
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'PAID', 'SHIPPED', 'COMPLETED', 'CANCELLED')",
            name="status",
        ),
        CheckConstraint(
            "total_amount_cents >= 0",
            name="total_amount_non_negative",
        ),
        Index("ix_orders_user_created", "user_id", desc("created_at")),
        Index("ix_orders_status_created", "status", desc("created_at")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # 对外订单号唯一；生成与冲突重试在 Service 层完成（ASM-018）。
    order_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    # 用户有订单时禁止删除，保留历史订单归属。
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    # 总额等于全部明细 subtotal_cents 之和，始终为整数分。
    total_amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # 地址为下单时录入的文本；取消时间仅在状态变为 CANCELLED 时写入。
    shipping_address: Mapped[str] = mapped_column(String(255), nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    user: Mapped["User"] = relationship(back_populates="orders")
    # 删除订单时明细级联删除；按 id 排序保证响应中的明细顺序稳定。
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderItem.id",
    )


class OrderItem(Base):
    """order_items 表。"""

    __tablename__ = "order_items"
    # 小计必须等于快照单价 × 数量，防止应用层计算错误写入不一致金额。
    __table_args__ = (
        CheckConstraint(
            "unit_price_cents_snapshot > 0",
            name="unit_price_positive",
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint(
            "subtotal_cents = unit_price_cents_snapshot * quantity",
            name="subtotal_matches",
        ),
        Index("ix_order_items_order", "order_id"),
        Index("ix_order_items_product", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # 订单明细随订单级联删除；商品侧 RESTRICT，下架/删除商品不影响历史明细。
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # 以下三个字段是下单瞬间的快照，之后改价/改名不影响历史订单（BR-002）。
    product_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_price_cents_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    subtotal_cents: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="order_items")

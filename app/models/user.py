"""用户 ORM 模型。"""

from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.cart_item import CartItem
    from app.models.order import Order


class UserRole(StrEnum):
    """用户角色；注册接口固定创建 user，管理员只能由脚本创建（ASM-008）。"""

    USER = "user"
    ADMIN = "admin"


class User(TimestampMixin, Base):
    """users 表。"""

    __tablename__ = "users"
    # 数据库兜底校验角色；业务层仍需阻止非法角色写入。
    __table_args__ = (CheckConstraint("role IN ('user', 'admin')", name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # email 在写入前统一转小写，唯一约束因此等同于“不区分大小写”。
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    # 只保存 Argon2id 哈希，永不对外输出。
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[str] = mapped_column(String(50), nullable=False)
    # 角色以数据库为准，每次认证请求重新读取，权限变更立即生效。
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=UserRole.USER.value,
        server_default=UserRole.USER.value,
    )
    # 停用账号仍保留数据，但登录与携带旧 token 的请求都会被拒绝。
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    # 删除用户时购物车项随数据库级联删除；订单保留以维持历史数据（RESTRICT）。
    cart_items: Mapped[list["CartItem"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="user")

"""导入全部 ORM 模型，确保 Base.metadata 完整注册。"""

from app.models.cart_item import CartItem
from app.models.category import Category
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.models.user import User, UserRole

__all__ = [
    "CartItem",
    "Category",
    "Order",
    "OrderItem",
    "OrderStatus",
    "Product",
    "User",
    "UserRole",
]

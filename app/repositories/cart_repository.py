"""购物车数据访问：所有查询与写入都强制带 user_id 条件（SEC-007）。"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.cart_item import CartItem
from app.models.product import Product


class CartRepository:
    """封装 cart_items 表的查询与写入；只 flush，不 commit。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_items_with_products(self, user_id: int) -> list[tuple[CartItem, Product]]:
        """一次 JOIN 取回当前用户的购物车行及对应商品信息（避免 N+1 查询）。"""
        stmt = (
            select(CartItem, Product)
            .join(Product, CartItem.product_id == Product.id)
            .where(CartItem.user_id == user_id)
            .order_by(CartItem.id.asc())
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).all()]

    def list_items_for_order(self, user_id: int) -> list[CartItem]:
        """按下单要求按 product_id 升序读取当前用户购物车项。

        统一升序处理多个商品可与数据库行锁顺序保持一致，避免并发死锁；
        这里只取 CartItem，不 JOIN 商品，快照以扣减库存时的 RETURNING 为准。
        """
        stmt = (
            select(CartItem)
            .where(CartItem.user_id == user_id)
            .order_by(CartItem.product_id.asc(), CartItem.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_by_user_product(self, user_id: int, product_id: int) -> CartItem | None:
        """按 (user_id, product_id) 唯一键查询单行。"""
        stmt = select(CartItem).where(
            CartItem.user_id == user_id,
            CartItem.product_id == product_id,
        )
        return self.db.scalar(stmt)

    def get_item_with_product(
        self,
        item_id: int,
        user_id: int,
    ) -> tuple[CartItem, Product] | None:
        """按 id + user_id 查询购物车行；归属条件放在 WHERE 中，防止越权读取。"""
        stmt = (
            select(CartItem, Product)
            .join(Product, CartItem.product_id == Product.id)
            .where(CartItem.id == item_id, CartItem.user_id == user_id)
        )
        row = self.db.execute(stmt).first()
        if row is None:
            return None
        return row[0], row[1]

    def add(self, user_id: int, product_id: int, quantity: int) -> CartItem:
        item = CartItem(user_id=user_id, product_id=product_id, quantity=quantity)
        self.db.add(item)
        self.db.flush()
        return item

    def update_quantity(self, item: CartItem, quantity: int) -> CartItem:
        item.quantity = quantity
        self.db.flush()
        return item

    def delete_item(self, item_id: int, user_id: int) -> int:
        """按 id + user_id 条件删除单项，返回受影响行数；不能删除他人购物车项。"""
        stmt = delete(CartItem).where(CartItem.id == item_id, CartItem.user_id == user_id)
        result = self.db.execute(stmt.execution_options(synchronize_session=False))
        return int(result.rowcount or 0)

    def delete_all_for_user(self, user_id: int) -> int:
        """清空指定用户的购物车，返回删除行数。"""
        stmt = delete(CartItem).where(CartItem.user_id == user_id)
        result = self.db.execute(stmt.execution_options(synchronize_session=False))
        return int(result.rowcount or 0)

"""购物车业务逻辑：所有操作以当前登录用户 id 为数据范围（REQ-021）。"""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CartItemNotFoundError,
    ProductNotFoundError,
    ProductUnavailableError,
    ValidationFailedError,
)
from app.core.money import multiply_cents, sum_cents
from app.models.cart_item import CartItem
from app.models.product import Product
from app.repositories.cart_repository import CartRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.cart import (
    MAX_CART_QUANTITY,
    CartItemAdd,
    CartItemRead,
    CartItemUpdate,
    CartRead,
)

logger = logging.getLogger(__name__)


class CartService:
    """购物车增删改查；事务边界在本层。"""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.cart = CartRepository(db)
        self.products = ProductRepository(db)

    def get_cart(self, user_id: int) -> CartRead:
        rows = self.cart.list_items_with_products(user_id)
        items = [self._to_item_read(item, product) for item, product in rows]
        # 合计仅累计仍可购买（available=true）的行；下架商品保留展示但不计入合计。
        available_items = [item for item in items if item.available]
        return CartRead(
            items=items,
            total_quantity=sum(item.quantity for item in available_items),
            total_amount_cents=sum_cents(item.subtotal_cents for item in available_items),
        )

    def add_item(self, user_id: int, payload: CartItemAdd) -> CartItemRead:
        product = self.products.get_by_id(payload.product_id)
        if product is None:
            raise ProductNotFoundError()
        # 已软删除/下架商品允许查看历史购物车，但不允许继续加购。
        if not product.is_active:
            raise ProductUnavailableError()

        existing = self.cart.get_by_user_product(user_id, payload.product_id)
        if existing is not None:
            return self._accumulate_quantity(existing, product, payload.quantity)

        try:
            item = self.cart.add(user_id, payload.product_id, payload.quantity)
            self.db.commit()
        except IntegrityError as exc:
            # 并发加购同一商品会触发 uq_cart_user_product 唯一约束；
            # 回滚后按“重复加购累加数量”语义重试一次，避免把并发冲突暴露为 500。
            self.db.rollback()
            existing = self.cart.get_by_user_product(user_id, payload.product_id)
            if existing is None:
                raise
            product = self.products.get_by_id(payload.product_id)
            if product is None:
                raise ProductNotFoundError() from exc
            return self._accumulate_quantity(existing, product, payload.quantity)

        self.db.refresh(item)
        logger.info("cart item added user_id=%s product_id=%s", user_id, payload.product_id)
        return self._to_item_read(item, product)

    def update_item(self, user_id: int, item_id: int, payload: CartItemUpdate) -> CartItemRead:
        row = self.cart.get_item_with_product(item_id, user_id)
        if row is None:
            # 不存在或属于其他用户都返回同一个 404，避免暴露他人资源是否存在（SEC-007）。
            raise CartItemNotFoundError()
        item, product = row
        self.cart.update_quantity(item, payload.quantity)
        self.db.commit()
        self.db.refresh(item)
        logger.info("cart item updated user_id=%s item_id=%s", user_id, item_id)
        return self._to_item_read(item, product)

    def delete_item(self, user_id: int, item_id: int) -> None:
        affected = self.cart.delete_item(item_id, user_id)
        if affected == 0:
            # 删除条件同时限定 id 与 user_id，越权删除同样返回 404。
            self.db.rollback()
            raise CartItemNotFoundError()
        self.db.commit()
        logger.info("cart item deleted user_id=%s item_id=%s", user_id, item_id)

    def clear_cart(self, user_id: int) -> None:
        # 无论购物车是否为空都返回成功，保证清空操作幂等（API-019）。
        self.cart.delete_all_for_user(user_id)
        self.db.commit()
        logger.info("cart cleared user_id=%s", user_id)

    def _accumulate_quantity(
        self,
        existing: CartItem,
        product: Product,
        added_quantity: int,
    ) -> CartItemRead:
        new_quantity = existing.quantity + added_quantity
        if new_quantity > MAX_CART_QUANTITY:
            # 累加后超过 99：返回 422 且保持原数量不变（API-016）。
            raise ValidationFailedError(
                details=[{"field": "quantity", "message": "累加后购物车数量不能超过 99"}]
            )
        self.cart.update_quantity(existing, new_quantity)
        self.db.commit()
        self.db.refresh(existing)
        logger.info(
            "cart item accumulated user_id=%s product_id=%s quantity=%s",
            existing.user_id,
            existing.product_id,
            existing.quantity,
        )
        return self._to_item_read(existing, product)

    def _to_item_read(self, item: CartItem, product: Product) -> CartItemRead:
        # 购物车返回当前商品名称/单价与整数分小计；available 表示当前是否可购买。
        return CartItemRead(
            id=item.id,
            product_id=item.product_id,
            product_name=product.name,
            unit_price_cents=product.price_cents,
            quantity=item.quantity,
            subtotal_cents=multiply_cents(product.price_cents, item.quantity),
            available=bool(product.is_active),
        )

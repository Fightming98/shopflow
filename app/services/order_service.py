"""订单业务逻辑：事务边界、库存一致性、状态机与数据隔离在 Service 层统一编排。"""

import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    CartEmptyError,
    InvalidOrderStatusError,
    OrderNotFoundError,
    ProductUnavailableError,
    StockInsufficientError,
)
from app.core.money import multiply_cents, sum_cents
from app.models.base import utc_now
from app.models.order import Order, OrderStatus
from app.repositories.cart_repository import CartRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.order import OrderCreate

logger = logging.getLogger(__name__)

# 订单号生成与数据库唯一冲突重试的最大尝试次数（ASM-018）。
MAX_ORDER_NO_ATTEMPTS = 5


@dataclass(frozen=True)
class _OrderLineSnapshot:
    """下单行快照：来自扣库存 RETURNING 的名称与单价，保证与库存变动同一时刻。"""

    product_id: int
    product_name: str
    unit_price_cents: int
    quantity: int
    subtotal_cents: int


def generate_order_no(now: datetime) -> str:
    """生成订单号：SF + UTC 时间 YYYYMMDDHHMMSS + 6 位随机数（DATABASE §3.5）。"""
    utc_time = now.astimezone(UTC) if now.tzinfo is not None else now.replace(tzinfo=UTC)
    random_suffix = secrets.randbelow(1_000_000)
    return f"SF{utc_time.strftime('%Y%m%d%H%M%S')}{random_suffix:06d}"


class OrderService:
    """订单创建、查询、取消与管理员状态流转；事务边界在本层。"""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.products = ProductRepository(db)
        self.cart = CartRepository(db)

    def create_order(self, user_id: int, payload: OrderCreate) -> Order:
        """以当前用户购物车下单；订单号唯一冲突时回滚整笔事务并重试。"""
        last_conflict: IntegrityError | None = None
        for attempt in range(1, MAX_ORDER_NO_ATTEMPTS + 1):
            try:
                return self._create_order_once(user_id, payload.shipping_address)
            except IntegrityError as exc:
                # 事务已在 _create_order_once 中回滚；只有订单号唯一约束冲突才重试整笔下单。
                self.db.rollback()
                last_conflict = exc
                if not self._is_order_no_conflict(exc):
                    raise
                logger.warning(
                    "order number conflict, retrying attempt=%s user_id=%s",
                    attempt,
                    user_id,
                )
        if last_conflict is not None:
            raise last_conflict
        # 循环至少执行一次，正常不会到达；保留显式异常避免返回 None。
        raise RuntimeError("订单创建失败")

    def list_user_orders(
        self,
        user_id: int,
        *,
        page: int,
        page_size: int,
        status: OrderStatus | None = None,
    ) -> tuple[list[tuple[Order, int]], int]:
        """分页查询当前用户订单，可按状态筛选；数据范围强制限定 user_id。"""
        status_value = status.value if status is not None else None
        return self.orders.list_for_user(
            user_id=user_id,
            status=status_value,
            page=page,
            page_size=page_size,
        )

    def get_order(self, user_id: int, order_id: int) -> Order:
        """查询当前用户订单详情（含快照明细）；不存在或不属于本人统一 404。"""
        order = self.orders.get_for_user(order_id, user_id)
        if order is None:
            raise OrderNotFoundError()
        return order

    def cancel_order(self, user_id: int, order_id: int) -> Order:
        """用户取消自己的 PENDING 订单并恢复库存（REQ-016）。

        通过带 user_id 与 status='PENDING' 条件的原子更新完成状态迁移：
        同一订单只有一次请求能更新成功（影响 1 行），因此库存只会恢复一次；
        重复/并发取消在第一步就失败，不会触达库存恢复逻辑。
        """
        now = utc_now()
        try:
            affected = self.orders.update_status_conditional(
                order_id,
                allowed_from=(OrderStatus.PENDING.value,),
                new_status=OrderStatus.CANCELLED.value,
                now=now,
                user_id=user_id,
                cancelled_at=now,
            )
            if affected == 0:
                # 先回滚释放可能持有的写事务，再区分“不存在/非本人”与“状态不允许”。
                self.db.rollback()
                existing = self.orders.get_for_user(order_id, user_id, with_items=False)
                if existing is None:
                    raise OrderNotFoundError()
                raise InvalidOrderStatusError()
            # 状态迁移成功后，在同一事务内按明细恢复库存；失败则由 except 整体回滚。
            self._restore_stock_for_order(order_id, now)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        cancelled = self.orders.get_for_user(order_id, user_id)
        if cancelled is None:
            raise RuntimeError("订单取消后读取失败")
        logger.info(
            "order cancelled order_id=%s order_no=%s user_id=%s",
            order_id,
            cancelled.order_no,
            user_id,
        )
        return cancelled

    def _restore_stock_for_order(self, order_id: int, now: datetime) -> None:
        """按订单明细数量逐项恢复库存；不检查商品 is_active，下架商品也要还库存。"""
        items = self.orders.list_items_by_order(order_id)
        for item in items:
            affected = self.products.restore_stock(item.product_id, item.quantity, now)
            if affected != 1:
                # 库存恢复失败必须抛异常让调用方回滚订单状态，不能留下“已取消未还库存”。
                raise RuntimeError(f"恢复商品 {item.product_id} 库存失败")

    def _create_order_once(self, user_id: int, shipping_address: str) -> Order:
        """单次下单事务：扣库存 → 写订单/明细 → 清空购物车，任一步失败整体回滚。"""
        # 按 product_id 升序读取购物车，固定多商品处理顺序，降低死锁风险。
        cart_items = self.cart.list_items_for_order(user_id)
        if not cart_items:
            raise CartEmptyError()

        now = utc_now()
        snapshots: list[_OrderLineSnapshot] = []
        try:
            for cart_item in cart_items:
                product_id = cart_item.product_id
                quantity = cart_item.quantity
                # 条件 UPDATE ... RETURNING：数据库原子完成“检查上架与库存 + 扣减 + 取快照”。
                deducted = self.products.deduct_stock(product_id, quantity, now)
                if deducted is None:
                    # 任一商品扣减失败：先回滚已扣减的前序商品库存，再判断失败原因。
                    self.db.rollback()
                    product = self.products.get_by_id(product_id)
                    if product is None or not product.is_active:
                        raise ProductUnavailableError(details=[{"product_id": product_id}])
                    raise StockInsufficientError(
                        details=[
                            {
                                "product_id": product_id,
                                "requested": quantity,
                                "available": product.stock,
                            }
                        ]
                    )
                product_name, unit_price_cents = deducted
                snapshots.append(
                    _OrderLineSnapshot(
                        product_id=product_id,
                        product_name=product_name,
                        unit_price_cents=unit_price_cents,
                        quantity=quantity,
                        subtotal_cents=multiply_cents(unit_price_cents, quantity),
                    )
                )

            # 金额全程使用整数分工具计算，总额严格等于各明细小计之和（BR-001）。
            total_amount_cents = sum_cents(snapshot.subtotal_cents for snapshot in snapshots)
            order_no = self._generate_unique_order_no(now)
            order = self.orders.add(
                order_no=order_no,
                user_id=user_id,
                status=OrderStatus.PENDING.value,
                total_amount_cents=total_amount_cents,
                shipping_address=shipping_address,
            )
            order_id = order.id
            for snapshot in snapshots:
                self.orders.add_item(
                    order_id=order_id,
                    product_id=snapshot.product_id,
                    product_name_snapshot=snapshot.product_name,
                    unit_price_cents_snapshot=snapshot.unit_price_cents,
                    quantity=snapshot.quantity,
                    subtotal_cents=snapshot.subtotal_cents,
                )
            # 购物车清理与库存扣减、订单写入处于同一事务，失败时一并回滚。
            self.cart.delete_all_for_user(user_id)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        logger.info(
            "order created order_id=%s order_no=%s user_id=%s total_amount_cents=%s",
            order_id,
            order_no,
            user_id,
            total_amount_cents,
        )
        created = self.orders.get_by_id(order_id)
        if created is None:
            raise RuntimeError("订单创建后读取失败")
        return created

    def _generate_unique_order_no(self, now: datetime) -> str:
        """生成候选订单号并预先避让已存在的编号，唯一性最终仍由数据库约束兜底。"""
        for _ in range(MAX_ORDER_NO_ATTEMPTS):
            candidate = generate_order_no(now)
            if not self.orders.order_no_exists(candidate):
                return candidate
        raise RuntimeError("无法生成唯一订单编号")

    @staticmethod
    def _is_order_no_conflict(exc: IntegrityError) -> bool:
        """判断 IntegrityError 是否由 orders.order_no 唯一约束冲突导致。"""
        original_message = str(getattr(exc, "orig", exc))
        return "orders.order_no" in original_message

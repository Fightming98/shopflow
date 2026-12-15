"""订单与订单明细数据访问；只 flush，不 commit（事务边界由 Service 控制）。"""

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.models.order import Order, OrderItem


class OrderRepository:
    """封装 orders / order_items 表的查询与写入。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(
        self,
        *,
        order_no: str,
        user_id: int,
        status: str,
        total_amount_cents: int,
        shipping_address: str,
    ) -> Order:
        """插入订单主记录并 flush 取得自增 id；唯一冲突由数据库约束抛出。"""
        order = Order(
            order_no=order_no,
            user_id=user_id,
            status=status,
            total_amount_cents=total_amount_cents,
            shipping_address=shipping_address,
        )
        self.db.add(order)
        self.db.flush()
        return order

    def add_item(
        self,
        *,
        order_id: int,
        product_id: int,
        product_name_snapshot: str,
        unit_price_cents_snapshot: int,
        quantity: int,
        subtotal_cents: int,
    ) -> OrderItem:
        """插入订单明细（含下单瞬间的名称与单价快照）。"""
        item = OrderItem(
            order_id=order_id,
            product_id=product_id,
            product_name_snapshot=product_name_snapshot,
            unit_price_cents_snapshot=unit_price_cents_snapshot,
            quantity=quantity,
            subtotal_cents=subtotal_cents,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def order_no_exists(self, order_no: str) -> bool:
        """检查订单编号是否已被占用，用于生成候选号时提前避让。"""
        stmt = select(Order.id).where(Order.order_no == order_no).limit(1)
        return self.db.scalar(stmt) is not None

    def _get_with_conditions(self, conditions: list[object], *, with_items: bool) -> Order | None:
        """按给定 WHERE 条件查询单个订单，按需预加载明细。"""
        stmt = select(Order).where(*conditions)
        if with_items:
            # 显式预加载明细，避免后续访问 order.items 触发额外查询（也兼容第 2 阶段异步化）。
            stmt = stmt.options(selectinload(Order.items))
        # populate_existing 确保长生命周期 Session 中已存在的同 id 对象整体刷新为最新值。
        stmt = stmt.execution_options(populate_existing=True)
        return self.db.scalar(stmt)

    def get_by_id(self, order_id: int, *, with_items: bool = True) -> Order | None:
        """按 id 查询订单（管理员/内部使用，不带用户归属条件）。"""
        return self._get_with_conditions([Order.id == order_id], with_items=with_items)

    def get_for_user(
        self,
        order_id: int,
        user_id: int,
        *,
        with_items: bool = True,
    ) -> Order | None:
        """按 id + user_id 查询订单；归属条件放在 WHERE，越权等价于不存在（SEC-007）。"""
        return self._get_with_conditions(
            [Order.id == order_id, Order.user_id == user_id],
            with_items=with_items,
        )

    def _list_with_item_counts(
        self,
        conditions: list[object],
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[Order, int]], int]:
        """按筛选条件分页查询订单，并用相关子查询一次取得每条订单的明细行数。"""
        total = int(self.db.scalar(select(func.count(Order.id)).where(*conditions)) or 0)
        item_count_subquery = (
            select(func.count(OrderItem.id))
            .where(OrderItem.order_id == Order.id)
            .correlate(Order)
            .scalar_subquery()
        )
        stmt = (
            select(Order, item_count_subquery.label("item_count"))
            .where(*conditions)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .execution_options(populate_existing=True)
        )
        rows = self.db.execute(stmt).all()
        return [(row[0], int(row[1])) for row in rows], total

    def list_for_user(
        self,
        *,
        user_id: int,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[Order, int]], int]:
        """分页查询当前用户订单；user_id 条件强制存在，支持按状态筛选（REQ-015/021）。"""
        conditions: list[object] = [Order.user_id == user_id]
        if status is not None:
            conditions.append(Order.status == status)
        return self._list_with_item_counts(conditions, page=page, page_size=page_size)

    def list_items_by_order(self, order_id: int) -> list[OrderItem]:
        """按 product_id 升序读取订单全部明细，供取消时按统一顺序恢复库存。"""
        stmt = (
            select(OrderItem)
            .where(OrderItem.order_id == order_id)
            .order_by(OrderItem.product_id.asc(), OrderItem.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def update_status_conditional(
        self,
        order_id: int,
        *,
        allowed_from: tuple[str, ...],
        new_status: str,
        now: datetime,
        user_id: int | None = None,
        cancelled_at: datetime | None = None,
    ) -> int:
        """带状态条件的原子更新，返回受影响行数（DATABASE §5.3/§5.4）。

        「状态判断 + 修改」在同一条 UPDATE 中完成，由数据库保证同一订单
        只会成功迁移一次，从而保证库存恢复等后续动作不重复执行。
        """
        values: dict[str, object] = {"status": new_status, "updated_at": now}
        if cancelled_at is not None:
            values["cancelled_at"] = cancelled_at
        # 用户取消必须同时带上 user_id 条件，防止越权操作他人订单（SEC-007）。
        conditions = [Order.id == order_id, Order.status.in_(allowed_from)]
        if user_id is not None:
            conditions.append(Order.user_id == user_id)
        stmt = (
            update(Order)
            .where(*conditions)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)

    def list_all(
        self,
        *,
        user_id: int | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[Order, int]], int]:
        """管理员分页查询全部订单，可按 user_id 与 status 筛选（REQ-018）。"""
        conditions: list[object] = []
        if user_id is not None:
            conditions.append(Order.user_id == user_id)
        if status is not None:
            conditions.append(Order.status == status)
        return self._list_with_item_counts(conditions, page=page, page_size=page_size)

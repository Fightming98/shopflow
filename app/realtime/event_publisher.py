"""订单事件发布抽象（ADR-016）。

第一阶段只提供 NoOp 实现：订单业务不依赖 Redis 即可独立运行；
第四阶段替换为 Redis Pub/Sub 实现时无需修改 OrderService 业务逻辑。
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class OrderStatusChangedEvent:
    """订单状态变更事件；只包含订单标识与状态信息，不含个人信息。"""

    order_id: int
    order_no: str
    from_status: str
    to_status: str
    occurred_at: datetime


class OrderEventPublisher(Protocol):
    """订单事件发布器接口：在数据库事务提交成功后调用。"""

    def publish_order_status_changed(self, event: OrderStatusChangedEvent) -> None: ...


class NoOpPublisher:
    """第一阶段空实现：不做任何外部发布，保证事务提交后的钩子可被调用。"""

    def publish_order_status_changed(self, event: OrderStatusChangedEvent) -> None:
        # 明确丢弃事件并返回 None；第四阶段替换为真实发布实现。
        del event
        return None

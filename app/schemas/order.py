"""订单请求与响应 Schema。"""

from pydantic import BaseModel, ConfigDict, Field

from app.models.order import OrderStatus
from app.schemas.common import UtcDateTime


class OrderCreate(BaseModel):
    """API-020 创建订单请求：以当前购物车全部商品下单，仅接收收货地址。"""

    model_config = ConfigDict(extra="forbid")

    shipping_address: str = Field(min_length=1, max_length=255)


class OrderItemRead(BaseModel):
    """订单明细响应：名称与单价来自下单时快照（BR-002），不使用商品当前数据。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    # ORM 字段名为 *_snapshot；API 契约输出 product_name / unit_price_cents。
    product_name: str = Field(validation_alias="product_name_snapshot")
    unit_price_cents: int = Field(validation_alias="unit_price_cents_snapshot")
    quantity: int
    subtotal_cents: int


class OrderRead(BaseModel):
    """订单详情响应（API-022）；管理员详情在子类中附加 user_id。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    status: OrderStatus
    total_amount_cents: int
    shipping_address: str
    items: list[OrderItemRead]
    created_at: UtcDateTime
    updated_at: UtcDateTime
    cancelled_at: UtcDateTime | None


class OrderListItem(BaseModel):
    """订单列表项（API-021）：不含明细，仅返回 item_count。"""

    id: int
    order_no: str
    status: OrderStatus
    total_amount_cents: int
    item_count: int
    created_at: UtcDateTime


class OrderListResponse(BaseModel):
    """API-021 我的订单分页列表响应。"""

    items: list[OrderListItem]
    total: int
    page: int
    page_size: int


class OrderStatusUpdateRequest(BaseModel):
    """API-025 管理员推进订单状态请求；目标状态必须是合法的订单状态枚举。"""

    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class AdminOrderListItem(OrderListItem):
    """管理员订单列表项（API-024）：在用户列表项基础上附加 user_id。"""

    user_id: int


class AdminOrderListResponse(BaseModel):
    """API-024 全部订单分页列表响应。"""

    items: list[AdminOrderListItem]
    total: int
    page: int
    page_size: int


class AdminOrderRead(OrderRead):
    """管理员订单详情（API-026）：在订单详情基础上附加 user_id。"""

    user_id: int

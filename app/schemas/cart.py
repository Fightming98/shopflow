"""购物车请求与响应 Schema。"""

from pydantic import BaseModel, ConfigDict, Field

# 与数据库 CHECK 约束（1–99）保持一致的上限，供累加校验复用。
MAX_CART_QUANTITY = 99


class CartItemAdd(BaseModel):
    """API-016 添加购物车请求；商品 ID 与数量均为严格整数。"""

    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(strict=True, gt=0)
    quantity: int = Field(strict=True, ge=1, le=MAX_CART_QUANTITY)


class CartItemUpdate(BaseModel):
    """API-017 修改购物车数量请求。"""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(strict=True, ge=1, le=MAX_CART_QUANTITY)


class CartItemRead(BaseModel):
    """购物车行：展示当前商品名称/价格，下单时才固化快照。"""

    id: int
    product_id: int
    product_name: str
    unit_price_cents: int
    quantity: int
    subtotal_cents: int
    available: bool


class CartRead(BaseModel):
    """API-015 查看购物车响应；合计只累计 available=true 的行。"""

    items: list[CartItemRead]
    total_quantity: int
    total_amount_cents: int

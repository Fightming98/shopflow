"""商品请求与响应 Schema。"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UtcDateTime


class ProductSort(StrEnum):
    """API-009 允许的排序方式。"""

    CREATED_DESC = "created_desc"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"


class ProductCreate(BaseModel):
    """API-011 创建商品请求；金额为严格整数分并必须 ≥ 1（BR-001）。"""

    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(strict=True, gt=0)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    # strict=True 使 19.9、"19900"、True 等非整数输入直接被拒绝为 422。
    price_cents: int = Field(strict=True, ge=1)
    stock: int = Field(default=0, strict=True, ge=0)


class ProductUpdate(BaseModel):
    """API-012 商品部分更新请求；不暴露 stock / is_active。"""

    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, strict=True, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    price_cents: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def reject_explicit_null_for_non_nullable_fields(self) -> "ProductUpdate":
        # 可选字段仅表示“可以省略”；category_id/name/price_cents 显式传 null 仍属非法。
        for field_name in ("category_id", "name", "price_cents"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} 不能为 null")
        return self


class StockAdjustRequest(BaseModel):
    """API-014 库存调整请求：delta 必须是非 0 整数，reason 仅用于日志。"""

    model_config = ConfigDict(extra="forbid")

    delta: int = Field(strict=True)
    reason: str | None = Field(default=None, max_length=100)

    @field_validator("delta")
    @classmethod
    def validate_delta_non_zero(cls, value: int) -> int:
        # 库存调整必须有实际增量，0 或浮点/布尔值都按 422 拒绝。
        if value == 0:
            raise ValueError("delta 不能为 0")
        return value


class ProductRead(BaseModel):
    """商品响应；字段与 API_SPEC §3 的 Product 结构一致（不输出 is_active）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    name: str
    description: str | None
    price_cents: int
    stock: int
    created_at: UtcDateTime
    updated_at: UtcDateTime


class ProductListResponse(BaseModel):
    """API-009 商品分页列表响应。"""

    items: list[ProductRead]
    total: int
    page: int
    page_size: int

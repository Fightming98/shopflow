"""商品分类请求与响应 Schema。"""

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    """API-006 / API-007 分类创建与整体更新请求。"""

    # 拒绝未定义字段，避免拼写错误被静默忽略。
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    sort_order: int = Field(default=0, strict=True)


class CategoryRead(BaseModel):
    """分类响应；字段与 API_SPEC §3 的 Category 结构一致。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    sort_order: int


class CategoryListResponse(BaseModel):
    """API-004 分类列表响应（不分页）。"""

    items: list[CategoryRead]

"""用户响应 Schema。"""

from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDateTime


class UserRead(BaseModel):
    """对外用户信息，不包含 password_hash 等内部字段。"""

    # 允许直接由 ORM User 转换为响应模型；字段白名单天然排除 password_hash。
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    nickname: str
    role: str
    created_at: UtcDateTime

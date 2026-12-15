"""当前用户接口（API-003）。"""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.user import UserRead

router = APIRouter(tags=["users"])


@router.get("/me", response_model=UserRead, summary="当前用户信息")
def read_current_user(current_user: User = Depends(get_current_user)) -> UserRead:
    """返回当前登录用户资料，不含密码哈希。"""
    # get_current_user 已完成签名校验、用户存在性与停用状态检查。
    return UserRead.model_validate(current_user)

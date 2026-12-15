"""注册与登录接口（API-001、API-002）。"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserRead
from app.services.auth_service import AuthService

# 路由器实例，所有路由都挂载在 /api/v1/auth 下。
router = APIRouter(tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="用户注册",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserRead:
    """创建普通用户账号，密码只以 Argon2id 哈希落库。"""
    # 注册接口固定创建 user，管理员只能通过命令行脚本创建（ASM-008）。
    user = AuthService(db).register(payload)  # 从左往右依次执行

    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenResponse, summary="用户登录")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """校验凭证并签发 30 分钟有效的 access token。"""
    # Service 负责凭证校验与 token 生成，路由层只组装 API 响应。
    token, expires_in = AuthService(db).login(payload)

    return TokenResponse(access_token=token, expires_in=expires_in)

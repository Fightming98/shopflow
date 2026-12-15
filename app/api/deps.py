"""FastAPI 认证与权限依赖。"""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AccountDisabledError,
    NotAuthenticatedError,
    PermissionDeniedError,
)
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository

# auto_error=False：缺少 token 时由我们抛出统一 AppError，而不是框架默认的 403。
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    
    """解析 Bearer token 并返回数据库中的当前用户。"""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise NotAuthenticatedError()

    # 解码只证明 token 合法；用户是否存在、是否停用仍以数据库当前状态为准。
    user_id = decode_access_token(credentials.credentials)
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise NotAuthenticatedError()
    if not user.is_active:
        raise AccountDisabledError()
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """仅允许 role=admin 的已登录用户访问。"""
    # 角色取数据库实时值，管理员被降权后旧 token 也会立即失去权限（SEC-006）。
    if current_user.role != UserRole.ADMIN.value:
        raise PermissionDeniedError()
    return current_user

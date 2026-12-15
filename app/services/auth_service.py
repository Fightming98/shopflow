"""认证业务逻辑。"""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    AccountDisabledError,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
)
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest

logger = logging.getLogger(__name__)


class AuthService:
    """注册与登录；事务边界在本层。"""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def register(self, payload: RegisterRequest) -> User:
        email = payload.email.lower()
        # 先做一次可读的重复检查；并发下最终仍依赖数据库唯一约束兜底。
        if self.users.get_by_email(email) is not None:
            raise EmailAlreadyExistsError()

        try:
            user = self.users.create(
                email=email,
                password_hash=hash_password(payload.password),
                nickname=payload.nickname,
                role=UserRole.USER.value,
            )
            self.db.commit()

        except IntegrityError as exc:
            # 两个请求同时通过上面的检查时，后提交者会触发唯一约束；回滚后映射为 409。
            self.db.rollback()
            if self.users.get_by_email(email) is not None:
                raise EmailAlreadyExistsError() from exc
            raise

        self.db.refresh(user)
        # 日志只记录用户 id，不记录邮箱、密码或哈希（SEC-010）。
        logger.info("user registered user_id=%s", user.id)
        return user

    def login(self, payload: LoginRequest) -> tuple[str, int]:
        user = self.users.get_by_email(payload.email.lower())
        
        # 用户不存在时仍校验一个假哈希，使两种失败路径的耗时尽量一致，降低账号枚举风险。
        stored_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
        password_matches = verify_password(payload.password, stored_hash)

        if user is None or not password_matches:
            # 邮箱不存在与密码错误共用同一错误，避免暴露账号是否存在（SEC-003）。
            raise InvalidCredentialsError()
        # 先验证凭证再判断停用，避免未持有正确密码的人探测账号状态。
        if not user.is_active:
            raise AccountDisabledError()

        token = create_access_token(user.id)
        expires_in = settings.access_token_expire_minutes * 60
        logger.info("user logged in user_id=%s", user.id)
        return token, expires_in

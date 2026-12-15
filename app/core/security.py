"""密码哈希与 JWT 编解码。

密码使用 pwdlib 推荐的 Argon2id；JWT 固定 HS256，密钥只来自配置。
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app.core.config import settings
from app.core.exceptions import NotAuthenticatedError, TokenExpiredError

_password_hasher = PasswordHash.recommended()

# 用户不存在时也执行一次哈希校验，降低通过响应时间枚举账号的可能。
DUMMY_PASSWORD_HASH = _password_hasher.hash("shopflow-dummy-password-2026")


def hash_password(password: str) -> str:
    """生成 Argon2id 密码哈希。"""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """校验密码；存储的哈希格式非法时按校验失败处理。"""
    try:
        return _password_hasher.verify(password, password_hash)
    except PwdlibError:
        # 哈希损坏或算法不识别属于数据异常，按凭证错误处理，避免 500 暴露细节。
        return False


def create_access_token(subject: int | str) -> str:
    """签发 HS256 access token，载荷仅包含 sub、iat、exp。"""
    issued_at = datetime.now(UTC)
    # 只放用户 id 与时间字段；角色每次查库，避免旧 token 保留过期权限。
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> int:
    """校验签名与 exp，返回用户 id；失败时抛出统一认证异常。"""
    try:
        # 显式指定唯一允许的算法，防止算法混淆攻击；exp/sub 为必需声明。
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        # 过期与非法分开返回，客户端可据此决定是否重新登录。
        raise TokenExpiredError() from exc
    except jwt.PyJWTError as exc:
        raise NotAuthenticatedError() from exc

    subject = payload.get("sub")
    try:
        # sub 统一存字符串，转换为内部整数 id；非数字视为非法凭证。
        return int(subject)
    except (TypeError, ValueError) as exc:
        raise NotAuthenticatedError() from exc

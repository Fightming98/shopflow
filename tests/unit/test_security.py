"""TEST-008：JWT 过期、篡改、错误密钥、缺少 sub 均校验失败。"""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.exceptions import NotAuthenticatedError, TokenExpiredError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def _encode(payload: dict[str, object]) -> str:
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


@pytest.mark.unit
def test_valid_token_returns_user_id() -> None:
    assert decode_access_token(create_access_token(42)) == 42


@pytest.mark.unit
def test_expired_token_is_rejected() -> None:
    # 手工构造 exp 已过期但签名合法的 token，验证解码层区分“过期”与“非法”。
    now = datetime.now(UTC)
    token = _encode(
        {
            "sub": "1",
            "iat": now - timedelta(minutes=31),
            "exp": now - timedelta(minutes=1),
        }
    )

    with pytest.raises(TokenExpiredError):
        decode_access_token(token)


@pytest.mark.unit
def test_tampered_token_is_rejected() -> None:
    with pytest.raises(NotAuthenticatedError):
        decode_access_token(create_access_token(1) + "tampered")


@pytest.mark.unit
def test_token_signed_with_wrong_key_is_rejected() -> None:
    # 用另一把密钥签名，模拟攻击者伪造 token；服务端验签必须失败。
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": "1",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        "a-different-secret-key-that-is-long-enough-for-hs256",
        algorithm="HS256",
    )

    with pytest.raises(NotAuthenticatedError):
        decode_access_token(token)


@pytest.mark.unit
def test_token_without_sub_is_rejected() -> None:
    now = datetime.now(UTC)
    token = _encode(
        {
            "iat": now,
            "exp": now + timedelta(minutes=5),
        }
    )

    with pytest.raises(NotAuthenticatedError):
        decode_access_token(token)


@pytest.mark.unit
def test_password_hash_is_argon2id_and_verifiable() -> None:
    password = "Passw0rd123"
    password_hash = hash_password(password)

    assert password_hash.startswith("$argon2id$")
    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("WrongPass1", password_hash)
    assert not verify_password(password, "invalid-hash")

"""TEST-009/010：当前用户信息与 token 校验。"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.models.user import User


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _expired_token(user_id: int) -> str:
    # 生成签名正确但 exp 已过期的 token，用于验证 API 层的 TOKEN_EXPIRED 映射。
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now - timedelta(minutes=31),
            "exp": now - timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


@pytest.mark.api
def test_me_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.api
def test_me_with_invalid_token_returns_401(client: TestClient) -> None:
    response = client.get(
        "/api/v1/users/me",
        headers=_auth_header("not-a-valid-token"),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.api
def test_me_with_expired_token_returns_401(
    client: TestClient,
    user: User,
) -> None:
    response = client.get(
        "/api/v1/users/me",
        headers=_auth_header(_expired_token(user.id)),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


@pytest.mark.api
def test_me_returns_current_user_without_password_hash(
    client: TestClient,
    user: User,
    user_token: str,
) -> None:
    response = client.get(
        "/api/v1/users/me",
        headers=_auth_header(user_token),
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"id", "email", "nickname", "role", "created_at"}
    assert body["id"] == user.id
    assert body["email"] == user.email
    assert body["nickname"] == user.nickname
    assert body["role"] == "user"
    assert body["created_at"].endswith("Z")
    assert "password_hash" not in body


@pytest.mark.api
def test_disabled_user_token_is_rejected(
    client: TestClient,
    make_user: Callable[..., User],
) -> None:
    # token 本身合法，但数据库中的用户已停用，每次请求查库应拒绝。
    disabled = make_user(
        email="token-disabled@example.com",
        is_active=False,
    )
    response = client.get(
        "/api/v1/users/me",
        headers=_auth_header(create_access_token(disabled.id)),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCOUNT_DISABLED"

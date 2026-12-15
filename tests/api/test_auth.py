"""TEST-001/002/003/005/006/007：注册与登录。"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.core.security import decode_access_token
from app.models.user import User


def _register_payload(**overrides: str) -> dict[str, str]:
    payload = {
        "email": "alice@example.com",
        "password": "Passw0rd123",
        "nickname": "小王",
    }
    payload.update(overrides)
    return payload


@pytest.mark.api
def test_register_success_returns_user(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="Alice@Example.COM"),
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "email", "nickname", "role", "created_at"}
    assert isinstance(body["id"], int)
    assert body["email"] == "alice@example.com"
    assert body["nickname"] == "小王"
    assert body["role"] == "user"
    assert body["created_at"].endswith("Z")


@pytest.mark.api
def test_register_duplicate_email_is_case_insensitive(client: TestClient) -> None:
    # 第二次注册使用不同大小写，仍应命中同一条邮箱唯一约束。
    first = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="Alice@Example.COM"),
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="alice@example.com"),
    )

    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


@pytest.mark.api
@pytest.mark.parametrize(
    ("payload", "invalid_field"),
    [
        (_register_payload(email="not-an-email"), "email"),
        (_register_payload(email="weak1@example.com", password="short1A"), "password"),
        (
            _register_payload(email="weak2@example.com", password="passwordonly"),
            "password",
        ),
        (_register_payload(email="weak3@example.com", password="12345678"), "password"),
        (_register_payload(email="weak4@example.com", nickname="   "), "nickname"),
    ],
)
def test_register_validation_errors(
    client: TestClient,
    payload: dict[str, str],
    invalid_field: str,
) -> None:
    response = client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(item["field"] == invalid_field for item in error["details"])


@pytest.mark.api
def test_login_success_returns_token(client: TestClient) -> None:
    registered = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="Login@Example.COM"),
    )
    assert registered.status_code == 201
    user_id = registered.json()["id"]

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "Passw0rd123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    assert decode_access_token(body["access_token"]) == user_id


@pytest.mark.api
def test_login_failures_are_indistinguishable(
    client: TestClient,
    make_user: Callable[..., User],
) -> None:
    make_user(email="known@example.com", password="Passw0rd123")

    wrong_password = client.post(
        "/api/v1/auth/login",
        json={"email": "known@example.com", "password": "WrongPass1"},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "Passw0rd123"},
    )

    # 两种失败必须返回完全相同的响应，防止通过错误差异枚举已注册邮箱。
    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.api
def test_disabled_account_cannot_login(
    client: TestClient,
    make_user: Callable[..., User],
) -> None:
    make_user(
        email="disabled@example.com",
        password="Passw0rd123",
        is_active=False,
    )

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@example.com", "password": "Passw0rd123"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCOUNT_DISABLED"

"""TEST-059：统一错误响应格式，500 不泄露堆栈。"""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import BaseModel, Field

from app.core.exceptions import (
    EmailAlreadyExistsError,
    NotAuthenticatedError,
    PermissionDeniedError,
)
from app.main import create_app
from app.models.user import User


class _QuantityPayload(BaseModel):
    quantity: int = Field(ge=1)


@pytest.fixture()
def probe_client() -> Iterator[TestClient]:
    """构造带有各类异常触发路由的独立应用。"""
    # 复用真实应用的全局处理器，只额外挂载用于触发指定错误的路由。
    probe: FastAPI = create_app()

    @probe.get("/probe/unauthorized")
    def unauthorized() -> None:
        raise NotAuthenticatedError()

    @probe.get("/probe/forbidden")
    def forbidden() -> None:
        raise PermissionDeniedError()

    @probe.get("/probe/conflict")
    def conflict() -> None:
        raise EmailAlreadyExistsError()

    @probe.post("/probe/validation")
    def validation(payload: _QuantityPayload) -> _QuantityPayload:
        return payload

    @probe.get("/probe/internal-error")
    def internal_error() -> None:
        raise RuntimeError("stack-marker-should-not-leak")

    with TestClient(probe, raise_server_exceptions=False) as test_client:
        yield test_client


def _assert_error(response: Response, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == code
    assert isinstance(error["message"], str)
    assert error["message"]
    return error


@pytest.mark.api
def test_error_401_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/unauthorized"), 401, "NOT_AUTHENTICATED")


@pytest.mark.api
def test_error_403_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/forbidden"), 403, "PERMISSION_DENIED")


@pytest.mark.api
def test_error_404_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/does-not-exist"), 404, "NOT_FOUND")


@pytest.mark.api
def test_error_409_has_unified_shape(probe_client: TestClient) -> None:
    _assert_error(probe_client.get("/probe/conflict"), 409, "EMAIL_ALREADY_EXISTS")


@pytest.mark.api
def test_error_422_has_field_details(probe_client: TestClient) -> None:
    error = _assert_error(
        probe_client.post("/probe/validation", json={"quantity": 0}),
        422,
        "VALIDATION_ERROR",
    )
    assert isinstance(error["details"], list)
    assert error["details"][0]["field"] == "quantity"
    assert isinstance(error["details"][0]["message"], str)


@pytest.mark.api
def test_error_500_hides_stack_trace(probe_client: TestClient) -> None:
    # 路由故意抛出带标记的异常；响应只能有通用文案，标记与堆栈不得出现。
    response = probe_client.get("/probe/internal-error")
    _assert_error(response, 500, "INTERNAL_ERROR")

    assert "stack-marker-should-not-leak" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text


@pytest.mark.api
def test_register_validation_error_uses_unified_format(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "weak", "nickname": ""},
    )

    error = _assert_error(response, 422, "VALIDATION_ERROR")
    assert isinstance(error["details"], list)


@pytest.mark.api
def test_duplicate_email_uses_unified_format(client: TestClient) -> None:
    payload = {
        "email": "duplicate@example.com",
        "password": "Passw0rd123",
        "nickname": "重复邮箱",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201

    _assert_error(
        client.post("/api/v1/auth/register", json=payload),
        409,
        "EMAIL_ALREADY_EXISTS",
    )


@pytest.mark.api
def test_missing_token_uses_unified_format(client: TestClient) -> None:
    _assert_error(
        client.get("/api/v1/users/me"),
        401,
        "NOT_AUTHENTICATED",
    )


@pytest.mark.api
def test_disabled_account_uses_unified_format(
    client: TestClient,
    make_user: Callable[..., User],
) -> None:
    make_user(
        email="disabled-errors@example.com",
        password="Passw0rd123",
        is_active=False,
    )

    _assert_error(
        client.post(
            "/api/v1/auth/login",
            json={"email": "disabled-errors@example.com", "password": "Passw0rd123"},
        ),
        403,
        "ACCOUNT_DISABLED",
    )

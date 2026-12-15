"""TEST-061：日志不包含密码、token、password_hash 等敏感值。

本文件在 TASK-102 验证请求日志中间件；TASK-105 补充真实注册/登录场景。
"""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models.user import User


@pytest.mark.integration
def test_request_logs_exclude_request_body_and_authorization(
    caplog: pytest.LogCaptureFixture,
) -> None:
    probe: FastAPI = create_app()

    @probe.post("/probe/sensitive")
    def sensitive(_payload: dict[str, str]) -> dict[str, bool]:
        return {"ok": True}

    caplog.set_level(logging.DEBUG)
    with TestClient(probe) as test_client:
        response = test_client.post(
            "/probe/sensitive",
            json={"password": "PlainTextPassword123"},
            headers={"Authorization": "Bearer secret-token-value-123"},
        )

    assert response.status_code == 200
    assert "PlainTextPassword123" not in caplog.text
    assert "secret-token-value-123" not in caplog.text


@pytest.mark.integration
def test_auth_logs_exclude_password_token_and_hash(
    client: TestClient,
    db_session: Session,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # 捕获注册、登录、/users/me 全流程日志，逐一确认敏感值未出现。
    caplog.set_level(logging.DEBUG)
    email = "logging@example.com"
    password = "LoggingSecret123"

    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "nickname": "日志测试"},
    )
    assert register.status_code == 201

    user = db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    password_hash = user.password_hash

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200

    logs = caplog.text
    assert password not in logs
    assert token not in logs
    assert password_hash not in logs

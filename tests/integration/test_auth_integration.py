"""TEST-004：数据库中的密码为 Argon2id 哈希，不等于明文且可校验。"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import EmailAlreadyExistsError
from app.core.security import verify_password
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService


@pytest.mark.integration
def test_password_is_stored_as_argon2id_hash(
    client: TestClient,
    db_session: Session,
) -> None:
    password = "Passw0rd123"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hash@example.com",
            "password": password,
            "nickname": "哈希测试",
        },
    )
    assert response.status_code == 201

    # 直接查库确认落库的是 Argon2id 哈希，而不是明文或可逆加密。
    user = db_session.scalar(select(User).where(User.email == "hash@example.com"))
    assert user is not None
    assert user.password_hash != password
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(password, user.password_hash)
    assert not verify_password("WrongPass1", user.password_hash)


@pytest.mark.integration
def test_register_maps_concurrent_duplicate_to_email_exists(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    existing = User(
        email="race@example.com",
        password_hash="not-used",
        nickname="并发重复",
    )
    db_session.add(existing)
    db_session.commit()

    # 模拟并发竞态：预检查时看不到记录，写入时触发唯一约束，回滚后复查到已有用户。
    service = AuthService(db_session)
    lookups = iter([None, existing])
    monkeypatch.setattr(service.users, "get_by_email", lambda _email: next(lookups))

    def raise_integrity_error(**_kwargs: str) -> User:
        raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))

    monkeypatch.setattr(service.users, "create", raise_integrity_error)
    payload = RegisterRequest(
        email="race@example.com",
        password="Passw0rd123",
        nickname="并发重复",
    )

    with pytest.raises(EmailAlreadyExistsError):
        service.register(payload)

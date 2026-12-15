"""TEST-011：require_admin 权限依赖。

第 1 周尚未实现 API-006~008、011~014、024~026 等管理员接口；
本测试验证这些接口将统一使用的 require_admin 依赖：普通用户 403、
管理员放行、未登录 401。接口级参数化覆盖在对应 TASK（第 2–3 周）补齐。
"""

from collections.abc import Iterator

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.exceptions import register_exception_handlers
from app.db.session import get_db
from app.models.user import User


@pytest.fixture()
def admin_probe_client(db_session: Session) -> Iterator[TestClient]:
    # 用一个只包含 require_admin 依赖的最小应用，隔离验证权限逻辑本身。
    probe = FastAPI()
    register_exception_handlers(probe)

    @probe.get("/probe/admin")
    def admin_only(current_user: User = Depends(require_admin)) -> dict[str, int]:
        return {"id": current_user.id}

    def override_get_db() -> Iterator[Session]:
        yield db_session

    probe.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(probe) as test_client:
            yield test_client
    finally:
        probe.dependency_overrides.clear()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.api
def test_anonymous_is_rejected(admin_probe_client: TestClient) -> None:
    response = admin_probe_client.get("/probe/admin")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.api
def test_regular_user_gets_403(
    admin_probe_client: TestClient,
    user_token: str,
) -> None:
    response = admin_probe_client.get(
        "/probe/admin",
        headers=_auth_header(user_token),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.api
def test_admin_is_allowed(
    admin_probe_client: TestClient,
    admin: User,
    admin_token: str,
) -> None:
    response = admin_probe_client.get(
        "/probe/admin",
        headers=_auth_header(admin_token),
    )

    assert response.status_code == 200
    assert response.json() == {"id": admin.id}

"""验证 create_admin 脚本创建管理员、哈希密码并拒绝重复账号。"""

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.user import User, UserRole
from app.scripts import create_admin


@pytest.mark.integration
def test_create_admin_script_creates_admin_and_rejects_duplicate(
    db_engine: Engine,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 把脚本的 Session 工厂重定向到测试引擎，避免写入开发数据库。
    def session_factory() -> Session:
        return Session(bind=db_engine)

    monkeypatch.setattr(create_admin, "SessionLocal", session_factory)
    # 替换交互式输入，自动化覆盖“创建成功”与“重复拒绝”两条路径。
    monkeypatch.setattr(create_admin, "_read_password", lambda: "AdminPass123")

    answers = iter(["admin-script@example.com", "管理员"])
    monkeypatch.setattr(create_admin, "_read_line", lambda _label: next(answers))

    assert create_admin.main() == 0
    assert "管理员创建成功" in capsys.readouterr().out

    answers = iter(["admin-script@example.com", "管理员"])
    assert create_admin.main() == 1
    assert "邮箱已存在" in capsys.readouterr().err

    users = db_session.scalars(select(User).where(User.email == "admin-script@example.com")).all()
    assert len(users) == 1
    admin = users[0]
    assert admin.role == UserRole.ADMIN.value
    assert admin.password_hash != "AdminPass123"
    assert verify_password("AdminPass123", admin.password_hash)

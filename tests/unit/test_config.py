"""TEST-087：JWT 密钥缺失或过短时应用拒绝启动。"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.unit
def test_settings_accept_valid_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    # 清除测试进程中的环境变量，并通过 _env_file=None 隔离项目根目录的 .env。
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    configured = Settings(
        _env_file=None,
        database_url="sqlite://",
        jwt_secret_key="x" * 32,
    )
    assert configured.jwt_algorithm == "HS256"
    assert configured.access_token_expire_minutes == 30


@pytest.mark.unit
def test_settings_reject_missing_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite://")


@pytest.mark.unit
def test_settings_reject_short_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "too-short")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite://")


@pytest.mark.unit
@pytest.mark.parametrize("secret", [None, "too-short"])
def test_app_startup_rejects_invalid_secret(tmp_path: Path, secret: str | None) -> None:
    # 构造干净的子进程环境：移除密钥与数据库配置，并在临时目录中启动以避开项目 .env。
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() not in {"JWT_SECRET_KEY", "DATABASE_URL"}
    }
    env["DATABASE_URL"] = "sqlite://"
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    if secret is not None:
        env["JWT_SECRET_KEY"] = secret

    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode != 0
    assert "jwt_secret_key" in result.stderr.lower()

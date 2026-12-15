"""应用配置：统一从环境变量与未提交的 .env 文件读取。"""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """ShopFlow 全局配置。

    敏感配置（尤其是 JWT_SECRET_KEY）只能来自环境变量或本地 .env；
    缺少 JWT_SECRET_KEY 或长度不足 32 字符时，实例化即失败，应用拒绝启动。
    """

    # 环境变量优先于.env
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,  # 匹配字段名时不区分大小写
        extra="ignore",  # 忽略未声明键，便于后续阶段在.env新增变量而不阻断启动
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "ShopFlow"
    app_version: str = "1.0.0"

    # 数据库地址必填；阶段 1 使用 SQLite 文件。
    database_url: str = Field(min_length=1)
    # JWT 密钥只允许来自环境变量/.env，长度不足 32 字符时拒绝启动（SEC-005）。
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)

    # 逗号分隔的 CORS 白名单；为空表示不启用跨域中间件。
    cors_origins: str = ""
    log_level: str = "INFO"
    cache_enabled: bool = False
    realtime_enabled: bool = False
    redis_url: str | None = None
    instance_id: str = "app"

    @property
    def cors_origin_list(self) -> list[str]:
        """把逗号分隔的 CORS 白名单转换为列表。"""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


# 模块级单例：导入时立即校验配置，缺少密钥会直接阻断应用启动。
settings = Settings()

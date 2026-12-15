"""通用 Schema 与时间序列化工具。"""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, PlainSerializer


def _serialize_utc_datetime(value: datetime) -> str:
    """把数据库中的 UTC 时间输出为带 Z 的 ISO 8601 字符串。"""
    # SQLite 读出的 datetime 可能不带时区，此时按 UTC 解释，避免被误当作本地时间。
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


# 所有对外时间字段统一使用该类型，保证响应始终是带 Z 的 UTC 字符串。
UtcDateTime = Annotated[
    datetime,
    PlainSerializer(_serialize_utc_datetime, return_type=str, when_used="json"),
]


class HealthResponse(BaseModel):
    """API-028 健康检查响应。"""

    status: str
    version: str

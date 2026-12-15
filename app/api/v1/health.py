"""健康检查接口（API-028）。"""

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="健康检查")
def health_check() -> HealthResponse:
    """返回服务状态与版本。"""
    # 健康检查不访问数据库，保证存活探针不被业务依赖阻塞（API-028）。
    return HealthResponse(status="ok", version=settings.app_version)

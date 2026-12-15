"""ShopFlow FastAPI 应用入口。"""

# import debugpy
# try:
#     # debugpy监听本地 9501 端口
#     debugpy.listen(("localhost", 9999))
#     print("Waiting for debugger attach")
#     debugpy.wait_for_client()
# except Exception as e:
#     print(f"[DEBUG] debugpy启动失败: {e}")

# 日志、类型注解、生命周期装饰器
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

# Web 框架与跨域中间件
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 路由汇总、配置对象、统一错误、请求日志
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.db.session import engine

logger = logging.getLogger(__name__)  # 每个模块用自己的名字建 logger


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    """应用生命周期：配置日志并记录启动/停止事件。"""
    # 在应用开始处理请求前完成日志初始化，避免模块导入阶段产生未配置日志。
    configure_logging()
    logger.info(
        "application started env=%s version=%s",
        settings.app_env,
        settings.app_version,
    )

    try:
        yield  # 应用正常运行期间停在这里
    finally:
        # 无论前面是否报错、也无论应用是正常退出还是异常崩溃，这里必定执行
        engine.dispose()  # 关闭连接池中的所有物理连接；之后 Engine 仍可用，会重新建池
        logger.info("application stopped")


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用。"""
    # 生产环境关闭 /docs、/redoc 与 OpenAPI，减少内部接口暴露（SEC-016）。
    docs_enabled = settings.app_env != "production"

    # 创建 FastAPI 实例
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,  # 把上面定义的生命周期挂上去
    )

    # 仅当配置了白名单时才启用 CORS，避免生产环境默认放开跨域（SEC-013）。
    if settings.cors_origin_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    # 请求日志中间件最后添加，位于最外层，可记录其他中间件处理后的最终状态码。
    application.add_middleware(RequestLoggingMiddleware)

    # 全局异常处理器必须早于路由注册，保证所有接口使用统一错误结构。
    register_exception_handlers(application)
    application.include_router(api_router)
    return application


# 供 uvicorn 以 app.main:app 导入的模块级实例。
app = create_app()

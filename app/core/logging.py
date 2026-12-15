"""统一日志配置与请求日志中间件。

日志只记录请求方法、路径、状态码与耗时，不记录请求体、Authorization、
密码、JWT 或 password_hash（SEC-010）。
"""

import logging
import sys
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

# 设置日志统一格式
_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
# 创建日志记录器
logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """配置根日志记录器；重复调用不会叠加 handler。"""
    # 从 logging 模块中提取对应的级别常量
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()  # 不传参就是根 logger

    # uvicorn/pytest 可能已经安装 handler，只在没有 handler 时初始化，避免重复输出。
    if not root.handlers:
        logging.basicConfig(level=level, format=_LOG_FORMAT, stream=sys.stdout)
    else:
        root.setLevel(level)


class RequestLoggingMiddleware:
    """记录每个 HTTP 请求的方法、路径、状态码与耗时。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # 只读取请求元信息；请求体、Authorization 与查询参数一律不记录（SEC-010）。
        method = scope.get("method", "")
        path = scope.get("path", "")
        status_code = 500
        started_at = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            # 从响应起始消息中取真实状态码，便于记录 4xx/5xx。
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            # 将请求转发给下一个中间件或最终的路由处理器，
            # 但把发送通道替换成自定义的 send_wrapper，以便读取最终响应状态码。
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # 堆栈由全局异常处理器记录；这里只记录失败请求的元信息。
            duration_ms = (time.perf_counter() - started_at) * 1000
            logger.error(
                "request failed method=%s path=%s duration_ms=%.2f",
                method,
                path,
                duration_ms,
            )
            raise

        duration_ms = (time.perf_counter() - started_at) * 1000
        logger.info(
            "request method=%s path=%s status=%d duration_ms=%.2f",
            method,
            path,
            status_code,
            duration_ms,
        )

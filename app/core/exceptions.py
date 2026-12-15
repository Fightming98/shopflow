"""业务异常与全局异常处理器。

所有错误响应遵循 API_SPEC.md 的统一结构：
{"error": {"code": "...", "message": "...", "details": [...]}}
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)  # 用自己的模块名命名日志记录器


class AppError(Exception):
    """业务异常基类；子类通过类属性定义 HTTP 状态码与稳定错误码。"""

    # 类属性让业务层只关心“抛哪种错误”，HTTP 映射集中在这里维护。
    status_code = 400
    code = "BAD_REQUEST"
    default_message = "请求无法处理"

    def __init__(self, message: str | None = None, details: Any = None) -> None:
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


# 以下异常与 API_SPEC 的稳定错误码一一对应，业务层只抛这些类型。
class NotAuthenticatedError(AppError):
    status_code = 401
    code = "NOT_AUTHENTICATED"
    default_message = "未认证或凭证无效"


class TokenExpiredError(AppError):
    status_code = 401
    code = "TOKEN_EXPIRED"
    default_message = "登录已过期，请重新登录"


class InvalidCredentialsError(AppError):
    status_code = 401
    code = "INVALID_CREDENTIALS"
    default_message = "邮箱或密码错误"


class AccountDisabledError(AppError):
    status_code = 403
    code = "ACCOUNT_DISABLED"
    default_message = "账号已停用"


class PermissionDeniedError(AppError):
    status_code = 403
    code = "PERMISSION_DENIED"
    default_message = "权限不足"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "资源不存在"


class EmailAlreadyExistsError(AppError):
    status_code = 409
    code = "EMAIL_ALREADY_EXISTS"
    default_message = "该邮箱已注册"


class CategoryNotFoundError(AppError):
    status_code = 404
    code = "CATEGORY_NOT_FOUND"
    default_message = "商品分类不存在"


class CategoryNameExistsError(AppError):
    status_code = 409
    code = "CATEGORY_NAME_EXISTS"
    default_message = "分类名称已存在"


class CategoryHasProductsError(AppError):
    status_code = 409
    code = "CATEGORY_HAS_PRODUCTS"
    default_message = "分类下仍有商品，无法删除"


class ProductNotFoundError(AppError):
    status_code = 404
    code = "PRODUCT_NOT_FOUND"
    default_message = "商品不存在"


class ValidationFailedError(AppError):
    """Service 层业务校验失败；结构与请求校验错误一致（422 VALIDATION_ERROR）。"""

    status_code = 422
    code = "VALIDATION_ERROR"
    default_message = "请求参数校验失败"


class StockInsufficientError(AppError):
    status_code = 409
    code = "STOCK_INSUFFICIENT"
    default_message = "商品库存不足"


class ProductUnavailableError(AppError):
    status_code = 409
    code = "PRODUCT_UNAVAILABLE"
    default_message = "商品已下架，无法购买"


class CartItemNotFoundError(AppError):
    status_code = 404
    code = "CART_ITEM_NOT_FOUND"
    default_message = "购物车商品不存在"


class CartEmptyError(AppError):
    status_code = 409
    code = "CART_EMPTY"
    default_message = "购物车为空，无法创建订单"


class OrderNotFoundError(AppError):
    status_code = 404
    code = "ORDER_NOT_FOUND"
    default_message = "订单不存在"


class InvalidOrderStatusError(AppError):
    status_code = 409
    code = "INVALID_ORDER_STATUS"
    default_message = "当前订单状态不允许该操作"


def _error_content(code: str, message: str, details: Any = None) -> dict[str, Any]:
    """组装统一错误响应体；details 仅在存在时输出。"""
    # 所有处理器共用此函数，避免各接口出现字段拼写或层级不一致。
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


async def _app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    # 4xx 属于预期业务结果，不记录堆栈；5xx 才需要排查。
    if exc.status_code >= 500:
        logger.error(
            "application error code=%s path=%s",
            exc.code,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_content(exc.code, exc.message, exc.details),
    )


async def _validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details: list[dict[str, str]] = []
    for error in exc.errors():
        # 去掉 body/query 等来源前缀，前端只关心字段路径，例如 "password"。
        location = [str(part) for part in error["loc"]]
        if location and location[0] in {"body", "query", "path", "header", "cookie"}:
            location = location[1:]
        details.append(
            {
                "field": ".".join(location) or "body",
                "message": error["msg"],
            }
        )
    logger.info("request validation failed path=%s", request.url.path)
    return JSONResponse(
        status_code=422,
        content=_error_content("VALIDATION_ERROR", "请求参数校验失败", details),
    )


# 框架层 HTTPException（如路由不存在、方法不允许）没有业务 code，这里统一映射。
_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "请求无法处理"),
    401: ("NOT_AUTHENTICATED", "未认证或凭证无效"),
    403: ("PERMISSION_DENIED", "权限不足"),
    404: ("NOT_FOUND", "资源不存在"),
    405: ("METHOD_NOT_ALLOWED", "请求方法不允许"),
    409: ("CONFLICT", "请求与当前资源状态冲突"),
}


async def _http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code >= 500:
        logger.error(
            "http error status=%d path=%s",
            exc.status_code,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_content("INTERNAL_ERROR", "服务器内部错误"),
            headers=exc.headers,
        )
    code, message = _HTTP_ERRORS.get(exc.status_code, ("HTTP_ERROR", "请求处理失败"))
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_content(code, message),
        headers=exc.headers,
    )


async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # 堆栈只写入服务端日志；响应固定为通用文案，不泄露内部实现（SEC-012）。
    logger.error(
        "unhandled exception path=%s",
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content=_error_content("INTERNAL_ERROR", "服务器内部错误"),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """注册全部全局异常处理器。"""
    # 注册顺序不影响匹配：Starlette 按异常类型的 MRO 选择最具体的处理器。
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unhandled_exception_handler)

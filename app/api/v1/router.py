"""API v1 路由汇总。"""

from fastapi import APIRouter

from app.api.v1 import admin, auth, cart, categories, health, orders, products, users

# 所有对外接口统一挂在 /api/v1 下，避免各模块重复书写前缀。
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(health.router)
api_router.include_router(auth.router, prefix="/auth")
api_router.include_router(users.router, prefix="/users")
api_router.include_router(categories.router)
api_router.include_router(products.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(admin.router)

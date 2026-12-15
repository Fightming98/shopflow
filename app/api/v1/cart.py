"""购物车接口（API-015 ~ API-019），仅限当前登录用户本人数据。"""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.cart import CartItemAdd, CartItemRead, CartItemUpdate, CartRead
from app.services.cart_service import CartService

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartRead, summary="查看购物车")
def get_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartRead:
    """只返回 JWT 对应用户自己的购物车，不接受客户端传入 user_id。"""
    # 数据范围唯一来源是认证依赖解析出的数据库用户 id。
    return CartService(db).get_cart(current_user.id)


@router.post(
    "/items",
    response_model=CartItemRead,
    status_code=status.HTTP_201_CREATED,
    summary="添加购物车商品",
)
def add_cart_item(
    payload: CartItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartItemRead:
    """添加商品；已存在同一商品时累加数量，累加后不得超过 99。"""
    return CartService(db).add_item(current_user.id, payload)


@router.patch("/items/{item_id}", response_model=CartItemRead, summary="修改购物车数量")
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartItemRead:
    """只能修改属于自己的购物车项；他人或不存在的项统一 404。"""
    return CartService(db).update_item(current_user.id, item_id, payload)


@router.delete(
    "/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除购物车项",
)
def delete_cart_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """只能删除属于自己的购物车项；他人或不存在的项统一 404。"""
    CartService(db).delete_item(current_user.id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="清空购物车")
def clear_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """清空当前用户购物车；空车重复调用也返回 204（幂等）。"""
    CartService(db).clear_cart(current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

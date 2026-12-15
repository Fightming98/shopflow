"""用户订单接口（API-020 ~ API-023），数据范围始终为当前登录用户本人。"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.order import OrderStatus
from app.models.user import User
from app.schemas.order import OrderCreate, OrderListItem, OrderListResponse, OrderRead
from app.services.order_service import OrderService

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post(
    "",
    response_model=OrderRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建订单",
)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderRead:
    """以当前用户购物车创建订单；库存扣减、订单写入与清空购物车同一事务。"""
    # 用户 id 只来自 JWT 解析出的当前用户，不接受客户端传入。
    order = OrderService(db).create_order(current_user.id, payload)
    return OrderRead.model_validate(order)


@router.get("", response_model=OrderListResponse, summary="我的订单列表")
def list_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderListResponse:
    """只查询当前用户本人的订单，支持分页与状态筛选。"""
    rows, total = OrderService(db).list_user_orders(
        current_user.id,
        page=page,
        page_size=page_size,
        status=status_filter,
    )
    items = [
        OrderListItem(
            id=order.id,
            order_no=order.order_no,
            status=OrderStatus(order.status),
            total_amount_cents=order.total_amount_cents,
            item_count=item_count,
            created_at=order.created_at,
        )
        for order, item_count in rows
    ]
    return OrderListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{order_id}", response_model=OrderRead, summary="订单详情")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderRead:
    """只能查看自己的订单；他人订单按不存在返回 404（SEC-007）。"""
    order = OrderService(db).get_order(current_user.id, order_id)
    return OrderRead.model_validate(order)


@router.post("/{order_id}/cancel", response_model=OrderRead, summary="取消订单")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderRead:
    """仅 PENDING 订单可取消；成功后恢复库存，重复取消返回 409。"""
    order = OrderService(db).cancel_order(current_user.id, order_id)
    return OrderRead.model_validate(order)

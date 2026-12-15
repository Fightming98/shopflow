"""管理员专属接口（API-014、API-024 ~ API-026），统一要求 admin 角色。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.schemas.order import (
    AdminOrderListItem,
    AdminOrderListResponse,
    AdminOrderRead,
    OrderStatusUpdateRequest,
)
from app.schemas.product import ProductRead, StockAdjustRequest
from app.services.order_service import OrderService
from app.services.product_service import ProductService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.patch(
    "/products/{product_id}/stock",
    response_model=ProductRead,
    summary="调整库存",
)
def adjust_product_stock(
    product_id: int,
    payload: StockAdjustRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
) -> ProductRead:
    """管理员按增量调整库存，调整后不得为负。"""
    product = ProductService(db).adjust_stock(
        product_id,
        payload,
        admin_id=current_admin.id,
    )
    return ProductRead.model_validate(product)


def _to_admin_order_list_item(order: Order, item_count: int) -> AdminOrderListItem:
    """把订单 ORM 与明细计数组装为管理员列表项响应。"""
    return AdminOrderListItem(
        id=order.id,
        order_no=order.order_no,
        status=OrderStatus(order.status),
        total_amount_cents=order.total_amount_cents,
        item_count=item_count,
        user_id=order.user_id,
        created_at=order.created_at,
    )


@router.get("/orders", response_model=AdminOrderListResponse, summary="全部订单列表")
def list_all_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    user_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminOrderListResponse:
    """管理员查看全部用户订单，支持分页、状态与用户筛选。"""
    rows, total = OrderService(db).list_all_orders(
        page=page,
        page_size=page_size,
        status=status_filter,
        user_id=user_id,
    )
    return AdminOrderListResponse(
        items=[_to_admin_order_list_item(order, item_count) for order, item_count in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/orders/{order_id}/status",
    response_model=AdminOrderRead,
    summary="推进订单状态",
)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
) -> AdminOrderRead:
    """管理员按状态机推进订单状态；目标为 CANCELLED 时恢复库存。"""
    order = OrderService(db).update_order_status(
        order_id,
        payload.status,
        admin_id=current_admin.id,
    )
    return AdminOrderRead.model_validate(order)


@router.get("/orders/{order_id}", response_model=AdminOrderRead, summary="订单详情（管理员）")
def get_order_detail(
    order_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminOrderRead:
    """管理员查看任意订单详情，包含下单时商品名称/单价快照。"""
    order = OrderService(db).get_order_for_admin(order_id)
    return AdminOrderRead.model_validate(order)

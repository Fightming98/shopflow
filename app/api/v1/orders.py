"""用户订单接口（API-020 ~ API-023），数据范围始终为当前登录用户本人。"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.order import OrderCreate, OrderRead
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

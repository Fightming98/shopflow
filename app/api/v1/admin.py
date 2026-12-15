"""管理员专属接口（API-014 库存调整；后续周次在此追加订单管理接口）。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.product import ProductRead, StockAdjustRequest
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

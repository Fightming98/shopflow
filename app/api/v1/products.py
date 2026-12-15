"""商品查询与管理接口（API-009 ~ API-013）。"""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductRead,
    ProductSort,
    ProductUpdate,
)
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=ProductListResponse, summary="商品列表")
def list_products(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category_id: int | None = Query(default=None, gt=0),
    keyword: str | None = Query(default=None, max_length=50),
    min_price_cents: int | None = Query(default=None, ge=0),
    max_price_cents: int | None = Query(default=None, ge=0),
    sort: ProductSort = Query(default=ProductSort.CREATED_DESC),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    """公开商品列表：仅返回上架商品，支持分页、筛选与排序。"""
    products, total = ProductService(db).list_products(
        page=page,
        page_size=page_size,
        category_id=category_id,
        keyword=keyword,
        min_price_cents=min_price_cents,
        max_price_cents=max_price_cents,
        sort=sort.value,
    )
    return ProductListResponse(
        items=[ProductRead.model_validate(product) for product in products],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{product_id}", response_model=ProductRead, summary="商品详情")
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductRead:
    """公开返回上架商品详情；已下架/软删除商品按不存在处理。"""
    product = ProductService(db).get_product(product_id)
    return ProductRead.model_validate(product)


@router.post(
    "",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建商品",
)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ProductRead:
    """管理员创建商品；分类必须存在，金额只接受严格整数分。"""
    product = ProductService(db).create_product(payload)
    return ProductRead.model_validate(product)


@router.patch("/{product_id}", response_model=ProductRead, summary="修改商品")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ProductRead:
    """管理员部分更新商品；不能通过本接口修改库存。"""
    product = ProductService(db).update_product(product_id, payload)
    return ProductRead.model_validate(product)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除商品（软删除）",
)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Response:
    """管理员软删除商品：置 is_active=false，不物理删除。"""
    ProductService(db).delete_product(product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

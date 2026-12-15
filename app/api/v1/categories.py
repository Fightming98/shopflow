"""商品分类接口（API-004 ~ API-008）。"""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryListResponse, CategoryRead
from app.services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=CategoryListResponse, summary="分类列表")
def list_categories(db: Session = Depends(get_db)) -> CategoryListResponse:
    """公开返回全部分类，按 sort_order、id 排序。"""
    categories = CategoryService(db).list_categories()
    return CategoryListResponse(
        items=[CategoryRead.model_validate(category) for category in categories]
    )


@router.get("/{category_id}", response_model=CategoryRead, summary="分类详情")
def get_category(category_id: int, db: Session = Depends(get_db)) -> CategoryRead:
    """公开返回单个分类详情。"""
    category = CategoryService(db).get_category(category_id)
    return CategoryRead.model_validate(category)


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建分类",
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> CategoryRead:
    """管理员创建分类；名称重复返回 409。"""
    category = CategoryService(db).create_category(payload)
    return CategoryRead.model_validate(category)


@router.put("/{category_id}", response_model=CategoryRead, summary="更新分类")
def update_category(
    category_id: int,
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> CategoryRead:
    """管理员整体更新分类。"""
    category = CategoryService(db).update_category(category_id, payload)
    return CategoryRead.model_validate(category)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除分类",
)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Response:
    """管理员删除无关联商品的分类；含商品返回 409。"""
    CategoryService(db).delete_category(category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

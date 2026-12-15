"""商品数据访问。"""

from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.product import Product

# 排序白名单：键与 API_SPEC 的 sort 参数一致，值为确定性排序子句（id 兜底）。
_SORT_CLAUSES: dict[str, tuple[Any, ...]] = {
    "created_desc": (Product.created_at.desc(), Product.id.desc()),
    "price_asc": (Product.price_cents.asc(), Product.id.asc()),
    "price_desc": (Product.price_cents.desc(), Product.id.desc()),
}


def escape_like(value: str) -> str:
    """转义 LIKE 通配符，使 % 与 _ 按字面量匹配（SEC-009）。"""
    # 必须先转义反斜杠本身，再转义 % 和 _，否则会破坏转义序列。
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ProductRepository:
    """封装 products 表的查询与写入；只 flush，不 commit。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _active_filters(
        self,
        *,
        category_id: int | None = None,
        keyword: str | None = None,
        min_price_cents: int | None = None,
        max_price_cents: int | None = None,
    ) -> list[Any]:
        """构造“仅上架商品 + 可选筛选条件”的 WHERE 子句列表。"""
        conditions: list[Any] = [Product.is_active.is_(True)]
        if category_id is not None:
            conditions.append(Product.category_id == category_id)
        if keyword:
            # 参数化表达式配合 ESCAPE，用户输入只作为字面量参与匹配。
            pattern = f"%{escape_like(keyword)}%"
            conditions.append(Product.name.ilike(pattern, escape="\\"))
        if min_price_cents is not None:
            conditions.append(Product.price_cents >= min_price_cents)
        if max_price_cents is not None:
            conditions.append(Product.price_cents <= max_price_cents)
        return conditions

    def list_active(
        self,
        *,
        page: int,
        page_size: int,
        category_id: int | None,
        keyword: str | None,
        min_price_cents: int | None,
        max_price_cents: int | None,
        sort: str,
    ) -> tuple[list[Product], int]:
        """分页查询上架商品，返回 (当前页商品, 满足条件的总数)。"""
        conditions = self._active_filters(
            category_id=category_id,
            keyword=keyword,
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
        )

        # 只做两次查询（COUNT + 分页数据），不加载关系，避免 N+1。
        total = int(self.db.scalar(select(func.count(Product.id)).where(*conditions)) or 0)
        order_clauses = _SORT_CLAUSES.get(sort, _SORT_CLAUSES["created_desc"])
        stmt = (
            select(Product)
            .where(*conditions)
            .order_by(*order_clauses)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def get_active_by_id(self, product_id: int) -> Product | None:
        """只查找上架商品；已软删除商品对外等同于不存在。"""
        stmt = select(Product).where(Product.id == product_id, Product.is_active.is_(True))
        return self.db.scalar(stmt)

    def get_by_id(self, product_id: int) -> Product | None:
        """按 id 查找任意状态的商品，供库存调整失败原因判定等内部逻辑使用。"""
        return self.db.get(Product, product_id)

    def create(
        self,
        *,
        category_id: int,
        name: str,
        description: str | None,
        price_cents: int,
        stock: int,
    ) -> Product:
        product = Product(
            category_id=category_id,
            name=name,
            description=description,
            price_cents=price_cents,
            stock=stock,
        )
        self.db.add(product)
        self.db.flush()
        return product

    def update(self, product: Product, updates: dict[str, Any]) -> Product:
        # updates 来自已通过 ProductUpdate 校验的字段白名单，不包含 stock/is_active。
        for field_name, value in updates.items():
            setattr(product, field_name, value)
        self.db.flush()
        return product

    def soft_delete(self, product: Product) -> Product:
        """软删除：仅置 is_active=false，保留行以维持订单/购物车外键引用（ADR-017）。"""
        product.is_active = False
        self.db.flush()
        return product

    def deduct_stock(
        self,
        product_id: int,
        quantity: int,
        now: datetime,
    ) -> tuple[str, int] | None:
        """下单条件扣减库存，成功返回更新瞬间的 (名称, 单价分)，失败返回 None。

        WHERE 同时校验商品上架且库存充足，判断与扣减由数据库原子完成，
        防止并发「先读后写」造成超卖（REQ-014）；RETURNING 取到的名称
        与单价即数据库实际扣减瞬间的值，避免读价与扣库存之间被改价。
        """
        stmt = (
            update(Product)
            .where(
                Product.id == product_id,
                Product.is_active.is_(True),
                Product.stock >= quantity,
            )
            .values(stock=Product.stock - quantity, updated_at=now)
            .returning(Product.name, Product.price_cents)
            .execution_options(synchronize_session=False)
        )
        row = self.db.execute(stmt).first()
        if row is None:
            return None
        return str(row[0]), int(row[1])

    def restore_stock(self, product_id: int, quantity: int, now: datetime) -> int:
        """取消订单时恢复库存，返回受影响行数；不检查 is_active（下架商品也要还库存）。"""
        stmt = (
            update(Product)
            .where(Product.id == product_id)
            .values(stock=Product.stock + quantity, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)

    def adjust_stock(self, product_id: int, delta: int, now: datetime) -> int:
        """条件更新库存，返回受影响行数（DATABASE §5.5）。

        把「库存不得为负」和「修改库存」放在同一条原子 UPDATE 中，
        避免先读后写在并发下丢失更新或产生负库存；
        is_active=true 条件同时阻止对已软删除商品调整库存。
        """
        stmt = (
            update(Product)
            .where(
                Product.id == product_id,
                Product.is_active.is_(True),
                Product.stock + delta >= 0,
            )
            .values(stock=Product.stock + delta, updated_at=now)
            # 条件更新直接作用于数据库，不同步会话中可能存在的旧对象。
            .execution_options(synchronize_session=False)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)

"""pytest 公共 fixture。"""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.category import Category
from app.models.product import Product
from app.models.user import User, UserRole


@pytest.fixture()
def db_engine() -> Iterator[Engine]:
    """每个测试使用独立内存 SQLite，启用外键并共享同一连接。"""
    # 内存库默认每个连接独立；StaticPool 复用同一连接，保证 Session 与请求看到同一份数据。
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # 每个测试独立建表；测试结束后随内存库一起释放，不污染开发数据库。
    Base.metadata.create_all(test_engine)
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Iterator[Session]:
    """绑定到测试 Engine 的 Session，测试之间互不共享。"""
    testing_session_local = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def make_product(db_session: Session) -> Callable[..., Product]:
    """创建分类与商品的工厂，金额一律整数分。"""
    sequence = {"value": 0}

    def factory(
        *,
        name: str = "测试商品",
        price_cents: int = 1000,
        stock: int = 10,
        category_name: str | None = None,
        is_active: bool = True,
    ) -> Product:
        # 自动生成唯一分类名，避免多个商品 fixture 触发分类唯一约束。
        sequence["value"] += 1
        category = Category(
            name=category_name or f"测试分类{sequence['value']}",
            description=None,
            sort_order=0,
        )
        db_session.add(category)
        db_session.flush()
        product = Product(
            category_id=category.id,
            name=name,
            description=None,
            price_cents=price_cents,
            stock=stock,
            is_active=is_active,
        )
        db_session.add(product)
        db_session.commit()
        db_session.refresh(product)
        return product

    return factory


@pytest.fixture()
def make_user(db_session: Session) -> Callable[..., User]:
    """创建用户的工厂，密码使用真实 Argon2id 哈希。"""

    def factory(
        *,
        email: str = "user@example.com",
        password: str = "Passw0rd123",
        nickname: str = "测试用户",
        role: str = UserRole.USER.value,
        is_active: bool = True,
    ) -> User:
        # 使用真实 Argon2id 哈希，保证登录与认证测试覆盖实际校验路径。
        user = User(
            email=email.lower(),
            password_hash=hash_password(password),
            nickname=nickname,
            role=role,
            is_active=is_active,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return factory


@pytest.fixture()
def user(make_user: Callable[..., User]) -> User:
    return make_user(email="user@example.com")


@pytest.fixture()
def admin(make_user: Callable[..., User]) -> User:
    return make_user(email="admin@example.com", role=UserRole.ADMIN.value)


@pytest.fixture()
def user_token(user: User) -> str:
    return create_access_token(user.id)


@pytest.fixture()
def admin_token(admin: User) -> str:
    return create_access_token(admin.id)


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    """返回注入测试 Session 的客户端，不修改业务代码。"""

    # 仅通过依赖覆盖注入测试 Session，不修改任何业务代码。
    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)

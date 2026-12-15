"""用户数据访问。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole


class UserRepository:
    """封装 users 表的查询与写入；只 flush，不 commit。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_email(self, email: str) -> User | None:
        # 使用 ORM 表达式参数化查询，调用方已负责把邮箱转为小写。
        return self.db.scalar(select(User).where(User.email == email))

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def create(
        self,
        *,
        email: str,
        password_hash: str,
        nickname: str,
        role: str = UserRole.USER.value,
    ) -> User:
        
        user = User(
            email=email,
            password_hash=password_hash,
            nickname=nickname,
            role=role,
        )

        self.db.add(user)

        # 只 flush 拿到自增 id；是否提交由 Service 的事务边界决定。
        self.db.flush()
        return user

"""命令行创建管理员账号（ASM-008）。

使用方式：
    python -m app.scripts.create_admin

密码通过 getpass 输入，不进入命令行历史；邮箱与密码校验复用注册 Schema。
"""

import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest


def _read_line(label: str) -> str:
    try:
        return input(label).strip()
    except (EOFError, KeyboardInterrupt) as exc:
        print("\n已取消。", file=sys.stderr)
        raise SystemExit(1) from exc


def _read_password() -> str:
    # 使用 getpass 而不是命令行参数/环境变量，避免密码进入 shell 历史或进程列表。
    try:
        password = getpass.getpass("管理员密码（输入时不回显）: ")
        confirmation = getpass.getpass("再次输入管理员密码: ")
    except (EOFError, KeyboardInterrupt) as exc:
        print("\n已取消。", file=sys.stderr)
        raise SystemExit(1) from exc

    if password != confirmation:
        print("两次输入的密码不一致。", file=sys.stderr)
        raise SystemExit(1)
    return password


def _print_validation_error(exc: ValidationError) -> None:
    print("输入不合法：", file=sys.stderr)
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"]) or "参数"
        print(f"- {field}: {error['msg']}", file=sys.stderr)


def main() -> int:
    email = _read_line("管理员邮箱: ")
    nickname = _read_line("管理员昵称: ") or "管理员"
    password = _read_password()

    # 复用注册 Schema，确保管理员与普通用户使用同一套邮箱/密码/昵称规则。
    try:
        payload = RegisterRequest(email=email, password=password, nickname=nickname)
    except ValidationError as exc:
        _print_validation_error(exc)
        return 1

    db = SessionLocal()
    try:
        users = UserRepository(db)
        # 脚本不允许覆盖已有账号，避免把普通用户意外提升为管理员。
        if users.get_by_email(payload.email.lower()) is not None:
            print("创建失败：该邮箱已存在，不能重复创建账号。", file=sys.stderr)
            return 1

        user = users.create(
            email=payload.email.lower(),
            password_hash=hash_password(payload.password),
            nickname=payload.nickname,
            role=UserRole.ADMIN.value,
        )
        db.commit()
        print(f"管理员创建成功：id={user.id} email={user.email}")
        return 0
    except IntegrityError:
        # 并发或预检查遗漏时，数据库唯一约束仍是最后防线。
        db.rollback()
        print("创建失败：邮箱已存在。", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - 命令行需要输出清晰错误
        db.rollback()
        print(f"创建失败：{exc}", file=sys.stderr)
        return 1
    finally:
        # 无论成功失败都关闭 Session，避免脚本退出时遗留数据库连接。
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

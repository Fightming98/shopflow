"""ShopFlow E2E 测试专用后端启动脚本。

职责：
1. 强制使用独立的 SQLite 测试数据库（frontend/tests/e2e/.tmp/e2e_shopflow.db），
   每次运行前重建，绝不触碰本地开发/生产数据库 shopflow.db；
2. 执行 Alembic 迁移并写入确定性的测试账号、分类与商品数据；
3. 在 127.0.0.1:8000 启动真实的 FastAPI 应用，供前端 Playwright 用例访问。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

E2E_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = E2E_DIR.parents[1]
REPO_ROOT = E2E_DIR.parents[2]
TMP_DIR = E2E_DIR / ".tmp"
DB_PATH = TMP_DIR / "e2e_shopflow.db"

# 以仓库根目录作为工作目录并加入模块搜索路径，确保可导入 app 包与读取 .env
os.chdir(REPO_ROOT)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# 必须在导入 app.core.config 之前设置环境变量，覆盖 .env 中的开发库配置
TMP_DIR.mkdir(parents=True, exist_ok=True)
for suffix in ("", "-wal", "-shm", "-journal"):
    db_file = Path(f"{DB_PATH}{suffix}")
    if db_file.exists():
        db_file.unlink()

REL_DB_PATH = DB_PATH.relative_to(REPO_ROOT).as_posix()
os.environ["DATABASE_URL"] = f"sqlite:///./{REL_DB_PATH}"
# 测试专用 JWT 密钥，仅用于本地 E2E，不读取也不泄露任何真实密钥
os.environ["JWT_SECRET_KEY"] = "e2e-test-only-secret-key-0123456789abcdef"
os.environ["APP_ENV"] = "development"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["CACHE_ENABLED"] = "false"
os.environ["REALTIME_ENABLED"] = "false"
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("PYTHONUTF8", "1")

from app.core.config import settings  # noqa: E402

# 双重校验：确保配置确实指向 E2E 测试库，避免误连业务数据库
assert "e2e_shopflow.db" in settings.database_url, settings.database_url

from alembic import command  # noqa: E402
from alembic.config import Config as AlembicConfig  # noqa: E402

alembic_cfg = AlembicConfig(str(REPO_ROOT / "alembic.ini"))
alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
command.upgrade(alembic_cfg, "head")

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Category, Product, User  # noqa: E402


def seed_data() -> None:
    """写入 E2E 用例需要的确定性基础数据（不含订单，订单由用例通过 API/UI 创建）。"""
    db = SessionLocal()
    try:
        admin = User(
            email="admin.e2e@shopflow-demo.com",
            password_hash=hash_password("AdminE2e123"),
            nickname="E2E管理员",
            role="admin",
            is_active=True,
        )
        normal_user = User(
            email="user.e2e@shopflow-demo.com",
            password_hash=hash_password("UserE2e123"),
            nickname="E2E用户",
            role="user",
            is_active=True,
        )
        db.add_all([admin, normal_user])
        db.flush()

        digital = Category(name="E2E数码", description="E2E 数码商品分类", sort_order=1)
        life = Category(name="E2E生活", description="E2E 生活商品分类", sort_order=2)
        db.add_all([digital, life])
        db.flush()

        products = [
            Product(
                category_id=digital.id,
                name="E2E 蓝牙耳机",
                description="主动降噪蓝牙耳机，用于 E2E 购物流程测试",
                price_cents=19900,
                stock=50,
                is_active=True,
            ),
            Product(
                category_id=life.id,
                name="E2E 精品咖啡豆",
                description="中深烘焙精品咖啡豆，用于 E2E 测试",
                price_cents=6800,
                stock=80,
                is_active=True,
            ),
            Product(
                category_id=digital.id,
                name="E2E 机械键盘",
                description="热插拔机械键盘，库存较低用于展示库存紧张",
                price_cents=29900,
                stock=5,
                is_active=True,
            ),
            Product(
                category_id=life.id,
                name="E2E 缺货商品",
                description="库存为 0，用于测试不可购买状态",
                price_cents=5000,
                stock=0,
                is_active=True,
            ),
            Product(
                category_id=life.id,
                name="E2E 已下架商品",
                description="已软删除商品，仅用于购物车不可购买状态测试",
                price_cents=4900,
                stock=40,
                is_active=False,
            ),
        ]
        db.add_all(products)
        db.commit()
        print(
            f"[e2e-backend] 测试数据库已初始化：{REL_DB_PATH}，"
            f"用户 2 个（管理员+普通用户），分类 2 个，商品 {len(products)} 个",
            flush=True,
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_data()
    import uvicorn

    print("[e2e-backend] 启动 FastAPI：http://127.0.0.1:8000", flush=True)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="warning")

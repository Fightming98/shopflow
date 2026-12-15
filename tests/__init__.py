"""测试包：在导入 app 之前固定测试环境变量，避免读取开发环境配置。"""

import os

# 必须在任何 app 模块导入前完成设置，否则 Settings 会读取开发环境的 .env。
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./shopflow.db"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-0123456789abcdef0123456789abcdef"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"

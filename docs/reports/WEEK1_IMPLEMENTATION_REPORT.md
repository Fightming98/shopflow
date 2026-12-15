# ShopFlow 第 1 周实施报告

- 实施日期：2026-12-07
- 运行环境：Conda `shopflow`，Python 3.12.16
- 范围：TASK-102 ~ TASK-105（TASK-101 为既有环境基线）

## 1. 开发任务完成情况

| TASK     | 任务内容        | 状态               | 关联 TEST          | 验收结果                                                   |
| -------- | --------------- | ------------------ | ------------------ | ---------------------------------------------------------- |
| TASK-101 | 环境与 Git 检查 | 已有基础，完成验证 | —                  | Python 3.12.16；`pip check` 通过；已建立基线提交           |
| TASK-102 | 项目骨架与配置  | 完成               | TEST-059/060/061/087 | 通过（TEST-059 的 API-009/020 用例顺延，见 §8）             |
| TASK-103 | 测试基础设施    | 完成               | —                  | Ruff/pytest 可运行；测试使用独立内存 SQLite 且启用外键      |
| TASK-104 | ORM 与 Alembic  | 完成               | TEST-062/063/064    | 通过                                                       |
| TASK-105 | 用户认证与权限  | 完成               | TEST-001~011        | TEST-001~010 通过；TEST-011 依赖级通过，接口级顺延，见 §8   |

## 2. 项目文件变更记录

### 新增

| 文件 / 目录 | 功能 |
| ----------- | ---- |
| `app/main.py` | FastAPI 应用入口、生命周期、中间件与路由注册 |
| `app/core/config.py` | Settings、环境变量/.env 加载、JWT 密钥长度校验 |
| `app/core/logging.py` | 统一日志配置与请求日志中间件 |
| `app/core/exceptions.py` | `AppError` 子类与全局异常处理器 |
| `app/core/security.py` | Argon2id 密码哈希、HS256 JWT 编解码 |
| `app/db/base.py`、`app/db/session.py` | DeclarativeBase、命名约定、Engine、Session、`get_db` |
| `app/models/*.py` | `users`、`categories`、`products`、`cart_items`、`orders`、`order_items` |
| `app/schemas/*.py` | 通用时间序列化、健康检查、认证与用户 Schema |
| `app/repositories/user_repository.py` | 用户查询与写入（只 flush） |
| `app/services/auth_service.py` | 注册、登录、事务边界与业务异常 |
| `app/api/deps.py` | `get_current_user`、`require_admin` |
| `app/api/v1/*.py` | v1 路由汇总、健康检查、注册/登录、当前用户 |
| `app/scripts/create_admin.py` | 命令行创建管理员 |
| `alembic.ini`、`alembic/` | Alembic 配置、同步 env、初始迁移 `5c9118055a8d` |
| `tests/`（13 个测试文件） | 单元、集成、API 测试与公共 fixture |
| `.gitignore`、`.env.example`、`ruff.toml`、`pytest.ini` | 工程基础配置 |
| `docs/reports/WEEK1_IMPLEMENTATION_REPORT.md` | 本报告 |

### 修改

| 文件 | 变更 |
| ---- | ---- |
| `app/api/v1/router.py` | 挂载 auth/users 路由 |
| `tests/conftest.py` | 逐步加入测试引擎、Session 覆盖、`make_product`、`make_user`、token fixtures |
| `tests/api/test_errors.py`、`tests/integration/test_logging.py` | 补充真实认证接口的错误格式与日志脱敏测试 |
| `ruff.toml` | 增加 first-party 导入配置 |

### 目录结构变化

新增 `app/core`、`app/db`、`app/models`、`app/schemas`、`app/repositories`、`app/services`、`app/api/v1`、`app/scripts`、`alembic/versions`、`tests/{unit,integration,api,e2e}`、`docs/reports`。

本地 `.env`、`shopflow.db`、`tmp/` 均由 `.gitignore` 排除，未提交。

## 3. 数据库验收情况

### 6 张核心表

| 表 | 唯一约束 | 外键 | CHECK |
| -- | -------- | ---- | ----- |
| `users` | `email` | — | `role IN ('user','admin')` |
| `categories` | `name` | — | — |
| `products` | — | `category_id → categories.id` RESTRICT | `price_cents > 0`、`stock >= 0` |
| `cart_items` | `(user_id, product_id)` | `user_id → users.id` CASCADE；`product_id → products.id` RESTRICT | `quantity BETWEEN 1 AND 99` |
| `orders` | `order_no` | `user_id → users.id` RESTRICT | 状态枚举、`total_amount_cents >= 0` |
| `order_items` | — | `order_id → orders.id` CASCADE；`product_id → products.id` RESTRICT | 单价 > 0、数量 > 0、小计 = 单价 × 数量 |

索引：`ix_products_category_active`、`ix_products_name`、`ix_orders_user_created`、`ix_orders_status_created`、`ix_order_items_order`、`ix_order_items_product`。订单索引按 DATABASE.md 使用 `created_at DESC`；SQLite autogenerate 无法反射表达式索引，已在迁移中人工补齐。

### 迁移验证

- 迁移版本：`5c9118055a8d (head)`
- `alembic upgrade head`：通过
- `alembic current`：`5c9118055a8d (head)`
- `alembic downgrade -1`：通过
- 再次 `alembic upgrade head`：通过
- 数据库包含 6 张业务表 + `alembic_version`
- TEST-062/063/064：通过（迁移建表/回退、CHECK 约束、外键约束）

## 4. API 验收情况

| 接口 / 行为 | 验证结果 |
| ----------- | -------- |
| `GET /api/v1/health` | 200 `{"status":"ok","version":"1.0.0"}`（实际启动 uvicorn `--reload` 验证） |
| `POST /api/v1/auth/register` | 201 返回用户；邮箱转小写；不含 `password_hash` |
| 重复邮箱（大小写变体） | 409 `EMAIL_ALREADY_EXISTS` |
| 非法邮箱 / 弱密码 / 空昵称 | 422 `VALIDATION_ERROR`，`details` 含字段错误 |
| `POST /api/v1/auth/login` | 200，`token_type=bearer`，`expires_in=1800` |
| 密码错误 / 邮箱不存在 | 均返回 401 `INVALID_CREDENTIALS`，响应体一致 |
| 停用账号登录 | 403 `ACCOUNT_DISABLED` |
| `GET /api/v1/users/me` | 200 返回当前用户，不含 `password_hash` |
| 无 token / 无效 token | 401 `NOT_AUTHENTICATED`；过期 token 为 401 `TOKEN_EXPIRED` |
| `require_admin` | 匿名 401；普通用户 403 `PERMISSION_DENIED`；管理员放行 |
| `create_admin` | 创建管理员成功；密码为 Argon2id；重复邮箱拒绝创建；已有集成测试覆盖 |

## 5. 自动化测试统计

真实运行命令：

```bash
python -m pytest --cov=app --cov-report=term-missing
```

| 项 | 数值 |
| -- | ---- |
| 测试总数 | 62 |
| 通过 | 62 |
| 失败 | 0 |
| 跳过 | 0 |
| 整体行覆盖率 | 91%（563 条语句，49 条未覆盖） |
| `app/services/` 覆盖率 | 98%（41 条语句，1 条未覆盖） |

仅有一条来自第三方 Starlette/anyio 的 `DeprecationWarning`，不影响验收。

## 6. 代码质量检查

| 检查 | 结果 |
| ---- | ---- |
| `python --version` | Python 3.12.16 |
| `python -m pip check` | `No broken requirements found.` |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | 55 files already formatted |
| `python -m pytest` | 62 passed |
| `alembic upgrade/current/downgrade/upgrade` | 均通过 |
| `uvicorn app.main:app --reload` + `/api/v1/health` | 200，响应符合 API-028 |

## 7. Git 提交记录

| TASK | Commit | 提交信息 |
| ---- | ------ | -------- |
| TASK-101 | `1db7f82` | chore: TASK-101 记录项目环境、依赖与工程文档基线 |
| TASK-102 | `684b2a0` | feat: TASK-102 搭建项目骨架、配置、日志、异常处理与健康检查 |
| TASK-103 | `82f272e` | test: TASK-103 建立数据库 Session 基础设施与隔离的内存 SQLite 测试库 |
| TASK-104 | `1717bc5` | feat: TASK-104 实现 6 张核心表的 ORM 模型、约束索引与 Alembic 初始迁移 |
| TASK-105 | `60d3df8` | feat: TASK-105 实现用户注册登录、JWT 认证、角色权限与管理员创建脚本 |

按 ROADMAP 要求，本周未创建 `v0.1.0` 标签。

## 8. 未完成事项与风险

### 文档范围冲突（非实现缺陷）

1. **TEST-011** 要求普通用户访问 API-006~008、011~014、024~026 全部返回 403，但这些管理员接口属于第 2–3 周 TASK-201/202/203/304。本周按禁止超前开发要求未实现这些接口，只验证所有管理员接口统一依赖的 `require_admin`：匿名 401、普通用户 403、管理员放行。接口级参数化覆盖需在对应周补齐。
2. **TEST-059** 引用 API-009/API-020（第 2–3 周接口）。本周已用现有注册/登录/用户接口及受控测试路由验证 401/403/404/409/422/500 的统一格式与 500 不泄露堆栈；API-009/020 的具体用例随接口实现补测。

上述两项来自 TESTING.md 将后续周接口的测试编号归入 TASK-102/TASK-105，与 ROADMAP 的周次划分不一致。未通过删除测试、降低断言或伪造结果规避。

### 其他说明

- `create_admin` 的交互式 `getpass` 终端输入无法在自动化环境中模拟；核心创建、重复拒绝、密码哈希逻辑已有集成测试，且已用临时数据库人工验证。
- 测试中的 `make_product` fixture 依赖 TASK-104 模型，因此与模型同批加入，不影响 TASK-103 的数据库隔离设施。
- 无环境阻塞项；`shopflow` 环境依赖与版本符合 requirements。

## 9. 最终验收结论

**PARTIAL PASS**

- 本周可实现的开发任务、数据库迁移、认证接口、代码质量检查与 62 个自动化测试全部通过，无失败、无跳过。
- 未给出 PASS 的原因仅是 §8 的两项文档范围冲突：TEST-011 的 9 个管理员接口与 TEST-059 的 API-009/020 属于后续周次，当前无法在不违反开发边界的前提下完成接口级验收。
- 若评审口径接受 `require_admin` 依赖级验证作为 TEST-011 的本周验收，并将 TEST-059 的后续接口用例顺延，则第 1 周交付可视为 PASS。

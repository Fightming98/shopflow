# ShopFlow

ShopFlow 是一个轻量级电商后端项目，使用 FastAPI + SQLAlchemy 2.0（同步）构建，覆盖「用户注册登录 → 商品浏览 → 购物车 → 下单 → 取消订单 → 管理员订单处理 → 实时通知（阶段 4）」的完整电商链路，同时作为 Python 后端工程化的学习实践项目。

当前仓库处于 **阶段 1（基础 MVP）完成状态**：已完成项目骨架、数据库迁移、认证与权限、分类与商品管理、库存调整、购物车、订单创建事务、订单查询、取消订单与库存恢复、管理员订单管理与状态机，并通过阶段 1 验收，对应版本标签 `v0.1.0`。

## 技术栈

| 类别 | 技术 |
| --- | --- |
| Web 框架 | FastAPI 0.115.6、Uvicorn |
| 数据校验 | Pydantic 2.10.3、pydantic-settings、email-validator |
| ORM 与迁移 | SQLAlchemy 2.0.36（同步）、Alembic 1.14.0 |
| 认证与安全 | PyJWT 2.10.1（HS256 JWT）、pwdlib[argon2]（Argon2id 密码哈希） |
| 数据库（阶段 1） | SQLite 文件 `shopflow.db`（WAL + 外键 + 忙等待超时） |
| 测试与质量 | pytest、pytest-cov、httpx、ruff |
| 环境管理 | Conda（Python 3.12）+ pip |

## 当前已实现功能

### 接口一览（统一前缀 `/api/v1`）

| 方法与路径 | 说明 | 权限 |
| --- | --- | --- |
| `GET /health` | 健康检查，返回 `{"status":"ok","version":"1.0.0"}` | 公开 |
| `POST /auth/register` | 用户注册（邮箱唯一且不区分大小写；Argon2id 哈希落库） | 公开 |
| `POST /auth/login` | 用户登录，签发 JWT access token（默认 30 分钟） | 公开 |
| `GET /users/me` | 当前登录用户信息（不含密码哈希） | 用户 |
| `GET /categories`、`GET /categories/{id}` | 分类列表（按 sort_order,id）与详情 | 公开 |
| `POST /categories`、`PUT /categories/{id}`、`DELETE /categories/{id}` | 管理员增改删分类；含商品的分类不可删除 | 管理员 |
| `GET /products`、`GET /products/{id}` | 商品分页/分类/关键字/价格区间/排序查询；仅上架商品 | 公开 |
| `POST /products`、`PATCH /products/{id}`、`DELETE /products/{id}` | 管理员创建、部分更新、软删除商品 | 管理员 |
| `PATCH /admin/products/{id}/stock` | 管理员按增量调整库存（条件更新，不得为负） | 管理员 |
| `GET /cart`、`POST /cart/items`、`PATCH /cart/items/{id}`、`DELETE /cart/items/{id}`、`DELETE /cart` | 购物车增删改查，仅限本人 | 用户 |
| `POST /orders` | 以当前购物车创建订单（条件扣库存、快照、清空购物车，单一事务） | 用户 |
| `GET /orders`、`GET /orders/{id}` | 我的订单分页/状态筛选、订单详情（快照明细） | 用户 |
| `POST /orders/{id}/cancel` | 取消本人 `PENDING` 订单并恢复库存（幂等/并发安全） | 用户 |
| `GET /admin/orders`、`GET /admin/orders/{id}` | 管理员全部订单列表（按用户/状态筛选）与任意订单详情 | 管理员 |
| `PATCH /admin/orders/{id}/status` | 管理员按状态机推进订单状态；`CANCELLED` 恢复库存 | 管理员 |

> 阶段 4 的 `WS /api/v1/ws/orders/{order_id}`（API-027）尚未实现，第一阶段仅预留 `NoOpPublisher` 事件发布抽象。

### 订单核心保证

- **单一事务**：库存扣减、订单主记录、订单明细、清空购物车在同一数据库事务内完成，任一步失败整体回滚。
- **防超卖**：库存扣减使用条件更新 `UPDATE ... WHERE is_active = TRUE AND stock >= qty RETURNING name, price_cents`，并按 `product_id` 升序处理多商品；以受影响行数判断成败。
- **商品快照**：订单明细保存下单瞬间的商品名称与单价（来自 `RETURNING`），之后改价、改名或软删除商品不影响历史订单。
- **整数分金额**：复用 `app/core/money.py`，全程整数分计算，禁止浮点参与。
- **取消幂等**：取消使用带 `status` 条件的原子更新，只有状态迁移成功的那一次请求才恢复库存；重复/并发取消返回 `409 INVALID_ORDER_STATUS`，库存只恢复一次。
- **状态机**：`PENDING → PAID → SHIPPED → COMPLETED`；`PENDING/PAID → CANCELLED`；终态不可变更；非法流转返回 `409 INVALID_ORDER_STATUS`。
- **数据隔离**：订单查询/取消在 SQL `WHERE` 中强制带 `user_id`，越权访问统一返回 `404`。
- **统一错误**：`{"error": {"code": "...", "message": "...", "details": [...]}}`，500 不泄露堆栈。

### Postman 等工具调试提示

- 基础地址：`http://127.0.0.1:8000/api/v1`；受保护接口在 Header 中添加 `Authorization: Bearer <access_token>`。
- 注册/登录返回 token 后，普通用户与管理员的 token 分别用于对应权限接口；管理员账号通过 `python -m app.scripts.create_admin` 创建，注册接口只会创建普通用户。
- `GET /api/v1/orders` 始终是「我的订单」，数据范围绑定当前 token 的用户 id；管理员 token 调用它时也只会看到管理员自己的订单（通常为空）。查看全部用户订单必须调用管理员接口 `GET /api/v1/admin/orders`。
- 管理员查看全部订单列表可带查询参数 `page`、`page_size`、`status`、`user_id`；订单详情使用 `GET /api/v1/admin/orders/{order_id}`，推进状态使用 `PATCH /api/v1/admin/orders/{order_id}/status`，请求体示例：`{"status": "PAID"}`（合法流转见上方订单核心保证与 `docs/API_SPEC.md`）。
- 创建订单前需先通过 `POST /api/v1/cart/items` 加购；`POST /api/v1/orders` 请求体示例：`{"shipping_address": "上海市浦东新区世纪大道1号"}`。

### 数据模型（6 张核心表）

| 表 | 说明 |
| --- | --- |
| `users` | 用户（`email` 唯一、`role` 为 `user`/`admin`、账号启用状态） |
| `categories` | 商品分类（`name` 唯一） |
| `products` | 商品（分类外键 RESTRICT、价格/库存 CHECK、软删除、索引） |
| `cart_items` | 购物车项（`(user_id, product_id)` 唯一、数量 1–99、级联删除） |
| `orders` | 订单（`order_no` 唯一、状态枚举、金额非负、用户/状态索引） |
| `order_items` | 订单明细（名称/单价快照、小计 = 快照单价 × 数量、级联/限制外键） |

初始迁移版本：`5c9118055a8d`（第 3 周未修改 ORM 模型，无需新增迁移）。

### 工程能力

- 分层架构：`api` → `services` → `repositories` → `models`，Router 不写业务/SQL，Repository 只 `flush`，Service 掌控事务边界。
- 配置经环境变量/`.env` 加载，`JWT_SECRET_KEY` 缺失或不足 32 字符时拒绝启动。
- 请求日志中间件、统一日志配置；日志不记录密码、token、`password_hash`。
- 阶段 1 仅依赖 SQLite 即可独立运行：`alembic upgrade head` → `uvicorn app.main:app --reload` → `/api/v1/health` 返回 200，无需 PostgreSQL、Redis、WebSocket 或 Docker。

### 目录结构

```text
shopflow/
├── app/
│   ├── main.py              # FastAPI 入口、中间件、生命周期
│   ├── api/                 # 依赖注入 deps.py 与 v1 路由
│   ├── core/                # 配置、日志、异常、安全、金额工具
│   ├── db/                  # DeclarativeBase、Engine、Session、get_db
│   ├── models/              # 6 张核心表的 ORM 模型（含 OrderStatus）
│   ├── schemas/             # Pydantic 请求/响应模型（含 order）
│   ├── repositories/        # 数据访问（user/category/product/cart/order）
│   ├── services/            # 业务逻辑与事务边界（含 order_service）
│   ├── realtime/            # 阶段 1 的 OrderEventPublisher NoOp 实现
│   └── scripts/             # create_admin 管理员创建脚本
├── alembic/                 # Alembic 配置与初始迁移
├── tests/                   # unit / integration / api / e2e 测试
├── docs/                    # 需求、架构、数据库、接口、测试与实施报告
├── requirements.txt         # 运行依赖
├── requirements-dev.txt     # 开发/测试依赖
├── environment.yml          # Conda 环境定义
├── alembic.ini  pytest.ini  ruff.toml  .env.example
```

## 后端启动流程

### 1. 创建并激活环境

```bash
conda env create -f environment.yml
conda activate shopflow
python -m pip install -r requirements-dev.txt   # 开发/测试；仅运行可装 requirements.txt
python -m pip check
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，至少确认以下配置（生成随机密钥：`python -c "import secrets; print(secrets.token_urlsafe(48))"`）：

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./shopflow.db
JWT_SECRET_KEY=<至少 32 字符的随机字符串>
ACCESS_TOKEN_EXPIRE_MINUTES=30
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
```

> 真实 `.env` 不提交到仓库；`JWT_SECRET_KEY` 不满足长度要求时应用会拒绝启动。

### 3. 初始化数据库

```bash
alembic upgrade head        # 建表（当前版本 5c9118055a8d）
alembic current             # 查看当前迁移版本
```

### 4. 创建管理员账号（可选）

```bash
python -m app.scripts.create_admin
```

按提示输入邮箱、昵称与密码（密码通过 `getpass` 隐藏输入，不进入命令历史）。

### 5. 启动服务

```bash
uvicorn app.main:app --reload
```

- Swagger 文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/v1/health>

### 6. 运行测试与代码检查

```bash
python -m pytest --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
python -m pip check
```

最近一次阶段 1 验收：275 passed / 0 failed / 0 skipped；整体行覆盖率 91%（含工作区未跟踪的 `app/scripts/seed_data.py`；不计该用户脚本时为 96%），`app/services/` 覆盖率 97.6%；`ruff check`、`ruff format --check`、`pip check` 与 Alembic 迁移检查全部通过。

### 常用迁移命令

| 目的 | 命令 |
| --- | --- |
| 升级到最新 | `alembic upgrade head` |
| 回退一步 | `alembic downgrade -1` |
| 生成新迁移 | `alembic revision --autogenerate -m "说明"` |
| 查看当前版本 | `alembic current` |

## 里程碑

| 阶段 | 周次 | 主题 | 状态 | 版本标签 |
| --- | --- | --- | --- | --- |
| 阶段 1 | 第 1–3 周 | 同步 FastAPI + SQLite + 完整电商 MVP（含订单事务与并发） | ✅ 已完成 | `v0.1.0` |
| 阶段 2 | 第 4 周 | asyncio + PostgreSQL + AsyncSession、数据迁移 | 待开始 | `v0.2.0` |
| 阶段 3 | 第 5 周 | Redis Cache-Aside 商品缓存与性能对比 | 待开始 | `v0.3.0` |
| 阶段 4 | 第 6–7 周 | WebSocket + Redis Pub/Sub + Docker Compose | 待开始 | `v1.0.0` |

## 文档导航

完整设计文档见 [docs/README.md](docs/README.md)，建议阅读顺序：

1. [PRD.md](docs/PRD.md) — 产品需求与业务规则
2. [ARCHITECTURE.md](docs/ARCHITECTURE.md) — 架构与分层
3. [DATABASE.md](docs/DATABASE.md) — 数据模型、约束与事务
4. [API_SPEC.md](docs/API_SPEC.md) — 接口契约
5. [TESTING.md](docs/TESTING.md) — 测试规范与用例清单
6. [ROADMAP.md](docs/ROADMAP.md) — 7 周任务与验收标准
7. [DEPLOYMENT.md](docs/DEPLOYMENT.md) — 本地运行与 Docker 部署
8. 实施报告：[第 1 周](docs/reports/WEEK1_IMPLEMENTATION_REPORT.md) · [第 2 周](docs/reports/WEEK2_IMPLEMENTATION_REPORT.md) · [第 3 周](docs/reports/WEEK3_IMPLEMENTATION_REPORT.md)
9. [DECISIONS.md](docs/DECISIONS.md) / [SECURITY.md](docs/SECURITY.md) — 技术决策与安全规范

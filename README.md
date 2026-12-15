# ShopFlow

ShopFlow 是一个轻量级电商后端项目，使用 FastAPI + SQLAlchemy 2.0 构建，覆盖「用户注册登录 → 商品浏览 → 购物车 → 下单 → 订单状态流转 → 实时通知」的完整电商链路，同时作为 Python 后端工程化的学习实践项目。

当前仓库处于 **阶段 1（基础 MVP）第 1 周完成状态**：已具备项目骨架、数据库迁移、用户认证与角色权限、统一异常处理和测试基础设施。

## 技术栈

| 类别 | 技术 |
|---|---|
| Web 框架 | FastAPI 0.115.6、Uvicorn |
| 数据校验 | Pydantic 2.10.3、pydantic-settings、email-validator |
| ORM 与迁移 | SQLAlchemy 2.0.36（同步）、Alembic 1.14.0 |
| 认证与安全 | PyJWT 2.10.1（HS256 JWT）、pwdlib[argon2]（Argon2id 密码哈希） |
| 数据库（阶段 1） | SQLite 文件 `shopflow.db` |
| 测试与质量 | pytest、pytest-cov、httpx、ruff |
| 环境管理 | Conda（Python 3.12）+ pip |

## 当前已实现功能

### 接口一览（统一前缀 `/api/v1`）

| 方法 | 路径 | 说明 | 权限 |
|---|---|---|---|
| GET | `/api/v1/health` | 健康检查，返回 `{"status":"ok","version":"1.0.0"}` | 公开 |
| POST | `/api/v1/auth/register` | 用户注册（邮箱唯一、不区分大小写；密码 Argon2id 哈希落库） | 公开 |
| POST | `/api/v1/auth/login` | 用户登录，签发 JWT access token（默认 30 分钟） | 公开 |
| GET | `/api/v1/users/me` | 获取当前登录用户信息（不含密码哈希） | 已登录用户 |

- 统一错误响应结构：`{"error": {"code": "...", "message": "...", "details": [...]}}`
- 已提供依赖 `require_admin`（匿名 401、普通用户 403、管理员放行），供后续管理员接口使用。
- 管理员账号通过命令行脚本创建，注册接口只创建普通用户。

### 数据模型（6 张核心表）

| 表 | 说明 |
|---|---|
| `users` | 用户（`email` 唯一、`role` 为 `user` / `admin`、账号启用状态） |
| `categories` | 商品分类（`name` 唯一） |
| `products` | 商品（分类外键 RESTRICT、价格/库存 CHECK 约束、软删除字段、索引） |
| `cart_items` | 购物车项（`(user_id, product_id)` 唯一、数量 1–99、级联删除） |
| `orders` | 订单（`order_no` 唯一、状态枚举、金额非负、用户/创建时间与状态索引） |
| `order_items` | 订单明细（下单快照、小计 = 单价 × 数量、级联/限制外键） |

初始迁移版本：`5c9118055a8d`。

### 工程能力

- 分层架构：`api` → `services` → `repositories` → `models`，依赖注入与事务边界清晰。
- 配置经环境变量/`.env` 加载，`JWT_SECRET_KEY` 缺失或不足 32 字符时拒绝启动。
- 请求日志中间件、统一日志配置、全局异常处理（5xx 不泄露堆栈）。
- 测试使用隔离的内存 SQLite 并启用外键约束；第 1 周实施时 62 个测试全部通过，整体覆盖率 91%。

### 目录结构

```text
shopflow/
├── app/
│   ├── main.py              # FastAPI 应用入口、中间件、生命周期
│   ├── api/                 # 路由与依赖（deps.py、v1/*）
│   ├── core/                # 配置、日志、异常、安全（JWT / 密码哈希）
│   ├── db/                  # DeclarativeBase、Engine、Session、get_db
│   ├── models/              # 6 张核心表的 ORM 模型
│   ├── schemas/             # Pydantic 请求/响应模型
│   ├── repositories/        # 数据访问层
│   ├── services/            # 业务逻辑与事务边界
│   └── scripts/             # create_admin 管理员创建脚本
├── alembic/                 # Alembic 配置与迁移脚本
├── tests/                   # unit / integration / api / e2e 测试
├── docs/                    # 需求、架构、数据库、接口、测试等完整文档
├── requirements.txt         # 运行依赖
├── requirements-dev.txt     # 开发/测试依赖
├── environment.yml          # Conda 环境定义
├── alembic.ini
├── pytest.ini
├── ruff.toml
└── .env.example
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

验证示例：

```bash
curl http://127.0.0.1:8000/api/v1/health
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Passw0rd123","nickname":"小明"}'
```

### 6. 运行测试与代码检查

```bash
python -m pytest --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
```

### 常用迁移命令

| 目的 | 命令 |
|---|---|
| 升级到最新 | `alembic upgrade head` |
| 回退一步 | `alembic downgrade -1` |
| 生成新迁移 | `alembic revision --autogenerate -m "说明"` |
| 查看当前版本 | `alembic current` |

## 下一阶段计划

### 近期目标：第 2 周（阶段 1）——商品与购物车

**目标**：完成商品目录管理与购物车能力，交付分类 / 商品 / 库存 / 购物车接口及测试，本周验收要求 `TEST-012~037、088` 通过且覆盖率不低于 80%。

| 任务 | 内容 | 关联接口 | 验收 |
|---|---|---|---|
| TASK-201 | 分类 CRUD（含「含商品的分类不可删除」限制） | API-004 ~ API-008 | TEST-012 ~ 017 |
| TASK-202 | 商品查询（分页 / 分类 / 关键字 / 价格区间 / 排序，仅上架商品）与管理（软删除、整数金额校验） | API-009 ~ API-013 | TEST-018 ~ 026、088 |
| TASK-203 | 库存调整（条件更新，避免并发超卖） | API-014 | TEST-027、028 |
| TASK-204 | 购物车 CRUD 与用户数据隔离 | API-015 ~ API-019 | TEST-029 ~ 037 |

同时补齐第 1 周顺延的接口级验证：TEST-011 涉及的后续管理员接口权限用例、TEST-059 中 API-009 / API-020 的用例将随对应接口实现一并补测。

### 后续里程碑一览

| 周次 | 阶段 | 主题 | 主要任务 | 交付标签 |
|---|---|---|---|---|
| 第 3 周 | 阶段 1 | 订单与事务（核心周） | 下单事务与条件扣库存、订单查询、取消订单与库存回补、管理员订单状态机、端到端验收 | `v0.1.0` |
| 第 4 周 | 阶段 2 | 异步化与 PostgreSQL | 启用 asyncpg / AsyncSession、各层异步改造、Alembic 异步迁移、SQLite→PostgreSQL 数据迁移、并发回归 | `v0.2.0` |
| 第 5 周 | 阶段 3 | Redis 缓存与性能 | Cache-Aside 商品缓存、主动缓存失效、Redis 故障降级、性能对比报告 | `v0.3.0` |
| 第 6–7 周 | 阶段 4 | 实时通知与部署 | WebSocket 订单推送、Redis Pub/Sub 多实例分发、Dockerfile 与 docker compose 一键启动、最终验收 | `v1.0.0` |

## 文档导航

完整设计文档见 [docs/README.md](docs/README.md)，建议阅读顺序：

1. [PRD.md](docs/PRD.md) — 产品需求与业务规则
2. [ARCHITECTURE.md](docs/ARCHITECTURE.md) — 架构与分层
3. [DATABASE.md](docs/DATABASE.md) — 数据模型、约束与事务
4. [API_SPEC.md](docs/API_SPEC.md) — 接口契约
5. [ROADMAP.md](docs/ROADMAP.md) — 7 周任务与验收标准
6. [DEPLOYMENT.md](docs/DEPLOYMENT.md) — 本地运行与 Docker 部署
7. [WEEK1_IMPLEMENTATION_REPORT.md](docs/reports/WEEK1_IMPLEMENTATION_REPORT.md) — 第 1 周实施报告
8. [DECISIONS.md](docs/DECISIONS.md) / [SECURITY.md](docs/SECURITY.md) / [TESTING.md](docs/TESTING.md) — 决策、安全与测试规范

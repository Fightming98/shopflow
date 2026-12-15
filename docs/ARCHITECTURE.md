# ShopFlow 系统架构设计

## 1. 设计原则

1. **简单优先**：第一阶段只用 FastAPI + SQLAlchemy 同步 + SQLite，能跑、能测、能看懂。
2. **分层清晰**：Router → Service → Repository → Database，单向依赖。
3. **渐进演进**：每个新技术（异步、Redis、WebSocket）都在前一阶段稳定后再引入，并通过开关/抽象隔离，第一阶段不依赖它们。
4. **数据库是唯一真相**：库存与订单只以数据库为准；Redis 只是加速/分发工具。

## 2. 技术栈

| 层次 | 第一阶段（MVP） | 第二阶段 | 第三阶段 | 第四阶段 |
|---|---|---|---|---|
| 语言/环境 | Python 3.12、Conda + pip | — | — | Conda 基础镜像 |
| Web 框架 | FastAPI 0.115、Uvicorn | async 路由 | — | WebSocket |
| 数据校验 | Pydantic 2.x | — | — | — |
| ORM | SQLAlchemy 2.x 同步 | AsyncSession | — | — |
| 数据库 | SQLite | PostgreSQL（asyncpg） | — | — |
| 迁移 | Alembic | Alembic（异步 env） | — | — |
| 缓存/消息 | — | — | Redis（redis-py） | Redis Pub/Sub |
| 测试 | pytest、httpx、pytest-cov | httpx.AsyncClient、pytest-asyncio | 性能脚本 | compose 集成测试 |
| 质量 | Ruff | — | — | — |
| 部署 | 本地 uvicorn | 本地 PostgreSQL 容器 | — | Docker、Docker Compose |

> 版本组合已在 Python 3.12 下用 `python -m pip install` + `python -m pip check` 验证（见 [CODING_STANDARDS.md](CODING_STANDARDS.md) §1）。

## 3. 总体架构图

![image-20261207111603546](E:\所有默认下载位置\md文件图片\image-20261207111603546.png)

```mermaid
flowchart TB
    Client[客户端 / Swagger UI / 测试]
    subgraph App[FastAPI 应用（模块化单体）]
        direction TB
        Router[Router 层<br/>api/v1/*.py<br/>参数校验·鉴权依赖·HTTP 映射]
        Service[Service 层<br/>services/*.py<br/>业务规则·事务边界]
        Repo[Repository 层<br/>repositories/*.py<br/>SQL 查询·持久化]
        Core[core/<br/>配置·安全·异常·日志]
        Router --> Service --> Repo
        Router -.使用.-> Core
        Service -.使用.-> Core
    end
    DB[(数据库<br/>阶段1: SQLite<br/>阶段2起: PostgreSQL)]
    Redis[(Redis<br/>阶段3: 缓存<br/>阶段4: Pub/Sub)]
    Client -->|HTTP /api/v1| Router
    Client -.->|WebSocket 阶段4| Router
    Repo --> DB
    Service -.阶段3: 缓存 Cache-Aside.-> Redis
    Service -.阶段4: 事件发布.-> Redis
```

虚线部分在第一阶段**不存在**。

## 4. 分层职责与规则

| 层 | 职责 | 允许 | 禁止 |
|---|---|---|---|
| Router（`api/`） | 解析请求、Pydantic 校验、鉴权依赖、调用 Service、返回响应 | 调用 Service、使用 Schema | 写业务规则、直接操作 Session/SQL |
| Service（`services/`） | 业务规则、权限判断（资源归属）、**事务边界**（commit/rollback）、编排多个 Repository | 调用 Repository、抛业务异常 | 依赖 FastAPI 对象（Request/Response）、拼 HTTP 状态码 |
| Repository（`repositories/`） | 封装 SQL/ORM 查询与写入；只 `flush`，不 `commit` | 使用 Session、ORM 模型 | 业务判断、`commit`、抛 HTTP 异常 |
| Database（`models/`、`db/`） | ORM 模型、Engine、Session、约束 | — | 包含业务逻辑 |

**为什么 Service 负责 commit？** 一个业务操作（如下单）会调用多个 Repository，必须在同一个事务里要么全成功、要么全失败；如果 Repository 各自 commit，就无法保证原子性。

**跨模块规则**：`OrderService` 下单需要同时处理购物车、商品库存、订单，因此允许它**直接使用** `CartRepository` 与 `ProductRepository`，以便共用同一个 Session/事务；除此之外，Service 之间不互相调用，避免循环依赖。

## 5. 模块划分

| 模块 | 职责 | 涉及 REQ |
|---|---|---|
| auth / users | 注册、登录、JWT、当前用户、角色依赖 | REQ-001~004 |
| catalog | 分类、商品、库存调整 | REQ-005~009 |
| cart | 购物车 | REQ-010、011、021 |
| orders | 下单、查询、取消、状态流转 | REQ-012~018 |
| core | 配置、安全工具、异常、日志 | REQ-019 |
| cache（阶段3） | Redis 缓存封装与降级 | REQ-022~024 |
| realtime（阶段4） | WebSocket 连接管理、Pub/Sub | REQ-026、027 |

## 6. 目录结构

```text
shopflow/
├── app/
│   ├── main.py                  # 创建 FastAPI 应用、注册路由与异常处理器
│   ├── core/
│   │   ├── config.py            # Settings（pydantic-settings，读取环境变量）
│   │   ├── security.py          # 密码哈希、JWT 编解码
│   │   ├── exceptions.py        # AppError 及子类、全局异常处理器
│   │   └── logging.py           # 日志配置
│   ├── db/
│   │   ├── base.py              # DeclarativeBase、命名约定
│   │   └── session.py           # engine、SessionLocal、get_db 依赖
│   ├── models/                  # ORM 模型：user、category、product、cart_item、order(含 OrderItem)
│   ├── schemas/                 # Pydantic：auth、user、category、product、cart、order、common
│   ├── repositories/            # user、category、product、cart、order
│   ├── services/                # auth、category、product、cart、order
│   ├── api/
│   │   ├── deps.py              # get_current_user、require_admin 等依赖
│   │   └── v1/
│   │       ├── router.py        # 汇总路由，前缀 /api/v1
│   │       ├── auth.py  users.py  categories.py  products.py
│   │       ├── cart.py  orders.py  admin.py  health.py
│   │       └── ws.py            # 阶段4
│   ├── cache/                   # 阶段3：redis 客户端、商品缓存
│   ├── realtime/                # 阶段4：event_publisher、连接管理、Pub/Sub 订阅
│   └── scripts/
│       ├── create_admin.py      # 命令行创建管理员
│       └── migrate_sqlite_to_pg.py  # 阶段2
├── alembic/                     # 迁移脚本；alembic.ini 位于项目根
├── tests/
│   ├── conftest.py              # 公共 fixture
│   ├── unit/  integration/  api/  e2e/
│   └── perf/                    # 阶段3 基准脚本
├── docs/                        # 本套文档
├── environment.yml  requirements.txt  requirements-dev.txt
├── ruff.toml  pytest.ini  .env.example  .gitignore
└── Dockerfile  docker-compose.yml  .dockerignore   # 阶段4
```

第一阶段**不会创建** `cache/`、`ws.py` 与 Docker 文件，它们在对应周才加入；第一阶段的 `realtime/` 仅放一个 NoOp 发布器（见 §9）。

## 7. 请求生命周期（以下单为例）

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Router orders.py
    participant D as deps.py
    participant S as OrderService
    participant P as Product/Cart/Order Repository
    participant DB as Database
    C->>R: POST /api/v1/orders + Bearer token
    R->>D: get_current_user（校验 JWT，查库得到用户与角色）
    D-->>R: current_user
    R->>S: create_order(user_id, payload)
    S->>P: 读取购物车 / 条件扣库存 / 写订单与明细 / 清购物车
    P->>DB: SQL（同一事务）
    alt 全部成功
        S->>DB: commit
        S-->>R: Order
        R-->>C: 201 + 订单 JSON
    else 任一步失败
        S->>DB: rollback
        S-->>R: 抛 AppError
        R-->>C: 409 + 统一错误 JSON
    end
```

## 8. 事务与会话

- 一次 HTTP 请求使用**一个 Session**（`get_db` 依赖创建，请求结束关闭）。
- Service 在业务成功时 `commit()`，异常时 `rollback()`。
- Repository 只调用 `flush()`（让 SQL 先发送、拿到自增 id），不 `commit()`。
- 具体 SQL 与顺序见 [DATABASE.md](DATABASE.md) §事务设计。

## 9. 为后续阶段预留的抽象（第一阶段已存在）

- **`OrderEventPublisher`**（`realtime/event_publisher.py`）：定义 `publish_order_status_changed(...)`。第一阶段注入 `NoOpPublisher`（什么都不做）；第四阶段替换为 `RedisPubSubPublisher`。这样 Service 代码不需要因引入 Redis 而改动。
- **`ProductCache`**（第三阶段才创建）：由 `CACHE_ENABLED` 开关控制；关闭时直接走数据库。
- 事件发布与缓存失效都发生在**事务提交之后**，避免「事务回滚了却已通知/已删缓存」。

## 10. 同步 → 异步演进方案（第二阶段，REQ-029/030）

**原则**：对外 API 契约不变，现有测试作为回归保护网；自底向上逐层改造。

| 步骤 | 内容 | 主要改动点 |
|---|---|---|
| 1 | 准备 PostgreSQL 与依赖 | 启动 PostgreSQL 容器；启用 `SQLAlchemy[asyncio]`、`asyncpg`、`pytest-asyncio` |
| 2 | 数据库层 | `create_engine` → `create_async_engine`；`sessionmaker` → `async_sessionmaker(expire_on_commit=False)`；`get_db` 改为 `async def` 的异步生成器；`DATABASE_URL` 改为 `postgresql+asyncpg://...` |
| 3 | ORM 模型 | 类型保持不变；核对时间字段使用带时区类型（`DateTime(timezone=True)`）；关系加载显式使用 `selectinload`，**禁止异步下的隐式懒加载** |
| 4 | Repository | 方法全部改为 `async def`；`session.execute/scalars` 加 `await`；`session.flush/commit` 加 `await` |
| 5 | Service | 方法改为 `async def`，对 Repository 调用加 `await`；事务逻辑与条件更新 SQL 不变 |
| 6 | Router | 路由函数改为 `async def`；依赖 `get_db` 注入 `AsyncSession` |
| 7 | Alembic | `alembic/env.py` 改为异步模板；以 PostgreSQL 重新生成基线迁移（第一阶段 SQLite 的迁移历史不直接复用，见 DATABASE.md §SQLite→PostgreSQL） |
| 8 | 测试 | `TestClient` → `httpx.AsyncClient(transport=ASGITransport(app=app))`；用例 `async def` + `pytest-asyncio`；数据库 fixture 改为 PostgreSQL 测试库 |
| 9 | 数据迁移 | `scripts/migrate_sqlite_to_pg.py` 迁移既有数据并校验（行数、金额合计、外键、序列重置） |
| 10 | 并发回归 | 在 PostgreSQL 上重跑并发下单/取消测试（TEST-067） |

> 为什么异步在这里有价值：等待数据库/Redis/网络 I/O 时，事件循环可以去处理其他请求；但 **CPU 密集操作（如 Argon2 哈希）不会因 async 变快**，应通过 `run_in_threadpool` 放到线程池，避免阻塞事件循环。

## 11. 缓存架构（第三阶段，REQ-022~025）

```mermaid
flowchart LR
    A[GET /products/id] --> B{Redis 命中?}
    B -- 命中 --> C[返回缓存]
    B -- 未命中/Redis 异常 --> D[查询数据库]
    D --> E{商品存在?}
    E -- 是 --> F[写缓存 TTL≈300s±抖动] --> G[返回]
    E -- 否 --> H[写空值缓存 TTL≈30s] --> I[404]
```

| 设计点 | 规则 |
|---|---|
| 缓存对象 | 商品详情 `product:{id}`；商品列表 `products:list:{参数哈希}`（TTL 较短 ≈60s） |
| TTL | 详情 300s，列表 60s，空值 30s；TTL 加 ±10% 随机抖动，避免同时过期（缓存雪崩） |
| 写策略 | 数据变化时**删除**缓存（不是更新缓存），下次读取回填，减少并发写入脏数据的概率 |
| 失效时机 | 商品新增/修改/删除、库存调整、**下单与取消订单（库存变化）**——均在**数据库事务提交后**删除相关键；列表缓存依赖 TTL 与「版本号」键整体失效 |
| 与库存的关系 | 缓存中的 `stock` **仅用于展示，可能滞后至 TTL**；下单扣减库存**永远以数据库条件更新为准**（BR-007，TEST-071） |
| 降级 | Redis 连接/超时异常时记录日志并回源数据库，不让缓存故障影响主业务（TEST-072） |

## 12. 实时通信架构（第四阶段，REQ-026/027）

```mermaid
flowchart LR
    Admin[管理员 PATCH 订单状态] --> A1
    subgraph A1[应用实例 A]
        S1[OrderService] -->|提交事务后| P1[Publisher]
    end
    P1 -->|PUBLISH order_events| R[(Redis Pub/Sub)]
    R -->|SUBSCRIBE| L1[实例 A 订阅器]
    R -->|SUBSCRIBE| L2[实例 B 订阅器]
    L1 --> W1[实例 A 的 WebSocket 连接]
    L2 --> W2[实例 B 的 WebSocket 连接]
    W1 --> U1[用户浏览器 1]
    W2 --> U2[用户浏览器 2]
```

| 设计点 | 规则 |
|---|---|
| 为什么需要 Pub/Sub | 用户的 WebSocket 可能连在实例 B，而状态变更请求落在实例 A；Pub/Sub 把事件广播给所有实例，由持有连接的实例转发 |
| 频道 | 统一频道 `shopflow:order_events`，消息体含 `order_id`；各实例按本机连接表按订单转发 |
| 可靠性（**重要**） | Pub/Sub 是「发后即忘」：订阅者离线或 Redis 重启期间的消息**会丢失**，不持久化、不重试、不确认。因此它**不是消息队列**，只做「尽力而为的实时提示」 |
| 一致性兜底 | 订单状态以数据库为准；客户端连接成功时服务端先推送一次当前状态；断线重连后客户端应调用 `GET /orders/{id}` 对账（TEST-081） |
| 认证与权限 | 连接后首条消息必须携带 JWT；校验订单归属（管理员除外）；失败按 [API_SPEC.md](API_SPEC.md) 的关闭码断开 |
| 消息内容 | 只含订单号、状态变化与时间，不含个人信息 |

## 13. 阶段独立性

| 能力 | 第一阶段 | 开关/抽象 |
|---|---|---|
| 数据库 | SQLite 文件，无需任何外部服务 | `DATABASE_URL` |
| 缓存 | 不创建 `cache/` 模块 | `CACHE_ENABLED=false`（默认） |
| 实时推送 | 仅 `NoOpPublisher`；无 WebSocket 路由 | `REALTIME_ENABLED=false`（默认） |

因此第一阶段只需 Conda 环境 + `uvicorn` 即可运行，无需 Redis、PostgreSQL、Docker。

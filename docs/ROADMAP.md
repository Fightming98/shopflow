# ShopFlow 项目实施路线图（7 周 / 4 阶段）

## 1. 总览

| 阶段 | 周次 | 主题 | 阶段交付物 |
|---|---|---|---|
| 阶段 1：基础 MVP | 第 1–3 周 | 同步 FastAPI + SQLite + Alembic + 测试 | 可独立运行的完整电商后端（打标签 `v0.1.0`） |
| 阶段 2：异步升级 | 第 4 周 | asyncio + PostgreSQL + AsyncSession | 同一套 API 在异步/PG 上通过全量回归（`v0.2.0`） |
| 阶段 3：性能优化 | 第 5 周 | Redis Cache-Aside + 性能测试 | 商品缓存与性能对比报告（`v0.3.0`） |
| 阶段 4：实时与部署 | 第 6–7 周 | WebSocket + Redis Pub/Sub + Docker | 实时通知 + `docker compose up` 一键运行（`v1.0.0`） |

> 说明：原始学习计划文档中的具体周次切分未提供，本路线图按「阶段 1 占 3 周、其余各 1–2 周」划分，已记录为 ASM-011，可在 [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) 中调整。

**工作方式**：每周按任务顺序做，每个任务 = 写代码 + 写测试 + 通过验收 + 提交。遇到困难先看对应文档。任务表中的「验收」都是**可执行**的：运行指定 TEST 或命令。

**每个任务的通用完成标准**：相关 TEST 通过；`ruff check .`、`ruff format --check .`、`python -m pip check` 通过；已提交。

---

## 第 1 周（阶段 1）：地基与认证

**目标**：搭好环境和骨架，数据库表建好，用户能注册登录。

<!--TASKS_W1-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-101 | 创建 Conda 环境、安装依赖、`pip check`、初始化 Git 与 .gitignore | — | — | `python --version` 为 3.12；`python -m pip check` 通过 |
| TASK-102 | 项目骨架：配置（Settings）、日志、AppError 与全局异常处理、`/health` | REQ-019, REQ-020 | API-028 | TEST-059/060/061/087 通过 |
| TASK-103 | 配置 Ruff、pytest；编写 conftest 公共 fixture（内存 SQLite） | — | — | `ruff check .`、`python -m pytest` 可运行 |
| TASK-104 | ORM 模型（6 张表）与约束；Alembic 初始迁移 | REQ-031, REQ-008 | — | TEST-062~064 通过 |
| TASK-105 | 认证与用户：注册、登录、/users/me、JWT、`require_admin`、`create_admin` 脚本 | REQ-001, REQ-002, REQ-003, REQ-004 | API-001, API-002, API-003 | TEST-001~011 通过 |
<!--/TASKS_W1-->

**本周交付物**：可运行的 `uvicorn app.main:app`；6 张表的 Alembic 迁移；注册/登录/me 接口；管理员创建脚本；测试基础设施。
**本周验收**：`/api/v1/health` 返回 200；TEST-001~011、059~064、087 通过。

---

## 第 2 周（阶段 1）：商品与购物车

**目标**：目录管理与购物车可用。

<!--TASKS_W2-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-201 | 分类 CRUD（含删除限制） | REQ-005 | API-004, API-005, API-006, API-007, API-008 | TEST-012~017 通过 |
| TASK-202 | 商品查询（分页/筛选/排序）与管理（软删除、整数金额校验） | REQ-006, REQ-007, REQ-008 | API-009, API-010, API-011, API-012, API-013 | TEST-018~026、088 通过 |
| TASK-203 | 库存调整（条件更新） | REQ-009 | API-014 | TEST-027/028 通过 |
| TASK-204 | 购物车 CRUD 与数据隔离 | REQ-010, REQ-011, REQ-021 | API-015, API-016, API-017, API-018, API-019 | TEST-029~037 通过 |
<!--/TASKS_W2-->

**本周交付物**：分类/商品/库存/购物车接口及测试。
**本周验收**：TEST-012~037、088 通过；覆盖率不低于 80%。

---

## 第 3 周（阶段 1）：订单与事务（核心周）

**目标**：下单、取消、状态流转全部正确，并发安全。

<!--TASKS_W3-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-301 | 创建订单事务（条件扣库存、快照、清购物车、回滚） | REQ-008, REQ-012, REQ-013, REQ-014 | API-020 | TEST-038~044 通过（含并发超卖） |
| TASK-302 | 订单查询（列表、详情、隔离） | REQ-015, REQ-021 | API-021, API-022 | TEST-045~047 通过 |
| TASK-303 | 取消订单（状态条件、库存恢复、幂等、并发） | REQ-016 | API-023 | TEST-048~053 通过 |
| TASK-304 | 管理员订单：列表、详情、状态机、管理员取消 | REQ-017, REQ-018 | API-024, API-025, API-026 | TEST-054~058 通过 |
| TASK-305 | 阶段 1 端到端测试与验收（覆盖率、独立运行检查、打标签 v0.1.0） | REQ-012, REQ-016 | API-020, API-023 | TEST-084/085 通过；满足阶段 1 门禁 |
<!--/TASKS_W3-->

**本周交付物**：订单全流程接口、事务与并发测试、E2E 测试、阶段 1 验收。
**阶段 1 验收（门禁）**：
- [ ] TEST-001~064、084、085、087、088 全部通过
- [ ] 整体覆盖率 ≥ 80%，`services/` ≥ 90%
- [ ] **不启动 Redis、PostgreSQL、WebSocket、Docker** 即可 `alembic upgrade head` 并运行
- [ ] 打标签 `v0.1.0`

---

## 第 4 周（阶段 2）：异步化与 PostgreSQL

**目标**：在不改变 API 契约的前提下完成异步升级。**自底向上改造，每步跑测试**（详细步骤见 ARCHITECTURE §10）。

<!--TASKS_W4-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-401 | 启动 PostgreSQL 容器；启用阶段 2 依赖并 `pip check`；准备 `TEST_DATABASE_URL` | REQ-029 | — | 可用 `psql`/客户端连接；`pip check` 通过 |
| TASK-402 | 数据库层与各层异步化：engine/session、Repository、Service、Router | REQ-029 | — | 应用可启动；阶段 1 用例逐层恢复通过 |
| TASK-403 | Alembic 异步 env 与 PostgreSQL 基线迁移；核对时间/布尔类型 | REQ-029, REQ-031 | — | TEST-062~064 在 PostgreSQL 上通过 |
| TASK-404 | 测试异步化（pytest-asyncio + httpx.AsyncClient）与全量回归 | REQ-029 | — | TEST-065 通过 |
| TASK-405 | SQLite→PostgreSQL 数据迁移脚本与校验 | REQ-030 | — | TEST-066 通过；校验报告一致 |
| TASK-406 | PostgreSQL 并发下单/取消回归 | REQ-029, REQ-014, REQ-016 | API-020, API-023 | TEST-067 通过 |
<!--/TASKS_W4-->

**需要调整的代码清单**：`requirements*.txt`（启用阶段 2 依赖）、`db/session.py`、全部 Repository/Service/Router（`async/await`）、`alembic/env.py`、`tests/conftest.py`（异步 fixture）、`.env`（`DATABASE_URL`）。
**本周验收**：TEST-065~067 通过；阶段 1 全部用例在 PostgreSQL 下通过；数据迁移校验脚本输出一致。

---

## 第 5 周（阶段 3）：Redis 缓存与性能

**目标**：商品读取加速，且不牺牲数据正确性。

<!--TASKS_W5-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-501 | 启动 Redis；封装连接与 `CACHE_ENABLED` 开关；异常降级工具 | REQ-022, REQ-024 | — | 关闭 Redis 时服务仍可用 |
| TASK-502 | 商品详情/列表 Cache-Aside（TTL+抖动、空值缓存） | REQ-022 | API-009, API-010 | TEST-068/069/073 通过 |
| TASK-503 | 缓存主动失效（商品变更、库存调整、下单/取消后） | REQ-023 | API-011, API-012, API-013, API-014 | TEST-070/071 通过 |
| TASK-504 | Redis 故障降级测试 | REQ-024 | API-009, API-010 | TEST-072 通过 |
| TASK-505 | 性能基准脚本与报告（缓存前后对比） | REQ-025 | API-009, API-010 | TEST-074 报告生成 |
<!--/TASKS_W5-->

**本周验收**：TEST-068~074 通过；`CACHE_ENABLED=false` 时阶段 1/2 用例仍全部通过；性能报告保存到 `docs/perf-report.md`（由你运行脚本后生成）。

---

## 第 6 周（阶段 4）：WebSocket 与 Pub/Sub

**目标**：订单状态变化可实时通知，并明确其「尽力而为」的边界。

<!--TASKS_W6-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-601 | `OrderEventPublisher` 接口完善与 Redis Pub/Sub 实现（提交事务后发布） | REQ-027 | API-025 | TEST-082 通过 |
| TASK-602 | WebSocket 端点：首条消息认证、订单权限、关闭码 | REQ-026 | API-027 | TEST-075~077、079 通过 |
| TASK-603 | 订阅器转发给本机连接；状态变更触发推送；多实例验证 | REQ-026, REQ-027 | API-025, API-027 | TEST-078/080 通过 |
| TASK-604 | 重连一致性：连接成功推送当前状态；GET 对账测试 | REQ-027 | API-022, API-027 | TEST-081 通过 |
<!--/TASKS_W6-->

**本周验收**：TEST-075~082 通过。

---

## 第 7 周（阶段 4）：容器化与最终验收

**目标**：一条命令启动完整系统，并完成全流程验收。

<!--TASKS_W7-->
| 任务 | 内容 | 关联 REQ | 关联 API | 验收 |
|---|---|---|---|---|
| TASK-701 | 编写 Dockerfile（Conda 基础镜像）与 .dockerignore | REQ-028 | — | `docker build` 成功且镜像内 `pip check` 通过 |
| TASK-702 | docker-compose：app×2、PostgreSQL、Redis、迁移任务 | REQ-028 | API-028 | TEST-083 通过 |
| TASK-703 | 全流程 E2E（管理员处理订单 + WebSocket 通知） | REQ-017, REQ-026 | API-025, API-027 | TEST-086 通过 |
| TASK-704 | 文档收尾：更新 DOCUMENT_REVIEW、处理待确认事项；全量回归；打标签 v1.0.0 | — | — | 满足最终验收门禁 |
<!--/TASKS_W7-->

**最终验收（v1.0.0 门禁）**：
- [ ] 全部 TEST-001~088 通过（性能测试 TEST-074 有报告）
- [ ] `docker compose up -d --build` 后各服务健康，`/api/v1/health` 返回 200
- [ ] `ruff`、`pip check` 通过；文档与实现一致，并更新 [DOCUMENT_REVIEW.md](DOCUMENT_REVIEW.md)
- [ ] 待确认事项（OPEN_QUESTIONS）均已确认或记录结论

---

## 风险与应对

| 风险 | 应对 |
|---|---|
| 第 3 周任务量大 | 优先保证 TASK-301~303（下单与取消），管理员订单（TASK-304）可压缩到最小 |
| 异步改造引入隐式懒加载错误 | 严格使用 `selectinload`；每改一层就跑一次测试 |
| Docker/Redis 环境问题 | 第 5 周只需一个 Redis 容器（`docker run`），完整 Compose 留到第 7 周 |

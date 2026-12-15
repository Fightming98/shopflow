# 文档一致性检查报告

检查对象：`docs/` 下全部文档、`environment.yml`、`requirements.txt`、`requirements-dev.txt`。
检查方式：**脚本自动检查**（编号、覆盖、阶段、禁用词、字段）+ **人工通读**。本报告只陈述实际执行过的检查。

## 1. 检查结论总览

| # | 检查项 | 结果 | 依据 |
|---|---|---|---|
| 1 | PRD 与 ROADMAP 功能范围一致 | ✅ | 31 个 REQ 全部映射到 ≥1 个 TASK（ROADMAP）与 ≥1 个 TEST；ROADMAP 中引用的 REQ/API/TEST 编号全部在定义文档中存在 |
| 2 | ARCHITECTURE 与目录结构一致 | ✅（人工） | 目录树（ARCH §6）与 CODING_STANDARDS §3、DEPLOYMENT（`alembic/`、`app/scripts/`）、TESTING（`tests/unit/integration/api/e2e/perf`）使用同一套路径；阶段 1 不创建 `cache/`、`ws.py`、Docker 文件 |
| 3 | DATABASE 与 API_SPEC 字段一致 | ✅ | 脚本提取 API_SPEC 中全部 JSON 键，除明确列出的派生字段（如 `item_count`、`available`、`total_quantity`）外均存在于 DATABASE；快照字段映射见 DATABASE §3.7 |
| 4 | SECURITY 与 API_SPEC 认证权限一致 | ✅（人工） | API_SPEC §11 权限速查与 SECURITY §4 权限矩阵一致；全部 10 个管理员接口由 TEST-011 参数化覆盖；越权统一 404 |
| 5 | TESTING 覆盖全部核心业务规则 | ✅ | 31 个 REQ 均有测试；28 个 API 均有测试；88 个测试均归属到某个 TASK；BR-001~BR-012 均出现在追踪矩阵 §3 |
| 6 | ROADMAP 与四阶段路线一致 | ✅ | 阶段 1=第 1–3 周、阶段 2=第 4 周、阶段 3=第 5 周、阶段 4=第 6–7 周；脚本校验：没有任何测试早于其依赖的 REQ/API 所属阶段 |
| 7 | 第一阶段能否不依赖 Redis/PostgreSQL/WebSocket 独立运行 | ✅ | `requirements.txt` 生效行仅含阶段 1 依赖（无 redis/asyncpg）；ARCH §13 定义 `CACHE_ENABLED=false`、`REALTIME_ENABLED=false` 与 NoOp 发布器；阶段 1 门禁要求「不启动 Redis/PostgreSQL/WebSocket/Docker」 |
| 8 | 第二阶段是否明确数据迁移与代码调整任务 | ✅ | ARCH §10（10 步改造）、DATABASE §7（类型、序列、顺序、校验、回滚）、ROADMAP TASK-401~406、TEST-065~067 |

## 2. 自动检查明细

| 检查 | 结果 |
|---|---|
| 编号定义数量 | REQ 31、NFR 8、BR 12、ASM 20、API 28、TEST 88、SEC 16、TASK 33、ADR 19 |
| 被引用但未定义的编号 | 0 |
| 区间写法（如 `TEST-048~053`）中含未定义编号 | 0 |
| 无测试的 REQ / 无测试的 API / 无任务的 REQ | 0 / 0 / 0 |
| API 总览表与各接口小节的「方法 + 路径」是否一致 | 28/28 一致 |
| 测试阶段早于其 REQ/API 阶段 | 0 |
| Markdown 代码围栏是否成对 | 全部成对 |
| Mermaid 图数量 | PRD 3（下单/取消流程、状态机）、ARCHITECTURE 4（总体架构、时序、缓存、实时）、DATABASE 1（ER） |
| 禁用/冲突内容（旧方案命令与锁文件、其他环境管理工具、`conda install` 装包、裸 `pip` 命令） | 0 处残留 |
| 裸 `pip install` 写法 | 0（全部为 `python -m pip`） |
| Pub/Sub 被描述为可靠/持久化队列 | 0 处 |

## 3. 检查中发现并已修正的问题

| 问题 | 处理 |
|---|---|
| CODING_STANDARDS 的禁止项里点名了其他环境管理工具，与「文档中不残留旧方案」的约束冲突 | 改为「禁止使用 Conda + pip 之外的任何环境/依赖管理工具」 |
| ARCHITECTURE §6 一句话表述含糊（阶段 1 目录哪些存在） | 改为明确：阶段 1 不创建 `cache/`、`ws.py`、Docker 文件，`realtime/` 仅放 NoOp 发布器 |
| 设计冲突：PATCH 商品若允许 `is_active=true` 则与「软删除不可恢复」矛盾 | `PATCH /products` 不暴露 `is_active`，删除仅走 DELETE（ASM-005） |
| 设计冲突：WebSocket 用 URL 携带 token 会进入访问日志 | 改为连接后首条消息认证（API-027、SECURITY §9） |
| 设计冲突：商品缓存含 `stock`，可能被误当作下单依据 | 明确缓存库存仅展示、下单只读数据库，并设 TEST-071 专项验证（BR-007） |
| Docker 若换用非 Conda 基础镜像，将与「统一 Conda + pip」冲突 | Dockerfile 基于 Conda 镜像，并以 ADR-015 记录代价 |

## 4. 已知差异与说明（非缺陷）

- API-009~014 的阶段标为 1，但关联了阶段 3 的 REQ-022/023：接口在阶段 1 就存在，缓存与失效是第三阶段对它们的**增强**，对应测试（TEST-068~074）已标为阶段 3。
- TEST-087、TEST-088 编号靠后，是后补的安全类用例，按主题归入第 1 周与第 2 周任务。

## 5. 本次实际验证与未验证事项

**已验证**
- 在 Python 3.12.3 下，`requirements-dev.txt` 能成功安装，`python -m pip check` 通过；追加阶段 2/3 的增量依赖（`asyncpg`、`redis`、`pytest-asyncio`、`SQLAlchemy[asyncio]`）后 `pip check` 仍通过。
- 最小冒烟：FastAPI `TestClient` 可正常响应；pwdlib Argon2 哈希/校验可用；PyJWT 可导入。
- SQLite 3.45.1 上验证了文档中的核心 SQL 思路：条件扣库存 + `RETURNING` 第二次扣减返回 0 行；CHECK 阻止负库存；`PENDING→CANCELLED` 条件更新第二次影响 0 行；外键在 `PRAGMA foreign_keys=ON` 下生效。
- Compose 示例 YAML 可被解析（5 个服务）。

**未验证（需你在开工后确认）**
- Mermaid 图未在渲染器中预览，请在支持 Mermaid 的编辑器中查看。
- Dockerfile、docker-compose 未实际构建运行；`continuumio/miniconda3` 的标签需在首次构建后固定（ASM-016）。
- Alembic 迁移、业务代码尚未编写（按要求只交付文档）；PostgreSQL 与 Redis 相关行为将在第 4–6 周通过测试验证。
- 依赖版本为 2026-06 知识截止前的稳定组合；升级前请重跑 `pip check` 与全量测试。

## 6. 后续维护规则

每次修改需求、接口或表结构时，同步更新对应的 REQ/API/TEST/TASK 编号及 [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md)，并重新检查本报告第 1 节的 8 项。

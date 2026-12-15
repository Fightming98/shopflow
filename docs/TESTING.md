# ShopFlow 测试规范

## 1. 测试目标与原则

1. **每条核心业务规则（BR-001~BR-012）至少有一个自动化测试**，每个 REQ 至少有一个 TEST（见 [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md)）。
2. 测试是阶段验收的唯一标准：**阶段验收 = 该阶段所有 TEST 通过 + 质量检查通过**。
3. 测试之间互相独立：每个用例使用全新数据库，不依赖执行顺序。
4. 并发与事务类测试优先级最高（库存与订单是系统的核心风险）。

## 2. 测试分层

| 层级 | 范围 | 特点 | 工具 | 目录 |
|---|---|---|---|---|
| 单元测试 | 单个函数/类：密码哈希、JWT、金额计算、配置校验 | 不连数据库、不走 HTTP，毫秒级 | pytest | `tests/unit/` |
| 集成测试 | Service + Repository + 真实数据库：事务、回滚、并发、约束、迁移、缓存 | 连接测试数据库 | pytest | `tests/integration/` |
| API 测试 | 通过 HTTP 调用接口：状态码、响应体、认证权限 | 使用 `TestClient`（阶段 2 起 `httpx.AsyncClient`） | pytest + httpx | `tests/api/` |
| 端到端业务测试 | 串联多个接口的完整业务流程 | 少而精，覆盖主流程 | pytest + httpx | `tests/e2e/` |
| 性能测试 | 缓存前后延迟与吞吐对比 | 不进常规 CI，手动运行 | `httpx.AsyncClient` + asyncio 脚本 | `tests/perf/` |

测试金字塔：单元多、集成适中、E2E 少。

## 3. 测试环境与约定

- 阶段 1：SQLite。普通用例使用内存库（`sqlite://` + `StaticPool`）；**并发用例**使用临时文件库（`tmp_path`），因为内存库无法跨线程共享。
- `tests/conftest.py` 提供 fixture：`db_session`、`client`、`user_token`、`admin_token`、`make_product`、`make_user`。
- 通过 FastAPI 的 `app.dependency_overrides[get_db]` 注入测试 Session，**不**修改业务代码。
- 阶段 2：测试库改为独立 PostgreSQL 数据库（`TEST_DATABASE_URL`）；阶段 3/4 用例用 marker（`phase3`、`phase4`）标记，未启动 Redis 时自动跳过。
- 测试数据由工厂函数创建，**金额一律整数分**。
- 禁止使用 `sleep` 等待缓存过期：TTL 测试通过可注入的时钟或极短 TTL（如 1 秒）实现。

### 常用命令

```bash
python -m pytest                              # 全部（自动跳过未启用阶段的用例）
python -m pytest -m "unit or integration"     # 只跑单元+集成
python -m pytest tests/api -k order           # 只跑订单相关 API 测试
python -m pytest --cov=app --cov-report=term-missing
ruff check . && ruff format --check .
python -m pip check
```

## 4. 通用验收标准

| 项 | 标准 |
|---|---|
| 阶段验收 | 该阶段及之前所有 TEST 通过，无跳过（应启用的 marker 不得 skip） |
| 覆盖率 | 整体行覆盖率 ≥ 80%，`app/services/` ≥ 90% |
| 代码质量 | `ruff check .` 与 `ruff format --check .` 无告警 |
| 依赖健康 | `python -m pip check` 通过 |
| 回归 | 进入下一阶段前，上一阶段全部测试保持通过 |
| 缺陷修复 | 每个 bug 修复必须附带能复现它的测试 |

## 5. 测试用例清单

层级说明：单元 / 集成 / API / WebSocket / E2E / 性能 / 部署 / 回归。

<!--TEST_TABLE-->
| 编号 | 层级 | 测试场景 | 关联 REQ | 关联 API | 阶段 |
|---|---|---|---|---|---|
| TEST-001 | API | 注册成功返回 201 与用户信息 | REQ-001 | API-001 | 1 |
| TEST-002 | API | 重复邮箱（含大小写变体）注册返回 409 EMAIL_ALREADY_EXISTS | REQ-001 | API-001 | 1 |
| TEST-003 | API | 邮箱格式非法、弱密码（过短/无数字/无字母）返回 422 | REQ-001 | API-001 | 1 |
| TEST-004 | 集成 | 数据库中 password_hash 为 Argon2 哈希串，不等于明文且可校验 | REQ-001 | — | 1 |
| TEST-005 | API | 登录成功返回 access_token 与 expires_in | REQ-002 | API-002 | 1 |
| TEST-006 | API | 密码错误与邮箱不存在返回相同的 401 INVALID_CREDENTIALS | REQ-002 | API-002 | 1 |
| TEST-007 | API | 停用账号登录返回 403 ACCOUNT_DISABLED | REQ-002 | API-002 | 1 |
| TEST-008 | 单元 | JWT 过期、篡改、错误密钥、缺少 sub 均校验失败 | REQ-002 | — | 1 |
| TEST-009 | API | 无 token / 错误 token 访问 /users/me 返回 401 | REQ-003 | API-003 | 1 |
| TEST-010 | API | /users/me 返回当前用户且不含 password_hash | REQ-003 | API-003 | 1 |
| TEST-011 | API | 普通用户访问全部管理员接口返回 403（参数化覆盖） | REQ-004 | API-006, API-007, API-008, API-011, API-012, API-013, API-014, API-024, API-025, API-026 | 1 |
| TEST-012 | API | 公开查询分类列表与详情 | REQ-005 | API-004, API-005 | 1 |
| TEST-013 | API | 管理员创建分类成功返回 201 | REQ-005 | API-006 | 1 |
| TEST-014 | API | 分类名重复返回 409 CATEGORY_NAME_EXISTS | REQ-005 | API-006, API-007 | 1 |
| TEST-015 | API | 管理员更新分类 | REQ-005 | API-007 | 1 |
| TEST-016 | API | 删除空分类 204；含商品分类返回 409 CATEGORY_HAS_PRODUCTS | REQ-005 | API-008 | 1 |
| TEST-017 | API | 分类不存在返回 404 CATEGORY_NOT_FOUND | REQ-005 | API-005, API-007, API-008 | 1 |
| TEST-018 | API | 商品列表分页，total/page/page_size 正确 | REQ-006 | API-009 | 1 |
| TEST-019 | API | 按分类、关键字、价格区间、排序筛选商品 | REQ-006 | API-009 | 1 |
| TEST-020 | API | 列表与详情只含上架商品，下架商品详情 404 | REQ-006, REQ-007 | API-009, API-010 | 1 |
| TEST-021 | API | 管理员创建商品，price_cents 为整数 | REQ-007, REQ-008 | API-011 | 1 |
| TEST-022 | API | price_cents 为浮点/0/负数、库存为负返回 422 | REQ-008 | API-011, API-012 | 1 |
| TEST-023 | API | 管理员部分更新商品 | REQ-007 | API-012 | 1 |
| TEST-024 | API | 删除为软删除：列表不可见，历史订单详情仍显示商品快照 | REQ-007, REQ-013 | API-013, API-022 | 1 |
| TEST-025 | 单元 | 订单小计与总额计算全程为整数，无浮点 | REQ-008 | — | 1 |
| TEST-026 | API | 商品不存在返回 404 PRODUCT_NOT_FOUND | REQ-006 | API-010, API-012, API-013 | 1 |
| TEST-027 | API | 管理员增加/减少库存 | REQ-009 | API-014 | 1 |
| TEST-028 | API | 调减后库存为负被拒绝 409 STOCK_INSUFFICIENT，库存不变 | REQ-009 | API-014 | 1 |
| TEST-029 | API | 加购成功返回 201 | REQ-010 | API-016 | 1 |
| TEST-030 | API | 重复加购累加数量，累加超过 99 返回 422 | REQ-010, REQ-011 | API-016 | 1 |
| TEST-031 | API | 加购下架商品 409 PRODUCT_UNAVAILABLE，不存在商品 404 | REQ-011 | API-016 | 1 |
| TEST-032 | API | 数量为 0、负数、超过 99 返回 422 | REQ-011 | API-016, API-017 | 1 |
| TEST-033 | API | 修改购物车项数量 | REQ-010 | API-017 | 1 |
| TEST-034 | API | 删除单项与清空购物车 | REQ-010 | API-018, API-019 | 1 |
| TEST-035 | API | 购物车返回小计与合计（整数分），下架商品标记 available=false | REQ-010, REQ-008 | API-015 | 1 |
| TEST-036 | API | 用户 A 无法读取/修改/删除用户 B 的购物车项（404） | REQ-021 | API-017, API-018 | 1 |
| TEST-037 | API | 未登录访问购物车接口返回 401 | REQ-010 | API-015 | 1 |
| TEST-038 | 集成 | 下单成功：订单、明细、库存扣减、购物车清空同在一个事务 | REQ-012, REQ-014 | API-020 | 1 |
| TEST-039 | API | 空购物车下单返回 409 CART_EMPTY | REQ-012 | API-020 | 1 |
| TEST-040 | 集成 | 库存不足返回 409，订单/明细/库存/购物车全部保持原样（回滚） | REQ-012, REQ-014 | API-020 | 1 |
| TEST-041 | 集成 | 多商品下单第二项失败，第一项已扣库存被回滚 | REQ-012 | API-020 | 1 |
| TEST-042 | 集成 | 快照：下单后修改商品名称与价格，订单详情仍为下单时数据 | REQ-013 | API-022 | 1 |
| TEST-043 | 集成 | 并发超卖：库存 1，N 个并发下单只有 1 个成功，库存不为负 | REQ-014 | API-020 | 1 |
| TEST-044 | 单元 | 订单总额等于明细小计之和，小计等于单价乘数量 | REQ-008, REQ-012 | API-020 | 1 |
| TEST-045 | API | 订单列表仅含本人订单，支持状态过滤与分页 | REQ-015 | API-021 | 1 |
| TEST-046 | API | 订单详情含明细快照 | REQ-015, REQ-013 | API-022 | 1 |
| TEST-047 | API | 他人订单的详情与取消均返回 404 | REQ-021 | API-022, API-023 | 1 |
| TEST-048 | API | 取消 PENDING 订单成功并恢复库存 | REQ-016 | API-023 | 1 |
| TEST-049 | 集成 | 重复取消返回 409 INVALID_ORDER_STATUS，库存只恢复一次 | REQ-016 | API-023 | 1 |
| TEST-050 | API | PAID/SHIPPED/COMPLETED 订单用户不可取消（409） | REQ-016 | API-023 | 1 |
| TEST-051 | 集成 | 并发取消同一订单，只有一次成功，库存只恢复一次 | REQ-016 | API-023 | 1 |
| TEST-052 | 集成 | 商品已下架后取消订单，库存仍被恢复 | REQ-016 | API-023 | 1 |
| TEST-053 | 集成 | 恢复库存步骤失败时整个取消回滚，订单状态不变 | REQ-016 | API-023 | 1 |
| TEST-054 | API | 管理员查看全部订单（按用户/状态筛选）与任意订单详情 | REQ-018 | API-024, API-026 | 1 |
| TEST-055 | API | 合法流转 PENDING→PAID→SHIPPED→COMPLETED | REQ-017 | API-025 | 1 |
| TEST-056 | API | 非法流转返回 409 INVALID_ORDER_STATUS（如 PENDING→SHIPPED、终态再变更） | REQ-017 | API-025 | 1 |
| TEST-057 | API | 管理员取消 PAID 订单并恢复库存 | REQ-016, REQ-017 | API-025 | 1 |
| TEST-058 | 集成 | 并发：同一订单同时 PAID 与 CANCELLED，仅一个生效且库存正确 | REQ-017 | API-025 | 1 |
| TEST-059 | API | 统一错误格式（401/403/404/409/422/500），500 不泄露堆栈 | REQ-019 | API-001, API-009, API-020 | 1 |
| TEST-060 | API | 健康检查返回 200 | REQ-020 | API-028 | 1 |
| TEST-061 | 集成 | 日志中不含密码、token、password_hash | REQ-002, REQ-019 | — | 1 |
| TEST-062 | 集成 | Alembic upgrade head 建出全部表，downgrade base 可回退 | REQ-031 | — | 1 |
| TEST-063 | 集成 | CHECK 约束：直接写入负库存、非正价格、非法状态均失败 | REQ-031, REQ-008, REQ-014 | — | 1 |
| TEST-064 | 集成 | 外键约束生效（PRAGMA foreign_keys=ON），引用不存在的记录失败 | REQ-031 | — | 1 |
| TEST-065 | 回归 | 阶段 1 全量 API/集成测试在 AsyncSession + PostgreSQL 下通过，API 契约不变 | REQ-029 | — | 2 |
| TEST-066 | 集成 | SQLite→PostgreSQL 数据迁移：各表行数一致、金额与库存合计一致、外键完整 | REQ-030 | — | 2 |
| TEST-067 | 集成 | PostgreSQL 上重跑并发下单与并发取消测试 | REQ-029, REQ-014, REQ-016 | API-020, API-023 | 2 |
| TEST-068 | 集成 | 商品详情第二次读取命中缓存 | REQ-022 | API-010 | 3 |
| TEST-069 | 集成 | TTL 到期后回源数据库并重建缓存 | REQ-022 | API-010 | 3 |
| TEST-070 | 集成 | 修改/删除商品、调整库存后缓存被主动失效，立即读到新值 | REQ-023 | API-010, API-011, API-012, API-013, API-014 | 3 |
| TEST-071 | 集成 | 缓存中库存为脏值（显示有货）而数据库为 0 时，下单仍失败 | REQ-022, REQ-014 | API-020 | 3 |
| TEST-072 | 集成 | Redis 不可用时接口降级回源数据库，业务正常 | REQ-024 | API-009, API-010 | 3 |
| TEST-073 | 集成 | 不存在的商品写入空值缓存（短 TTL），防止缓存穿透 | REQ-022 | API-010 | 3 |
| TEST-074 | 性能 | 基准脚本输出缓存开启前后 P50/P95/QPS 对比并保存报告 | REQ-025 | API-009, API-010 | 3 |
| TEST-075 | WebSocket | 连接后未在 5 秒内发送 auth，或格式错误，连接被 4401 关闭 | REQ-026 | API-027 | 4 |
| TEST-076 | WebSocket | 无效、篡改或过期 token 被 4401 关闭 | REQ-026 | API-027 | 4 |
| TEST-077 | WebSocket | 订阅他人订单被 4403 关闭；订单不存在被 4404 关闭 | REQ-026 | API-027 | 4 |
| TEST-078 | WebSocket | 订单状态变更后，订阅者收到 order_status_changed 消息 | REQ-026 | API-025, API-027 | 4 |
| TEST-079 | WebSocket | 管理员可订阅任意订单 | REQ-026 | API-027 | 4 |
| TEST-080 | 集成 | 双实例：实例 B 变更订单状态，连接在实例 A 的客户端收到消息 | REQ-027 | API-025, API-027 | 4 |
| TEST-081 | 集成 | 断线重连/漏消息后，通过 GET 订单获取最新权威状态（Pub/Sub 不补发） | REQ-027 | API-022, API-027 | 4 |
| TEST-082 | 集成 | Redis 不可用时状态变更仍成功写库，仅实时推送丢失 | REQ-027 | API-025 | 4 |
| TEST-083 | 部署 | docker compose up 后迁移完成，两个实例 /health 均返回 200 | REQ-028 | API-028 | 4 |
| TEST-084 | E2E | 注册→登录→浏览→加购→下单→查看订单 | REQ-001, REQ-002, REQ-006, REQ-010, REQ-012, REQ-015 | API-001, API-002, API-009, API-016, API-020, API-022 | 1 |
| TEST-085 | E2E | 下单→取消→库存恢复→再次下单成功 | REQ-012, REQ-016 | API-010, API-020, API-023 | 1 |
| TEST-086 | E2E | 管理员推进订单 PAID→SHIPPED→COMPLETED，用户 WebSocket 收到通知 | REQ-017, REQ-026 | API-025, API-027 | 4 |
| TEST-087 | 单元 | 配置校验：缺少或过短的 JWT_SECRET_KEY 导致应用拒绝启动 | REQ-002 | — | 1 |
| TEST-088 | API | 关键字含 % _ ' ; 等字符不报错、不改变查询语义 | REQ-006 | API-009 | 1 |
<!--/TEST_TABLE-->

## 6. 各模块必要测试场景（摘要）

| 模块 | 必须覆盖的场景 | 用例 |
|---|---|---|
| 认证 | 注册成功/重复/弱密码；登录成功/失败/停用；token 过期/篡改；密码哈希；密钥校验 | TEST-001~011、TEST-087 |
| 分类 | 增删改查、重名、删除受限、权限 | TEST-012~017 |
| 商品 | 分页筛选、软删除、整数金额、权限、关键字注入 | TEST-018~026、TEST-088 |
| 库存 | 增减、不得为负 | TEST-027~028 |
| 购物车 | 增删改、累加、上限、下架商品、隔离 | TEST-029~037 |
| 订单创建 | 事务原子、回滚、快照、并发超卖 | TEST-038~044 |
| 订单查询 | 本人隔离、过滤、详情 | TEST-045~047 |
| 取消订单 | 状态条件、幂等、并发、库存恢复 | TEST-048~053 |
| 管理订单 | 状态机、非法流转、并发 | TEST-054~058 |
| 横切 | 统一错误、健康检查、日志脱敏、迁移与约束 | TEST-059~064 |
| 阶段 2 | 异步回归、数据迁移、PG 并发 | TEST-065~067 |
| 阶段 3 | 缓存命中/过期/失效/降级/一致性/性能 | TEST-068~074 |
| 阶段 4 | WebSocket 认证权限、推送、Pub/Sub 多实例、可靠性边界、Compose | TEST-075~083 |
| E2E | 购物、取消、管理员处理 + 通知 | TEST-084~086 |

## 7. 关键测试的实现要点

**并发超卖（TEST-043）**：库存设为 1，用多个线程（阶段 2 起用 `asyncio.gather`）同时对不同用户发起下单；断言「成功数 = 1、失败数 = N-1、最终库存 = 0、订单数 = 1」。

**重复/并发取消（TEST-049、051）**：对同一订单连续取消两次、并发取消多次；断言只有一次成功、库存只增加订单数量、其余返回 `409 INVALID_ORDER_STATUS`。

**事务回滚（TEST-040、041、053）**：购物车含两个商品，第二个库存不足（或用 `monkeypatch` 让恢复库存步骤抛异常）；断言所有表恢复原状。

**缓存与库存分离（TEST-071）**：先读取商品使其进入缓存（库存 10），再直接用 SQL 把数据库库存改为 0，然后下单；断言下单失败——证明下单读的是数据库，不是缓存。

**Pub/Sub 不可靠性（TEST-081、082）**：这两个测试**用来记录并验证限制**：Redis 不可用或订阅者离线时不会补发消息，但数据库状态正确，客户端通过 GET 对账。

## 8. 阶段验收对照

| 阶段 | 通过条件 |
|---|---|
| 1（第 1–3 周） | TEST-001~064、084、085、087、088 全部通过；覆盖率达标；不启动 Redis/PostgreSQL 即可运行 |
| 2（第 4 周） | 阶段 1 全部测试在 AsyncSession + PostgreSQL 下通过（TEST-065）；TEST-066、067 通过 |
| 3（第 5 周） | TEST-068~074 通过；关闭 Redis 后阶段 1 测试仍全部通过 |
| 4（第 6–7 周） | TEST-075~083、086 通过；`docker compose up` 后全部服务健康 |

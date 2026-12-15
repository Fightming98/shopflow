# ShopFlow 第 3 周实施报告

- 实施日期：2026-12-15
- 运行环境：Conda `shopflow`，Python 3.12.16
- 范围：阶段 1 第 3 周，TASK-301 ~ TASK-305（订单与事务、阶段 1 验收）
- 最终验收结论：**PASS**（详见 §12）

## 1. 项目环境与 Git 状态

| 项 | 实际结果 |
| --- | --- |
| Conda 环境 | `shopflow` |
| Python 解释器 | `D:\python\Anaconda\envs\shopflow\python.exe`（Python 3.12.16；系统默认 `python` 指向 base 3.12.4，本周所有命令均显式使用 shopflow 解释器） |
| `python -m pip check` | `No broken requirements found.` |
| Git 分支 | `master` |
| 本周起始 Commit | `9c7cb3e`（`docs: 新增第 2 周实施报告`） |
| 本周最终提交 | `docs: record ShopFlow stage 1 MVP implementation`（本报告所在提交，即 `v0.1.0` 标签指向的提交） |
| Alembic 当前版本 | `5c9118055a8d (head)` |
| 开发前测试基线 | 192 passed / 0 failed / 0 skipped；工作区存在用户未跟踪的 `app/scripts/seed_data.py`，含该文件时整体覆盖率 88%（不含该用户文件对应第 2 周报告的 95%）；`app/services/` 97.7%；`ruff check`、`ruff format --check`、`pip check`、Alembic 检查均通过 |

> 用户未跟踪文件 `Prompt/第2周开发任务_Prompt.md`、`Prompt/第3周开发任务_Prompt.md`、`app/scripts/seed_data.py` 全程保持未修改、未提交，也未通过重置或清理工作区掩盖差异。

## 2. 任务完成情况

| TASK | 开发内容 | 状态 | 关联测试 | 结果 |
| --- | --- | --- | --- | --- |
| TASK-301 | 创建订单事务（条件扣库存、快照、整数分、清空购物车、回滚、并发防超卖） | 完成 | TEST-038~044 | 全部通过（含真实多线程并发超卖测试与数据库唯一约束冲突重试） |
| TASK-302 | 用户订单列表与详情、状态筛选、分页、用户数据隔离、快照展示 | 完成 | TEST-045~047 | 全部通过；补齐 TEST-042 的 API-022 详情快照验证 |
| TASK-303 | 取消订单（状态条件更新、库存恢复、重复/并发幂等、下架恢复、失败回滚） | 完成 | TEST-048~053 | 全部通过（含重复取消、5 线程并发取消、恢复失败回滚） |
| TASK-304 | 管理员订单列表/详情、订单状态机、管理员取消、权限与遗留测试补齐 | 完成 | TEST-054~058、TEST-011（API-024~026） | 全部通过；补齐 TEST-024、TEST-025、TEST-059 订单相关用例 |
| TASK-305 | 阶段 1 E2E 业务闭环、全量回归、验收门禁、文档与 `v0.1.0` 标签 | 完成 | TEST-084、TEST-085、阶段 1 门禁 | 全部通过（E2E 3 个、全量 275 passed、`v0.1.0` 已创建） |

## 3. 订单事务说明

### 3.1 订单创建事务边界

`OrderService.create_order()` 是唯一事务边界，单次下单在 `_create_order_once()` 内按顺序执行：

1. `CartRepository.list_items_for_order(user_id)` 按 `product_id` 升序读取当前用户购物车项；购物车为空抛出 `409 CART_EMPTY`。
2. 对每个购物车项调用 `ProductRepository.deduct_stock()`，执行原子条件更新并取回更新瞬间的商品名称与单价：

   ```sql
   UPDATE products
      SET stock = stock - :quantity, updated_at = :now
    WHERE id = :product_id
      AND is_active = TRUE
      AND stock >= :quantity
   RETURNING name, price_cents
   ```

   受影响行数为 0 时先回滚已扣减的前序商品，再查询商品区分原因：不存在或已下架映射为 `409 PRODUCT_UNAVAILABLE`，否则映射为 `409 STOCK_INSUFFICIENT`（`details` 含 `product_id`、`requested`、`available`）。
3. 使用 `app/core/money.py` 的 `multiply_cents()` / `sum_cents()` 以整数分计算每行小计与订单总额。
4. 生成 `SF + UTC YYYYMMDDHHMMSS + 6 位随机数` 订单号并预检占用；插入 `orders`（`status=PENDING`）与 `order_items`（保存快照名称、快照单价、数量、小计）。
5. `CartRepository.delete_all_for_user(user_id)` 清空购物车。
6. 全部成功后 `commit()`；任何异常（库存不足、商品不可用、订单/明细写入失败、订单号冲突等）在 `except` 中 `rollback()`，保证库存、订单、明细、购物车整体原子一致。

### 3.2 库存扣减策略与并发防超卖

- 使用数据库条件更新（判断与修改在同一条 SQL 内），未采用「先 SELECT 再在 Python 判断后 UPDATE」。
- 多商品按 `product_id` 升序逐项处理，降低死锁风险。
- 订单号预检重复后重新生成；并发下若仍触发 `UNIQUE (order_no)` 约束，捕获 `IntegrityError` 后回滚整笔事务并重试（最多 5 次，DATABASE/ASM-018），不会覆盖已有订单；重试耗尽后抛出原异常由统一异常处理返回 500。
- Repository 全部只 `flush()`，不单独 `commit()`；由 OrderService 统一提交/回滚。
- 并发验证（TEST-043）：临时文件 SQLite（`WAL` + `PRAGMA foreign_keys=ON` + `busy_timeout=5000`）上 5 个线程各自独立 Session 同时抢购库存为 1 的商品，结果成功 1 单、`STOCK_INSUFFICIENT` 4 单、无任何 `OperationalError` 等非业务异常，最终库存 0、订单 1、明细 1；成功用户购物车清空，失败用户购物车保留（回滚）。

### 3.3 商品快照与金额

- 订单明细名称/单价直接来自扣减库存语句的 `RETURNING`，取到的是数据库扣减瞬间的值，避免「读价格」与「扣库存」之间改价。
- 订单详情统一基于 `order_items` 的快照字段输出 `product_name` / `unit_price_cents`；域名映射在 `OrderItemRead` Schema 中完成（`validation_alias`）。
- 测试覆盖：下单后管理员改名/改价（TEST-042）、软删除（TEST-024）后历史订单仍返回原始名称、单价与小计；订单总额始终等于明细小计之和，JSON 字段均为 Python `int`。

### 3.4 事务失败场景覆盖

| 场景 | 测试 |
| --- | --- |
| 购物车为空 | TEST-039（`409 CART_EMPTY`） |
| 库存不足，全部表回滚 | TEST-040 |
| 多商品第二项库存不足，第一项已扣库存回滚 | TEST-041 |
| 订单明细写入中途抛异常，库存/订单/明细/购物车全回滚 | `test_create_order_rolls_back_when_order_item_write_fails` |
| 商品软删除/下架 | `test_create_order_product_unavailable_rolls_back` |
| 订单号冲突预检重试与数据库唯一冲突重试 | `test_order_no_collision_retries_with_new_number`、`test_order_no_db_conflict_retries_whole_transaction` |
| 编号生成耗尽时回滚库存与购物车 | `test_order_no_generation_exhausted_rolls_back_stock` |

## 4. 订单取消说明

- **合法状态迁移**：普通用户仅可取消本人 `PENDING` 订单；`PAID`、`SHIPPED`、`COMPLETED`、`CANCELLED` 返回 `409 INVALID_ORDER_STATUS`（TEST-050）。
- **原子状态迁移**：`OrderRepository.update_status_conditional()` 执行带 `WHERE id = :id AND user_id = :uid AND status = 'PENDING'` 的 `UPDATE`，同时写入 `status='CANCELLED'`、`cancelled_at`、`updated_at`；以受影响行数判断成功，不依赖 Python 的 if 判断。
- **库存恢复**：仅当状态更新影响 1 行时，才在同一事务内按订单明细（`product_id` 升序）执行 `stock = stock + :quantity`；恢复语句不检查 `is_active`，因此商品已软删除/下架仍恢复库存（TEST-052）。
- **幂等与并发**：重复/并发取消在第 1 步条件更新时只有一次能影响 1 行，其余请求回滚并返回 `409`，因此库存只恢复一次。并发验证（TEST-051）使用临时文件 SQLite + 5 个线程各自独立 Session，结果成功 1 次、409 4 次、最终库存恰好加回一次、`cancelled_at` 有值。
- **失败回滚**：恢复库存影响行数不为 1 或抛出异常时，`except` 整体回滚订单状态更新与已恢复库存（TEST-053），订单保持 `PENDING`、`cancelled_at` 为空、库存不变。
- **越权隔离**：取消 SQL 带 `user_id` 条件，他人订单与不存在订单统一返回 `404 ORDER_NOT_FOUND`（TEST-047）；状态更新成功后通过列表/详情接口直接读取新的 `CANCELLED` 与 `cancelled_at`。

## 5. 管理员订单管理说明

- **列表**：`GET /api/v1/admin/orders`（API-024），支持 `page`、`page_size`、`status`、`user_id` 筛选，响应同 API-021 并附加 `user_id`；列表项用相关子查询计算 `item_count`，不泄露 `email`、`password_hash` 等认证字段。
- **详情**：`GET /api/v1/admin/orders/{order_id}`（API-026），不受订单归属限制，返回订单主记录、`user_id` 与明细快照。
- **状态机**：`OrderService.ORDER_STATUS_TRANSITIONS` 定义合法流转；`update_order_status()` 通过 `UPDATE ... WHERE id = :id AND status IN (:allowed_from)` 条件更新，并发下仅一次成功。

| from | 允许的 to |
| --- | --- |
| `PENDING` | `PAID`、`CANCELLED` |
| `PAID` | `SHIPPED`、`CANCELLED` |
| `SHIPPED` | `COMPLETED` |
| `COMPLETED` / `CANCELLED` | 无（终态不可变） |

- **管理员取消**：`PATCH /api/v1/admin/orders/{id}/status` 目标为 `CANCELLED` 时，仅允许当前状态为 `PENDING` 或 `PAID`；以读取到的当前状态作为条件更新期望值，同一事务内恢复库存并写入 `cancelled_at`，重复取消返回 `409`。这保证并发 `PAID` 与 `CANCELLED` 只有一个迁移生效（TEST-058），多个管理员同时取消也只执行一次有效迁移与一次库存恢复。
- **事件发布预留**：新增 `app/realtime/event_publisher.py`，定义 `OrderEventPublisher`、`OrderStatusChangedEvent` 与阶段 1 的 `NoOpPublisher`；取消与状态变更只在事务提交成功后调用发布钩子，阶段 1 不引入 Redis。
- **权限测试结果**：`tests/api/test_permissions.py` 中 TEST-011 参数化覆盖全部 10 个管理员接口（API-006~008、011~014、024~026）× 3 种场景（匿名 401、普通用户 403、管理员通过权限检查并完成真实业务操作），共 30 个接口级参数化用例 + 3 个原依赖探测用例，全部通过。

## 6. 第一、二周遗留测试补齐情况

| 遗留项 | 补齐内容 | 实际结果 |
| --- | --- | --- |
| TEST-011 | 新增 API-024 / API-025 / API-026 的匿名/普通用户/管理员三类权限用例；管理员场景均先通过业务接口创建真实订单，再验证列表返回该订单、状态推进成功为 `PAID`、详情返回对应订单 | 完整补齐，全部通过（10 个管理员接口全量覆盖） |
| TEST-024 | 保留第 2 周已有的软删除持久化断言；新增 API-013 + API-022 接口级用例：下单后管理员软删除商品，商品详情返回 404，历史订单详情与列表仍返回原名称/单价/小计/总额 | 完整补齐，API-022 订单详情部分通过 |
| TEST-025 | 保留原有金额工具单测；新增 API-020 订单接口金额用例：多商品订单（19900×2、3500×1、990×3）小计与总额均为整数且总额等于小计之和；另补充 TEST-044 单元测试 | 完整补齐，全部通过 |
| TEST-059 | 在原有统一错误格式用例基础上，新增 API-020 相关接口级用例：未登录 401、空购物车 409 `CART_EMPTY`、收货地址为空/缺失/超长 422 字段级 `details`、库存不足 409 `STOCK_INSUFFICIENT` 含库存 details、商品下架 409 `PRODUCT_UNAVAILABLE`、未预期异常 500 `INTERNAL_ERROR` 且响应不包含堆栈/异常类型/标记字符串 | 完整补齐，全部通过 |

本周未删除任何已有测试，也未弱化任何断言；第 1、2 周 192 个测试保持通过无回归。

## 7. 文件变更记录

### 7.1 新增文件

| 文件 | 对应 TASK | 说明 |
| --- | --- | --- |
| `app/schemas/order.py` | TASK-301~304 | 订单创建、明细/详情/列表、管理员订单与状态更新请求 Schema |
| `app/repositories/order_repository.py` | TASK-301~304 | 订单写入、订单号检查、订单查询（含用户隔离）、条件状态更新、明细读取 |
| `app/services/order_service.py` | TASK-301~304 | 订单事务、条件扣库存、快照、取消、状态机、管理员订单业务与事件钩子 |
| `app/api/v1/orders.py` | TASK-301~303 | API-020 创建、API-021 列表、API-022 详情、API-023 取消 |
| `app/realtime/__init__.py` | TASK-304 | 实时能力包初始化 |
| `app/realtime/event_publisher.py` | TASK-304 | `OrderEventPublisher` 接口、事件结构、阶段 1 `NoOpPublisher` |
| `tests/integration/test_order_creation.py` | TASK-301 | TEST-038~042、TEST-044 与事务/订单号/回滚专项测试（12 个用例） |
| `tests/integration/test_order_concurrency.py` | TASK-301/304 | TEST-043 并发下单、TEST-058 并发 PAID/CANCELLED、多管理员并发取消（3 个用例） |
| `tests/integration/test_order_cancellation.py` | TASK-303 | TEST-049、TEST-051~053（5 个用例） |
| `tests/integration/test_order_service_error_paths.py` | TASK-304 | 订单号冲突耗尽、条件更新竞争 404/409 等防御分支（7 个用例） |
| `tests/api/test_orders.py` | TASK-301~304 | API-020~023 契约与隔离、TEST-024/025/042 订单相关用例 |
| `tests/api/test_admin_orders.py` | TASK-304 | TEST-054~057 管理员列表/详情/状态机/取消（15 个用例） |
| `tests/e2e/test_order_flow.py` | TASK-305 | TEST-084、TEST-085 与阶段 1 完整业务闭环 E2E（3 个用例） |
| `docs/reports/WEEK3_IMPLEMENTATION_REPORT.md` | TASK-305 | 本报告 |

### 7.2 修改文件

| 文件 | 对应 TASK | 变更 |
| --- | --- | --- |
| `app/core/exceptions.py` | TASK-301 | 新增 `CartEmptyError`、`OrderNotFoundError`、`InvalidOrderStatusError` |
| `app/repositories/cart_repository.py` | TASK-301 | 新增 `list_items_for_order()`（按 `product_id` 升序读取） |
| `app/repositories/product_repository.py` | TASK-301/303 | 新增 `deduct_stock()`（条件更新 + `RETURNING`）与 `restore_stock()`（不检查 `is_active`） |
| `app/api/v1/router.py` | TASK-301 | 挂载 `orders` 路由 |
| `app/api/v1/admin.py` | TASK-304 | 新增 API-024 / API-025 / API-026 管理员订单接口 |
| `tests/api/test_permissions.py` | TASK-304 | 补齐 API-024~026 参数化权限用例并新增订单准备辅助函数 |
| `tests/api/test_orders.py` | TASK-302~304 | 追加查询、取消、快照、隔离、TEST-024/025 订单相关用例 |
| `tests/api/test_errors.py` | TASK-304 | 追加 TEST-059 API-020 统一异常用例 |
| `tests/integration/test_order_concurrency.py` | TASK-304 | 追加 TEST-058 与多管理员并发取消用例 |
| `README.md` | TASK-305 | 更新为阶段 1 完成状态、接口一览、订单核心保证、测试统计与里程碑 |

### 7.3 未修改/未提交的用户文件

- `Prompt/第2周开发任务_Prompt.md`、`Prompt/第3周开发任务_Prompt.md`、`app/scripts/seed_data.py`：用户个人未跟踪文件，保持原样，未纳入任何提交或标签。

## 8. 数据库与 Alembic

- **是否修改 ORM 模型**：否。第 1 周建立的 `orders`、`order_items` 模型及约束/索引已完整满足第 3 周需求，本周只新增 Repository/Service/Router/Schema 与测试，未改动任何模型或 Alembic 迁移文件。
- **是否需要新的迁移**：不需要；因此无新增迁移文件编号，当前迁移仍为 `5c9118055a8d`。
- **迁移验证（全新临时 SQLite 文件）**：
  - `alembic upgrade head` 成功，生成 `alembic_version` 与 6 张业务表：`cart_items`、`categories`、`order_items`、`orders`、`products`、`users`。
  - `alembic downgrade base` 成功，仅剩 `alembic_version`。
  - 再次 `alembic upgrade head` 成功，6 张业务表恢复。
- **6 张业务表最终状态**：与第 1、2 周一致；订单相关表关键约束在本周测试中继续生效：
  - `orders`：`order_no` 唯一约束、状态枚举 CHECK、`total_amount_cents >= 0`、用户外键 RESTRICT；第 3 周订单号冲突重试测试验证唯一约束兜底。
  - `order_items`：名称/单价快照字段、`subtotal_cents = unit_price_cents_snapshot * quantity` CHECK、`order_id` 级联、`product_id` RESTRICT；快照与金额测试验证。
  - 本地开发库 `shopflow.db` 未被测试修改；所有验收使用全新临时 SQLite 文件。

## 9. 自动化测试统计

真实运行命令：`python -m pytest --cov=app --cov-report=term-missing`

| 项 | 数值 |
| --- | --- |
| 测试总数 | 275 |
| 通过 | 275 |
| 失败 | 0 |
| 跳过 | 0 |
| 运行耗时 | 40.92s（仅 1 条第三方 Starlette/anyio DeprecationWarning） |
| 整体行覆盖率 | 91%（1615 语句 / 147 未覆盖，工作区含用户未跟踪的 `app/scripts/seed_data.py` 88 条 0% 覆盖） |
| 整体行覆盖率（不含未提交的 `seed_data.py`） | 96%（1527 语句 / 59 未覆盖） |
| `app/services/` 行覆盖率 | 97.6%（457 语句 / 11 未覆盖，报告四舍五入显示 98%） |
| 本周新增 E2E 测试结果 | `tests/e2e/test_order_flow.py` 3 个用例全部通过：TEST-084、TEST-085、阶段 1 管理员参与完整闭环 |

与第 1、2 周对比：

| 指标 | 第 1 周 | 第 2 周 | 第 3 周（实际） |
| --- | --- | --- | --- |
| 测试通过数 | 62 | 192 | 275 |
| 整体覆盖率 | 91% | 95% | 91%（工作区含用户未跟踪 `seed_data.py`；不含该文件为 96%） |
| services 覆盖率 | 98%（97.6%） | 97.7% | 97.6% |

> 说明：第 2 周报告统计时工作区尚无 `app/scripts/seed_data.py`。本次开发开始前重新运行基线时，该用户未跟踪文件已存在，实际整体覆盖率为 88%（1222/142）；本周新增 83 个测试后提升至 91%。`seed_data.py` 不属于项目提交，未修改、未删除、未纳入覆盖率豁免。

### 新增/修改核心模块覆盖率（真实运行数据）

| 模块 | 语句数 | 未覆盖 | 覆盖率 |
| --- | --- | --- | --- |
| `app/api/v1/orders.py` | 26 | 0 | 100% |
| `app/api/v1/admin.py` | 29 | 0 | 100% |
| `app/schemas/order.py` | 49 | 0 | 100% |
| `app/repositories/order_repository.py` | 61 | 0 | 100% |
| `app/repositories/product_repository.py` | 63 | 0 | 100% |
| `app/repositories/cart_repository.py` | 39 | 0 | 100% |
| `app/realtime/event_publisher.py` | 15 | 0 | 100% |
| `app/services/order_service.py` | 199 | 5 | 97% |
| `app/services/` 合计 | 457 | 11 | 97.6% |

`order_service.py` 未覆盖的 5 条语句均为事务提交后的防御性「读取不到刚写入订单」或不可达分支，核心业务流程、事务回滚、并发竞争、状态机与错误映射均已覆盖。

## 10. 代码质量与独立运行验收

| 检查 | 实际结果 |
| --- | --- |
| `python --version`（shopflow 环境） | Python 3.12.16 |
| `python -m pip check` | `No broken requirements found.` |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `90 files already formatted` |
| `python -m pytest` | 275 passed / 0 failed / 0 skipped |
| `alembic current` | `5c9118055a8d (head)` |
| Alembic 临时库迁移验证 | `upgrade head` 建出 6 张业务表；`downgrade base` 成功回退；再次 `upgrade head` 成功 |
| 真实 Uvicorn 启动验证 | 在新迁移的临时 SQLite 文件上启动 `uvicorn app.main:app`，`GET /api/v1/health` 返回 200 `{"status":"ok","version":"1.0.0"}`；并完成真实 HTTP 全流程验收（管理员登录/建分类/建商品、用户注册登录、浏览、加购、下单、库存扣减、取消恢复库存、再次下单、管理员推进 PAID→SHIPPED→COMPLETED），输出 `LIVE UVICORN VERIFICATION PASSED: 22 checks` |
| SQLite 独立运行验证 | 未启动 PostgreSQL、Redis、WebSocket、Docker；仅本地 SQLite 完成迁移、启动与全流程验证 |

## 11. Git 提交和版本标签

| 任务/类型 | Commit | 提交信息 |
| --- | --- | --- |
| TASK-301 | `5edbd69` | `feat: TASK-301 implement transactional order creation` |
| TASK-302 | `51631db` | `feat: TASK-302 implement user order queries` |
| TASK-303 | `1be9b13` | `feat: TASK-303 implement safe order cancellation` |
| TASK-304 | `e1258fd` | `feat: TASK-304 implement admin order management and status machine` |
| TASK-305（测试） | `c5dcc22` | `test: TASK-305 complete stage 1 E2E and acceptance` |
| TASK-305（文档） | 本报告所在提交 | `docs: record ShopFlow stage 1 MVP implementation` |

- **是否创建 `v0.1.0`**：是（带注释标签）。
- **`v0.1.0` 对应 Commit**：`docs: record ShopFlow stage 1 MVP implementation`（本报告所在提交；标签确认信息见 `git show v0.1.0 --stat`）。
- 标签不包含任何用户未跟踪的个人文件。

## 12. 最终验收结论

**PASS**

判定依据（全部基于实际执行结果）：

1. TASK-301 ~ TASK-305 全部完成；TEST-038~058、TEST-084、TEST-085 全部通过；阶段 1 范围内的 TEST-001~064、087、088 无回归，全量 275 passed / 0 failed / 0 skipped。
2. 整体行覆盖率 91%（≥80%；不含未提交的用户脚本 `seed_data.py` 为 96%），`app/services/` 97.6%（≥90%）。
3. 订单事务原子性、回滚、快照、整数分金额、条件扣库存防超卖（真实多线程并发测试）全部验证通过。
4. 取消订单的状态条件、库存恢复、重复/并发幂等（含多管理员并发取消）、下架商品恢复、恢复失败整体回滚全部验证通过。
5. 用户订单数据隔离（他人详情/取消 404、列表只含本人）、管理员权限（10 个管理员接口 × 3 角色参数化）、订单状态机与非法流转 409 全部验证通过。
6. 遗留测试 TEST-011、TEST-024、TEST-025、TEST-059 的订单相关部分已完整补齐并通过，未删除或弱化任何测试。
7. `pip check`、`ruff check .`、`ruff format --check .`、Alembic 升级/回退、真实 `uvicorn` 启动 + SQLite 独立运行（含 22 项真实 HTTP 流程检查）全部通过。
8. 已创建带注释标签 `v0.1.0`，指向包含完整实现、测试、README 与本报告的提交。

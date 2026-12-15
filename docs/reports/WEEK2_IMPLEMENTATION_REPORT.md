# ShopFlow 第 2 周实施报告

- 实施日期：2026-12-15
- 运行环境：Conda `shopflow`，Python 3.12.16
- 范围：阶段 1 第 2 周，TASK-201 ~ TASK-204（商品管理与购物车）

## 1. 开发环境

| 项 | 实际结果 |
| --- | --- |
| Python 版本 | `3.12.16`（`D:\python\Anaconda\envs\shopflow\python.exe`，Conda 环境 `shopflow`） |
| pip check | `No broken requirements found.` |
| Git 初始状态 | 分支 `master`，HEAD `24b0d77`；仅存在未跟踪的 `Prompt/第2周开发任务_Prompt.md`（用户文件，未提交） |
| Alembic 初始版本 | `5c9118055a8d (head)` |
| 第 1 周回归基线 | 62 passed；整体覆盖率 91%（566 语句 / 49 未覆盖）；`services/` 98%（40/41，97.6%） |

> 说明：当前终端默认 `python` 指向 base 环境（3.12.4），与项目的 Conda `shopflow`（3.12.16）不同。本次所有 pytest、ruff、alembic 与验收命令均显式使用 `shopflow` 环境解释器；日常开发建议先 `conda activate shopflow`。

## 2. TASK 完成情况

| TASK | 开发任务 | 状态 | 关联 TEST | 实际验收结果 |
| --- | --- | --- | --- | --- |
| TASK-201 | 分类 CRUD（含名称唯一、删除限制） | 完成 | TEST-012~017 | 全部通过；TEST-011 分类接口权限用例通过 |
| TASK-202 | 商品查询与管理（分页/筛选/排序/软删除/整数金额） | 完成 | TEST-018~026、088 | 全部通过；TEST-059 API-009 用例通过（跨周部分见 §3） |
| TASK-203 | 库存调整（条件更新防并发负库存） | 完成 | TEST-027~028 | 全部通过；补充并发减库存集成测试通过 |
| TASK-204 | 购物车 CRUD 与用户数据隔离 | 完成 | TEST-029~037 | 全部通过；跨用户读写隔离用例通过 |

## 3. 遗留测试补齐情况

### 3.1 TEST-011 管理员接口权限（本周已实现接口）

在 `tests/api/test_permissions.py` 中新增接口级参数化用例，覆盖 7 个第 2 周管理员接口：API-006、API-007、API-008、API-011、API-012、API-013、API-014。

- 匿名访问：统一返回 `401 NOT_AUTHENTICATED`。
- 普通用户访问：统一返回 `403 PERMISSION_DENIED`。
- 管理员访问：通过权限检查并成功完成创建/更新/删除/库存调整操作（201/200/204/200）。
- 原第 1 周 `require_admin` 依赖级探测测试保留不变。
- 结果：7 接口 × 3 角色场景共 21 个参数化用例全部通过；加上原探测测试该文件共 24 个用例通过。

### 3.2 TEST-059 统一异常处理（API-009 相关）

在 `tests/api/test_errors.py` 中新增 5 个接口级用例，全部通过：

- API-009 分页参数 `page=0` → `422 VALIDATION_ERROR`，结构为统一 `{"error": {...}}`，`details` 为字段错误数组且包含 `field=page`。
- API-009 非法排序 `sort=bad_sort` → `422 VALIDATION_ERROR`，`details` 含 `field=sort`。
- API-009 `keyword` 超过 50 字符 → `422 VALIDATION_ERROR`，`details` 含 `field=keyword`。
- 商品查询相关业务异常（API-010 不存在商品）→ `404 PRODUCT_NOT_FOUND` 统一格式。
- API-009 注入未预期异常（`RuntimeError`）→ `500 INTERNAL_ERROR`，响应不包含堆栈、异常类型或测试标记字符串。

### 3.3 顺延到后续周次的遗留用例（未伪装通过）

| 用例 | 顺延原因 | 状态 |
| --- | --- | --- |
| TEST-011 中 API-024~026 管理员订单接口权限 | 订单模块属第 3 周 TASK-304，本周按范围禁止提前开发 | **顺延，未实现** |
| TEST-059 中 API-020 创建订单异常用例 | 创建订单属第 3 周 TASK-301 | **顺延，未实现** |
| TEST-024 中 API-022 历史订单详情展示部分 | API-022 属第 3 周 TASK-302；本周已用 API-013 + 数据库 `order_items` 快照验证软删除不破坏历史快照 | **API-022 接口级部分顺延** |
| TEST-025 中订单接口金额计算部分 | API-020 属第 3 周；本周已实现并单测共享金额工具 `app/core/money.py`（整数分小计/合计，禁止浮点） | **订单接口部分顺延** |

以上顺延项均未通过删除测试、弱化断言或提前实现订单模块来规避。

## 4. 文件变更记录

### 4.1 新增文件

| 文件 | 对应任务 | 主要功能 |
| --- | --- | --- |
| `app/schemas/category.py` | TASK-201 | 分类创建/整体更新、响应与列表 Schema |
| `app/repositories/category_repository.py` | TASK-201 | 分类列表/详情/重名查询/关联商品计数/增改删（只 flush） |
| `app/services/category_service.py` | TASK-201 | 分类业务规则、唯一约束 409 映射、删除限制与外键兜底 |
| `app/api/v1/categories.py` | TASK-201 | API-004~008 路由与管理员依赖 |
| `app/core/money.py` | TASK-202 | 整数分乘法/求和服务，拒绝浮点与 bool |
| `app/schemas/product.py` | TASK-202/203 | 商品创建/部分更新/响应/分页、排序枚举、库存调整 Schema |
| `app/repositories/product_repository.py` | TASK-202/203 | 上架商品分页筛选排序、LIKE 转义、软删除、条件更新库存 |
| `app/services/product_service.py` | TASK-202/203 | 商品查询/创建/更新/软删除/库存调整事务与异常映射 |
| `app/api/v1/products.py` | TASK-202 | API-009~013 路由与查询参数校验 |
| `app/api/v1/admin.py` | TASK-203 | API-014 管理员库存调整路由 |
| `app/schemas/cart.py` | TASK-204 | 加购/改数量/购物车行/汇总 Schema，数量上限常量 99 |
| `app/repositories/cart_repository.py` | TASK-204 | 强制带 `user_id` 的购物车 JOIN 查询、按条件删除（只 flush） |
| `app/services/cart_service.py` | TASK-204 | 加购累加、数量边界、下架判断、合计计算、用户隔离与事务 |
| `app/api/v1/cart.py` | TASK-204 | API-015~019 路由，仅使用 JWT 解析出的当前用户 ID |
| `tests/api/test_categories.py` | TASK-201 | TEST-012~017（7 个用例） |
| `tests/api/test_products.py` | TASK-202 | TEST-018~024、026、088 及校验场景（40 个用例） |
| `tests/unit/test_money.py` | TASK-202 | TEST-025 金额整数分单元测试（12 个用例） |
| `tests/api/test_stock.py` | TASK-203 | TEST-027/028 及非法参数、下架/不存在场景（10 个用例） |
| `tests/integration/test_stock_concurrency.py` | TASK-203 | 临时文件 SQLite + 10 线程并发调减防负库存（1 个用例） |
| `tests/api/test_cart.py` | TASK-204 | TEST-029~037（27 个用例） |
| `tests/integration/test_service_error_paths.py` | 覆盖率补充 | Service 并发/约束冲突异常分支与回滚测试（7 个用例） |
| `docs/reports/WEEK2_IMPLEMENTATION_REPORT.md` | 本报告 | 第 2 周实施与验收记录 |

### 4.2 修改文件

| 文件 | 对应任务 | 主要功能 / 变更 |
| --- | --- | --- |
| `app/core/exceptions.py` | TASK-201~204 | 新增分类、商品、校验、库存、购物车相关 `AppError` 子类（错误码与 API_SPEC 一致） |
| `app/api/v1/router.py` | TASK-201~204 | 依次挂载 categories/products/cart/admin 路由 |
| `tests/api/test_permissions.py` | TASK-201~203 | 追加 TEST-011 接口级参数化权限用例（原依赖探测用例保持不变） |
| `tests/api/test_errors.py` | TASK-202 | 追加 TEST-059 API-009 相关接口级异常用例 |
| `app/core/logging.py` | 工程修复 | 仅拆分超长中文注释以满足 Ruff E501，无行为变化 |
| `app/api/deps.py` | 工程修复 | 仅移除多余空行/尾部空白，无行为变化 |
| `app/repositories/user_repository.py` | 工程修复 | 仅移除多余空行/尾部空白，无行为变化 |
| `app/services/auth_service.py` | 工程修复 | 仅移除尾部空白，无行为变化 |

### 4.3 删除文件

无。

## 5. 数据库与迁移

- **ORM 模型变化**：无。第 1 周已创建的 6 张表及字段、CHECK/UNIQUE/外键约束、索引完全满足第 2 周需求。
- **迁移文件**：无新增迁移。原因：模型与现有迁移 `5c9118055a8d` 一致，无字段/约束/索引差异；未修改已提交的初始迁移。
- **Alembic 状态**：`alembic current` 输出 `5c9118055a8d (head)`。
- **`alembic check` 说明**：报告了 `orders` 表两个 DESC 表达式索引（`ix_orders_user_created`、`ix_orders_status_created`）的反射差异。这是第 1 周报告已记录的 SQLite autogenerate 无法反射表达式索引的既有局限，与本周模型变更无关；本周未据此生成迁移，保留人工审阅过的初始迁移定义。
- **数据库验证结果**：
  - 原有迁移建表/回退测试 TEST-062 通过；CHECK/外键约束 TEST-063/064 通过。
  - 分类被商品引用时（含 `is_active=false` 商品）删除被 `409 CATEGORY_HAS_PRODUCTS` 拒绝，且外键 RESTRICT 兜底。
  - 商品软删除仅置 `is_active=false`，数据行与历史 `order_items` 快照保持完整。
  - 库存条件更新在并发下不产生负库存，数据库 CHECK 兜底仍有效。
  - 购物车 `(user_id, product_id)` 唯一约束、数量 1–99 CHECK、用户/商品外键在 API 与约束测试中均验证。
  - 真实启动验收时在全新临时 SQLite 文件上执行 `alembic upgrade head` 成功；本地 `shopflow.db` 未被测试修改。

## 6. API 验收结果

本周新增/实现接口均按 API_SPEC 契约返回；下表列出 HTTP 状态码与真实测试结果（TestClient 自动化测试 + 真实 uvicorn 启动验收均通过）。

| 编号 | 方法与路径 | 认证 | 成功状态码 | 错误场景（已测） | 验收结果 |
| --- | --- | --- | --- | --- | --- |
| API-004 | GET `/api/v1/categories` | 公开 | 200 | — | 通过（按 sort_order,id 排序，不分页） |
| API-005 | GET `/api/v1/categories/{id}` | 公开 | 200 | 404 CATEGORY_NOT_FOUND | 通过 |
| API-006 | POST `/api/v1/categories` | 管理员 | 201 | 401/403、409 CATEGORY_NAME_EXISTS、422 | 通过 |
| API-007 | PUT `/api/v1/categories/{id}` | 管理员 | 200 | 401/403、404、409、422 | 通过 |
| API-008 | DELETE `/api/v1/categories/{id}` | 管理员 | 204 | 401/403、404、409 CATEGORY_HAS_PRODUCTS | 通过 |
| API-009 | GET `/api/v1/products` | 公开 | 200 | 422 VALIDATION_ERROR（分页/筛选/排序/关键字）、500 不泄露堆栈 | 通过（仅上架商品；分页/筛选/排序/关键字转义） |
| API-010 | GET `/api/v1/products/{id}` | 公开 | 200 | 404 PRODUCT_NOT_FOUND（含下架/软删除） | 通过 |
| API-011 | POST `/api/v1/products` | 管理员 | 201 | 401/403、404 CATEGORY_NOT_FOUND、422（浮点/0/负数/负库存/超长） | 通过 |
| API-012 | PATCH `/api/v1/products/{id}` | 管理员 | 200 | 401/403、404（商品/分类）、422（含禁止改库存/状态） | 通过 |
| API-013 | DELETE `/api/v1/products/{id}` | 管理员 | 204 | 401/403、404 PRODUCT_NOT_FOUND | 通过（软删除） |
| API-014 | PATCH `/api/v1/admin/products/{id}/stock` | 管理员 | 200 | 401/403、404、409 STOCK_INSUFFICIENT、422 | 通过（条件更新 + 并发未负库存） |
| API-015 | GET `/api/v1/cart` | 用户 | 200 | 401 NOT_AUTHENTICATED | 通过（仅本人；下架项 available=false 且不计合计） |
| API-016 | POST `/api/v1/cart/items` | 用户 | 201 | 401、404 PRODUCT_NOT_FOUND、409 PRODUCT_UNAVAILABLE、422（数量/累加超 99） | 通过 |
| API-017 | PATCH `/api/v1/cart/items/{id}` | 用户 | 200 | 401、404 CART_ITEM_NOT_FOUND（含他人项）、422 | 通过 |
| API-018 | DELETE `/api/v1/cart/items/{id}` | 用户 | 204 | 401、404 CART_ITEM_NOT_FOUND（含他人项） | 通过 |
| API-019 | DELETE `/api/v1/cart` | 用户 | 204 | 401 | 通过（空车重复清空幂等 204） |

**实际启动验收**：启动真实 `uvicorn app.main:app`（指向新迁移的临时 SQLite 数据库，经 `alembic upgrade head`），通过 HTTP 完成 57 项端到端检查（注册登录、分类 CRUD、商品查询/筛选/分页/排序/关键字转义、商品管理、软删除、库存调整、购物车 CRUD、用户隔离、权限 401/403/404/409/422 与统一错误结构），全部通过，输出 `LIVE API VERIFICATION PASSED: 57 checks`。

## 7. 自动化测试统计

真实运行命令：`python -m pytest --cov=app --cov-report=term-missing`

| 项 | 第 1 周基线 | 第 2 周结果 | 变化 |
| --- | --- | --- | --- |
| 测试总数 | 62 | 192 | +130 |
| 通过 | 62 | 192 | +130 |
| 失败 | 0 | 0 | 0 |
| 跳过 | 0 | 0 | 0 |
| 整体行覆盖率 | 91%（566 语句 / 49 未覆盖） | 95%（1134 语句 / 54 未覆盖） | +4 个百分点 |
| `app/services/` 覆盖率 | 98%（40/41，97.6%） | 98%（252/258，97.7%） | +0.1 个百分点 |

- 仅存在 1 条第三方 Starlette/anyio 的 `DeprecationWarning`，与第 1 周相同，不影响验收。
- 新增/补充测试数量：`tests/api/test_categories.py` 7、`tests/api/test_products.py` 40、`tests/unit/test_money.py` 12、`tests/api/test_stock.py` 10、`tests/integration/test_stock_concurrency.py` 1、`tests/api/test_cart.py` 27、`tests/integration/test_service_error_paths.py` 7、`tests/api/test_errors.py` +5、`tests/api/test_permissions.py` +21，合计 130；第 1 周原有 62 个用例全部保持通过。

### 新增/修改模块覆盖率（真实运行数据）

| 模块 | 语句数 | 未覆盖 | 覆盖率 |
| --- | --- | --- | --- |
| `app/api/v1/categories.py` | 28 | 0 | 100% |
| `app/api/v1/products.py` | 28 | 0 | 100% |
| `app/api/v1/admin.py` | 12 | 0 | 100% |
| `app/api/v1/cart.py` | 25 | 0 | 100% |
| `app/core/money.py` | 16 | 0 | 100% |
| `app/schemas/category.py` | 14 | 0 | 100% |
| `app/schemas/product.py` | 51 | 0 | 100% |
| `app/schemas/cart.py` | 21 | 0 | 100% |
| `app/repositories/category_repository.py` | 31 | 0 | 100% |
| `app/repositories/product_repository.py` | 53 | 0 | 100% |
| `app/repositories/cart_repository.py` | 36 | 0 | 100% |
| `app/services/category_service.py` | 60 | 1 | 98% |
| `app/services/product_service.py` | 80 | 2 | 98% |
| `app/services/cart_service.py` | 77 | 2 | 97% |

未覆盖的少量语句均为极端竞态下“再次抛错/商品不存在”防御分支（如回查仍缺失的裸 `raise` 与并发删除后的防御分支），核心业务路径与错误映射均已覆盖。

## 8. 代码质量检查

| 检查 | 结果 |
| --- | --- |
| `python --version`（shopflow 环境） | Python 3.12.16 |
| `python -m pip check` | `No broken requirements found.` |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `76 files already formatted` |
| `python -m pytest --cov=app --cov-report=term-missing` | 192 passed, 1 warning（第三方弃用警告）, 27.95s；整体 95%，services 97.7% |
| Alembic | `alembic current` 为 `5c9118055a8d (head)`；临时库 `alembic upgrade head` 成功 |
| 数据库验证 | 6 表、约束、索引、软删除、库存条件更新、购物车唯一约束均通过自动化测试 |
| 实际启动测试 | 真实 uvicorn + 临时库运行 57 项 HTTP 检查全部通过 |

补充说明：

- 第 1 周遗留了 3 个文件的 Ruff 格式差异与 `app/core/logging.py` 的一处超长注释，导致 `ruff format --check .` 不通过；已通过独立 `chore` 提交修复（仅格式/注释换行，无逻辑改动），本次验收在此基础上通过。
- 代码注释遵循项目 `CLAUDE.md` 要求，新增核心业务逻辑、事务/并发、权限隔离、数据库约束与异常处理均带中文注释。

## 9. Git 提交记录

| 提交 | TASK / 类型 | 提交信息 |
| --- | --- | --- |
| `3cc9f6f` | chore | `chore: 修复第 1 周遗留的 Ruff 格式与行长问题` |
| `a4c9d96` | TASK-201 | `feat: TASK-201 implement category CRUD` |
| `edaf90f` | TASK-202 | `feat: TASK-202 implement product query and management` |
| `4daf75c` | TASK-203 | `feat: TASK-203 implement safe inventory adjustment` |
| `88ffe5c` | TASK-204 | `feat: TASK-204 implement shopping cart CRUD and isolation` |
| `26a29e4` | test | `test: 补充第 2 周 Service 并发冲突分支测试` |

- 第二周结束后未创建 `v0.1.0` 标签（按 ROADMAP 属于第 3 周 TASK-305）。
- 未提交 `.env`、`shopflow.db`、缓存、临时测试产物及用户未跟踪文件 `Prompt/第2周开发任务_Prompt.md`。
- 本报告随独立 `docs` 提交归档。

## 10. 问题与风险

### 未完成功能（按范围顺延，非缺陷）

- 第 3 周订单模块未提前实现：API-020 ~ API-026 及订单事务/状态机/并发测试（TASK-301 ~ TASK-305）留待第 3 周。
- 第 4~7 周异步、PostgreSQL、Redis、WebSocket、Docker 均未触碰。
- 对应顺延测试：TEST-011 的 API-024~026、TEST-059 的 API-020、TEST-024 的 API-022 接口部分、TEST-025 的订单接口计算部分，已在 §3.3 明确标记。

### 测试失败

无。第 2 周全量 192 项测试全部通过，无跳过；第 1 周原有 62 项测试无回归。

### 文档冲突

- TEST-011 包含第 3 周管理员订单接口（API-024~026），TEST-059 包含第 3 周 API-020，与其归属 TASK-102/105 存在跨周范围差异；已按第 1 周报告口径，在对应周次补齐当前已实现接口的用例并记录顺延项。
- TEST-024 同时引用 API-013 与 API-022，TEST-025 描述订单金额计算但归属 TASK-202；本周完成可执行部分（软删除 + 数据库快照验证、共享金额工具整数分单测），接口级部分顺延第 3 周。
- 未修改任何核心文档的业务规则，未删除或弱化测试。

### 数据库问题

- 无新增迁移；初始迁移 `5c9118055a8d` 与现有模型满足本周需求。
- `alembic check` 对 `orders` DESC 表达式索引给出反射差异提示，属于第 1 周已记录的 SQLite autogenerate 既有局限，并非本周引入的结构漂移；本次未自动生成迁移，以免破坏人工审阅过的索引定义。

### 设计取舍与尚未解决的技术问题

- 对于已软删除（`is_active=false`）商品：API-010 按 404 隐藏；API-012/013/014 统一按 `404 PRODUCT_NOT_FOUND` 处理（API-014 契约仅列出 404/409，且商品状态不允许调整）；API-016 加购则按 API 契约返回 `409 PRODUCT_UNAVAILABLE`。该边界已写入实现与测试。
- 购物车下架商品行保留展示并计算行小计，但 `total_quantity` / `total_amount_cents` 仅累计 `available=true` 的行（符合 API-015）。
- 购物车并发加购依赖 `uq_cart_user_product` 唯一约束兜底，冲突后回滚并按累加语义重试一次（已用分支测试验证）。
- 环境注意：终端默认 `python` 非 Conda `shopflow` 环境；后续命令请显式激活环境，避免依赖版本差异。
- 无阻塞第 3 周开发的技术风险；下周可复用 `ProductRepository.adjust_stock` 的条件更新模式与 `app/core/money.py` 整数分工具。

## 11. 最终验收结论

**PASS**

判定依据：

- TASK-201 ~ TASK-204 全部实现并通过验收；本周范围 TEST-012~037、088 全部通过。
- TEST-011 本周已实现的 7 个管理员接口权限参数化用例全部通过；TEST-059 API-009 相关统一异常用例全部通过。
- 全量自动化测试 192 passed / 0 failed / 0 skipped；整体覆盖率 95%（≥80%），`services/` 97.7%（≥90%）。
- `pip check`、`ruff check .`、`ruff format --check .`、Alembic 版本检查、真实启动 FastAPI 的 57 项接口检查全部通过。
- 第 1 周原有 62 项测试全部保持通过，无回归；未提前开发第 3 周及后续功能。
- 跨周顺延测试项已在 §3.3 与 §10 如实记录，未伪装为已通过。

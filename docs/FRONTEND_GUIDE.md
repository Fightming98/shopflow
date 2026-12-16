# ShopFlow 前端开发指南

本文档说明 ShopFlow 前端工程的技术架构、目录职责、路由设计、API 层、状态管理、权限模型、测试体系，以及与后续异步后端升级的兼容性。后端接口契约仍以 `docs/API_SPEC.md` 与实际 FastAPI 代码为准，本文档不修改原十份核心工程规范。

## 1. 技术架构

```text
┌─────────────────────────────────────────────────────────────┐
│                    Vue 3 浏览器应用                          │
│  views/ 页面                                                 │
│    │ 调用                                                     │
│  stores/ Pinia（认证状态、购物车状态）                        │
│    │ 调用                                                     │
│  api/ 领域请求模块（auth/users/categories/products/cart/orders）│
│    │ 统一经过                                                  │
│  api/client.ts Axios 实例（JWT 注入、错误归一化、401 处理）     │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP JSON  /api/v1
                           │ 开发环境：Vite Proxy → http://127.0.0.1:8000
                           ▼
                 FastAPI 后端（Sync SQLAlchemy + SQLite）
```

设计原则：

- 组件与页面不直接创建 Axios 请求，所有接口集中在 `src/api/`。
- 全局状态仅放入 Pinia 中真正跨页面共享的数据（登录用户、购物车汇总）；页面局部数据留在组件内。
- 所有金额在类型与请求层保持整数「分」，只在展示层经 `formatMoney` 转换为元。
- 以真实后端响应为准：不硬编码假数据、不在前端模拟订单状态变化或库存修改。

## 2. 项目目录

```text
frontend/
├── public/favicon.svg
├── src/
│   ├── api/                  # 统一接口层
│   │   ├── client.ts         # Axios 实例 + 请求/响应拦截器
│   │   ├── auth.ts           # API-001/002
│   │   ├── users.ts          # API-003
│   │   ├── categories.ts     # API-004 ~ API-008
│   │   ├── products.ts       # API-009 ~ API-014
│   │   ├── cart.ts           # API-015 ~ API-019
│   │   └── orders.ts         # API-020 ~ API-026
│   ├── components/
│   │   ├── common/           # BrandLogo、Loading/Empty/Error 状态、OrderStatusTag、ProductVisual
│   │   ├── product/          # ProductCard、ProductFilters
│   │   ├── cart/             # CartSummary
│   │   └── order/            # OrderItemsTable
│   ├── layouts/
│   │   ├── MainLayout.vue    # 用户商城布局（顶部导航、搜索、购物车角标、移动端抽屉）
│   │   └── AdminLayout.vue   # 管理后台布局（侧边菜单、顶栏面包屑、管理员信息）
│   ├── router/index.ts       # 路由表与全局权限守卫
│   ├── stores/
│   │   ├── index.ts          # 全局 Pinia 实例
│   │   ├── auth.ts           # 认证状态
│   │   └── cart.ts           # 购物车状态
│   ├── types/                # 与后端契约对应的 TypeScript 类型
│   │   ├── common.ts         # 分页与错误结构
│   │   ├── auth.ts           # User / TokenResponse / 登录注册请求
│   │   ├── product.ts        # Category / Product / 查询与写请求
│   │   ├── cart.ts           # CartItem / CartResponse
│   │   └── order.ts          # Order / AdminOrder / 列表项 / 请求参数
│   ├── utils/
│   │   ├── format.ts         # formatMoney、yuanToCents、formatDateTime
│   │   ├── error.ts          # ApiError、错误解析与错误码文案映射
│   │   ├── orderStatus.ts    # 状态中文映射、流转表、取消条件
│   │   ├── pagination.ts     # 分页参数规范化
│   │   ├── productQuery.ts   # 商品筛选 URL/表单/API 参数映射
│   │   ├── token.ts          # sessionStorage token 封装
│   │   └── validators.ts     # 与后端规则对齐的表单校验
│   ├── views/
│   │   ├── home/             # 首页
│   │   ├── products/         # 商品列表、商品详情
│   │   ├── auth/             # 登录、注册
│   │   ├── cart/             # 购物车
│   │   ├── checkout/         # 订单结算
│   │   ├── orders/           # 我的订单、订单详情
│   │   ├── admin/            # 后台首页、商品/分类/库存/订单管理、管理员订单详情
│   │   └── NotFoundView.vue
│   ├── styles/main.css       # CSS Variables 与全局基础样式
│   ├── App.vue
│   └── main.ts
├── tests/
│   ├── unit/                 # Vitest 单元测试
│   └── e2e/                  # Playwright E2E 与隔离后端启动脚本
├── index.html
├── package.json / package-lock.json
├── tsconfig.json
├── vite.config.ts / vitest.config.ts / playwright.config.ts
├── eslint.config.js
└── .env.example
```

## 3. 路由设计

| 路径 | 名称 | 布局 | 访问控制 | 页面 |
| --- | --- | --- | --- | --- |
| `/` | `home` | MainLayout | 公开 | 首页（分类导航、真实商品推荐） |
| `/products` | `products` | MainLayout | 公开 | 商品列表（搜索/分类/价格/排序/分页） |
| `/products/:id` | `product-detail` | MainLayout | 公开 | 商品详情与加入购物车 |
| `/login` | `login` | MainLayout | `guestOnly` | 用户登录 |
| `/register` | `register` | MainLayout | `guestOnly` | 用户注册 |
| `/cart` | `cart` | MainLayout | `requiresAuth` | 购物车 |
| `/checkout` | `checkout` | MainLayout | `requiresAuth` | 订单结算（整单） |
| `/orders` | `orders` | MainLayout | `requiresAuth` | 我的订单 |
| `/orders/:id` | `order-detail` | MainLayout | `requiresAuth` | 订单详情与取消 |
| `/admin` | `admin-dashboard` | AdminLayout | `requiresAuth + requiresAdmin` | 后台首页（功能入口与管理员信息） |
| `/admin/products` | `admin-products` | AdminLayout | `requiresAuth + requiresAdmin` | 商品管理 |
| `/admin/products/new` | `admin-product-new` | AdminLayout | `requiresAuth + requiresAdmin` | 新增商品 |
| `/admin/products/:id/edit` | `admin-product-edit` | AdminLayout | `requiresAuth + requiresAdmin` | 编辑商品 |
| `/admin/categories` | `admin-categories` | AdminLayout | `requiresAuth + requiresAdmin` | 分类管理 |
| `/admin/inventory` | `admin-inventory` | AdminLayout | `requiresAuth + requiresAdmin` | 库存管理 |
| `/admin/orders` | `admin-orders` | AdminLayout | `requiresAuth + requiresAdmin` | 管理员全局订单 |
| `/admin/orders/:id` | `admin-order-detail` | AdminLayout | `requiresAuth + requiresAdmin` | 管理员订单详情与状态推进 |
| `/:pathMatch(.*)*` | `not-found` | 独立页 | 公开 | 404 |

路由守卫逻辑（`src/router/index.ts`）：

1. 每次导航先调用 `authStore.restoreSession()`：若 `sessionStorage` 中存在 token，则调用 `GET /users/me` 重新核实用户与角色。
2. 目标路由需要登录但未认证：跳转 `/login?redirect=<原路径>`，未过期场景提示“请先登录”。
3. 目标路由需要管理员但当前用户不是 `admin`：提示“您没有访问管理后台的权限”并返回首页。
4. `guestOnly` 页面在已登录时跳转首页。
5. 页面标题由 `route.meta.title` 在 `afterEach` 中设置。

## 4. API 模块设计

### 4.1 Axios 客户端

`src/api/client.ts` 提供唯一 Axios 实例：

- `baseURL` 来自 `VITE_API_BASE_URL`，默认 `/api/v1`。
- 超时 15 秒；`Content-Type: application/json`。
- 请求拦截器从 `utils/token.ts` 读取当前 token 并附加 `Authorization: Bearer <access_token>`。
- 响应拦截器将网络异常、非 JSON 响应、统一错误包络 `{"error":{"code","message","details"}}` 全部转换为 `ApiError`（`status`、`code`、`message`、`details`、`handledGlobally`）。
- 401 全局处理：仅当请求携带 token 且不是 `/auth/login`、`/auth/register` 自身时触发；清理 `sessionStorage` 中的 token，通知 `main.ts` 中注册的回调清空 Pinia 登录态与购物车、统一弹出一条提示并按需带 `redirect` 跳转登录页。1.5 秒窗口内并发的多个 401 合并为一次处理，避免重复弹窗与跳转。
- `ApiError.handledGlobally` 标记已在拦截器统一处理过的错误，页面层 `showApiError` 不再重复弹窗。

### 4.2 错误处理约定

- 业务分支优先依据 `error.code`（如 `STOCK_INSUFFICIENT`、`CART_EMPTY`、`PRODUCT_UNAVAILABLE`、`INVALID_ORDER_STATUS`、`CATEGORY_HAS_PRODUCTS` 等），不依赖后端 `message` 的固定中文文本。
- `utils/error.ts` 维护错误码 → 友好中文提示映射；`VALIDATION_ERROR` 优先展示 `details[].message`（例如购物车累加超过 99 的后端字段提示）。
- 未知错误码回退到后端 `message`，再回退到 HTTP 状态码默认文案；网络失败统一提示检查网络或后端服务。
- 结算页对 `STOCK_INSUFFICIENT` 额外展示 `details` 中的商品、请求数量与可用库存；对 `CART_EMPTY` / `PRODUCT_UNAVAILABLE` 自动刷新购物车状态。
- 购物车、分类、商品、订单等页面均提供 Loading / Empty / Error（含重试）/ 成功提示 / 二次确认。

### 4.3 接口与页面对应

| API | 前端模块 | 使用页面 |
| --- | --- | --- |
| API-001 注册 | `api/auth.ts` | 注册页 |
| API-002 登录 | `api/auth.ts` | 登录页 |
| API-003 当前用户 | `api/users.ts` | 会话恢复、登录后核实角色 |
| API-004/005 分类查询 | `api/categories.ts` | 首页、商品列表/详情、后台分类/商品/库存页 |
| API-006/007/008 分类管理 | `api/categories.ts` | 后台分类管理 |
| API-009 商品列表 | `api/products.ts` | 首页、商品列表、后台商品管理、库存管理 |
| API-010 商品详情 | `api/products.ts` | 商品详情、编辑商品回填 |
| API-011/012/013 商品写操作 | `api/products.ts` | 后台新增/编辑/软删除商品 |
| API-014 库存调整 | `api/products.ts` | 后台库存管理弹窗 |
| API-015 ~ API-019 购物车 | `api/cart.ts` | 导航角标、商品详情加购、购物车、结算 |
| API-020 创建订单 | `api/orders.ts` | 结算页 |
| API-021 ~ API-023 用户订单 | `api/orders.ts` | 我的订单、订单详情（取消） |
| API-024 ~ API-026 管理员订单 | `api/orders.ts` | 后台订单管理、管理员订单详情（状态推进） |

> API-027（WebSocket 订单状态通知）在当前后端尚未实现，前端未调用。API-028 健康检查由 Playwright `webServer` 就绪检测使用。

### 4.4 与后端实际实现 / API_SPEC 的差异记录

开发前对比了 `docs/API_SPEC.md` 与实际 FastAPI 路由/Schema，发现以下差异，前端按**实际后端行为**实现，未修改后端与规范文档：

1. **API-027 未实现**：规范中列为阶段 4，当前代码没有 WebSocket 路由；前端不连接、不伪造该功能。
2. **API-025 响应结构**：规范写“响应 200：Order”，实际返回 `AdminOrderRead`（`OrderRead` + `user_id`）；前端类型使用 `AdminOrder` 并按此渲染。
3. **写接口更严格**：Category/Product/Cart/Order/Stock 的请求模型均为 `extra="forbid"`，且商品/购物车/库存数值字段为 Pydantic `strict=True`（拒绝浮点、数字字符串、布尔值）；`ProductUpdate` 不接受 `stock`/`is_active`，显式 `null` 对 `category_id/name/price_cents` 非法但允许 `description: null`。前端表单只提交允许字段并使用整数金额。
4. **API-010 缓存说明未生效**：规范注明阶段 3 起读取缓存，当前代码始终查库；前端按普通 200/404 处理，并在下单时处理库存不足。
5. **校验边界细节**：`category_id > 0`、价格区间 `min_price_cents/max_price_cents >= 0` 且 `min <= max`（倒置返回 422 且 details 字段为 `min_price_cents`）；`sort` 仅允许 `created_desc/price_asc/price_desc`；`keyword` 最长 50 字符且空串等价不过滤；`PATCH /cart/items/{id}` 不校验库存，只有创建订单时校验。
6. **错误码补充**：框架层还存在 `NOT_FOUND`(404)、`METHOD_NOT_ALLOWED`(405)、`BAD_REQUEST`(400)、`CONFLICT`(409) 等未在规范错误码表中列出的通用码；前端解析器可兼容任意 `error.code` 并对未知码回退。
7. **时间戳精度**：实际响应可能带微秒（如 `2026-01-15T08:30:00.123456Z`），前端 `formatDateTime` 使用 `Date` 解析并格式化为本地时间。
8. **认证接口多余字段**：注册/登录请求模型会忽略多余 JSON 字段，其余写接口会因多余字段返回 422；前端只提交契约字段。
9. **分类写接口**：`PUT /categories/{id}` 为整体替换，未传 `description`/`sort_order` 会重置为 `null`/`0`，前端编辑时始终完整提交三个字段。
10. **软删除商品库存调整**：返回 `404 PRODUCT_NOT_FOUND`（商品不存在或已下架）；前端据此提示并刷新列表。

## 5. 状态管理

### 5.1 Auth Store（`src/stores/auth.ts`）

- `token`：初始值读取自 `sessionStorage`（key：`shopflow_access_token`），绝不使用 `localStorage` 保存 token，不保存密码。
- `user`：仅在登录成功调用 `/users/me` 或会话恢复调用 `/users/me` 后写入；`isAdmin` 完全依据 `user.role === 'admin'`，不读取任何前端缓存的角色字段。
- `login(payload)`：调用 API-002 → 写入 token → 调用 API-003 → 任一失败都会清理半登录状态。
- `restoreSession()`：页面刷新后若存在 token 则调用 `/users/me` 核实；并发调用复用同一 Promise（single-flight），避免重复请求。401 或账号停用会清除本地登录态；网络异常保留 token 但用户未核实，视为未登录。
- `handleUnauthorized()`：由 401 拦截器回调触发，清空 token/user 并标记 `sessionExpired`，用于避免路由守卫与拦截器重复提示。
- `logout()`：后端无 token 黑名单，仅清理本地会话状态。
- 登录后角色以 `/users/me` 数据库返回为准；后端每次请求都会重新读取数据库角色，因此角色变更立即生效。

### 5.2 Cart Store（`src/stores/cart.ts`）

- 保存 `GET /cart` 返回的 `CartResponse`、加载/变更中状态与派生汇总（`totalQuantity`、`totalAmountCents`、`unavailableItems`）。
- 加购、修改数量、删除、清空操作成功后均重新调用 `GET /cart`，金额与合计始终以后端为准，不在前端自行计算。
- 下架商品（`available=false`）仍展示在列表中但禁用数量修改，不计入合计（遵循后端返回），并阻止整单结算，直到用户移除。
- 退出登录或 401 会话失效时调用 `reset()`，避免切换账号串数据。

## 6. 权限管理

- 前端角色仅有两类：`user` 与 `admin`；管理员只能通过后端脚本 `python -m app.scripts.create_admin` 创建，注册页不包含角色选择。
- 路由守卫与页面条件渲染（如顶部“管理后台”入口仅 `isAdmin` 显示）属于 **UX 控制**，不是安全边界；后端每个受保护接口都会重新校验 JWT、账号状态与角色。
- 管理员全局订单必须调用 `GET /api/v1/admin/orders`（API-024）；普通用户接口 `GET /orders` 即使由管理员调用也只返回其本人订单，前端严格区分两套函数与页面。
- 用户订单页面仅允许 `PENDING` 订单展示取消按钮；管理员订单详情仅根据后端状态机转换表展示允许的目标状态按钮，实际合法性由后端 `PATCH /admin/orders/{id}/status` 校验；发生 409 `INVALID_ORDER_STATUS` 时刷新详情展示后端当前状态。
- 管理员页面不得依赖本地角色伪造：应用不读取 `localStorage`/`sessionStorage` 中的角色信息，正常用户即使手动写入伪造角色键，进入 `/admin` 仍会被 `/users/me` 返回的 `role=user` 拦截，直接调用管理员 API 仍返回 403。

## 7. UI 与交互规范

- 视觉方向：Modern Minimal Commerce，配色变量集中于 `src/styles/main.css`（主色 `#2563EB`、深色 `#1D4ED8`、背景 `#F8FAFC`、卡片 `#FFFFFF`、主文本 `#0F172A`、次级文本 `#64748B`、成功 `#16A34A`、警告 `#D97706`、错误 `#DC2626`、边框 `#E2E8F0`）。
- 商城布局：顶部导航（品牌、导航、搜索、购物车角标、用户菜单/登录注册）、移动端抽屉导航、商品网格、筛选侧栏、订单表格与移动端断点适配。
- 后台布局：左侧菜单、顶栏面包屑与管理员信息、内容区；表格 + 统一弹窗表单 + 状态 Tag + 分页 + 加载/空/错误状态。
- 商品没有图片字段：`ProductVisual` 使用按商品 ID 稳定配色的 CSS 图形与分类语义图标，并标注“示意图”，不冒充真实商品图片。
- 所有写操作有成功提示与必要的二次确认；金额展示使用 `formatMoney`（如 `19900 -> ¥199.00`、`199 -> ¥1.99`）。
- 后台首页不展示虚构的销售额、订单量或库存总量，仅展示真实功能入口与当前管理员账户信息。

## 8. 测试体系

### 8.1 单元测试（Vitest）

- 配置：`vitest.config.ts`（jsdom、`tests/unit/**/*.spec.ts`、`clearMocks`/`restoreMocks`）。
- 覆盖：金额格式化、元/分转换、订单状态映射与状态机、API 错误解析与提示去重、分页参数处理、商品筛选参数映射、认证 Store、Token 过期/失效处理、`OrderStatusTag` 组件渲染。
- 当前结果：8 个文件、57 个用例全部通过。

### 8.2 E2E（Playwright）

- 配置：`playwright.config.ts`，单 worker 顺序执行，桌面 Chromium 视口，`baseURL=http://localhost:5173`。
- `webServer` 同时启动：
  1. `node tests/e2e/start-backend.mjs` → 探测 ShopFlow Python 环境 → 运行 `run_backend.py`：新建隔离 SQLite 测试库、执行 Alembic 迁移、写入测试账号/分类/商品、启动真实 FastAPI（127.0.0.1:8000）。
  2. `npm run dev` → Vite 开发服务器（5173），通过代理转发 `/api` 至真实后端。
- 场景与任务测试 A–E 一一对应，见 `frontend/README.md` 与实施报告。E2E 同时通过 API 断言验证后端权威状态（库存扣减/恢复、订单快照、购物车清空、重复取消 409、管理员 403、状态机终态等）。
- 隔离测试数据库位于 `frontend/tests/e2e/.tmp/e2e_shopflow.db`（ignored），不触碰本地 `shopflow.db`。

## 9. 与后续异步后端升级的兼容性

- **阶段 2（异步 FastAPI + SQLAlchemy Async + PostgreSQL，v0.2.0）**：项目文档明确 HTTP API 契约保持不变；前端仅通过 REST/JSON 通信，不依赖会话 Cookie、WebSocket 或同步实现细节，无需改动即可继续对接。
- **阶段 3（Redis Cache-Aside，v0.3.0）**：商品列表/详情读取缓存后 `stock` 仅为展示值，可能滞后至 TTL；前端不缓存商品库存作为下单依据，仍以 `POST /orders` 的原子库存校验为准，并已处理 `409 STOCK_INSUFFICIENT` 的明细提示；商品写操作/库存调整成功后前端会刷新列表与详情。
- **阶段 4（WebSocket + Redis Pub/Sub，v1.0.0）**：API-027 当前未实现，前端未接入。未来接入时应遵循契约：
  - 连接 `WS /api/v1/ws/orders/{order_id}` 后 5 秒内发送首条消息 `{"type":"auth","token":"<access_token>"}`，token 不放入 URL；
  - 处理 `auth_ok`（含当前状态快照）与 `order_status_changed` 事件；
  - 处理关闭码 4401（认证失败/超时）、4403（无权访问）、4404（订单不存在）；
  - 推送为尽力而为，不保证投递：断线重连或怀疑漏消息时必须重新调用 `GET /orders/{id}` / `GET /admin/orders/{id}` 获取权威状态，不能仅依赖推送。
  - 当前订单详情页的刷新/取消/状态推进逻辑已以 REST 数据为权威，接入推送时只需在收到事件后触发重新拉取。
- **未来增强（当前不实现、不 Mock）**：商品图片字段与上传 API、后台经营统计接口、支付网关、订单超时自动取消、Refresh Token 等均需后端先行提供契约；前端已在文档中列出边界，不在本次正式范围中伪造接口。

## 10. 代码规范摘要

- Vue 3 Composition API + `<script setup lang="ts">`，TypeScript `strict: true`（含 `noUnusedLocals`、`noUnusedParameters`）。
- 核心业务逻辑、权限判断、API 请求处理、错误处理与复杂状态管理均有中文注释说明意图（遵循根目录 `CLAUDE.md`）。
- API 与业务组件分离，页面不硬编码 API URL；Element Plus 通用组件用于表单、表格、分页、弹窗；Scoped CSS 配合全局 CSS Variables。
- 不引入 React/Next/Nuxt/jQuery/微前端/额外状态库；不提交密钥；`.env.example` 仅包含 `VITE_API_BASE_URL`。

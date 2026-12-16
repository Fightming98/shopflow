# ShopFlow 前端工程实施报告

报告日期：2026-12-16
对应任务：`Prompt/前端工程开发任务书.md`（Phase FE-01 ~ FE-06）
开发方式：在现有 `master` 分支工作区直接开发，前端代码位于 `frontend/`；未修改后端业务代码、数据库迁移、后端测试、`docs/API_SPEC.md`、`docs/DATABASE.md` 及原有十份核心工程文档。

---

## 1. 前端技术栈及实际安装版本

验证环境：Node.js `v24.9.0`、npm `11.14.1`、Windows 11；E2E 使用的后端环境为 Conda `shopflow` 环境（Python 3.12.16，FastAPI 等既有依赖）。依赖统一由 npm 管理，`frontend/package.json` 固定版本并提交 `frontend/package-lock.json`。

### 运行依赖

| 技术 | 实际安装版本 |
| --- | --- |
| Vue 3 | 3.5.47 |
| TypeScript（严格模式） | 5.9.3 |
| Vite | 8.4.4 |
| Element Plus | 2.14.9 |
| Pinia | 4.1.0 |
| Vue Router | 5.7.1 |
| Axios | 1.22.0 |
| lucide-vue-next | 1.0.0 |

### 开发与测试依赖

| 工具 | 实际安装版本 | 说明 |
| --- | --- | --- |
| @vitejs/plugin-vue | 6.1.1 | Vue SFC 插件 |
| vue-tsc | 3.4.1 | 类型检查 |
| Vitest | 4.1.12 | 单元测试 |
| jsdom | 29.0.0 | 浏览器环境模拟 |
| @vue/test-utils | 2.6.0 | 组件测试 |
| @playwright/test | 1.66.0 | 浏览器 E2E |
| ESLint | 10.17.0 | Lint |
| @eslint/js | 10.0.1 | ESLint 推荐规则 |
| typescript-eslint | 8.76.0 | TS 规则与解析器 |
| eslint-plugin-vue | 10.13.0 | Vue 规则 |
| vue-eslint-parser | 10.5.1 | Vue 解析器 |
| globals | 17.15.0 | 全局变量定义 |
| @types/node | 24.19.5 | Node 类型 |

版本说明：

- TypeScript 选用 5.9.3：当前 `typescript-eslint@8.76.0` 的 peer 要求为 `typescript >=4.8.4 <6.1.0`，避免使用尚不兼容的 TS 7。
- Vitest/jsdom 选用 4.1.12 / 29.0.0：与项目 Node 24.9.0 及 Vite 8.4.4 兼容（jsdom 30+ 要求 Node ≥24.15）。
- Playwright Chromium 浏览器通过 `npx playwright install chromium` 安装，用于 E2E。

---

## 2. 新增文件与目录

### 新增目录与文件统计

- `frontend/`：共 84 个文件（含 `package.json`、`package-lock.json`、配置、源码、测试与 `frontend/README.md`，不含 `node_modules/`、`dist/`、测试临时产物）。
- 新增文档：`docs/FRONTEND_GUIDE.md`、`docs/reports/FRONTEND_IMPLEMENTATION_REPORT.md`（本报告）。
- 更新文档：根目录 `README.md`（补充全栈架构、前端启动、前后端联合启动与文档导航，保留原有后端说明）。
- 保护原有文件：`master` 分支与 `v0.1.0` 标签保持不变；工作区原有未跟踪文件 `Prompt/前端工程开发任务书.md`、`Prompt/第2周开发任务_Prompt.md`、`Prompt/第3周开发任务_Prompt.md`、`app/scripts/seed_data.py` 均保留且未提交。未修改 `app/`、`alembic/`、`tests/`（后端）及现有核心文档。

### 目录结构

```text
frontend/
├── public/favicon.svg
├── src/
│   ├── api/                  # client.ts + auth/users/categories/products/cart/orders
│   ├── components/
│   │   ├── common/           # BrandLogo、LoadingState、EmptyState、ErrorState、OrderStatusTag、ProductVisual
│   │   ├── product/          # ProductCard、ProductFilters
│   │   ├── cart/             # CartSummary
│   │   └── order/            # OrderItemsTable
│   ├── layouts/              # MainLayout.vue、AdminLayout.vue
│   ├── router/index.ts       # 路由与全局守卫
│   ├── stores/               # index.ts、auth.ts、cart.ts
│   ├── styles/main.css       # CSS Variables 与基础样式
│   ├── types/                # common/auth/product/cart/order
│   ├── utils/                # format/error/orderStatus/pagination/productQuery/token/validators
│   ├── views/
│   │   ├── home/             # HomeView.vue
│   │   ├── products/         # ProductListView.vue、ProductDetailView.vue
│   │   ├── auth/             # LoginView.vue、RegisterView.vue
│   │   ├── cart/             # CartView.vue
│   │   ├── checkout/         # CheckoutView.vue
│   │   ├── orders/           # OrderListView.vue、OrderDetailView.vue
│   │   ├── admin/            # Dashboard/ProductManage/ProductForm/CategoryManage/Inventory/OrderManage/AdminOrderDetail
│   │   └── NotFoundView.vue
│   ├── App.vue
│   ├── env.d.ts
│   └── main.ts
├── tests/
│   ├── unit/                 # 8 个 Vitest 测试文件
│   └── e2e/                  # 5 个 Playwright 测试文件 + helpers.ts + run_backend.py + start-backend.mjs
├── index.html
├── package.json / package-lock.json
├── tsconfig.json
├── vite.config.ts
├── vitest.config.ts
├── playwright.config.ts
├── eslint.config.js
├── .env.example
├── .gitignore
└── README.md
```

---

## 3. 页面开发完成情况

全部页面均已完成并接入真实后端接口，包含 Loading / Empty / Error（重试）/ 成功提示 / 二次确认 / 表单校验。

| # | 页面 | 路由 | 状态 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | 用户首页 | `/` | ✅ 完成 | 品牌 Logo、顶部导航、分类导航（API-004）、商品搜索、最新上架商品（API-009，`page_size=8`）、登录/注册/购物车/订单/管理员入口；无虚构统计，展示实时商品总数与分类数；管理员专属入口仅 `role=admin` 显示 |
| 2 | 商品列表 | `/products` | ✅ 完成 | 关键词、分类、最低/最高价（元输入转整数分）、排序（`created_desc/price_asc/price_desc`）、分页全部由 API-009 完成后端筛选；URL query 驱动，可刷新/前进后退/分享 |
| 3 | 商品详情 | `/products/:id` | ✅ 完成 | 名称、描述、价格、库存、分类、数量选择（1–99）、加入购物车、缺货不可购买提示；使用本地 `ProductVisual` 示意图，未虚构图片字段 |
| 4 | 用户登录 | `/login` | ✅ 完成 | API-002 登录 → API-003 获取当前用户写入 Pinia；邮箱/密码校验、错误提示、登录后安全回跳（防 open redirect）；无管理员注册入口 |
| 5 | 用户注册 | `/register` | ✅ 完成 | API-001；邮箱/昵称/密码/确认密码校验与后端规则对齐；成功反馈并引导登录；不包含角色选择 |
| 6 | 购物车 | `/cart` | ✅ 完成 | API-015~019；数量修改、单项删除、清空、小计与汇总（以后端返回为准）、`available=false` 下架状态与禁用结算、空状态、未登录由路由守卫生效 |
| 7 | 订单结算 | `/checkout` | ✅ 完成 | API-020；展示购物车整单商品、地址 1–255 校验、提交前二次确认、成功后跳转订单详情并展示创建成功横幅；处理空车/下架/库存不足（展示请求量与可用库存明细）；无支付网关、无部分勾选结算 |
| 8 | 我的订单 | `/orders` | ✅ 完成 | API-021；状态筛选 Tab、分页、订单编号/时间/商品数量/总额/中文状态 Tag/查看详情 |
| 9 | 订单详情 | `/orders/:id` | ✅ 完成 | API-022/023；订单号、状态、时间、地址、快照明细、总金额；仅 `PENDING` 显示取消按钮，二次确认成功后重新获取详情；重复取消等错误按后端返回展示 |
| 10 | 后台首页 | `/admin` | ✅ 完成 | 管理员信息（昵称/邮箱/角色/ID/创建时间）与商品、分类、库存、订单管理入口；后端无统计接口故不展示虚构经营数据 |
| 11 | 商品管理 | `/admin/products`、`/admin/products/new`、`/admin/products/:id/edit` | ✅ 完成 | API-009/010/011/012/013；列表筛选分页、新增、编辑（仅提交 API-012 允许字段，库存只读并引导到库存管理）、软删除确认 |
| 12 | 分类管理 | `/admin/categories` | ✅ 完成 | API-004~008；列表、新增/编辑弹窗、删除确认；展示名称重复与分类含商品禁止删除错误 |
| 13 | 库存管理 | `/admin/inventory` | ✅ 完成 | API-009/014；商品库存列表、增减模式、正整数数量、原因（≤100）、实时预览调整后库存、负数拦截、后端 409/404 处理、成功后重新拉取列表 |
| 14 | 管理员订单管理 | `/admin/orders` | ✅ 完成 | API-024（严格使用 `/admin/orders`）；状态与用户 ID 筛选、分页、查看详情 |
| 15 | 管理员订单详情 | `/admin/orders/:id` | ✅ 完成 | API-026/025；订单详情与快照、仅按状态机显示允许按钮（PENDING→PAID/CANCELLED；PAID→SHIPPED/CANCELLED；SHIPPED→COMPLETED；终态无操作）、二次确认、409 后刷新、已取消恢复库存由后端保证 |
| 附加 | 404 页面 | 任意未匹配路径 | ✅ 完成 | 友好 404 与返回首页入口 |

响应式：商城与后台均实现桌面/平板/移动端断点样式（顶部导航移动抽屉、商品双列、侧栏折叠、后台侧栏抽屉）。自动化 E2E 在桌面 Chromium 视口执行，未进行人工移动端视觉走查。

---

## 4. API 对接完成情况

所有 API 请求集中在 `src/api/`，页面无直接 Axios 调用，无硬编码 API URL。开发环境基础路径 `/api/v1`，Vite 代理 `/api` → `http://127.0.0.1:8000`。

| API | 方法与路径 | 前端对接 | 结果 |
| --- | --- | --- | --- |
| API-001 | POST `/auth/register` | `api/auth.ts` `register` | ✅ 已对接并在 E2E 注册 UI 验证 |
| API-002 | POST `/auth/login` | `api/auth.ts` `login` | ✅ |
| API-003 | GET `/users/me` | `api/users.ts` `getCurrentUser` | ✅ 登录后与会话恢复均调用 |
| API-004/005 | GET `/categories`、`/categories/{id}` | `api/categories.ts` | ✅（列表用于导航/筛选/映射；详情函数已封装） |
| API-006/007/008 | POST/PUT/DELETE `/categories` | `api/categories.ts` | ✅ E2E 验证创建与含商品不可删除 |
| API-009 | GET `/products` | `api/products.ts` | ✅ 首页/列表/后台复用，服务端筛选排序分页 |
| API-010 | GET `/products/{id}` | `api/products.ts` | ✅ 详情/编辑回填/测试校验 |
| API-011/012/013 | POST/PATCH/DELETE `/products` | `api/products.ts` | ✅ E2E 验证新增、编辑（不改库存）、软删除 |
| API-014 | PATCH `/admin/products/{id}/stock` | `api/products.ts` | ✅ E2E 验证库存 10 → 7 |
| API-015~019 | `/cart` 相关 | `api/cart.ts` | ✅ E2E 验证查看、加购、改数量、清空（删除单项目已实现，E2E 经清空/改量覆盖） |
| API-020 | POST `/orders` | `api/orders.ts` | ✅ E2E 验证整单创建、快照、扣库存、清空购物车 |
| API-021/022/023 | GET `/orders`、`/orders/{id}`、POST `/orders/{id}/cancel` | `api/orders.ts` | ✅ E2E 验证列表、详情、取消、库存恢复、重复取消 409 |
| API-024 | GET `/admin/orders` | `api/orders.ts` | ✅ E2E 验证全局列表与 status/user_id 筛选 |
| API-025/026 | PATCH `/admin/orders/{id}/status`、GET `/admin/orders/{id}` | `api/orders.ts` | ✅ E2E 验证状态机 PENDING→PAID→SHIPPED→COMPLETED |
| API-027 | WS `/ws/orders/{id}` | 未调用 | 后端当前未实现，前端不伪造该能力 |
| API-028 | GET `/health` | Playwright `webServer` 就绪探测 | ✅（页面未直接展示） |

接口契约核对与差异（详见 `docs/FRONTEND_GUIDE.md` §4.4）：

- API-025 实际返回 `AdminOrderRead`（含 `user_id`），前端按 `AdminOrder` 类型处理。
- 写接口 `extra="forbid"`、数值字段 `strict=True`，`PATCH /products/{id}` 不允许 `stock`；前端严格只提交允许字段与整数金额。
- API-010 缓存说明尚未在阶段 1 代码中生效；前端按普通 200/404 与下单库存不足错误处理。
- 框架层通用错误码（`NOT_FOUND`、`METHOD_NOT_ALLOWED` 等）与时间戳微秒精度已兼容。
- 未发现前端使用了后端不存在的接口，也未修改后端来迁就前端。

安全与通用处理：

- 请求拦截器自动附加 `Authorization: Bearer <token>`；token 仅存 `sessionStorage`。
- 响应拦截器统一解析 `{"error":{"code","message","details"}}`，按 `error.code` 生成中文提示；并发 401 合并处理，清空登录态并引导重新登录。
- 不依赖后端 `message` 固定文案做业务判断；不记录/不展示 token；未在 `VITE_` 环境变量中放置任何后端密钥。

---

## 5. 用户业务闭环验收

通过 Playwright E2E（真实 Vite 前端 + 真实 FastAPI 后端 + 隔离 SQLite 测试库）验收：

### 测试 A：用户购物流程（`01-storefront-flow.spec.ts`）— 通过

1. 打开首页，验证真实商品网格（含 `E2E 蓝牙耳机`）与真实分类（`E2E数码`）。
2. 点击进入 `/products`。
3. 关键词搜索“蓝牙耳机”：结果计数“共找到 1 件商品”、仅 1 张商品卡片。
4. 进入商品详情：名称、`¥199.00`、库存 50 件。
5. 未登录点击加入购物车 → 跳转登录页 → 点击注册入口 → 在注册页完成注册 → 自动回登录页并预填邮箱/显示注册成功提示 → 登录后回跳商品详情。
6. 加入购物车：成功提示、导航购物车角标为 1。
7. 购物车中点击数量 +1：小计更新为 `¥398.00`、汇总数量 2 件、汇总金额 `¥398.00`。
8. 进入 `/checkout`，展示结算商品。
9. 填写收货地址“上海市浦东新区世纪大道 1 号”。
10. 提交订单并二次确认 → 跳转订单详情，展示创建成功横幅。
11. 订单详情展示订单号 `SF...`、状态“待处理”、总额 `¥398.00`、地址、商品快照名称与单价 `¥199.00`。
12. 后端断言：订单 `PENDING`、总额 39800 分、快照名称/单价/数量正确、购物车已清空、商品库存相对下单前精确减少 2 件。

### 测试 B：用户取消订单（`02-order-cancel.spec.ts`）— 通过

1. UI 登录新用户。
2. 点击导航“我的订单”，订单列表展示预置 PENDING 订单。
3. 订单行状态 Tag 为“待处理”，进入订单详情。
4. 点击“取消订单”，弹出二次确认。
5. 确认后后端返回成功，提示“订单已取消”。
6. 页面状态 Tag 刷新为“已取消”，取消按钮消失，显示取消时间。
7. 后端断言：`GET /orders/{id}` 状态 `CANCELLED` 且 `cancelled_at` 非空；商品库存恢复至下单前；重复调用取消接口返回 `409 INVALID_ORDER_STATUS`。

---

## 6. 管理员业务闭环验收

### 测试 C：管理员商品管理（`03-admin-product.spec.ts`）— 通过

1. 管理员账号 UI 登录，首页显示管理员入口，进入 `/admin` 后台首页。
2. 进入分类管理，新增分类“E2E测试分类xxxxxx”，列表出现且公开分类接口可查到。
3. 进入商品管理新增商品：选择新分类、名称、描述、价格 `123.45`（元）→ 提交后后端 `price_cents=12345`、`stock=10`，列表展示 `¥123.45`。
4. 编辑商品：编辑页库存为只读（无库存输入框）；修改名称与价格 `234.50` 后保存，后端名称更新、价格 `23450`、库存保持 10 不变。
5. 库存管理：筛选商品 → 调整库存 → 减少 3 件、原因“盘点损耗”，预览 7 件 → 提交成功提示“库存调整成功，当前库存 7 件”，列表与后端库存均为 7。
6. 删除商品：确认后提示“已删除并下架”，列表行消失；公开商品详情接口返回 `404 PRODUCT_NOT_FOUND`（软删除，非物理删除）。
7. 后端约束：分类下存在已软删除商品时删除分类返回 `409 CATEGORY_HAS_PRODUCTS`。

### 测试 D：管理员订单管理（`04-admin-order.spec.ts`）— 通过

1. 通过真实用户 API 创建一笔 PENDING 订单（2 件精品咖啡豆，总额 `¥136.00`）。
2. 管理员 UI 登录进入 `/admin/orders`，全局订单表展示该订单、用户 ID、状态“待处理”、`¥136.00`。
3. 选择状态“待处理”并输入用户 ID 查询，请求 URL 确认命中 `/admin/orders?page=1&page_size=20&status=PENDING&user_id=<id>`，结果正确。
4. 打开管理员订单详情，展示订单号、用户 ID、总额、快照与状态；仅显示 `PAID`/`CANCELLED` 操作按钮（无 `SHIPPED`/`COMPLETED`）。
5. 确认付款：PENDING → PAID，按钮变为 `SHIPPED`/`CANCELLED`。
6. 确认发货：PAID → SHIPPED，按钮仅剩 `COMPLETED`（无 `CANCELLED`）。
7. 确认完成：SHIPPED → COMPLETED，显示终态提示且无任何状态操作按钮。
8. 后端断言：管理员订单详情接口返回 `status=COMPLETED` 且 `user_id` 正确。

### 测试 E：权限控制（`05-permissions.spec.ts`）— 通过

- 匿名用户访问 `/orders`、`/cart`、`/checkout`、`/admin` 均被重定向至 `/login?redirect=<原路径>`；匿名调用 `GET /orders` 返回 `401 NOT_AUTHENTICATED`。
- 普通用户 UI 登录后不显示管理后台入口；直接访问 `/admin` 被守卫拦截并提示“您没有访问管理后台的权限”返回首页。
- 普通用户 token 直接调用 `GET /admin/orders`、`POST /categories`、`DELETE /products/1` 均由后端返回 `403 PERMISSION_DENIED`。
- Token 失效：将 `sessionStorage` token 替换为无效值后访问 `/orders`，前端调用 `/users/me` 得到 401 → 清除 token、提示“登录状态已失效，请重新登录”并跳转 `/login?redirect=/orders`；重新登录后成功回跳订单页。
- 本地角色伪造：普通用户登录后向 `sessionStorage` 写入 `shopflow_role=admin`、向 `localStorage` 写入伪造 user，访问 `/admin` 仍被拦截（角色取自 `/users/me` 数据库返回 `role=user`）；使用当前 token 调用管理员接口仍为 403。

---

## 7. 单元测试数量与结果

命令：`npm run test:unit`（Vitest 4.1.12）
最终结果：**8 个测试文件通过，57 个用例通过，0 失败，0 跳过**（exit code 0）。

| 文件 | 用例数 | 覆盖内容 |
| --- | --- | --- |
| `tests/unit/format.spec.ts` | 7 | `formatMoney`（19900→¥199.00、199→¥1.99、0、负数、非法输入）、`centsToYuanInput`、`yuanToCents` 精确转换与非法输入、`formatDateTime` |
| `tests/unit/orderStatus.spec.ts` | 7 | 5 个状态中文映射与大小写校验、Tag 类型、状态流转表、管理员操作文案、用户取消条件 |
| `tests/unit/error.spec.ts` | 8 | 错误包络解析、库存明细、字段级校验提示、未知码/非 JSON/网络兜底、`ApiError`、`showApiError` 分组与全局处理去重 |
| `tests/unit/pagination.spec.ts` | 5 | 页码/每页条数边界（1–100）、分页参数生成、总页数计算 |
| `tests/unit/productQuery.spec.ts` | 10 | 路由 query 解析与非法回落、API-009 参数映射（空值省略/关键词修剪）、表单价格元转分与区间校验、URL query 往返 |
| `tests/unit/authStore.spec.ts` | 9 | 初始未登录、登录成功 sessionStorage 存储与 `/users/me` 角色、普通用户、登录后取用户失败清理、注册不自动登录、会话恢复单飞并发、无 token 初始化、退出清理 |
| `tests/unit/tokenExpiry.spec.ts` | 5 | token 过期/无效清理、`handleUnauthorized` 标记会话过期、重新登录重置标记、网络异常不清 token |
| `tests/unit/orderStatusTag.spec.ts` | 6 | `OrderStatusTag` 组件 5 个状态中文展示与危险色样式 |

---

## 8. E2E 测试数量与结果

命令：`npm run test:e2e`（Playwright 1.66.0，Chromium，隔离 SQLite 测试库 + 真实 FastAPI + Vite 开发服务器）
最终结果：**5 个测试通过，0 失败**，耗时 48.0s（单 worker 顺序执行）。

| 用例 | 文件 | 结果 | 耗时（最终运行） |
| --- | --- | --- | --- |
| 测试 A：用户购物全流程（真实后端） | `01-storefront-flow.spec.ts` | ✅ 通过 | 5.7s |
| 测试 B：用户取消待处理订单并恢复库存 | `02-order-cancel.spec.ts` | ✅ 通过 | 2.8s |
| 测试 C：管理员分类、商品、库存与软删除全流程 | `03-admin-product.spec.ts` | ✅ 通过 | 8.8s |
| 测试 D：管理员全局订单筛选与状态机推进 | `04-admin-order.spec.ts` | ✅ 通过 | 6.2s |
| 测试 E：匿名、普通用户、Token 失效与角色伪造的权限控制 | `05-permissions.spec.ts` | ✅ 通过 | 6.6s |

测试隔离确认：

- E2E 测试数据库为 `frontend/tests/e2e/.tmp/e2e_shopflow.db`（每次运行重建，已加入 `.gitignore`）。
- `run_backend.py` 通过设置环境变量覆盖 `DATABASE_URL` 并断言路径包含 `e2e_shopflow.db` 后，才执行 Alembic 迁移与启动应用；未触碰本地 `shopflow.db`（测试前后文件修改时间保持 2026-12-15 23:54:57 不变）。
- 测试账号（`admin.e2e@shopflow-demo.com` / `user.e2e@shopflow-demo.com` 等）仅写入隔离测试库，不涉及生产数据。

---

## 9. TypeScript 检查

- 命令：`npm run type-check`（`vue-tsc --noEmit`）
- 配置：`tsconfig.json` 开启 `strict: true`、`noUnusedLocals`、`noUnusedParameters`、`noFallthroughCasesInSwitch`
- 结果：**通过（exit code 0，无错误）**。
- 类型约束：所有接口响应均定义具体接口类型（User、Category、Product、CartItem、CartResponse、Order、AdminOrder、OrderItem、PaginatedResponse、ApiError、TokenResponse 等），无 `any` 响应类型；金额字段均为 `number` 整数分；未使用 `@ts-ignore`/`@ts-expect-error`。

---

## 10. Lint 检查

- 命令：`npm run lint`（`eslint .`）
- 配置：`eslint.config.js`（ESLint 扁平配置，`@eslint/js` 推荐 + `typescript-eslint` 推荐 + `eslint-plugin-vue` flat/recommended；启用 `vue/no-v-html: error`、`@typescript-eslint/no-explicit-any: error`；因项目未引入 Prettier，关闭 3 条纯排版类规则 `vue/max-attributes-per-line`、`vue/singleline-html-element-content-newline`、`vue/html-self-closing`，保留语义与安全规则）。
- 结果：**通过（exit code 0，0 errors，0 warnings）**，检查范围包含 `src/`、`tests/` 与配置文件。

---

## 11. Production Build

- 命令：`npm run build`（先执行 `vue-tsc --noEmit`，再执行 `vite build`）
- 结果：**构建成功（exit code 0）**，产物输出至 `frontend/dist/`（已被 `.gitignore` 忽略）。
- 构建表现：各页面按路由懒加载生成独立 chunk；主入口 `index-*.js` 约 1,098 kB（gzip 约 359 kB），主要因全量引入 Element Plus 组件与样式。构建无错误；`chunkSizeWarningLimit` 设为 1200 kB，无警告输出。
- 后续优化建议：可使用按需引入/自动导入或手动 `manualChunks` 拆分 Element Plus 以减小首屏体积（不影响当前功能与验收）。

---

## 12. Git 提交记录

开发前基线：当前分支 `master`，存在标签 `v0.1.0`，存在 4 个用户未跟踪文件（`Prompt/` 下 3 个任务书文件与 `app/scripts/seed_data.py`），已全部保留且未纳入提交。未执行 `git push`。

本次前端相关提交（`git log --oneline`）：

| 提交哈希 | 提交信息 |
| --- | --- |
| `edbe886` | `feat: initialize Vue3 frontend project` |
| `95fb4f0` | `feat: implement storefront and product catalog` |
| `ee6f47d` | `feat: implement authentication and shopping cart` |
| `4b69516` | `feat: implement checkout and order pages` |
| `fae3155` | `feat: implement admin management console` |
| `54ba91a` | `test: add frontend unit and e2e tests` |
| `c325d63` | `test: cover user registration UI in storefront e2e flow` |
| 本次文档提交 | `docs: add frontend development documentation`（包含 `frontend/README.md`、`docs/FRONTEND_GUIDE.md`、本报告与根 `README.md` 更新） |

---

## 13. 未解决问题与说明

1. **API 规范与实际实现差异**：已按实际后端契约实现并在 `docs/FRONTEND_GUIDE.md` §4.4 记录，主要包括 API-025 返回 `AdminOrderRead`、写接口 `extra="forbid"` 与严格整数、API-027 WebSocket 未实现、API-010 缓存说明未生效、框架通用错误码与时戳微秒精度。未修改后端或 `API_SPEC.md`。
2. **lucide-vue-next@1.0.0 已标记 deprecated**：npm 提示建议迁移到 `@lucide/vue`；因任务强制指定 `lucide-vue-next`，本次保留该依赖（图标正常可用），未来可在技术栈评审后迁移。
3. **Node 版本提示**：本地 Node v24.9.0 低于部分最新间接开发依赖声明的引擎要求（如 `@babel/types`、`ast-kit` 要求 ≥24.11，`nopt` 要求 ≥24.15），npm 输出 EBADENGINE 警告；实际 type-check、lint、unit、build、E2E 均通过。建议后续升级到更新的 Node LTS。
4. **Windows Git Bash 路径盘符大小写问题**：在 Git Bash 下工作目录盘符为小写 `d:`，会导致 Node ESM 与 Vite 模块 URL（`D:`）大小写不一致，出现 Vitest “failed to find the runner” 环境错误；在 PowerShell/CMD（盘符 `D:`）中运行全部测试正常。已在 `frontend/README.md` 常见问题中说明。
5. **移动端响应式**：已实现所有主要页面的移动端断点样式，但自动化 E2E 仅覆盖桌面 Chromium 视口，未进行人工移动端视觉走查。
6. **功能边界（后端/任务约束）**：无商品图片字段与上传接口（使用本地示意图）；无真实支付网关；无后台经营统计接口（不展示虚构数据）；仅支持整单结算；无订单超时自动取消；WebSocket 实时通知待阶段 4 实现。均为既定范围，不存在 Mock API 冒充业务能力。
7. **未单独 E2E 覆盖的边界 UI**：如分页翻页控件交互、售后/更多异常分支以单元测试与 API 映射为主；核心业务闭环 A–E 均已真实浏览器验收。

---

## 14. 最终验收结论

**验收结论：PASS**

| 验收项 | 结果 | 依据 |
| --- | --- | --- |
| Vue 3 + TypeScript + Vite 工程正常运行 | ✅ | `npm run dev` 由 E2E webServer 启动并完成全部浏览器用例；`npm run build` 成功 |
| npm 依赖完整、`package-lock.json` 存在 | ✅ | 版本固定于 `frontend/package.json`，锁文件随首个提交提交 |
| TypeScript strict 检查通过 | ✅ | `npm run type-check` exit 0 |
| Lint 检查通过 | ✅ | `npm run lint` exit 0，0 errors / 0 warnings |
| Vitest 测试通过 | ✅ | 8 文件 / 57 用例全部通过 |
| Production Build 成功 | ✅ | `npm run build` 成功生成 `frontend/dist/` |
| 用户商城 15 项功能（首页、列表、详情、注册登录、购物车 CRUD、下单、订单、取消） | ✅ | 页面实现 + E2E 测试 A/B + 后端断言 |
| 管理后台功能（分类/商品/库存/全局订单/状态推进/权限入口） | ✅ | 页面实现 + E2E 测试 C/D/E + 后端断言 |
| Token 自动携带、失效处理、普通用户隔离、后端最终权限控制 | ✅ | Axios 拦截器 + Auth Store 单测 + E2E 测试 E（含普通用户直调管理员 API 403） |
| 未暴露后端密钥、未开发不存在的后端接口、未修改后端业务规则 | ✅ | `.env.example` 仅 `VITE_API_BASE_URL`；API 清单与后端实际路由一致；`git diff` 无后端/迁移/核心文档改动 |
| 最终交付物（frontend、frontend/README、FRONTEND_GUIDE、本报告、根 README 更新、Git 提交） | ✅ | 均已创建/更新并提交；未执行 push；用户未跟踪文件保留 |

# ShopFlow 前端工程

ShopFlow 的用户商城（Storefront）与管理员运营后台（Admin Console），基于 Vue 3 + TypeScript + Vite 构建，通过 HTTP RESTful API 与仓库根目录下的 FastAPI 后端真实对接。

## 技术栈

| 分类 | 技术 | 实际版本 |
| --- | --- | --- |
| 前端框架 | Vue 3（Composition API + `<script setup lang="ts">`） | 3.5.47 |
| 编程语言 | TypeScript（strict 模式） | 5.9.3 |
| 构建工具 | Vite | 8.4.4 |
| UI 组件库 | Element Plus | 2.14.9 |
| 状态管理 | Pinia | 4.1.0 |
| 路由 | Vue Router | 5.7.1 |
| HTTP 客户端 | Axios | 1.22.0 |
| 图标 | lucide-vue-next | 1.0.0 |
| 样式 | CSS Variables + Scoped CSS | — |
| 单元测试 | Vitest + @vue/test-utils + jsdom | 4.1.12 / 2.6.0 / 29.0.0 |
| 浏览器测试 | Playwright | 1.66.0 |
| Lint / 类型检查 | ESLint + typescript-eslint + vue-eslint-parser / vue-tsc | 10.17.0 / 8.76.0 / 10.5.1 / 3.4.1 |
| 包管理 | npm（保留 `package-lock.json`） | 11.14.1 |

> 验证环境：Node.js v24.9.0（Vite 要求 `^20.19.0 || >=22.12.0`）、npm 11.14.1、Windows 11。

## 环境要求

- Node.js 20.19+ 或 22.12+（建议当前 LTS）。
- npm。
- 可运行的 ShopFlow FastAPI 后端：Conda 环境 `shopflow`（Python 3.12），已执行数据库迁移；E2E 测试也需要该环境的 Python 依赖（FastAPI、SQLAlchemy、Alembic、PyJWT、pwdlib、uvicorn）。

## 安装

```bash
cd frontend
npm install
```

依赖版本已在 `package.json` 中固定，`package-lock.json` 随仓库提交。浏览器测试首次使用前安装 Chromium：

```bash
npx playwright install chromium
```

> 网络受限时可使用镜像：`PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright npx playwright install chromium`。

## 环境变量

复制 `.env.example` 为 `.env.local` 后按需修改：

```dotenv
VITE_API_BASE_URL=/api/v1
```

- 默认值即 `/api/v1`，开发环境由 Vite 代理将 `/api` 转发到 `http://127.0.0.1:8000`，无需调整后端 CORS。
- 前端环境变量会被打包进浏览器代码，**禁止**将任何后端密钥（如 `JWT_SECRET_KEY`）写入 `VITE_` 变量。
- 若生产环境前后端分离部署，可将 `VITE_API_BASE_URL` 设为后端完整地址，并在后端 `CORS_ORIGINS` 中放行前端域名。

## 开发启动（前后端联合）

### 终端一：启动后端

```bash
conda activate shopflow
alembic upgrade head
uvicorn app.main:app --reload
```

后端地址：<http://127.0.0.1:8000>，Swagger：<http://127.0.0.1:8000/docs>。

如需管理员账号，在仓库根目录执行：

```bash
python -m app.scripts.create_admin
```

### 终端二：启动前端

```bash
cd frontend
npm install
npm run dev
```

访问 <http://localhost:5173>。

Vite 开发服务器配置（`vite.config.ts`）：

- 端口 `5173`
- 代理：`/api` → `http://127.0.0.1:8000`
- 路径别名：`@` → `frontend/src`

## 常用命令

| 命令 | 说明 |
| --- | --- |
| `npm run dev` | 启动 Vite 开发服务器 |
| `npm run build` | 类型检查并生产构建，产物位于 `frontend/dist` |
| `npm run preview` | 本地预览生产构建 |
| `npm run type-check` | `vue-tsc --noEmit` 严格类型检查 |
| `npm run lint` | ESLint 检查 |
| `npm run test:unit` | 执行 Vitest 单元测试（当前 8 个文件、57 个用例） |
| `npm run test:e2e` | 启动隔离测试后端与前端并执行 Playwright E2E（5 个业务流程） |
| `npm run test:e2e:ui` | 以 Playwright UI 模式运行 E2E |

## 测试说明

### 单元测试（Vitest）

覆盖目录 `tests/unit/`：

- 金额格式化与元/分精确转换（`format.spec.ts`）
- 订单状态中文映射、标签类型与状态机允许转换（`orderStatus.spec.ts`）
- API 错误包络解析、错误码映射与去重提示（`error.spec.ts`）
- 分页参数规范化（`pagination.spec.ts`）
- 商品筛选 URL 解析、API 查询参数映射与表单价格转换（`productQuery.spec.ts`）
- 用户认证 Store、token 存储、登录/退出/会话恢复（`authStore.spec.ts`）
- Token 过期/失效清理与会话标记（`tokenExpiry.spec.ts`）
- `OrderStatusTag` 组件渲染（`orderStatusTag.spec.ts`）

### E2E 测试（Playwright）

`tests/e2e/` 中 5 个用例覆盖任务要求的测试 A–E：

1. `01-storefront-flow.spec.ts`：用户注册/登录、首页、商品列表搜索、商品详情、加入购物车、修改数量、结算下单、订单详情。
2. `02-order-cancel.spec.ts`：我的订单、取消 PENDING 订单二次确认、状态刷新为已取消、库存恢复、重复取消 409。
3. `03-admin-product.spec.ts`：管理员登录、新建分类、新建商品、编辑商品、调整库存、软删除商品、分类含商品不可删除。
4. `04-admin-order.spec.ts`：管理员全局订单列表、状态与用户筛选、订单详情、PENDING → PAID → SHIPPED → COMPLETED。
5. `05-permissions.spec.ts`：匿名访问受保护页面、普通用户访问管理页与管理员 API、Token 失效重新登录、本地伪造角色无效。

E2E 测试数据隔离方式：

- `tests/e2e/start-backend.mjs` 自动寻找装有 ShopFlow 后端依赖的 Python（可用环境变量 `SHOPFLOW_PYTHON` 显式指定）。
- `tests/e2e/run_backend.py` 每次运行都会重建独立 SQLite 数据库 `tests/e2e/.tmp/e2e_shopflow.db`（已被 `.gitignore` 忽略），执行 `alembic upgrade head` 并写入确定性的测试账号、分类与商品，然后在 `127.0.0.1:8000` 启动真实 FastAPI 应用。
- **不会使用或修改本地开发/业务数据库 `shopflow.db`**。
- E2E 运行前请确保 `8000` 与 `5173` 端口未被其他进程占用（可先停止本地 `uvicorn` 与 `npm run dev`）。
- 测试账号与明文密码仅存在于隔离 E2E 测试库中，不涉及生产数据。

## 生产构建与部署

```bash
npm run build
```

构建产物输出至 `frontend/dist/`。使用静态服务器托管时需：

- 配置 History 路由回退（所有非静态资源路径回退到 `index.html`）。
- 将 `/api` 反向代理到 FastAPI，或通过 `VITE_API_BASE_URL` 指向后端实际地址。

## 业务与安全约束

- 金额展示统一由整数「分」转换（`formatMoney`），提交接口时仍保持整数分。
- Access Token 仅保存于 `sessionStorage`，不保存密码；刷新页面后调用 `/users/me` 重新核实身份与角色；过期或 401 时清理登录态并引导重新登录。`sessionStorage` 可降低持久化风险，但不能防御 XSS。
- 前端路由守卫只负责体验层的页面可见性控制，最终权限校验始终由 FastAPI 后端完成。
- 商品数据没有图片字段，页面使用本地 CSS 图标示意图（`ProductVisual`），不冒充真实商品图片。
- 不支持在线支付、部分商品结算、商品图片上传、首页经营统计等后端未提供的能力，也不使用 Mock 数据冒充真实业务。

## 常见问题

- **E2E 找不到 Python 环境**：先执行 `conda activate shopflow`，或设置 `SHOPFLOW_PYTHON` 指向 `shopflow` 环境的 Python 可执行文件。
- **Windows 下 Git Bash 运行 Vitest 报 “Vitest failed to find the runner”**：这是 Git Bash 将当前目录盘符转为小写（`d:`）导致 Node ESM 与 Vite 模块 URL 大小写不一致的环境问题。请在 PowerShell / CMD 中运行 `npm run test:unit`（或确保工作目录盘符为大写）。
- **npm 提示部分间接依赖 EBADENGINE**：本地 Node 24.9.0 低于部分最新开发依赖声明的 `>=24.11` / `>=24.15`，当前构建与测试均正常；建议升级到更新的 Node LTS。

## 相关文档

- 前端开发指南：[`docs/FRONTEND_GUIDE.md`](../docs/FRONTEND_GUIDE.md)
- 前端实施验收报告：[`docs/reports/FRONTEND_IMPLEMENTATION_REPORT.md`](../docs/reports/FRONTEND_IMPLEMENTATION_REPORT.md)
- 后端接口规范：[`docs/API_SPEC.md`](../docs/API_SPEC.md)

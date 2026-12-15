# ShopFlow API 接口规范

## 1. 通用约定

| 项 | 约定 |
|---|---|
| 基础路径 | `/api/v1` |
| 数据格式 | 请求/响应均为 `application/json`（UTF-8） |
| 认证方式 | `Authorization: Bearer <access_token>`；认证等级：**公开**（无需 token）、**用户**（任意已登录用户）、**管理员**（role=admin） |
| 金额 | 整数「分」，字段名以 `_cents` 结尾，**不接受浮点数**（BR-001） |
| 时间 | ISO 8601 UTC，如 `2026-01-15T08:30:00Z` |
| ID | 整数 |
| 成功响应 | 直接返回资源对象（不再包一层 `data`）；删除类返回 `204 No Content` |
| 列表分页 | 查询参数 `page`（≥1，默认 1）、`page_size`（1–100，默认 20）；响应 `{"items": [...], "total": 0, "page": 1, "page_size": 20}` |
| 越权访问 | 访问他人的购物车/订单一律返回 `404`（不暴露资源是否存在，见 SECURITY SEC-007） |
| 交互文档 | 开发环境 `/docs`（Swagger UI）；生产环境关闭（见 DEPLOYMENT） |

### 1.1 统一错误响应（REQ-019）

```json
{
  "error": {
    "code": "STOCK_INSUFFICIENT",
    "message": "商品库存不足",
    "details": [{"product_id": 3, "requested": 5, "available": 2}]
  }
}
```

`details` 可省略；校验错误时为字段错误数组（`field`、`message`）。`500` 只返回 `INTERNAL_ERROR` 与通用文案，**不包含堆栈**。

### 1.2 HTTP 状态码

| 状态码 | 含义 | 典型场景 |
|---|---|---|
| 200 | 成功 | 查询、更新、取消、登录 |
| 201 | 已创建 | 注册、创建分类/商品/订单、加购 |
| 204 | 无内容 | 删除 |
| 401 | 未认证 | 缺少/无效/过期 token；登录凭证错误 |
| 403 | 无权限 | 角色不足；账号被停用 |
| 404 | 资源不存在 | 不存在或不属于当前用户 |
| 409 | 业务冲突 | 重复、库存不足、状态不允许、分类含商品 |
| 422 | 参数校验失败 | 格式、范围、类型错误 |
| 500 | 服务器内部错误 | 未预期异常 |

### 1.3 错误码

| code | HTTP | 说明 |
|---|---|---|
| VALIDATION_ERROR | 422 | 请求参数校验失败 |
| NOT_AUTHENTICATED | 401 | 缺少、无效或篡改的 token |
| TOKEN_EXPIRED | 401 | token 已过期 |
| INVALID_CREDENTIALS | 401 | 邮箱或密码错误（两者不区分，防账号枚举） |
| ACCOUNT_DISABLED | 403 | 账号已停用 |
| PERMISSION_DENIED | 403 | 权限不足 |
| CATEGORY_NOT_FOUND / PRODUCT_NOT_FOUND / CART_ITEM_NOT_FOUND / ORDER_NOT_FOUND | 404 | 资源不存在（或不属于当前用户） |
| EMAIL_ALREADY_EXISTS | 409 | 邮箱已注册 |
| CATEGORY_NAME_EXISTS | 409 | 分类名重复 |
| CATEGORY_HAS_PRODUCTS | 409 | 分类下仍有商品，不可删除 |
| PRODUCT_UNAVAILABLE | 409 | 商品已下架或不存在于可购买范围 |
| STOCK_INSUFFICIENT | 409 | 库存不足 / 调整后库存为负 |
| CART_EMPTY | 409 | 购物车为空 |
| INVALID_ORDER_STATUS | 409 | 当前订单状态不允许该操作 |
| INTERNAL_ERROR | 500 | 内部错误 |

## 2. 接口总览

<!--API_TABLE-->
| 编号 | 方法 | 路径（均以 `/api/v1` 开头） | 认证 | 关联 REQ | 阶段 | 说明 |
|---|---|---|---|---|---|---|
| API-001 | POST | `/api/v1/auth/register` | 公开 | REQ-001 | 1 | 用户注册 |
| API-002 | POST | `/api/v1/auth/login` | 公开 | REQ-002 | 1 | 用户登录 |
| API-003 | GET | `/api/v1/users/me` | 用户 | REQ-003 | 1 | 当前用户信息 |
| API-004 | GET | `/api/v1/categories` | 公开 | REQ-005 | 1 | 分类列表 |
| API-005 | GET | `/api/v1/categories/{category_id}` | 公开 | REQ-005 | 1 | 分类详情 |
| API-006 | POST | `/api/v1/categories` | 管理员 | REQ-004, REQ-005 | 1 | 创建分类 |
| API-007 | PUT | `/api/v1/categories/{category_id}` | 管理员 | REQ-004, REQ-005 | 1 | 更新分类 |
| API-008 | DELETE | `/api/v1/categories/{category_id}` | 管理员 | REQ-004, REQ-005 | 1 | 删除分类 |
| API-009 | GET | `/api/v1/products` | 公开 | REQ-006, REQ-008, REQ-022 | 1 | 商品列表 |
| API-010 | GET | `/api/v1/products/{product_id}` | 公开 | REQ-006, REQ-008, REQ-022 | 1 | 商品详情 |
| API-011 | POST | `/api/v1/products` | 管理员 | REQ-004, REQ-007, REQ-008, REQ-023 | 1 | 创建商品 |
| API-012 | PATCH | `/api/v1/products/{product_id}` | 管理员 | REQ-004, REQ-007, REQ-008, REQ-023 | 1 | 修改商品 |
| API-013 | DELETE | `/api/v1/products/{product_id}` | 管理员 | REQ-004, REQ-007, REQ-023 | 1 | 删除商品（软删除） |
| API-014 | PATCH | `/api/v1/admin/products/{product_id}/stock` | 管理员 | REQ-004, REQ-009, REQ-023 | 1 | 调整库存 |
| API-015 | GET | `/api/v1/cart` | 用户 | REQ-010, REQ-021 | 1 | 查看购物车 |
| API-016 | POST | `/api/v1/cart/items` | 用户 | REQ-010, REQ-011, REQ-021 | 1 | 添加购物车商品 |
| API-017 | PATCH | `/api/v1/cart/items/{item_id}` | 用户 | REQ-010, REQ-021 | 1 | 修改数量 |
| API-018 | DELETE | `/api/v1/cart/items/{item_id}` | 用户 | REQ-010, REQ-021 | 1 | 删除购物车项 |
| API-019 | DELETE | `/api/v1/cart` | 用户 | REQ-010, REQ-021 | 1 | 清空购物车 |
| API-020 | POST | `/api/v1/orders` | 用户 | REQ-008, REQ-012, REQ-013, REQ-014, REQ-021 | 1 | 创建订单 |
| API-021 | GET | `/api/v1/orders` | 用户 | REQ-015, REQ-021 | 1 | 我的订单列表 |
| API-022 | GET | `/api/v1/orders/{order_id}` | 用户 | REQ-013, REQ-015, REQ-021 | 1 | 订单详情 |
| API-023 | POST | `/api/v1/orders/{order_id}/cancel` | 用户 | REQ-016, REQ-021 | 1 | 取消订单 |
| API-024 | GET | `/api/v1/admin/orders` | 管理员 | REQ-004, REQ-018 | 1 | 全部订单列表 |
| API-025 | PATCH | `/api/v1/admin/orders/{order_id}/status` | 管理员 | REQ-004, REQ-016, REQ-017 | 1 | 推进订单状态 |
| API-026 | GET | `/api/v1/admin/orders/{order_id}` | 管理员 | REQ-004, REQ-018 | 1 | 订单详情（管理员） |
| API-027 | WS | `/api/v1/ws/orders/{order_id}` | 用户/管理员 | REQ-026, REQ-027 | 4 | 订单状态实时通知 |
| API-028 | GET | `/api/v1/health` | 公开 | REQ-020 | 1 | 健康检查 |
<!--/API_TABLE-->

## 3. 通用数据结构

**User**：`{"id": 1, "email": "a@example.com", "nickname": "小王", "role": "user", "created_at": "..."}`

**Category**：`{"id": 1, "name": "手机数码", "description": "…", "sort_order": 0}`

**Product**：
```json
{"id": 10, "category_id": 1, "name": "无线耳机", "description": "降噪", "price_cents": 19900, "stock": 50, "created_at": "...", "updated_at": "..."}
```

**Order**（详情）：
```json
{
  "id": 100, "order_no": "SF20260115083000123456", "status": "PENDING",
  "total_amount_cents": 39800, "shipping_address": "上海市浦东新区…",
  "items": [
    {"id": 1, "product_id": 10, "product_name": "无线耳机", "unit_price_cents": 19900, "quantity": 2, "subtotal_cents": 39800}
  ],
  "created_at": "...", "updated_at": "...", "cancelled_at": null
}
```
`items[].product_name` / `unit_price_cents` 来自订单明细**快照**（BR-002）。订单列表项不含 `items`，改为 `item_count`。

## 4. 认证与用户

### API-001 用户注册
`POST /api/v1/auth/register`　认证：公开

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| email | string | 是 | 合法邮箱，≤255，保存时转小写 |
| password | string | 是 | 8–64 位，至少含 1 个字母和 1 个数字 |
| nickname | string | 是 | 1–50 字符 |

请求：`{"email": "a@example.com", "password": "Passw0rd123", "nickname": "小王"}`
响应 `201`：User（见 §3）。错误：`409 EMAIL_ALREADY_EXISTS`、`422 VALIDATION_ERROR`。

### API-002 用户登录
`POST /api/v1/auth/login`　认证：公开

请求：`{"email": "a@example.com", "password": "Passw0rd123"}`
响应 `200`：
```json
{"access_token": "eyJhbGciOi...", "token_type": "bearer", "expires_in": 1800}
```
错误：`401 INVALID_CREDENTIALS`、`403 ACCOUNT_DISABLED`。

### API-003 当前用户信息
`GET /api/v1/users/me`　认证：用户

响应 `200`：User。错误：`401 NOT_AUTHENTICATED` / `TOKEN_EXPIRED`。

## 5. 分类

### API-004 分类列表
`GET /api/v1/categories`　认证：公开　响应 `200`：`{"items": [Category...]}`（按 `sort_order, id` 排序，不分页）。

### API-005 分类详情
`GET /api/v1/categories/{category_id}`　认证：公开　响应 `200`：Category。错误：`404 CATEGORY_NOT_FOUND`。

### API-006 创建分类
`POST /api/v1/categories`　认证：管理员

请求：`{"name": "手机数码", "description": "手机与配件", "sort_order": 0}`（`name` 1–50，必填）
响应 `201`：Category。错误：`409 CATEGORY_NAME_EXISTS`、`403 PERMISSION_DENIED`。

### API-007 更新分类
`PUT /api/v1/categories/{category_id}`　认证：管理员

请求体同 API-006（整体更新）。响应 `200`：Category。错误：`404`、`409 CATEGORY_NAME_EXISTS`。

### API-008 删除分类
`DELETE /api/v1/categories/{category_id}`　认证：管理员

响应 `204`。错误：`404 CATEGORY_NOT_FOUND`、`409 CATEGORY_HAS_PRODUCTS`（含已下架商品也算，因外键 RESTRICT）。

## 6. 商品

### API-009 商品列表
`GET /api/v1/products`　认证：公开　仅返回上架商品

| 查询参数 | 类型 | 说明 |
|---|---|---|
| page / page_size | int | 分页 |
| category_id | int | 按分类 |
| keyword | string | 名称模糊匹配（≤50 字符；`%` `_` 按字面量处理） |
| min_price_cents / max_price_cents | int | 价格区间（分） |
| sort | string | `created_desc`（默认）、`price_asc`、`price_desc` |

响应 `200`：
```json
{"items": [{"id": 10, "category_id": 1, "name": "无线耳机", "description": "降噪", "price_cents": 19900, "stock": 50, "created_at": "...", "updated_at": "..."}],
 "total": 1, "page": 1, "page_size": 20}
```

### API-010 商品详情
`GET /api/v1/products/{product_id}`　认证：公开　响应 `200`：Product。错误：`404 PRODUCT_NOT_FOUND`（含已下架）。

> 阶段 3 起该接口读取缓存，`stock` 仅用于展示，可能滞后至 TTL；下单以数据库为准。

### API-011 创建商品
`POST /api/v1/products`　认证：管理员

| 字段 | 类型 | 必填 | 规则 |
|---|---|---|---|
| category_id | int | 是 | 分类必须存在，否则 `404 CATEGORY_NOT_FOUND` |
| name | string | 是 | 1–100 |
| description | string | 否 | ≤2000 |
| price_cents | int | 是 | ≥1，**必须是整数** |
| stock | int | 否 | ≥0，默认 0 |

请求：`{"category_id": 1, "name": "无线耳机", "price_cents": 19900, "stock": 50}`
响应 `201`：Product。错误：`422`（如 `price_cents: 19.9` 或 `0`）。

### API-012 修改商品（部分更新）
`PATCH /api/v1/products/{product_id}`　认证：管理员

可选字段：`category_id`、`name`、`description`、`price_cents`；**不能**通过此接口改库存（使用 API-014）。响应 `200`：Product。错误：`404`、`422`。

### API-013 删除商品（软删除）
`DELETE /api/v1/products/{product_id}`　认证：管理员

将 `is_active` 置为 false；商品从列表/详情消失，已有订单明细与快照不受影响；购物车中的该商品在 `GET /cart` 中标记 `available=false`，下单时被拒绝。响应 `204`。错误：`404 PRODUCT_NOT_FOUND`。

### API-014 调整库存
`PATCH /api/v1/admin/products/{product_id}/stock`　认证：管理员

请求：`{"delta": -5, "reason": "盘点损耗"}`（`delta` 非 0 整数；`reason` 可选，≤100，仅写入日志）
响应 `200`：Product。错误：`409 STOCK_INSUFFICIENT`（调整后为负）、`404`。

## 7. 购物车（仅限本人）

购物车行：`{"id": 1, "product_id": 10, "product_name": "无线耳机", "unit_price_cents": 19900, "quantity": 2, "subtotal_cents": 39800, "available": true}`。购物车显示**当前**商品价格；下单时才固化为快照。

### API-015 查看购物车
`GET /api/v1/cart`　认证：用户

响应 `200`：`{"items": [购物车行...], "total_quantity": 2, "total_amount_cents": 39800}`（合计仅累计 `available=true` 的行）。

### API-016 添加商品
`POST /api/v1/cart/items`　认证：用户

请求：`{"product_id": 10, "quantity": 2}`（`quantity` 1–99；已存在则累加，累加后超过 99 返回 `422`）
响应 `201`：购物车行。错误：`404 PRODUCT_NOT_FOUND`、`409 PRODUCT_UNAVAILABLE`、`422`。

### API-017 修改数量
`PATCH /api/v1/cart/items/{item_id}`　认证：用户

请求：`{"quantity": 3}`。响应 `200`：购物车行。错误：`404 CART_ITEM_NOT_FOUND`（含他人的 item）、`422`。

### API-018 删除单项
`DELETE /api/v1/cart/items/{item_id}`　认证：用户　响应 `204`。错误：`404 CART_ITEM_NOT_FOUND`。

### API-019 清空购物车
`DELETE /api/v1/cart`　认证：用户　响应 `204`（空车也返回 204，幂等）。

## 8. 订单（用户）

### API-020 创建订单
`POST /api/v1/orders`　认证：用户

以**当前购物车全部商品**创建订单（ASM-003）。事务内完成：扣库存、写订单与明细（含快照）、清空购物车。

请求：`{"shipping_address": "上海市浦东新区…"}`（1–255 字符）
响应 `201`：Order（`status` 为 `PENDING`）。
错误：`409 CART_EMPTY`、`409 STOCK_INSUFFICIENT`（`details` 列出商品与可用库存）、`409 PRODUCT_UNAVAILABLE`、`422`。失败时库存、订单、购物车均不变。

### API-021 我的订单列表
`GET /api/v1/orders`　认证：用户

查询参数：`page`、`page_size`、`status`（可选）。响应 `200`：
```json
{"items": [{"id": 100, "order_no": "SF20260115083000123456", "status": "PENDING", "total_amount_cents": 39800, "item_count": 1, "created_at": "..."}],
 "total": 1, "page": 1, "page_size": 20}
```

### API-022 订单详情
`GET /api/v1/orders/{order_id}`　认证：用户　响应 `200`：Order。错误：`404 ORDER_NOT_FOUND`（含他人的订单）。

### API-023 取消订单
`POST /api/v1/orders/{order_id}/cancel`　认证：用户

仅当订单为 `PENDING` 时可取消，成功后恢复库存。响应 `200`：Order（`status=CANCELLED`，`cancelled_at` 有值）。
错误：`404 ORDER_NOT_FOUND`、`409 INVALID_ORDER_STATUS`（已取消/已付款/已发货/已完成，包括重复取消）。

## 9. 订单（管理员）

### API-024 全部订单列表
`GET /api/v1/admin/orders`　认证：管理员　参数：`page`、`page_size`、`status`、`user_id`。响应同 API-021（附加 `user_id` 字段）。

### API-025 推进订单状态
`PATCH /api/v1/admin/orders/{order_id}/status`　认证：管理员

请求：`{"status": "PAID"}`。允许的流转见 DATABASE §5.4；`CANCELLED` 会恢复库存。
响应 `200`：Order。错误：`404 ORDER_NOT_FOUND`、`409 INVALID_ORDER_STATUS`、`422`。
成功后（阶段 4）发布订单状态变更事件。

### API-026 订单详情（管理员）
`GET /api/v1/admin/orders/{order_id}`　认证：管理员　响应 `200`：Order（附加 `user_id`）。错误：`404 ORDER_NOT_FOUND`。

## 10. WebSocket 与运维

### API-027 订单状态实时通知（阶段 4）
`WS /api/v1/ws/orders/{order_id}`　认证：首条消息携带 JWT；用户须是订单所有者，管理员可订阅任意订单（ASM-012）

**为什么不把 token 放在 URL 查询参数？** URL 常被代理、访问日志记录，token 会泄露；因此先建立连接，再用第一条消息认证。

交互流程：

1. 客户端连接后，**5 秒内**发送：`{"type": "auth", "token": "<access_token>"}`。
2. 服务端校验 token 与订单权限，成功回复订单当前状态快照：
   `{"type": "auth_ok", "order_id": 100, "status": "PENDING"}`
3. 之后订单状态变化时推送：
   `{"type": "order_status_changed", "order_id": 100, "order_no": "SF2026…", "from_status": "PENDING", "to_status": "PAID", "occurred_at": "2026-01-15T08:31:00Z"}`

| 关闭码 | 含义 |
|---|---|
| 4401 | 未在时限内认证、消息格式错误、token 无效或过期 |
| 4403 | 无权访问该订单 |
| 4404 | 订单不存在 |

**可靠性声明**：推送为「尽力而为」，基于 Redis Pub/Sub，**不保证投递**（BR-010）。客户端在断线重连、或怀疑漏消息时，应调用 API-022 获取权威状态。

### API-028 健康检查
`GET /api/v1/health`　认证：公开　响应 `200`：`{"status": "ok", "version": "1.0.0"}`。

## 11. 权限速查

| 接口范围 | 访客 | 用户 | 管理员 |
|---|---|---|---|
| 注册/登录/健康检查/分类与商品查询 | ✅ | ✅ | ✅ |
| `/users/me`、`/cart/*`、`/orders/*` | ❌ 401 | ✅（仅本人数据） | ✅（仅本人数据） |
| 分类/商品写操作、`/admin/*` | ❌ 401 | ❌ 403 | ✅ |
| `WS /ws/orders/{id}` | ❌ 4401 | ✅（仅本人订单，否则 4403） | ✅（任意订单） |

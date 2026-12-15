# 需求—API—测试—任务 追踪矩阵

本文件由脚本根据 PRD / API_SPEC / TESTING / ROADMAP 中的编号数据生成，并经一致性检查（见 [DOCUMENT_REVIEW.md](DOCUMENT_REVIEW.md)）。区间写法 `TEST-001~011` 表示连续编号。

## 1. 需求 → API / 测试 / 任务

| REQ | 需求名称 | 阶段 | API | 测试用例 | 开发任务 |
|---|---|---|---|---|---|
| REQ-001 | 用户注册 | 1 | API-001 | TEST-001~004, TEST-084 | TASK-105 |
| REQ-002 | 用户登录 | 1 | API-002 | TEST-005~008, TEST-061, TEST-084, TEST-087 | TASK-105 |
| REQ-003 | 当前用户信息 | 1 | API-003 | TEST-009~010 | TASK-105 |
| REQ-004 | 角色与权限 | 1 | API-006~008, API-011~014, API-024~026 | TEST-011 | TASK-105 |
| REQ-005 | 商品分类 | 1 | API-004~008 | TEST-012~017 | TASK-201 |
| REQ-006 | 商品查询 | 1 | API-009~010 | TEST-018~020, TEST-026, TEST-084, TEST-088 | TASK-202 |
| REQ-007 | 商品管理 | 1 | API-011~013 | TEST-020~021, TEST-023~024 | TASK-202 |
| REQ-008 | 金额整数分 | 1 | API-009~012, API-020 | TEST-021~022, TEST-025, TEST-035, TEST-044, TEST-063 | TASK-104, TASK-202, TASK-301 |
| REQ-009 | 库存管理 | 1 | API-014 | TEST-027~028 | TASK-203 |
| REQ-010 | 购物车 | 1 | API-015~019 | TEST-029~030, TEST-033~035, TEST-037, TEST-084 | TASK-204 |
| REQ-011 | 加购校验 | 1 | API-016 | TEST-030~032 | TASK-204 |
| REQ-012 | 创建订单 | 1 | API-020 | TEST-038~041, TEST-044, TEST-084~085 | TASK-301, TASK-305 |
| REQ-013 | 订单明细快照 | 1 | API-020, API-022 | TEST-024, TEST-042, TEST-046 | TASK-301 |
| REQ-014 | 防超卖 | 1 | API-020 | TEST-038, TEST-040, TEST-043, TEST-063, TEST-067, TEST-071 | TASK-301, TASK-406 |
| REQ-015 | 订单查询 | 1 | API-021~022 | TEST-045~046, TEST-084 | TASK-302 |
| REQ-016 | 取消订单 | 1 | API-023, API-025 | TEST-048~053, TEST-057, TEST-067, TEST-085 | TASK-303, TASK-305, TASK-406 |
| REQ-017 | 订单状态流转 | 1 | API-025 | TEST-055~058, TEST-086 | TASK-304, TASK-703 |
| REQ-018 | 管理员订单查询 | 1 | API-024, API-026 | TEST-054 | TASK-304 |
| REQ-019 | 统一错误响应 | 1 | — | TEST-059, TEST-061 | TASK-102 |
| REQ-020 | 健康检查 | 1 | API-028 | TEST-060 | TASK-102 |
| REQ-021 | 数据隔离 | 1 | API-015~023 | TEST-036, TEST-047 | TASK-204, TASK-302 |
| REQ-022 | 商品缓存 | 3 | API-009~010 | TEST-068~069, TEST-071, TEST-073 | TASK-501~502 |
| REQ-023 | 缓存失效 | 3 | API-011~014 | TEST-070 | TASK-503 |
| REQ-024 | 缓存降级 | 3 | — | TEST-072 | TASK-501, TASK-504 |
| REQ-025 | 性能测试 | 3 | — | TEST-074 | TASK-505 |
| REQ-026 | 订单状态 WebSocket | 4 | API-027 | TEST-075~079, TEST-086 | TASK-602~603, TASK-703 |
| REQ-027 | Pub/Sub 分发 | 4 | API-027 | TEST-080~082 | TASK-601, TASK-603~604 |
| REQ-028 | 容器化部署 | 4 | — | TEST-083 | TASK-701~702 |
| REQ-029 | 异步与 PostgreSQL | 2 | — | TEST-065, TEST-067 | TASK-401~404, TASK-406 |
| REQ-030 | 数据迁移 | 2 | — | TEST-066 | TASK-405 |
| REQ-031 | 迁移与约束 | 1 | — | TEST-062~064 | TASK-104, TASK-403 |

## 2. API → 测试

| API | 方法与路径 | 认证 | 关联 REQ | 测试用例 |
|---|---|---|---|---|
| API-001 | POST `/api/v1/auth/register` | 公开 | REQ-001 | TEST-001~003, TEST-059, TEST-084 |
| API-002 | POST `/api/v1/auth/login` | 公开 | REQ-002 | TEST-005~007, TEST-084 |
| API-003 | GET `/api/v1/users/me` | 用户 | REQ-003 | TEST-009~010 |
| API-004 | GET `/api/v1/categories` | 公开 | REQ-005 | TEST-012 |
| API-005 | GET `/api/v1/categories/{category_id}` | 公开 | REQ-005 | TEST-012, TEST-017 |
| API-006 | POST `/api/v1/categories` | 管理员 | REQ-004, REQ-005 | TEST-011, TEST-013~014 |
| API-007 | PUT `/api/v1/categories/{category_id}` | 管理员 | REQ-004, REQ-005 | TEST-011, TEST-014~015, TEST-017 |
| API-008 | DELETE `/api/v1/categories/{category_id}` | 管理员 | REQ-004, REQ-005 | TEST-011, TEST-016~017 |
| API-009 | GET `/api/v1/products` | 公开 | REQ-006, REQ-008, REQ-022 | TEST-018~020, TEST-059, TEST-072, TEST-074, TEST-084, TEST-088 |
| API-010 | GET `/api/v1/products/{product_id}` | 公开 | REQ-006, REQ-008, REQ-022 | TEST-020, TEST-026, TEST-068~070, TEST-072~074, TEST-085 |
| API-011 | POST `/api/v1/products` | 管理员 | REQ-004, REQ-007, REQ-008, REQ-023 | TEST-011, TEST-021~022, TEST-070 |
| API-012 | PATCH `/api/v1/products/{product_id}` | 管理员 | REQ-004, REQ-007, REQ-008, REQ-023 | TEST-011, TEST-022~023, TEST-026, TEST-070 |
| API-013 | DELETE `/api/v1/products/{product_id}` | 管理员 | REQ-004, REQ-007, REQ-023 | TEST-011, TEST-024, TEST-026, TEST-070 |
| API-014 | PATCH `/api/v1/admin/products/{product_id}/stock` | 管理员 | REQ-004, REQ-009, REQ-023 | TEST-011, TEST-027~028, TEST-070 |
| API-015 | GET `/api/v1/cart` | 用户 | REQ-010, REQ-021 | TEST-035, TEST-037 |
| API-016 | POST `/api/v1/cart/items` | 用户 | REQ-010, REQ-011, REQ-021 | TEST-029~032, TEST-084 |
| API-017 | PATCH `/api/v1/cart/items/{item_id}` | 用户 | REQ-010, REQ-021 | TEST-032~033, TEST-036 |
| API-018 | DELETE `/api/v1/cart/items/{item_id}` | 用户 | REQ-010, REQ-021 | TEST-034, TEST-036 |
| API-019 | DELETE `/api/v1/cart` | 用户 | REQ-010, REQ-021 | TEST-034 |
| API-020 | POST `/api/v1/orders` | 用户 | REQ-008, REQ-012, REQ-013, REQ-014, REQ-021 | TEST-038~041, TEST-043~044, TEST-059, TEST-067, TEST-071, TEST-084~085 |
| API-021 | GET `/api/v1/orders` | 用户 | REQ-015, REQ-021 | TEST-045 |
| API-022 | GET `/api/v1/orders/{order_id}` | 用户 | REQ-013, REQ-015, REQ-021 | TEST-024, TEST-042, TEST-046~047, TEST-081, TEST-084 |
| API-023 | POST `/api/v1/orders/{order_id}/cancel` | 用户 | REQ-016, REQ-021 | TEST-047~053, TEST-067, TEST-085 |
| API-024 | GET `/api/v1/admin/orders` | 管理员 | REQ-004, REQ-018 | TEST-011, TEST-054 |
| API-025 | PATCH `/api/v1/admin/orders/{order_id}/status` | 管理员 | REQ-004, REQ-016, REQ-017 | TEST-011, TEST-055~058, TEST-078, TEST-080, TEST-082, TEST-086 |
| API-026 | GET `/api/v1/admin/orders/{order_id}` | 管理员 | REQ-004, REQ-018 | TEST-011, TEST-054 |
| API-027 | WS `/api/v1/ws/orders/{order_id}` | 用户/管理员 | REQ-026, REQ-027 | TEST-075~081, TEST-086 |
| API-028 | GET `/api/v1/health` | 公开 | REQ-020 | TEST-060, TEST-083 |

## 3. 业务规则 → 需求 / 测试

| 业务规则 | 关联 REQ | 关键测试 |
|---|---|---|
| BR-001 金额整数分 | REQ-008 | TEST-021、022、025、044、063 |
| BR-002 订单明细快照 | REQ-013 | TEST-024、042、046 |
| BR-003 事务一致性 | REQ-012 | TEST-038、040、041 |
| BR-004 取消状态条件与防重复恢复 | REQ-016、017 | TEST-048~053、057、058 |
| BR-005 数据隔离与管理员独立 | REQ-004、021 | TEST-011、036、047 |
| BR-006 密码哈希与密钥环境变量 | REQ-001、002 | TEST-004、087 |
| BR-007 缓存不替代库存/订单 | REQ-022 | TEST-071 |
| BR-008 缓存 TTL/失效/一致性 | REQ-022、023 | TEST-069、070、073 |
| BR-009 WebSocket 认证与权限 | REQ-026 | TEST-075~077、079 |
| BR-010 Pub/Sub 非可靠队列 | REQ-027 | TEST-080~082 |
| BR-011 模块化单体、无微服务 | — | 架构约束，由 TASK-105 起的目录与评审清单检查 |
| BR-012 每阶段有测试与验收 | 全部 | TESTING §8、ROADMAP 门禁 |

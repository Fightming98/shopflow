# ShopFlow 数据库设计

## 1. 设计约定

| 项 | 约定 |
|---|---|
| 数据库 | 阶段 1：SQLite；阶段 2 起：PostgreSQL。字段类型选用两者都支持的通用类型 |
| 金额 | `INTEGER`，单位「分」，字段名以 `_cents` 结尾；**禁止** FLOAT/REAL/DECIMAL 参与计算（BR-001） |
| 时间 | 统一存 UTC；API 以 ISO 8601（带 `Z`）输出 |
| 主键 | 自增整数 `id` |
| 命名 | 表名复数蛇形、字段蛇形；约束使用命名约定（`pk_`、`fk_`、`uq_`、`ck_`、`ix_`）便于迁移 |
| 删除策略 | 商品软删除（`is_active=false`）；订单与明细不删除 |
| 约束 | 业务校验在应用层完成，**同时**用 CHECK/外键/唯一约束做数据库兜底 |

## 2. ER 图

```mermaid
erDiagram
    users ||--o{ cart_items : "拥有"
    users ||--o{ orders : "下单"
    categories ||--o{ products : "包含"
    products ||--o{ cart_items : "被加购"
    orders ||--|{ order_items : "包含"
    products ||--o{ order_items : "被购买(引用)"

    users {
        int id PK
        string email UK
        string password_hash
        string nickname
        string role "user|admin"
        bool is_active
        datetime created_at
        datetime updated_at
    }
    categories {
        int id PK
        string name UK
        string description
        int sort_order
        datetime created_at
        datetime updated_at
    }
    products {
        int id PK
        int category_id FK
        string name
        text description
        int price_cents "分, >0"
        int stock "件, >=0"
        bool is_active
        datetime created_at
        datetime updated_at
    }
    cart_items {
        int id PK
        int user_id FK
        int product_id FK
        int quantity "1-99"
        datetime created_at
        datetime updated_at
    }
    orders {
        int id PK
        string order_no UK
        int user_id FK
        string status
        int total_amount_cents
        string shipping_address
        datetime created_at
        datetime updated_at
        datetime cancelled_at
    }
    order_items {
        int id PK
        int order_id FK
        int product_id FK
        string product_name_snapshot
        int unit_price_cents_snapshot
        int quantity
        int subtotal_cents
    }
```

## 3. 表结构

### 3.1 users

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| email | VARCHAR(255) | NOT NULL，UNIQUE | 统一转小写后保存 |
| password_hash | VARCHAR(255) | NOT NULL | Argon2id 哈希串，永不输出 |
| nickname | VARCHAR(50) | NOT NULL | |
| role | VARCHAR(20) | NOT NULL，默认 `user`，CHECK IN (`user`,`admin`) | 角色 |
| is_active | BOOLEAN | NOT NULL，默认 true | 停用账号 |
| created_at / updated_at | DATETIME | NOT NULL | UTC |

### 3.2 categories

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| name | VARCHAR(50) | NOT NULL，UNIQUE | |
| description | VARCHAR(255) | NULL | |
| sort_order | INTEGER | NOT NULL，默认 0 | 展示排序 |
| created_at / updated_at | DATETIME | NOT NULL | |

### 3.3 products

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| category_id | INTEGER | NOT NULL，FK → categories.id，`ON DELETE RESTRICT` | |
| name | VARCHAR(100) | NOT NULL | |
| description | TEXT | NULL | |
| price_cents | INTEGER | NOT NULL，CHECK `> 0` | 单价（分） |
| stock | INTEGER | NOT NULL，默认 0，CHECK `>= 0` | 库存，数据库兜底禁止为负 |
| is_active | BOOLEAN | NOT NULL，默认 true | 软删除/下架 |
| created_at / updated_at | DATETIME | NOT NULL | |

### 3.4 cart_items

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| user_id | INTEGER | NOT NULL，FK → users.id，`ON DELETE CASCADE` | |
| product_id | INTEGER | NOT NULL，FK → products.id，`ON DELETE RESTRICT` | |
| quantity | INTEGER | NOT NULL，CHECK `BETWEEN 1 AND 99` | |
| created_at / updated_at | DATETIME | NOT NULL | |
| — | — | UNIQUE (`user_id`, `product_id`) | 同商品只占一行，重复加购累加 |

### 3.5 orders

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| order_no | VARCHAR(32) | NOT NULL，UNIQUE | 对外订单号：`SF` + UTC 时间 `YYYYMMDDHHMMSS` + 6 位随机数；冲突时重试（ASM-018） |
| user_id | INTEGER | NOT NULL，FK → users.id，`ON DELETE RESTRICT` | |
| status | VARCHAR(20) | NOT NULL，CHECK IN (`PENDING`,`PAID`,`SHIPPED`,`COMPLETED`,`CANCELLED`) | 见 PRD §4.3 状态机 |
| total_amount_cents | INTEGER | NOT NULL，CHECK `>= 0` | 明细 `subtotal_cents` 之和 |
| shipping_address | VARCHAR(255) | NOT NULL | 文本地址（ASM-014） |
| cancelled_at | DATETIME | NULL | 取消时间 |
| created_at / updated_at | DATETIME | NOT NULL | |

### 3.6 order_items

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| order_id | INTEGER | NOT NULL，FK → orders.id，`ON DELETE CASCADE` | |
| product_id | INTEGER | NOT NULL，FK → products.id，`ON DELETE RESTRICT` | 仅用于关联与库存恢复 |
| product_name_snapshot | VARCHAR(100) | NOT NULL | **下单时商品名称**（BR-002） |
| unit_price_cents_snapshot | INTEGER | NOT NULL，CHECK `> 0` | **下单时单价（分）** |
| quantity | INTEGER | NOT NULL，CHECK `> 0` | |
| subtotal_cents | INTEGER | NOT NULL，CHECK `= unit_price_cents_snapshot * quantity` | 小计 |

### 3.7 数据库字段 ↔ API 字段映射

| 数据库 | API 字段 |
|---|---|
| `order_items.product_name_snapshot` | `items[].product_name` |
| `order_items.unit_price_cents_snapshot` | `items[].unit_price_cents` |
| 其余字段 | 同名（`created_at` 等） |
| `users.password_hash` | **永不输出** |

## 4. 索引

| 索引 | 表 | 字段 | 目的 |
|---|---|---|---|
| uq_users_email | users | email | 登录查询、唯一性 |
| uq_categories_name | categories | name | 唯一性 |
| ix_products_category_active | products | (category_id, is_active) | 按分类浏览在售商品 |
| ix_products_name | products | name | 关键字查询（阶段 1 使用 `LIKE '%kw%'`，数据量大时前缀匹配才用索引；全文检索不在范围内） |
| uq_cart_user_product | cart_items | (user_id, product_id) | 唯一性，同时覆盖按用户查询 |
| uq_orders_order_no | orders | order_no | 唯一性 |
| ix_orders_user_created | orders | (user_id, created_at DESC) | 我的订单列表 |
| ix_orders_status_created | orders | (status, created_at DESC) | 管理员按状态筛选 |
| ix_order_items_order | order_items | order_id | 查询订单明细 |
| ix_order_items_product | order_items | product_id | 外键检查、按商品统计 |

## 5. 事务设计

### 5.1 通用规则

- Service 开启事务边界，Repository 只 `flush`（见 ARCHITECTURE §8）。
- 库存修改**只允许**使用「条件更新」（把判断和修改放在同一条 SQL 里，由数据库保证原子），**不要**先 `SELECT` 再在 Python 里判断后 `UPDATE`（那样并发时会超卖）。
- 涉及多个商品时按 `product_id` 升序处理，保证加锁顺序一致，避免 PostgreSQL 下的死锁。
- SQLite 配置（阶段 1）：每个连接执行 `PRAGMA foreign_keys=ON`（默认关闭！）、`journal_mode=WAL`、`busy_timeout=5000`；写事务按 SQLAlchemy 官方「SQLite 事务」做法显式 `BEGIN`，确保事务边界与预期一致（TEST-064）。

### 5.2 创建订单（REQ-012/013/014）

```text
BEGIN
 1. 读取用户购物车项（含 product_id、quantity）；为空 → 回滚，409 CART_EMPTY
 2. 将购物车项按 product_id 升序，逐项执行条件更新并取回快照：
      UPDATE products
         SET stock = stock - :qty, updated_at = :now
       WHERE id = :pid AND is_active = TRUE AND stock >= :qty
   RETURNING name, price_cents
    · 影响 0 行 → 回滚；再查询该商品判断原因：
        不存在/已下架 → 409 PRODUCT_UNAVAILABLE；否则 → 409 STOCK_INSUFFICIENT
    · 影响 1 行 → 取得「更新瞬间」的 name、price_cents 作为快照
      （用 RETURNING 可避免「读价格」与「扣库存」之间价格被修改）
 3. total_amount_cents = Σ(price_cents × quantity)（整数）
 4. INSERT orders(status='PENDING', total_amount_cents, ...)  → 得到 order_id
 5. INSERT order_items(快照名称、快照单价、quantity、subtotal_cents) × N
 6. DELETE FROM cart_items WHERE user_id = :uid
COMMIT      -- 任一步异常 → ROLLBACK，库存/订单/明细/购物车全部保持原样
事务提交后：失效商品缓存（阶段 3）、发布事件（阶段 4，仅状态变更时）
```

> `RETURNING` 需要 SQLite ≥ 3.35（Conda 的 Python 3.12 自带 3.45+，已验证）与 PostgreSQL（原生支持）。

### 5.3 取消订单（REQ-016）

```text
BEGIN
 1. UPDATE orders
       SET status='CANCELLED', cancelled_at=:now, updated_at=:now
     WHERE id=:oid AND user_id=:uid AND status='PENDING'     -- 管理员：去掉 user_id，状态条件为 IN ('PENDING','PAID')
    · 影响 0 行 → 订单不存在或不属于本人 → 404；存在但状态不符 → 409 INVALID_ORDER_STATUS（回滚）
    · 影响 1 行 → 继续
 2. 读取该订单全部 order_items，按 product_id 升序：
      UPDATE products SET stock = stock + :qty WHERE id = :pid      -- 不检查 is_active：商品下架也要还库存
COMMIT
```

**防重复恢复的原理**：第 1 步是「状态从 PENDING 变为 CANCELLED」的条件更新，对同一订单**只会成功一次**。重复点击、并发请求中失败的那些在第 1 步就返回，永远走不到第 2 步。第 1、2 步在同一事务，若恢复库存失败，状态更新一并回滚，不会出现「已取消但没还库存」或「还了两次库存」（TEST-049/051/053）。

### 5.4 订单状态流转（管理员，REQ-017）

使用同样的条件更新：`UPDATE orders SET status=:to WHERE id=:oid AND status=:from`，其中 `from→to` 必须在允许表内：

| from | 允许的 to |
|---|---|
| PENDING | PAID、CANCELLED |
| PAID | SHIPPED、CANCELLED |
| SHIPPED | COMPLETED |
| COMPLETED / CANCELLED | （终态，不可变） |

`to = CANCELLED` 时复用 §5.3 的恢复库存逻辑。

### 5.5 库存调整（REQ-009）

```sql
UPDATE products SET stock = stock + :delta, updated_at = :now
 WHERE id = :pid AND stock + :delta >= 0
```
影响 0 行 → 商品不存在 404 或结果为负 409 STOCK_INSUFFICIENT。

## 6. 迁移管理（REQ-031）

- 所有表结构变更**只能**通过 Alembic 迁移脚本完成，禁止手工改表。
- 阶段 1：`alembic revision --autogenerate -m "init"` 生成初始迁移；SQLite 下 `render_as_batch=True` 以支持改表。
- 迁移文件必须人工审阅，确认 CHECK/UNIQUE/索引都已包含（autogenerate 不一定能检测全部 CHECK 约束）。
- 每个迁移必须可 `upgrade head` 与 `downgrade base`（TEST-062）。

## 7. SQLite → PostgreSQL（第二阶段，REQ-029/030）

| 事项 | 说明 / 任务 |
|---|---|
| 迁移历史 | PostgreSQL 使用**新的基线迁移**（由当前模型生成），不重放 SQLite 的历史 |
| 布尔与时间 | SQLite 以 0/1 与字符串保存；迁移脚本需转换为 PostgreSQL `boolean` 与 `timestamptz`（按 UTC） |
| 自增序列 | 数据导入后必须重置序列：`SELECT setval(pg_get_serial_sequence('<表>','id'), (SELECT MAX(id) FROM <表>));` |
| 导入顺序 | 按外键依赖：users → categories → products → cart_items → orders → order_items |
| 校验 | 每表行数一致；`SUM(total_amount_cents)`、`SUM(stock)` 一致；抽样比对订单与明细；外键完整（TEST-066） |
| 回滚预案 | 迁移前备份 SQLite 文件；迁移在空库执行，失败则清库重来 |
| 区分大小写 | PostgreSQL 的 `LIKE` 区分大小写，关键字搜索改用 `ILIKE` |

## 8. 可选的未来扩展（范围外）

库存流水表 `inventory_logs`（审计每次库存变化）、订单状态日志表 `order_status_logs`。MVP 阶段以应用日志替代，见 ASM-019。

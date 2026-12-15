# ShopFlow 安全规范

每条要求有编号 SEC-xxx，并给出验证方式（测试编号见 [TESTING.md](TESTING.md)）。

## 1. 安全要求总表

| 编号 | 要求 | 对应 REQ | 验证 |
|---|---|---|---|
| SEC-001 | 密码使用 Argon2id 哈希存储，禁止明文/可逆加密 | REQ-001 | TEST-004 |
| SEC-002 | 密码策略：8–64 位，含字母和数字 | REQ-001 | TEST-003 |
| SEC-003 | 登录失败统一返回 `INVALID_CREDENTIALS`，不区分「邮箱不存在」与「密码错误」 | REQ-002 | TEST-006 |
| SEC-004 | JWT 使用 HS256 签名，必须校验签名、`exp`、`sub`；过期时间 30 分钟 | REQ-002 | TEST-008、TEST-009 |
| SEC-005 | `JWT_SECRET_KEY` 仅来自环境变量，长度 ≥ 32，缺失时拒绝启动 | REQ-002 | TEST-087 |
| SEC-006 | 角色以数据库为准，每次请求查库；管理员接口统一依赖 `require_admin` | REQ-004 | TEST-011 |
| SEC-007 | 购物车与订单所有读写带 `user_id` 条件；越权返回 404 | REQ-021 | TEST-036、TEST-047 |
| SEC-008 | 所有入参经 Pydantic 校验（类型、长度、范围）；金额只接受整数 | REQ-008 | TEST-003、TEST-022、TEST-032 |
| SEC-009 | 仅使用 ORM/参数化查询；`LIKE` 关键字中的 `%`、`_` 转义 | REQ-006 | TEST-088 |
| SEC-010 | 日志不得包含密码、token、密钥、`password_hash` | REQ-019 | TEST-061 |
| SEC-011 | 任何响应不得包含 `password_hash` | REQ-003 | TEST-010 |
| SEC-012 | 错误响应不泄露堆栈、SQL、内部路径 | REQ-019 | TEST-059 |
| SEC-013 | CORS 使用白名单（`CORS_ORIGINS`），生产禁止 `*` | — | 部署检查清单 |
| SEC-014 | WebSocket 必须认证并校验订单权限 | REQ-026 | TEST-075、TEST-076、TEST-077 |
| SEC-015 | Redis 设置密码、仅内网访问；Pub/Sub 消息不含个人敏感信息 | REQ-027 | 部署检查清单 |
| SEC-016 | 生产环境关闭 `/docs`、`/redoc`；容器以非 root 用户运行 | REQ-028 | 部署检查清单 |

## 2. 密码哈希（SEC-001/002）

- 使用 `pwdlib[argon2]` 的 `PasswordHash.recommended()`（Argon2id，带随机盐，参数由库的推荐默认值提供）。
- **为什么不用 SHA256/MD5？** 它们计算极快，攻击者能每秒尝试海量密码；Argon2 刻意设计得慢且占内存，大幅提高暴力破解成本。
- 数据库只存哈希串；原始密码只在注册/登录请求处理的内存中短暂存在，不写日志。
- 哈希/校验是 CPU 密集操作：异步阶段需放入线程池（`run_in_threadpool`），避免阻塞事件循环。

## 3. JWT 生命周期（SEC-004/005）

| 项 | 规定 |
|---|---|
| 算法 | HS256（单体应用共享同一密钥，足够且最简单；固定算法，校验时**显式指定** `algorithms=["HS256"]`） |
| 载荷 | `sub`（用户 id，字符串）、`iat`、`exp`；**不放**邮箱、角色等可变或敏感信息 |
| 有效期 | access token 30 分钟（`ACCESS_TOKEN_EXPIRE_MINUTES=30`） |
| 刷新 | 不提供 refresh token（ASM-007）；过期后重新登录 |
| 注销 | 无状态，客户端丢弃 token 即可；服务端黑名单不在范围内（已列入待确认事项） |
| 密钥 | `JWT_SECRET_KEY` 来自环境变量；生成：`python -c "import secrets; print(secrets.token_urlsafe(48))"`；泄露后更换密钥会使所有 token 失效 |
| 校验流程 | 解码并验签 → 检查 `exp` → 按 `sub` 查用户 → 用户不存在或 `is_active=false` 则拒绝 → 角色取数据库当前值 |
| 响应 | 缺失/篡改 → `401 NOT_AUTHENTICATED`；过期 → `401 TOKEN_EXPIRED` |

> 为什么角色不放进 token？若把角色写进 token，管理员被降权后旧 token 在过期前仍有管理员权限；每次查库虽多一次查询，但权限变更立即生效。

## 4. 用户角色与权限（SEC-006）

| 资源 / 操作 | 访客 | user | admin |
|---|---|---|---|
| 注册、登录、浏览分类与商品 | ✅ | ✅ | ✅ |
| 自己的购物车 | ❌ | ✅ | ✅ |
| 创建/查看/取消自己的订单 | ❌ | ✅（仅 PENDING 可取消） | ✅ |
| 分类、商品增删改、库存调整 | ❌ | ❌ | ✅ |
| 查看所有订单、推进状态、取消 PAID 订单 | ❌ | ❌ | ✅ |
| 订阅订单 WebSocket | ❌ | 仅本人订单 | 任意订单 |

- 管理员账号**不能**通过注册接口创建（注册一律为 `user`）；通过命令行 `python -m app.scripts.create_admin` 创建（ASM-008）。
- 管理员权限相关接口集中在 `admin` 路由与商品/分类写接口，统一使用 `Depends(require_admin)`。

## 5. 数据隔离（SEC-007）

- **规则**：Repository 中购物车、订单的查询方法**必须**接收 `user_id` 并加入 `WHERE`；禁止「先按 id 查再比较归属」的写法（容易遗漏）。
- 越权返回 `404` 而非 `403`，避免攻击者通过状态码判断他人订单 id 是否存在（防 IDOR——不安全的直接对象引用）。
- 管理员访问他人订单必须走 `/admin/*` 接口，且不能经此访问他人购物车。
- WebSocket 在 `auth` 成功后再次校验订单归属（TEST-077）。

## 6. 输入校验（SEC-008/009）

| 字段 | 规则 |
|---|---|
| email | 合法邮箱格式（`email-validator`），≤255，小写化 |
| password | 8–64，含字母和数字 |
| 金额/库存/数量 | 严格整数；价格 ≥1；库存 ≥0；购物车数量 1–99；`delta` ≠ 0 |
| 文本字段 | 限制最大长度（见 API_SPEC） |
| 分页 | `page_size` ≤100，防止一次拉取过多数据 |
| 查询关键字 | ≤50 字符，转义 `%`/`_` |
| 请求体大小 | 由 Uvicorn/反向代理限制，应用层不接收文件上传 |

SQL 注入防护靠**参数化查询**：只用 ORM 表达式，禁止拼接 SQL 字符串。

## 7. 敏感信息保护（SEC-005/010/011/012）

- 密钥、数据库口令、Redis 口令只放环境变量；`.env` 不入库，`.env.example` 只含占位符。
- 日志脱敏：不记录请求体全文；异常日志可含堆栈，但**响应**不含。
- Docker 镜像不 `COPY .env`；Compose 通过环境变量或 `.env` 文件在运行时注入。
- 密钥泄露应急：立即更换 `JWT_SECRET_KEY`（所有用户需重新登录）、更换数据库/Redis 口令。

## 8. 接口安全要求

- 生产环境必须 HTTPS（由反向代理/网关终止 TLS；WebSocket 使用 `wss://`）。
- CORS：`CORS_ORIGINS` 逗号分隔的白名单（SEC-013）。
- 登录接口限流、账号锁定**不在 MVP 范围**，列为未来增强（需 Redis，第三阶段之后可选）。
- 生产环境关闭 `/docs`、`/redoc`、`/openapi.json`（`APP_ENV=production` 时 `docs_url=None`）。
- 依赖安全：定期 `python -m pip check`；建议在开发环境额外使用 `pip-audit` 扫描已知漏洞（可选，不计入必需依赖）。

## 9. Redis 与 WebSocket 安全（SEC-014/015）

- Redis 启用 `requirepass`，Compose 内部网络访问，不对外映射端口（本地调试除外）。
- Pub/Sub 消息只含订单号、状态变化、时间，不含地址、邮箱等个人信息。
- WebSocket：未在 5 秒内认证即关闭（4401）；认证成功后校验订单归属（4403）；单连接只服务一个订单。
- 缓存键不包含用户隐私；缓存只存公开的商品信息。

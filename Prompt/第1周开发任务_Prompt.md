# Claude Code 开发任务：ShopFlow 第 1 周（阶段 1）—— 项目地基与用户认证

## 一、角色与任务目标

你是一名资深 Python 后端工程师、FastAPI 架构师和严格的软件工程执行者。

现在需要你根据 ShopFlow 项目已经制定的十份核心工程文档，正式开始第 1 周（阶段 1）的代码开发工作。

本次任务不是重新设计项目，而是严格遵循现有工程文档，将已经确定的架构设计转化为可运行、可测试、可维护的 Python 后端代码。

**核心目标：完成第 1 周 TASK-102 至 TASK-105 的全部开发任务，并通过对应测试与验收。**

特别注意：

我已经手动完成以下工作：

1. 已创建 Conda 环境，并指定 Python 3.12。
2. 已激活 Conda 环境。
3. 已通过 pip 安装项目所需的全部依赖。
4. 已初始化 Git 仓库。

因此：

- 不要重复创建 Conda 环境。
- 不要重新安装全部依赖。
- 不要再次执行 git init。
- 不要使用 uv、Poetry、Pipenv。
- 不要擅自重建或覆盖现有项目文件。

你可以执行必要的环境检查，但不要重复执行已经完成的初始化工作。

## 二、开发前置要求：强制读取项目核心文档

在编写任何业务代码之前，必须先完整阅读项目根目录下 `/docs` 文件夹中的以下十份核心文档：

1. docs/PRD.md
2. docs/ARCHITECTURE.md
3. docs/DATABASE.md
4. docs/API_SPEC.md
5. docs/CODING_STANDARDS.md
6. docs/SECURITY.md
7. docs/TESTING.md
8. docs/ROADMAP.md
9. docs/DEPLOYMENT.md
10. docs/DECISIONS.md

同时阅读以下辅助文档（如果存在）：

- README.md
- docs/TRACEABILITY_MATRIX.md
- docs/OPEN_QUESTIONS.md
- docs/DOCUMENT_REVIEW.md

### 文档约束规则

以上文档是本项目开发的最高依据。

必须严格遵守：

1. 项目目录结构必须遵循 ARCHITECTURE.md，不得擅自重新设计目录结构。
2. 数据库模型、字段、字段类型、外键、索引及约束必须遵循 DATABASE.md。
3. API 路由、请求参数、响应格式和 HTTP 状态码必须遵循 API_SPEC.md。
4. Python 命名、类型注解、分层架构、依赖管理必须遵循 CODING_STANDARDS.md。
5. 用户认证、JWT、密码哈希、角色权限必须遵循 SECURITY.md。
6. 测试方法、测试用例编号及验收标准必须遵循 TESTING.md。
7. 本周开发范围和任务顺序必须遵循 ROADMAP.md。
8. 技术选型必须遵循 DECISIONS.md。
9. 功能需求和业务规则必须遵循 PRD.md。
10. 项目环境和启动方式必须遵循 DEPLOYMENT.md。

如果不同文档之间存在冲突：

- 首先检查 DOCUMENT_REVIEW.md 和 OPEN_QUESTIONS.md 是否已经解释。
- 不允许自行随意更改已经确定的业务规则或 API 契约。
- 记录冲突涉及的文档、章节和具体内容。
- 对不受冲突影响的任务继续开发；对冲突涉及的部分暂缓擅自实现，并在最终报告中明确列出。

阅读完文档后，先输出一份简要的开发理解报告，包括：

- 本周开发目标。
- 本周需要完成的 TASK 编号。
- 各 TASK 关联的 REQ、API、TEST 编号。
- 预计新增和修改的核心文件。
- 关键技术约束。
- 当前环境与 Git 检查结果。

然后立即进入代码开发，不要只给计划而不执行。

## 三、开发前环境检查

首先检查当前工作目录和项目环境。

执行以下检查：

```
python --version

python -m pip check

python -c "import sys; print(sys.executable)"

git rev-parse --show-toplevel

git status --short

git log -1 --oneline
```

检查要求：

1. 确认当前 Python 版本为 3.12。
2. 确认 Python 解释器来自已经激活的 Conda 环境。
3. 确认 pip 依赖关系正常。
4. 确认 Git 仓库正常。
5. 检查 `.gitignore` 是否存在且符合 CODING_STANDARDS.md。
6. 检查当前项目目录和已有代码文件。

如果发现某项依赖缺失，不要盲目重装全部依赖，应首先核对 requirements.txt、requirements-dev.txt 与现有环境。

如果存在用户尚未提交的 Git 修改，必须保护这些修改，不允许覆盖、重置或删除。

## 四、第 1 周开发任务

严格按照 ROADMAP.md 中 TASK-102 至 TASK-105 的顺序执行。

TASK-101 已由我手动完成环境创建、依赖安装和 Git 初始化，本次仅进行状态验证；如果 `.gitignore` 缺失或需要完善，可以根据项目规范补齐。

### TASK-102：项目基础骨架与核心配置

关联需求：

- REQ-019
- REQ-020

关联接口：

- API-028

关联测试：

- TEST-059
- TEST-060
- TEST-061
- TEST-087

开发内容：

1. 按照 ARCHITECTURE.md 创建和完善项目目录结构。
2. 实现项目统一配置管理 Settings。
3. 实现环境变量加载机制。
4. 提供 `.env.example`，不得提交真实密钥。
5. 实现统一日志配置。
6. 实现统一业务异常 AppError。
7. 实现全局异常处理器。
8. 实现健康检查接口。
9. 完成 FastAPI 应用入口 main.py。
10. 确保应用可以通过 `uvicorn app.main:app --reload` 启动。

重点要求：

- 配置、日志、异常处理不得随意散落在各业务模块中。
- 全局异常响应必须遵循 API_SPEC.md。
- 健康检查路径和响应格式必须遵循 API-028。
- 优先采用应用生命周期管理配置和资源，不要在模块导入时随意创建难以关闭的连接。
- 不要为了提前支持 Redis、PostgreSQL 等后续功能而增加不必要的代码。

验收：
TEST-059、060、061、087。

### TASK-103：代码质量与自动化测试基础设施

开发内容：

1. 根据 CODING_STANDARDS.md 配置 Ruff。
2. 根据 TESTING.md 配置 pytest。
3. 编写 tests/conftest.py。
4. 创建公共测试 Fixture。
5. 配置独立的内存 SQLite 测试数据库。
6. 保证测试之间相互隔离。
7. 配置测试时的数据初始化和清理机制。

特别要求：

- 测试数据库不能污染正常开发数据库。
- 不允许测试直接使用生产配置。
- 不允许测试依赖外部 PostgreSQL 或 Redis 服务。
- Fixture 必须遵循项目架构与数据库 Session 管理规范。
- 测试代码也必须遵循项目编码规范。

验收：

```
ruff check .

ruff format --check .

python -m pytest
```

确保测试框架能够正常运行，并为后续各模块测试提供可复用的基础设施。

### TASK-104：ORM 数据模型与 Alembic 初始迁移

关联需求：

- REQ-031
- REQ-008

关联测试：

- TEST-062
- TEST-063
- TEST-064

开发内容：

根据 DATABASE.md 和 ARCHITECTURE.md，实现完整的 6 张核心数据表：

1. users
2. categories
3. products
4. cart_items
5. orders
6. order_items

具体字段、数据类型、主外键、唯一约束、索引和关联关系以 DATABASE.md 为唯一依据。

实施要求：

1. 使用 SQLAlchemy 2.x 同步 ORM 模式。
2. 所有 ORM 模型放置在 ARCHITECTURE.md 规定的目录中。
3. 正确处理一对多、多对一等关系。
4. 正确配置外键和数据库约束。
5. 避免循环导入问题。
6. 正确处理时间字段及默认值。
7. 确保金额字段按照数据库规范使用整数分。
8. 遵循数据库文档中的软删除、状态字段等设计约束。
9. 配置 Alembic。
10. 正确配置 Alembic 的 Base metadata。
11. 生成初始数据库迁移文件。
12. 验证数据库可以完成升级和降级。

迁移验收：

```
alembic upgrade head

alembic current

alembic downgrade -1

alembic upgrade head
```

注意：

- 不允许手动创建与 ORM 不一致的数据库表。
- 不允许为了通过迁移而随意修改已经确定的数据模型。
- 不允许将后续 PostgreSQL 异步化提前引入本周代码。
- 必须验证 Alembic 能够正确识别全部模型。

验收：
TEST-062、063、064。

### TASK-105：用户认证与权限管理

关联需求：

- REQ-001
- REQ-002
- REQ-003
- REQ-004

关联 API：

- API-001
- API-002
- API-003

关联测试：

- TEST-001 至 TEST-011

这是本周最重要的业务开发任务。

请严格依据 PRD.md、API_SPEC.md、SECURITY.md，实现用户认证体系。

#### 1. 用户注册

实现用户注册 API：

- 请求参数校验。
- 用户名或邮箱等唯一性检查，以 API_SPEC.md 为准。
- 密码安全哈希。
- 用户数据入库。
- 重复用户的异常处理。
- 正确返回注册结果。

严禁明文存储用户密码。

#### 2. 用户登录

实现登录 API：

- 验证用户身份。
- 验证密码哈希。
- 登录失败的异常处理。
- 生成 JWT。
- 返回符合 API_SPEC.md 的 Token 响应。

JWT 必须严格遵守 SECURITY.md 中规定的：

- 签名算法。
- Secret Key 管理方式。
- Token 过期时间。
- Payload 字段。
- 身份解析规则。
- 异常处理策略。

不得自行使用硬编码密钥。

#### 3. 当前用户信息

实现：

```
GET /api/v1/users/me
```

要求：

- 通过 JWT 验证当前用户身份。
- 正确解析 Token。
- 返回当前登录用户的信息。
- 未登录或 Token 无效时返回规范规定的错误响应。
- 不允许返回密码哈希或其他敏感字段。

#### 4. 权限依赖注入

实现：

- 获取当前登录用户的依赖函数。
- `require_admin` 管理员权限依赖。
- 普通用户与管理员的角色权限控制。

所有接口必须遵循 SECURITY.md 的权限设计。

#### 5. 管理员创建脚本

按照 ROADMAP.md 的要求，实现 `create_admin` 脚本。

要求：

- 可以在命令行运行。
- 使用现有 Conda 环境。
- 通过统一数据库 Session 访问数据库。
- 密码必须安全哈希。
- 不能将管理员密码硬编码到代码中。
- 管理员账号不能重复创建。
- 脚本运行失败时提供清晰错误信息。
- 正确关闭数据库连接与 Session。

具体脚本路径和交互方式以 ARCHITECTURE.md、CODING_STANDARDS.md 为准。

验收：
TEST-001 至 TEST-011。

## 五、本周开发边界：严格禁止超前开发

本周只完成基础骨架、测试设施、6 张数据库表、用户注册登录及管理员权限。

以下任务属于后续周次，不得提前实现：

第 2 周：

- 分类 CRUD。
- 商品 CRUD。
- 商品分页、筛选和排序。
- 库存管理 API。
- 购物车 CRUD。

第 3 周：

- 订单创建。
- 订单取消。
- 库存事务与并发控制。
- 管理员订单管理。

第 4 周：

- PostgreSQL。
- AsyncSession。
- 异步数据库。
- 异步路由升级。

第 5 周：

- Redis 缓存。
- Cache-Aside。
- 性能优化。

第 6 周：

- WebSocket。
- Redis Pub/Sub。

第 7 周：

- Docker Compose 完整部署。

本周必须保持：

- FastAPI。
- SQLite。
- 同步 SQLAlchemy。
- 同步 Session。
- 本地测试环境。
- Conda + pip。

可以创建后续需要的必要目录，但不要提前实现对应功能，也不要为了预留扩展点引入复杂抽象。

## 六、开发执行规范

### 1. 严格遵循项目架构

按照 ARCHITECTURE.md 中已经定义的目录结构创建文件。

不要：

- 擅自更改目录层次。
- 将所有业务代码写进 main.py。
- 将数据库操作全部写在 Router 中。
- 将业务逻辑与 API 请求处理混合。
- 创建重复的配置文件或重复的工具模块。
- 使用不符合项目规范的额外设计模式。

### 2. 分层开发

依据架构文档实现：

- Router：负责 HTTP 请求和响应。
- Schema：负责请求和响应数据校验。
- Service：负责业务逻辑。
- Repository：负责数据库访问。
- Model：负责 ORM 数据模型。
- Core：负责配置、异常、安全等公共功能。

每层的职责和文件位置严格以 ARCHITECTURE.md 为准。

### 3. 编码质量

必须遵守：

- Python 类型注解。
- Pydantic 2.x 规范。
- SQLAlchemy 2.x 规范。
- 清晰的函数与变量命名。
- 合理的异常处理。
- 必要的代码注释和 Docstring。
- 避免重复代码。
- 不允许使用大量无必要的 try-except 隐藏异常。
- 不允许通过硬编码绕开业务规则。
- 不允许为了通过测试而修改预期正确的测试结果。

### 4. 环境与依赖管理

继续使用当前已经激活的 Conda 环境。

依赖管理统一使用 pip。

如果确实发现缺少项目文档规定的依赖：

- 先检查 requirements.txt 和 requirements-dev.txt。
- 只添加实际缺失的依赖。
- 使用 `python -m pip` 执行操作。
- 不允许引入 uv、Poetry、Pipenv。
- 不允许随意升级现有依赖版本。

### 5. Git 版本控制

按照 ROADMAP.md 的要求，每个 TASK 完成、测试通过后进行一次 Git 提交。

建议提交顺序：

- TASK-102：项目基础骨架。
- TASK-103：测试和代码质量基础设施。
- TASK-104：数据库模型和初始迁移。
- TASK-105：用户认证与权限管理。

每次提交前：

- 检查 Git 状态。
- 只提交本任务涉及的文件。
- 不覆盖用户已有修改。
- 不使用 `git reset --hard`。
- 不使用 `git clean -fd`。
- 不执行强制推送。
- 不修改或覆盖已有提交历史。

如果 Git 作者信息未配置，不要擅自修改全局 Git 配置，应在报告中说明。

本周不创建 `v0.1.0` 标签，因为该版本标签属于第 3 周 TASK-305 的阶段验收任务。

## 七、测试与验收：必须执行，不得只检查代码

每完成一个 TASK，立即执行其对应测试。

不能将全部测试留到最后。

开发过程中遇到：

- 导入错误。
- 循环依赖。
- 类型检查问题。
- 数据库迁移错误。
- JWT 认证错误。
- API 响应不一致。
- 测试失败。

必须分析原因并修复，然后重新运行相关测试。

不得只向我报告错误而不尝试修复。

但禁止通过删除测试、降低测试断言、跳过测试、屏蔽异常或修改业务规范来伪造通过结果。

### 第 1 周最终验收命令

根据项目现有配置执行：

```
python --version

python -m pip check

ruff check .

ruff format --check .

python -m pytest
```

然后验证应用启动：

```
uvicorn app.main:app --reload
```

通过浏览器访问项目健康检查接口：

```
http://127.0.0.1:8000/api/v1/health
```

要求 HTTP 状态码为 200，响应内容符合 API-028。

### 必须全部满足的验收标准

- TASK-102 至 TASK-105 全部完成。
- TEST-001~011 全部通过。
- TEST-059~064 全部通过。
- TEST-087 通过。
- 6 张核心数据表与 Alembic 初始迁移正确。
- 用户注册、登录、JWT 验证和 /users/me 正常。
- require_admin 权限验证正常。
- create_admin 脚本可以运行。
- Ruff 检查通过。
- pytest 测试通过。
- pip check 通过。
- FastAPI 应用能够正常启动。
- 健康检查 API 正常返回 200。
- 没有实现超出第 1 周范围的业务功能。
- Git 提交记录完整。

如果 TESTING.md 中的测试编号与 ROADMAP.md 不一致，必须先核对文档追踪矩阵，不得擅自编造或省略测试。

## 八、最终交付报告

完成开发后，生成：

```
docs/reports/WEEK1_IMPLEMENTATION_REPORT.md
```

内容要求：内容必须简洁，只列出结论即可不再赘述解释。

报告至少包含以下内容：

### 1. 开发任务完成情况

| TASK     | 任务内容        | 状态               | 关联 TEST | 验收结果 |
| -------- | --------------- | ------------------ | --------- | -------- |
| TASK-101 | 环境与 Git 检查 | 已有基础，完成验证 | —         | —        |
| TASK-102 | 项目骨架与配置  |                    |           |          |
| TASK-103 | 测试基础设施    |                    |           |          |
| TASK-104 | ORM 与 Alembic  |                    |           |          |
| TASK-105 | 用户认证与权限  |                    |           |          |

### 2. 项目文件变更记录

列出：

- 新增文件。
- 修改文件。
- 文件对应的功能。
- 目录结构变化。

### 3. 数据库验收情况

列出 6 张表、主要关系、迁移状态及验证结果。

### 4. API 验收情况

列出健康检查、注册、登录和当前用户接口的验证结果。

### 5. 自动化测试统计

列出：

- 测试总数。
- 通过数量。
- 失败数量。
- 跳过数量。
- 测试覆盖率。
- services/ 的代码覆盖率。

覆盖率必须来自真实运行结果，不允许估算或编造。

### 6. 代码质量检查

列出 Ruff、pip check、pytest 的真实执行结果。

### 7. Git 提交记录

列出本周各 TASK 对应的 Commit Hash 和提交信息。

### 8. 未完成事项与风险

如果存在未完成测试、环境问题、文档冲突或暂时无法修复的问题，必须明确列出，不能标记为全部通过。

### 9. 最终验收结论

明确给出以下结论之一：

- PASS：所有本周任务与验收条件均已通过。
- PARTIAL PASS：主要开发完成，但部分测试或验收条件未通过。
- FAIL：存在核心功能未实现或关键验收不通过。

只有所有要求全部通过，才能给出 PASS。

## 九、最终执行指令

现在开始执行：

1. 读取全部项目核心文档。
2. 检查现有 Conda 环境、pip 依赖、项目文件和 Git 状态。
3. 按照 ARCHITECTURE.md 建立项目骨架。
4. 严格按照 ROADMAP.md 的 TASK-102、TASK-103、TASK-104、TASK-105 顺序实施开发。
5. 每个任务完成后立即执行测试、修复问题并重新回归。
6. 完成每个任务后按照要求提交 Git。
7. 最后执行第 1 周完整验收。
8. 生成 WEEK1_IMPLEMENTATION_REPORT.md。

**核心原则：先阅读文档，再编写代码；先完成当前任务，再进入下一任务；先通过测试，再进行 Git 提交。**

不要只输出代码示例或开发方案。你需要直接在当前项目工作区中创建、修改实际文件，执行真实测试，并交付可运行的代码。

从现在开始执行第 1 周开发任务。
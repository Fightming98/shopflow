# ShopFlow Python 工程编码规范

## 1. 环境与依赖管理（Conda + pip）

**分工**：Conda 只负责 Python 版本与虚拟环境隔离；pip 负责**所有**第三方包。**禁止**使用 Conda + pip 之外的任何环境/依赖管理工具，也**不要**用 `conda install` 安装 Python 包（避免两套包管理混装导致冲突）。

### 1.1 创建与激活环境

```bash
conda env create -f environment.yml        # 推荐：按文件创建（等价于下一行）
# conda create -n shopflow python=3.12 pip -y
conda activate shopflow
python --version                           # 应为 3.12.x
```

### 1.2 安装依赖（始终使用 `python -m pip`，确保装进当前环境）

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pip check                        # 必须输出 No broken requirements found.
```

### 1.3 新增/升级依赖的流程

1. `python -m pip install <包>==<版本>`
2. 将 `<包>==<版本>` 手动写入 `requirements.txt`（运行依赖）或 `requirements-dev.txt`（开发/测试依赖）。
3. 运行 `python -m pip check` 与全量测试；通过后一起提交。
4. 卸载：`python -m pip uninstall <包>`，并从 requirements 文件中删除对应行。

规则：`requirements.txt` **只记录直接依赖并固定版本**（间接依赖由 pip 解析）；不要把 `pip freeze` 的全部输出直接覆盖进去；不要引入未经 `pip check` 验证的版本组合。

### 1.4 环境重建与导出

```bash
conda env remove -n shopflow               # 如需重建
conda env create -f environment.yml
conda activate shopflow
python -m pip install -r requirements-dev.txt
```

`environment.yml` 仅包含 Python 版本与 pip（保持精简）。如需重新导出：`conda env export --from-history > environment.yml`（`--from-history` 只导出显式安装的包，避免写入平台相关内容）；导出后须确认其中**没有**业务依赖。

## 2. 代码质量工具

`ruff.toml`：

```toml
line-length = 100
target-version = "py312"

[lint]
select = ["E", "F", "I", "UP", "B", "SIM", "N"]   # 基础错误、导入排序、现代语法、常见 bug、命名

[format]
quote-style = "double"
```

提交前必须执行：

```bash
ruff check .
ruff format .
python -m pytest
```

`pytest.ini`：

```ini
[pytest]
testpaths = tests
addopts = -ra --strict-markers
markers =
    unit: 单元测试
    integration: 集成测试
    api: API 测试
    e2e: 端到端测试
    perf: 性能测试
    phase2: 需要 PostgreSQL
    phase3: 需要 Redis
    phase4: 需要 Redis 与多实例
```

## 3. 目录与职责

目录结构见 [ARCHITECTURE.md](ARCHITECTURE.md) §6。一个新业务功能的文件落点：`models/` → `schemas/` → `repositories/` → `services/` → `api/v1/`，并在 `tests/` 下添加对应测试。

## 4. 导入规范

- 顺序：标准库 → 第三方 → 本项目，三组之间空一行（由 Ruff 的 `I` 规则自动排序）。
- 使用**绝对导入**：`from app.services.order_service import OrderService`；不使用 `from x import *`。
- 依赖方向：`api → services → repositories → models`；**禁止反向导入**（例如 Repository 不得导入 Service）。`core/` 可被所有层导入，但不得导入上层。

## 5. 命名规范

| 对象 | 规则 | 示例 |
|---|---|---|
| 模块/函数/变量 | `snake_case` | `create_order` |
| 类 | `PascalCase` | `OrderService` |
| 常量/枚举成员 | `UPPER_SNAKE_CASE` | `MAX_CART_QUANTITY` |
| Pydantic Schema | `<资源><用途>` | `ProductCreate`、`ProductUpdate`、`ProductRead` |
| 路由文件 | 资源复数 | `products.py` |
| 金额字段 | 以 `_cents` 结尾 | `price_cents` |
| 测试 | `test_<行为>_<条件>` | `test_cancel_order_twice_restores_stock_once` |

## 6. 类型注解

- 所有函数的参数与返回值**必须**有类型注解（使用 Python 3.12 语法：`list[int]`、`str | None`）。
- ORM 模型使用 SQLAlchemy 2.x 的 `Mapped[...]` 与 `mapped_column(...)`。
- 订单状态使用 `StrEnum`（`OrderStatus`），不要在代码里散落字符串字面量。

## 7. 金额规范（BR-001）

- 金额变量、字段、Schema 一律为 `int`（分），命名以 `_cents` 结尾。
- 禁止 `float`/`Decimal` 参与金额计算；展示层（前端）才把分转成元。
- Pydantic 使用严格整数：`price_cents: int = Field(gt=0, strict=True)`，使 `19.9` 被拒绝。

## 8. Pydantic Schema 规范

- Schema 与 ORM 模型分离：Router 不直接返回 ORM 对象，使用 `XxxRead` 并设置 `model_config = ConfigDict(from_attributes=True)`。
- 请求 Schema 声明所有约束（长度、范围），让 FastAPI 自动返回 `422`。
- 输出 Schema **不得**包含 `password_hash` 等内部字段。
- 更新类 Schema 的字段全部可选，Service 中用 `model_dump(exclude_unset=True)` 取得需要修改的字段。
- 路由必须声明 `response_model` 与成功状态码。

## 9. 数据库 Session 规范

```python
# db/session.py（阶段 1，同步）
def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- 一个请求一个 Session，通过 `Depends(get_db)` 注入；**禁止**全局共享 Session。
- **Service 负责 `commit()` / `rollback()`**，Repository 只 `flush()`。
- 查询写在 Repository，使用 SQLAlchemy 参数化表达式；**禁止字符串拼接 SQL**。
- 涉及库存的修改必须用条件更新（见 DATABASE §5）；禁止「先读后写」。
- 第二阶段异步化后：禁止隐式懒加载，必须用 `selectinload`/`joinedload` 显式加载关系。

## 10. 异常处理规范

- 业务错误抛出 `AppError` 的子类（定义在 `core/exceptions.py`），携带 `code`、`message`、`status_code`、可选 `details`：

```python
class AppError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

class StockInsufficientError(AppError):
    status_code = 409
    code = "STOCK_INSUFFICIENT"
```

- `main.py` 注册全局处理器：`AppError`、`RequestValidationError`（→ `VALIDATION_ERROR`）、未捕获 `Exception`（→ `500 INTERNAL_ERROR`，日志记录堆栈，响应不含堆栈）。
- Service 抛业务异常，**不要**抛 `HTTPException`；Repository 不抛业务异常。
- 禁止裸 `except:` 与吞掉异常；捕获后要么处理、要么重新抛出。

## 11. 日志规范

- 使用标准库 `logging`，模块内 `logger = logging.getLogger(__name__)`；输出到 stdout。
- 格式：`时间 级别 模块 消息`；级别由 `LOG_LEVEL` 控制。
- 记录：请求方法与路径、状态码、耗时、业务关键事件（下单、取消、状态变更、库存调整，含 `order_id`/`user_id`）。
- **禁止记录**：密码、JWT、`password_hash`、`JWT_SECRET_KEY`、完整请求体（TEST-061）。
- 使用 `logger.info("order created order_id=%s", order_id)` 形式，不要用 f-string 拼接。

## 12. 配置与环境变量

- 所有配置通过 `core/config.py` 的 `Settings(BaseSettings)` 读取；业务代码**只**通过 `settings` 获取配置，不直接读 `os.environ`。
- 敏感配置（`JWT_SECRET_KEY`、`DATABASE_URL`、`REDIS_URL`）**只来自环境变量或未提交的 `.env`**，代码和文档中不出现真实密钥。
- `.env` 必须加入 `.gitignore`；仓库只提交 `.env.example`（占位符）。
- 启动时校验：缺少 `JWT_SECRET_KEY` 或长度 < 32 字符则**拒绝启动**（TEST-087）。
- 完整变量清单见 [DEPLOYMENT.md](DEPLOYMENT.md) §3。

## 13. 测试与提交

- 新功能必须同时提交测试；覆盖率要求见 [TESTING.md](TESTING.md)。
- 提交信息：`<类型>: <说明>`，类型取 `feat`、`fix`、`test`、`docs`、`refactor`、`chore`。
- 每个 `TASK-xxx` 完成后做一次提交，并在说明中引用任务编号。

## 14. 代码评审清单

- [ ] 分层没有越界（Router 无业务/SQL，Repository 无 commit）
- [ ] 金额全为整数分，库存变更使用条件更新
- [ ] 购物车/订单查询都带 `user_id` 条件
- [ ] 新接口有认证依赖与权限校验、有 `response_model`
- [ ] 日志无敏感信息；错误使用 `AppError` 子类
- [ ] 有对应测试；`ruff check`、`ruff format --check`、`pytest`、`pip check` 全部通过
- [ ] 新增依赖已写入 requirements 并固定版本

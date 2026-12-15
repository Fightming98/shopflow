# ShopFlow 部署规范

## 1. 环境创建（Conda + pip）

```bash
conda env create -f environment.yml
conda activate shopflow
python -m pip install -r requirements.txt          # 仅运行
python -m pip install -r requirements-dev.txt      # 开发 + 测试（含 requirements.txt）
python -m pip check
```

按阶段启用依赖：进入第 4/5 周时，取消 `requirements.txt` 与 `requirements-dev.txt` 中对应注释，再次执行 `python -m pip install -r ...` 与 `python -m pip check`。

## 2. 各阶段运行方式一览

| 阶段 | 运行方式 | 外部服务 |
|---|---|---|
| 1 | 本机 `uvicorn` + SQLite 文件 | 无 |
| 2 | 本机 `uvicorn` + PostgreSQL 容器 | PostgreSQL |
| 3 | 同上 + Redis 容器 | PostgreSQL、Redis |
| 4 | `docker compose up`（app×2、PostgreSQL、Redis） | 全部由 Compose 提供 |

## 3. 环境变量

| 变量 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `APP_ENV` | 否 | `development` | `development` / `test` / `production`；生产关闭 `/docs` |
| `DATABASE_URL` | 是 | — | 阶段 1：`sqlite:///./shopflow.db`；阶段 2 起：`postgresql+asyncpg://user:pass@host:5432/shopflow` |
| `TEST_DATABASE_URL` | 阶段 2 起测试用 | — | 独立的测试库，**不得**与业务库相同 |
| `JWT_SECRET_KEY` | 是 | — | ≥32 字符的随机串，缺失/过短拒绝启动 |
| `JWT_ALGORITHM` | 否 | `HS256` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 否 | `30` | |
| `CORS_ORIGINS` | 否 | 空 | 逗号分隔白名单 |
| `LOG_LEVEL` | 否 | `INFO` | |
| `CACHE_ENABLED` | 否 | `false` | 阶段 3 起可设为 `true` |
| `REDIS_URL` | 启用 Redis 时 | — | 例：`redis://:密码@redis:6379/0` |
| `REALTIME_ENABLED` | 否 | `false` | 阶段 4 起 `true`（需要 Redis） |
| `INSTANCE_ID` | 否 | `app` | 多实例日志标识 |

`.env.example`（提交到仓库；真实 `.env` 不提交）：

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./shopflow.db
JWT_SECRET_KEY=请替换为随机字符串
ACCESS_TOKEN_EXPIRE_MINUTES=30
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
CACHE_ENABLED=false
REALTIME_ENABLED=false
```

生成密钥：`python -c "import secrets; print(secrets.token_urlsafe(48))"`。

## 4. 阶段 1：本地运行

```bash
conda activate shopflow
cp .env.example .env                    # 然后编辑 .env，填入 JWT_SECRET_KEY
alembic upgrade head                    # 建表
python -m app.scripts.create_admin      # 按提示创建管理员（口令不写入命令行历史）
uvicorn app.main:app --reload           # 浏览 http://127.0.0.1:8000/docs
```

数据库迁移常用命令：

| 目的 | 命令 |
|---|---|
| 升级到最新 | `alembic upgrade head` |
| 回退一步 | `alembic downgrade -1` |
| 生成新迁移 | `alembic revision --autogenerate -m "说明"` |
| 查看当前版本 | `alembic current` |

SQLite 备份：停止服务后复制 `shopflow.db`（或使用 `sqlite3 shopflow.db ".backup 'backup.db'"`）。

## 5. 阶段 2/3：本地依赖服务（单独启动容器）

```bash
docker run -d --name shopflow-pg -e POSTGRES_USER=shopflow -e POSTGRES_PASSWORD=<密码> \
  -e POSTGRES_DB=shopflow -p 5432:5432 postgres:16-alpine
docker run -d --name shopflow-redis -p 6379:6379 redis:7-alpine redis-server --requirepass <密码>
```

然后修改 `.env` 中的 `DATABASE_URL`（`postgresql+asyncpg://shopflow:<密码>@localhost:5432/shopflow`）、`REDIS_URL`，执行 `alembic upgrade head`。

## 6. 阶段 4：Docker

### 6.1 Dockerfile（仍以 Conda + pip 构建，与本地环境一致）

```dockerfile
ARG MINICONDA_TAG=latest
FROM continuumio/miniconda3:${MINICONDA_TAG}

WORKDIR /srv/shopflow
COPY environment.yml requirements.txt ./
RUN conda env create -f environment.yml && conda clean -afy
RUN conda run -n shopflow python -m pip install --no-cache-dir -r requirements.txt \
 && conda run -n shopflow python -m pip check

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN useradd --create-home appuser && chown -R appuser /srv/shopflow
USER appuser
EXPOSE 8000
CMD ["conda", "run", "--no-capture-output", "-n", "shopflow", \
     "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`.dockerignore`：`.env`、`*.db`、`.git`、`tests`、`docs`、`__pycache__`、`.pytest_cache`、`.ruff_cache`。

> 说明：Conda 基础镜像比 `python:3.12-slim` 大，但换来**与本地开发完全一致的环境管理方式**（见 ADR-001、ADR-015）。首次构建成功后，请把 `MINICONDA_TAG` 固定为已验证的具体版本标签。

### 6.2 docker-compose.yml

```yaml
x-app: &app
  build: .
  environment: &app-env
    APP_ENV: production
    DATABASE_URL: postgresql+asyncpg://shopflow:${POSTGRES_PASSWORD}@db:5432/shopflow
    JWT_SECRET_KEY: ${JWT_SECRET_KEY}
    CORS_ORIGINS: ${CORS_ORIGINS:-}
    CACHE_ENABLED: "true"
    REALTIME_ENABLED: "true"
    REDIS_URL: redis://:${REDIS_PASSWORD}@redis:6379/0
  depends_on:
    db:
      condition: service_healthy
    redis:
      condition: service_healthy

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: shopflow
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: shopflow
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U shopflow"]
      interval: 5s
      retries: 10

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--requirepass", "${REDIS_PASSWORD}"]
    healthcheck:
      test: ["CMD-SHELL", "redis-cli -a ${REDIS_PASSWORD} ping | grep PONG"]
      interval: 5s
      retries: 10

  migrate:                     # 一次性任务：执行数据库迁移后退出
    <<: *app
    command: ["conda", "run", "--no-capture-output", "-n", "shopflow", "alembic", "upgrade", "head"]
    restart: "no"

  app1:
    <<: *app
    environment: { <<: *app-env, INSTANCE_ID: app1 }
    ports: ["8001:8000"]
    depends_on:
      migrate: { condition: service_completed_successfully }

  app2:                        # 第二个实例，用于验证 Pub/Sub 跨实例分发
    <<: *app
    environment: { <<: *app-env, INSTANCE_ID: app2 }
    ports: ["8002:8000"]
    depends_on:
      migrate: { condition: service_completed_successfully }

volumes:
  pgdata:
```

`.env`（供 Compose 读取，不提交）：`POSTGRES_PASSWORD`、`REDIS_PASSWORD`、`JWT_SECRET_KEY`、`CORS_ORIGINS`。

### 6.3 启动、迁移、日志

| 目的 | 命令 |
|---|---|
| 构建并启动 | `docker compose up -d --build` |
| 查看状态 | `docker compose ps` |
| 查看应用日志 | `docker compose logs -f app1 app2` |
| 查看迁移日志 | `docker compose logs migrate` |
| 健康检查 | `curl http://localhost:8001/api/v1/health` 与 `:8002` |
| 创建管理员 | `docker compose run --rm app1 conda run -n shopflow python -m app.scripts.create_admin` |
| 停止 | `docker compose down`（保留数据卷）；`docker compose down -v` 会**删除数据库数据** |

日志输出到容器 stdout，由 Docker 收集；生产中可接入集中日志系统（不在范围内）。

## 7. 部署检查清单

- [ ] `APP_ENV=production`，`/docs` 已关闭（SEC-016）
- [ ] `JWT_SECRET_KEY` 随机且 ≥32 字符，未写入镜像或仓库（SEC-005）
- [ ] 数据库、Redis 口令不是默认值；Redis 未对外暴露（SEC-015）
- [ ] `CORS_ORIGINS` 为明确白名单（SEC-013）
- [ ] 容器以非 root 运行；`python -m pip check` 在镜像构建时已通过
- [ ] 已执行迁移且 `/api/v1/health` 返回 200
- [ ] 已创建管理员账号，数据库有备份策略
- [ ] 通过 HTTPS/WSS 对外提供服务（由反向代理负责）

## 8. 回滚

- 应用：重新部署上一个镜像标签。
- 数据库：`alembic downgrade -1`（先备份）；涉及数据变更的迁移须在迁移文件中写明回退方式。

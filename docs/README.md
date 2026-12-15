# ShopFlow 文档索引

| 顺序 | 文档 | 作用 |
|---|---|---|
| 1 | [PRD.md](PRD.md) | 做什么：目标、角色、需求（REQ）、业务规则（BR）、范围边界 |
| 2 | [ARCHITECTURE.md](ARCHITECTURE.md) | 怎么搭：分层、目录、同步到异步演进 |
| 3 | [DATABASE.md](DATABASE.md) | 数据怎么存：ER 图、表、约束、事务 |
| 4 | [API_SPEC.md](API_SPEC.md) | 接口契约（API-xxx） |
| 5 | [CODING_STANDARDS.md](CODING_STANDARDS.md) | 代码怎么写、Conda + pip 怎么用 |
| 6 | [SECURITY.md](SECURITY.md) | 安全要求（SEC-xxx） |
| 7 | [TESTING.md](TESTING.md) | 怎么验收（TEST-xxx） |
| 8 | [ROADMAP.md](ROADMAP.md) | 7 周任务与每周验收（TASK-xxx） |
| 9 | [DEPLOYMENT.md](DEPLOYMENT.md) | 本地运行与 Docker 部署 |
| 10 | [DECISIONS.md](DECISIONS.md) | 技术决策记录（ADR-xxx） |
| 附 | [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md) | 需求 ↔ API ↔ 测试 ↔ 任务追踪矩阵 |
| 附 | [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | 待确认事项与假设（ASM-xxx） |
| 附 | [DOCUMENT_REVIEW.md](DOCUMENT_REVIEW.md) | 文档一致性检查报告 |

**新手阅读路线**：PRD → ARCHITECTURE → DATABASE → API_SPEC → ROADMAP（开始动手）→ 编码时随时查 CODING_STANDARDS / SECURITY / TESTING。

**ID 约定**：REQ 需求、NFR 非功能需求、BR 业务规则、ASM 假设、API 接口、TEST 测试、SEC 安全要求、TASK 开发任务、ADR 技术决策。

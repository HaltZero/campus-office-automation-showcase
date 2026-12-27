# Campus Office Automation · 高校办公自动化系统

A relational database course project (*Database Principles and Applications* / 《数据库原理及应用》) unifying campus announcements, official documents, meetings, mail, attachments, and office-supply requests in one workbench.

## Technical Architecture · 技术结构

| Layer | Stack & Responsibility |
| --- | --- |
| Frontend / 前端 | Vue 3, TypeScript, Element Plus — business views and user feedback |
| Backend / 后端 | FastAPI, SQLAlchemy — workflow operations, authorization, and data access |
| Database / 数据库 | MySQL — relational schema, constraints, indexes, and queries |

## From Requirements to Verification · 从需求到验证

1. **Data Modeling / 业务建模**: Separates users, roles, and organizations from documents, meetings, attachments, and supply claims.
2. **Access Control / 权限设计**: Enforces who can view or act on specific records on the server side rather than relying solely on UI visibility.
3. **Scenario Acceptance / 场景验收**: Covers announcement reading, document routing, meetings and mail, attachment access, and idempotent supply requests.

- **[View sanitized attachment test cases / 查看附件功能的脱敏测试示例](docs/attachment-test-cases.md)** *(preserved unchanged)*

---

## Standalone SQLite Demo · SQLite 幂等领用示例与测试

This repository adds a **brand-new, standalone Python + SQLite example** (`supply_claim_demo.py`) and zero-dependency standard-library unit tests (`test_supply_claim_demo.py`) demonstrating atomic, idempotent office-supply claiming:

本仓新增**完全独立**的 SQLite 幂等物资领用示例与标准库单元测试，演示事务与约束设计：

- `BEGIN IMMEDIATE` transaction wraps lookup, conditional stock deduction (`WHERE stock >= ?`), and claim insertion.
- `UNIQUE(idempotency_key)` guarantees duplicate retries return the original claim (`replayed=True`) without double-deducting stock.
- Reusing the same `idempotency_key` with a different requester, item, or quantity raises `IdempotencyConflictError` and leaves stock untouched.
- Insufficient stock triggers a clean rollback and raises `InsufficientStockError`.

### Run & Verify · 运行与验证

Requires Python 3.10+ (standard library only).

```sh
python supply_claim_demo.py
python -m unittest -v test_supply_claim_demo.py
```

---

## Public Scope · 公开范围说明

- 本仓为课程项目展示，**不提供**完整源码、原始实验报告、内部部署配置或真实办公数据。
- This showcase repository provides documentation, sanitized test specifications, and a standalone SQLite example only — no full course codebase, raw lab reports, internal deployment configs, or real records are published.

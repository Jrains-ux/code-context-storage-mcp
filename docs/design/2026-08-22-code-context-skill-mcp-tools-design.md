# 技术方案：面向 Skill 的 Storage MCP Tools

> 设计日期：2026-08-22；版本：MVP-1

## 1. 目标与边界

Skill 负责读取 Git 源码、调度 Agent、生成中间文档、重试和维护覆盖率。Storage MCP 负责物理对象的 schema 校验、幂等读写、事务和确定性图查询。Skill 不直接访问 SQLite；MCP 不修改 Manifest、Task、过程日志或覆盖率文件。

分层关系：Bootstrap 负责 Repository -> Module、global-manifest 和 node-rules；Code Mining 负责 Module -> Task -> File Agent 和分析产物；Review 负责 candidate -> accepted/rejected 和索引；Query 只读查询；Storage MCP 负责 `node`、`edge`、`evidence`、`node_semantic`、`semantic_fts`。

## 2. 状态归属

| 内容 | 所属 | 位置 |
|---|---|---|
| 模块边界 | Bootstrap | `global-manifest.json` |
| 文件状态、重试次数 | Code Mining | `modules/<module_id>/manifest.json` |
| Task 状态 | Code Mining | `tasks/<task_id>/manifest.json` |
| Agent 交接 | Code Mining | `process-log.md`、结构化 JSON |
| 覆盖率 | Code Mining | `coverage-report.json/.md` |
| 代码事实 | Storage MCP | `node`、`edge`、`evidence` |
| AI 节点语义 | Storage MCP | `node_semantic(candidate)` |
| 倒排索引 | Review/Admin | `semantic_fts` |

## 3. 设计原则

1. Tool 面向对象或确定性查询，不面向流程。使用 `node_upsert`，不使用 `mine_file`、`retry_task`、`assign_agent`。
2. 写入请求绑定 `repository_id`、`target_commit`、`module_id`、`run_id`、`idempotency_key`。
3. 校验和写入分离；服务端写入时仍重复关键校验。
4. 重试必须幂等；同一文件的 Node 和 Evidence 使用一个事务。
5. MCP 返回物理写入结果，不改变 Skill 的文件完成状态。

## 4. Tool 契约

### Node

`node_validate`、`node_upsert`、`node_batch_upsert`、`node_get`、`node_batch_get`。

校验必填字段、`kind/sub_kind`、按 `kind` 对应的 `payload`、源码范围、稳定 `node_id`、版本和证据引用。`payload` 只能保存源码、注解、接口定义或受版本控制配置中的直接事实。

### Evidence

`evidence_validate`、`evidence_upsert`、`evidence_batch_upsert`、`evidence_get`、`evidence_batch_get`。

Evidence 不可变。同一 `evidence_id` 只能以相同内容幂等写入；源码版本变化必须创建新 Evidence。

### 文件事实原子提交

`code_facts_validate`、`code_facts_commit`。请求包含单个文件的 `nodes[]` 和 `evidence[]`；服务端校验引用、版本和 schema，然后在一个事务中写入两类对象，失败全部回滚。它不写 Edge、Node Semantic、Manifest 或 Coverage。

### Edge

`edge_validate`、`edge_upsert`、`edge_batch_upsert`、`edge_get`、`edge_batch_get`。

校验起点/终点存在、版本一致、关系约束矩阵、`call_sites`、证据引用、稳定 ID 和幂等键。AI 推断关系必须是 `evidence_level=ai_inferred`、`is_heuristic=true`、`status=active`。Tool 只持久化结果，不推断关系。

### Node Semantic

`node_semantic_validate`、`node_semantic_upsert`、`node_semantic_batch_upsert`、`node_semantic_get`。

Code Mining 只能写入 `semantic_source=ai_inferred`、`status=candidate`；Review 才能写入 `accepted`、`rejected` 或 `stale`。语义必须关联已有 Node 和 Evidence。

### 图读取

`graph_context_get`、`graph_traverse`。这是确定性只读能力，支持起点、方向、深度、边类型、节点预算和边预算，返回 Node、Edge、Semantic、Evidence、版本和截断标志。Code Mining 用于跨模块上下文；Query 用于查询扩展。

### 倒排索引

`semantic_index_rebuild`、`semantic_index_get`。`semantic_fts` 由 `accepted node_semantic` 派生。Code Mining 不拥有这两个 Tool；Review/Admin 在审核或发布后重建索引。

## 5. Skill 权限矩阵

| Skill | 最小权限 |
|---|---|
| Bootstrap | `node_get`、`node_batch_get`、`graph_context_get`（可只读） |
| Code Mining | `code_facts_validate`、`code_facts_commit`、`edge_validate`、`edge_batch_upsert`、`node_semantic_validate`、`node_semantic_batch_upsert`、`graph_context_get`、`node_batch_get`、`evidence_batch_get` |
| Review | `node_get`、`edge_get`、`node_semantic_get`、`node_semantic_upsert`、`evidence_batch_get`、`semantic_index_rebuild` |
| Query | `graph_context_get`、`graph_traverse`、`node_batch_get`、`edge_batch_get`、`node_semantic_get`、`evidence_batch_get`、`semantic_index_get` |

Code Mining 禁止业务字典、业务映射、快照发布、索引重建和流程控制 Tool。

## 6. Code Mining 调用流程

读取 global-manifest -> 自己生成 module-manifest -> 生成 task-manifest -> 一个文件一个 Agent 串行分析 -> 写 node-analysis/evidence 文档 -> `code_facts_validate` -> `code_facts_commit` -> 必要时 `graph_context_get` -> AI 生成 Edge 和 node_semantic -> `edge_validate`/`edge_batch_upsert` -> `node_semantic_validate`/`node_semantic_batch_upsert` -> Skill 更新 process-log、Manifest 和 coverage-report。

MCP 成功只表示物理写入完成。文件只有 Node、Edge、Semantic 三阶段都成功，才由 Code Mining 更新为 `completed`。

## 7. 错误与恢复

Schema 错误、版本冲突和关系矩阵冲突不可自动重试；数据库锁、临时 I/O 和 MCP 不可用可重试，最多五次。幂等重放返回既有提交结果。Agent 重启时从过程文档和结构化产物恢复，不依赖对话记忆。

统一错误至少包含 `ok`、`code`、`message`、`retryable` 和 `details`。

## 8. SQLite 约束

SQLite 用关系模型表达图：`node` 是顶点，`edge.from_node_id/to_node_id` 是关系，遍历使用递归 CTE。必须启用外键、`repository_id + target_commit` 版本隔离、唯一约束、Evidence 不可变约束、Edge 外键、写入事务和幂等键。MVP 不引入原生图数据库。

## 9. 验收标准

1. Skill 不打开 SQLite 文件也能完成事实写入。
2. Node/Evidence 原子提交失败时不产生部分数据。
3. 相同幂等键重试不会重复对象。
4. Code Mining 不能写入 `semantic_fts` 或 `accepted` 语义。
5. 跨模块 Edge 可先读取目标节点再提交。
6. AI Edge 都有 Evidence，并标记 `ai_inferred` 和启发式属性。
7. 查询不会混合不同 `target_commit` 的结果。
8. Manifest、Task、过程文档和 Coverage 不进入物理图表。

## 10. 实施顺序

完善四类对象 schema 校验 -> 实现 `code_facts_validate/commit` 事务接口 -> 实现 Edge 关系矩阵和批量幂等写入 -> 实现 `graph_context_get` -> 接入 Code Mining adapter -> 增加 Review 索引重建权限 -> 补充版本、回滚、幂等、权限和跨模块测试。

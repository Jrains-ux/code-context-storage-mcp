# Code Mining Storage MCP Tool 契约设计

> 本文只定义 Code Mining 拥有的 Tool；其他 Skill 的 Tool 不在本文范围内。

Code Mining 的 Tool 只负责 Node、Evidence、Edge、Node Semantic 的校验/读写和上下文读取。Module Manifest、Task Manifest、重试、Agent 调度、过程文档和 Coverage 由 Code Mining 自己管理。

本设计参考 `E:/AiDoc/project/other/CodeGraphContext` 的三层实现：`tool_definitions.py` 负责严格 JSON Schema，MCP Server 负责 JSON-RPC 分发，Handler/Repository 负责业务校验和数据库访问。保留该分层，但不采用其 `add_code_to_graph`、`check_job_status`、`execute_cypher_query` 等索引流程或原始查询 Tool。

## 1. Tool 分组

| 分组 | Tool |
|---|---|
| Node | `node_validate`、`node_upsert`、`node_batch_upsert`、`node_get`、`node_batch_get` |
| Evidence | `evidence_validate`、`evidence_upsert`、`evidence_batch_upsert`、`evidence_get`、`evidence_batch_get` |
| 文件事实事务 | `code_facts_validate`、`code_facts_commit` |
| Edge | `edge_validate`、`edge_upsert`、`edge_batch_upsert`、`edge_get`、`edge_batch_get` |
| Node Semantic | `node_semantic_validate`、`node_semantic_upsert`、`node_semantic_batch_upsert`、`node_semantic_get` |
| 图读取 | `graph_context_get`、`graph_traverse` |
| 派生索引 | `semantic_index_rebuild`、`semantic_index_get` |

以下不属于 Storage MCP：`mine_file`、`retry_task`、`split_module`、`assign_agent`、`coverage_record`、`complete_module`。

## 2. 通用请求上下文

所有写入 Tool 都必须包含：

```json
{
  "repository_id": "order-service",
  "target_commit": "4f2a9c1",
  "module_id": "order-domain",
  "run_id": "run-order-domain-001",
  "idempotency_key": "unique-request-key"
}
```

`repository_id + target_commit` 是事实版本边界；`module_id` 和 `run_id` 用于范围审计；`idempotency_key` 用于重试去重。

通用成功响应：

```json
{
  "ok": true,
  "operation_id": "op-001",
  "idempotent_replay": false,
  "data": {}
}
```

通用失败响应：

```json
{
  "ok": false,
  "code": "NODE_SCHEMA_INVALID",
  "message": "payload.return_type is required",
  "retryable": false,
  "details": {}
}
```

## 3. Node Tools

### `node_validate`

用途：只校验，不写库。

请求：`context`、`nodes[]`。

校验内容：

- 必填字段和枚举值；
- `kind/sub_kind` 的组合；
- 按 `kind` 校验 `payload`；
- `file_path/start_line/end_line`；
- `node_id` 稳定性和重复；
- `target_commit` 一致性；
- `evidence_refs` 可解析；
- `payload` 不得包含 AI 业务结论或运行时观测。

返回：每个 Node 的 `valid`、错误码和规范化结果。

### `node_upsert`

用途：幂等写入单个 Node。

约束：

- 必须先通过服务端校验；
- 相同 `node_id + target_commit` 幂等更新；
- 不允许跨版本覆盖；
- 不负责写 Evidence。

### `node_batch_upsert`

用途：写入同一文件或同一批次的多个 Node。

事务语义：批次全成功或全回滚。

### `node_get` / `node_batch_get`

用途：按 `node_id`、`file_path`、`module_id`、`target_commit` 读取 Node。默认禁止跨版本查询。

## 4. Evidence Tools

### `evidence_validate`

校验 `evidence_type`、源码范围、`source_revision`、`snippet_hash`、关联 Node/Edge 和敏感信息过滤。

### `evidence_upsert` / `evidence_batch_upsert`

Evidence 是不可变对象：

- 首次写入成功后禁止更新内容；
- 相同 ID 和相同 hash 视为幂等重放；
- 相同 ID 但 hash 不同返回 `EVIDENCE_IMMUTABLE`；
- 源码版本变化必须创建新 Evidence。

### `evidence_get` / `evidence_batch_get`

按 Evidence ID 或对象引用读取证据元数据。默认返回片段摘要或 hash，不返回完整源码快照。

## 5. 文件事实事务 Tools

### `code_facts_validate`

一次校验一个文件的 `nodes[] + evidence[]`，检查引用闭包、版本、源码范围、Node Schema 和 Evidence Schema。

### `code_facts_commit`

一次事务写入一个文件的 Node 和 Evidence。

请求：

```json
{
  "context": {
    "repository_id": "order-service",
    "module_id": "order-domain",
    "run_id": "run-001",
    "target_commit": "4f2a9c1",
    "file_path": "src/main/java/OrderService.java",
    "idempotency_key": "facts:OrderService.java:4f2a9c1:v1"
  },
  "nodes": [],
  "evidence": []
}
```

事务规则：

1. Node 和 Evidence 全部校验通过才开始事务。
2. 任意一条失败，全部回滚。
3. 重试返回原提交结果，不重复插入。
4. 不写 Edge、Node Semantic、Manifest、Task 或 Coverage。

## 6. Edge Tools

### `edge_validate`

校验：

- `from_node_id` 和 `to_node_id` 存在；
- 起点和终点版本一致；
- 起点/终点 `kind` 允许该 `edge_type`；
- `relation_key` 区分同一对节点上的不同关系；
- `call_sites` 和 `evidence_refs` 完整；
- Edge ID 稳定；
- `semantics` 是关系解释，不是新的 Node 事实。

### `edge_upsert` / `edge_batch_upsert`

写入 Edge。AI 推断关系必须携带：

```json
{
  "evidence_level": "ai_inferred",
  "is_heuristic": true,
  "status": "active"
}
```

批量写入必须支持单事务和幂等键。关系矩阵冲突返回 `EDGE_RELATION_NOT_ALLOWED`，不得降级成 `calls`。

### `edge_get` / `edge_batch_get`

按 Edge ID、节点 ID、Edge Type、模块和版本读取关系。

## 7. Node Semantic Tools

### `node_semantic_validate`

校验 Node 存在、摘要非空、业务词结构、证据引用、语义来源和状态。

### `node_semantic_upsert` / `node_semantic_batch_upsert`

Code Mining 只能使用：

```json
{
  "semantic_source": "ai_inferred",
  "status": "candidate"
}
```

服务端拒绝 Code Mining 写入 `accepted` 或 `human_confirmed`。Review Skill 才能执行审核状态变更。

### `node_semantic_get`

按 Node、Semantic ID、状态和版本读取语义。默认查询不得把 `candidate` 当作已确认结果。

## 8. 图读取 Tools

### `graph_context_get`

输入：起点 Node、版本、需要包含的对象、深度和预算。

输出：`nodes[]`、`edges[]`、`node_semantics[]`、`evidence[]`、`truncated`、`target_commit`。

该 Tool 允许 Code Mining 获取其他模块上下文，但只读，不改变模块边界。

### `graph_traverse`

输入：`start_node_ids`、`direction`、`depth`、`edge_types`、`node_budget`、`edge_budget`。

执行确定性递归遍历，不接受 AI 生成的 SQL，不写入结果。

## 9. 派生索引 Tools

### `semantic_index_rebuild`

从指定版本中 `status=accepted` 的 Node Semantic 全量重建受影响词项。必须在事务中替换词项集合。

### `semantic_index_get`

按 `repository_id`、`normalized_term`、版本读取索引命中。只返回索引引用，完整 Node/Semantic/Evidence 由其他读取 Tool 回读。

Code Mining 不拥有这两个 Tool。

## 10. 权限矩阵

| Skill | Tool 权限 |
|---|---|
| Bootstrap | Node 只读、`graph_context_get` |
| Code Mining | Node/Evidence/Edge 写入、Candidate Semantic 写入、图上下文读取 |
| Review | Semantic 状态审核、索引重建、证据读取 |
| Query | 全部图和语义只读、索引读取 |

## 11. 验收重点

1. 每个 Tool 都能脱离 Skill 流程单独校验参数和权限。
2. `code_facts_commit` 具备 Node/Evidence 原子性。
3. Edge 关系矩阵由 MCP 确定性校验。
4. Code Mining 无法写 `semantic_fts`、`accepted` Semantic 或业务表。
5. 所有写入具备版本隔离、幂等和可审计上下文。
6. 图遍历不执行 AI SQL，不产生隐式持久化。

## 12. 参考实现落地约束

参考 CodeGraphContext 的 `tool_definitions.py`，九个 Code Mining Tool 必须在集中注册表中声明 `name`、`description`、`inputSchema`、`required` 和枚举值。禁止用 `additionalProperties=true` 代替真实契约；未知字段在 MCP 入口拒绝。

参考其 JSON-RPC stdio/SSE 分发方式，Server 只做 `initialize`、`tools/list`、`tools/call`、参数结构校验和统一错误封装。Server 不读取源码、不创建 Task、不管理重试；stdout 只输出协议响应，诊断日志写 stderr。

每个 Tool 映射到独立 Handler，再调用 Storage Repository。`code_facts_commit` 调用 SQLite transaction；`edge_batch_upsert` 调用关系矩阵校验和 Edge Repository；`node_semantic_batch_upsert` 调用 Candidate Validator；`graph_context_get` 调用递归 CTE Repository；批量读取 Tool 只调用对应 Repository。

参考项目的 `add_code_to_graph` 和 `check_job_status` 属于索引流程控制，本项目不采用；参考项目的 `execute_cypher_query` 属于原始查询，本项目禁止。解析和 Agent 已由 Code Mining Skill 负责，MCP 只接收结构化结果。MVP 固定 SQLite，但通过 Repository 抽象保留后续替换空间。

## 13. Tool 注册验收

1. `tools/list` 只向 Code Mining 暴露九个 Tool。
2. 每个 Tool 的 JSON Schema 能独立验证输入、必填字段和枚举。
3. `code_facts_commit` 失败时 Node/Evidence 不出现部分提交。
4. Edge 关系矩阵由 Handler 确定性执行。
5. Code Mining 无法调用索引重建、快照发布、业务映射和原始查询 Tool。
6. MCP 进程重启后，Skill 可使用同一 `idempotency_key` 恢复提交。

## 14. Code Mining Tool 详细契约

本节是 Code Mining 的最终暴露面。前文的 `node_upsert`、`evidence_upsert`、`edge_upsert` 等是 Storage Repository 的内部原子能力；Code Mining 不直接看到这些 Tool，只看到下面九个组合 Tool。

### 14.1 `code_facts_validate`

**作用**：在任何物理写入前验证单个源码文件的 Node/Evidence 完整性，防止 AI 输出半成品、错误 payload 或悬空证据引用进入存储层。

**输入**：

```json
{
  "context": {
    "repository_id": "order-service",
    "module_id": "order-domain",
    "run_id": "run-001",
    "target_commit": "4f2a9c1",
    "file_path": "src/main/java/OrderService.java"
  },
  "nodes": [],
  "evidence": []
}
```

**输出**：`valid`、`node_results[]`、`evidence_results[]`、`errors[]`、`warnings[]`。每个结果包含对象 ID、字段路径、错误码和修复建议。

**流程**：MCP 参数 Schema -> 文件路径/commit 范围 -> Node 公共字段 -> `kind` 专属 payload -> Evidence 版本/hash -> 引用闭包 -> 重复 ID -> 返回校验报告；不写任何表。

**主要错误**：`NODE_SCHEMA_INVALID`、`NODE_PAYLOAD_INVALID`、`SOURCE_RANGE_INVALID`、`EVIDENCE_REF_MISSING`、`VERSION_CONTEXT_MISMATCH`。

### 14.2 `code_facts_commit`

**作用**：原子保存一个文件的 Node 和 Evidence，使文件级 Node 结果不会出现“节点已写入、证据未写入”的半成功状态。

**输入**：`code_facts_validate` 的全部输入，加 `context.idempotency_key`。

**输出**：`committed`、`node_ids[]`、`evidence_ids[]`、`inserted_count`、`updated_count`、`idempotent_replay`。

**流程**：查询幂等记录 -> 服务端重复关键校验 -> 开启事务 -> Evidence 不可变写入 -> Node 外键/引用校验 -> Node 写入 -> 提交；任一步失败全部回滚。

**事务边界**：只包含 `evidence` 和 `node`，不包含 Edge、Node Semantic、Manifest、Task 或 Coverage。

**主要错误**：`FACT_BATCH_INVALID`、`EVIDENCE_IMMUTABLE`、`NODE_ID_CONFLICT`、`STORAGE_BUSY`。

### 14.3 `edge_validate`

**作用**：校验 AI 生成的关系是否连接真实节点、符合关系约束矩阵并具有证据，避免把不确定关系伪装成静态事实。

**输入**：`repository_id`、`target_commit`、`edges[]`。Edge 至少包含 `edge_id`、起止 Node、`edge_type`、`semantics`、`evidence_level`、`is_heuristic`、`evidence_refs` 和 `status`。

**输出**：`valid`、`accepted_edge_ids[]`、`rejected[]`。拒绝项包含 `edge_id`、`code`、`message`、`matrix_cell`。

**流程**：读取起止 Node -> 检查版本/仓库一致 -> 查询关系矩阵 -> 校验 call site 和 Evidence -> 校验 AI 标记 -> 返回结果；不写表。

**主要错误**：`EDGE_NODE_NOT_FOUND`、`EDGE_RELATION_NOT_ALLOWED`、`EDGE_EVIDENCE_MISSING`、`EDGE_VERSION_MISMATCH`。

### 14.4 `edge_batch_upsert`

**作用**：将一个文件或一个 Edge 分析单元产生的多个关系一次性提交，保证批量结果可重试且不重复。

**输入**：写入上下文、`idempotency_key`、`edges[]`。

**输出**：`committed`、`edge_ids[]`、`inserted_count`、`updated_count`、`rejected[]`、`idempotent_replay`。

**流程**：幂等检查 -> 服务端执行 `edge_validate` -> 开启 Edge 批次事务 -> 按稳定 `edge_id` upsert -> 提交或回滚 -> 返回逐项结果。

**约束**：AI 关系必须 `evidence_level=ai_inferred`、`is_heuristic=true`；关系矩阵冲突不可降级成 `calls`。

### 14.5 `node_semantic_validate`

**作用**：检查 AI 对 Node 的业务解释是否有 Node/Evidence 支撑，并强制候选状态，防止未经审核的解释进入可信索引。

**输入**：`repository_id`、`target_commit`、`semantics[]`。每项包含 `semantic_id`、`node_id`、`summary`、`business_terms`、`semantic_source`、`evidence_refs`、`status`。

**输出**：`valid`、`semantic_results[]`、`errors[]`。

**流程**：确认 Node -> 检查版本 -> 检查 summary 和业务词结构 -> 检查 Evidence -> 强制 `semantic_source=ai_inferred`、`status=candidate` -> 返回结果；不写表。

**主要错误**：`SEMANTIC_NODE_NOT_FOUND`、`SEMANTIC_EVIDENCE_MISSING`、`SEMANTIC_STATUS_FORBIDDEN`、`SEMANTIC_SCHEMA_INVALID`。

### 14.6 `node_semantic_batch_upsert`

**作用**：批量保存一个文件的候选节点语义，支持 AI 失败重试和同版本幂等更新。

**输入**：写入上下文、`idempotency_key`、`semantics[]`。

**输出**：`committed`、`semantic_ids[]`、`inserted_count`、`updated_count`、`idempotent_replay`。

**流程**：幂等检查 -> 重新执行候选语义校验 -> 开启事务 -> 按 `node_id + target_commit` 保证单条当前记录 -> 提交或回滚 -> 返回结果。

**约束**：不更新 `semantic_fts`；不允许 Code Mining 写入 `accepted`、`rejected` 或 `human_confirmed`。

### 14.7 `graph_context_get`

**作用**：为 Edge 和 Semantic Agent 提供跨文件、跨模块的只读上下文，解决当前文件分析需要引用其他模块节点的问题。

**输入**：`repository_id`、`target_commit`、`start_node_ids[]`、`direction`、`depth`、`edge_types[]`、`node_budget`、`edge_budget`、`include[]`。

**输出**：`nodes[]`、`edges[]`、`node_semantics[]`、`evidence[]`、`truncated`、`target_commit`、`omitted_counts`。

**流程**：校验起点和版本 -> 校验深度/边类型/预算 -> 使用参数化递归 CTE -> 回读 include 指定对象 -> 超预算截断 -> 返回只读子图。

**约束**：禁止传入 SQL/Cypher；不改变模块边界；不创建新 Edge；默认不把 candidate 语义当作 accepted 结果。

### 14.8 `node_batch_get`

**作用**：按 Node ID 批量读取起点、终点和跨模块候选节点，供 AI 形成上下文。

**输入**：`repository_id`、`target_commit`、`node_ids[]`，可选 `file_path`、`module_id`、`include_payload`。

**输出**：`nodes[]`、`missing_node_ids[]`、`target_commit`。

**流程**：校验版本 -> 批量查询 -> 过滤其他版本 -> 标注 stale/status -> 返回缺失 ID；不写表。

### 14.9 `evidence_batch_get`

**作用**：批量取得 Node/Edge/Semantic 引用的证据元数据，使后续 Agent 能核对源码范围和版本。

**输入**：`repository_id`、`target_commit`、`evidence_ids[]`、可选 `include_snippet`。

**输出**：`evidence[]`、`missing_evidence_ids[]`、`target_commit`。默认只返回 hash、路径、行范围和 extractor；只有显式 `include_snippet=true` 才返回片段摘要。

**流程**：校验版本 -> 批量查询不可变 Evidence -> 返回元数据/摘要 -> 不修改数据。

## 15. Code Mining 调用时序

```text
File Agent
  -> code_facts_validate
  -> code_facts_commit
Edge/Semantic Agent
  -> graph_context_get（需要跨模块上下文时）
  -> edge_validate
  -> edge_batch_upsert
  -> node_semantic_validate
  -> node_semantic_batch_upsert
Code Mining Skill
  -> 更新 process-log / Module Manifest / Task Manifest / Coverage
```

MCP 返回 `committed=true` 只表示物理对象写入完成；Skill 必须在所有阶段成功后，才把文件标记为 `completed`。

## 12. Code Mining Tool 逐项契约

以下契约是 Code Mining 的唯一 MCP 调用面。每项都明确输入、输出和服务端流程。

### 12.1 `code_facts_validate`

**输入**：`context(repository_id,module_id,run_id,target_commit,file_path)`、`nodes[]`、`evidence[]`。

**输出**：`valid`、`node_count`、`evidence_count`、逐项 `errors[]` 和 `warnings[]`。

**流程**：校验版本和路径 -> 校验 Node 公共字段及按 kind 的 payload -> 校验 Evidence 范围/hash -> 校验 evidence_refs 闭包 -> 拒绝业务推断 -> 只返回结果，不写库。

### 12.2 `code_facts_commit`

**输入**：与 `code_facts_validate` 相同，增加 `idempotency_key`。

**输出**：`committed`、`node_ids[]`、`evidence_ids[]`、`idempotent_replay`。

**流程**：检查幂等键 -> 服务端重复关键校验 -> 开启事务 -> 写不可变 Evidence -> 写 Node -> 任一失败全部回滚 -> 返回实际 ID。该 Tool 不写 Edge、Semantic 或 Skill 文件。

### 12.3 `edge_validate`

**输入**：`context(repository_id,target_commit)`、`edges[]`。

**输出**：`valid`、`accepted_edge_ids[]`、逐项 `rejected[]`（包含错误码和原因）。

**流程**：读取起点/终点 -> 校验版本 -> 校验 kind-to-kind 关系矩阵 -> 校验 edge_type/relation_key/call_sites/evidence_refs -> 校验 AI 推断标记 -> 只返回结果，不写库。

### 12.4 `edge_batch_upsert`

**输入**：`context(repository_id,module_id,run_id,target_commit,idempotency_key)`、`edges[]`。

**输出**：`committed`、`edge_ids[]`、`rejected[]`、`idempotent_replay`。

**流程**：检查幂等键 -> 重复执行 edge_validate -> 单批次事务写入 -> 冲突或失败回滚 -> 返回提交结果。关系矩阵冲突不得降级为 `calls`。

### 12.5 `node_semantic_validate`

**输入**：`context(repository_id,target_commit)`、`semantics[]`。

**输出**：`valid`、`accepted_semantic_ids[]`、`errors[]`。

**流程**：确认 Node 存在且版本一致 -> 校验 summary/business_terms/evidence_refs -> 强制 `semantic_source=ai_inferred` 和 `status=candidate` -> 拒绝 accepted/human_confirmed -> 只返回结果。

### 12.6 `node_semantic_batch_upsert`

**输入**：`context(repository_id,module_id,run_id,target_commit,idempotency_key)`、`semantics[]`。

**输出**：`committed`、`semantic_ids[]`、`idempotent_replay`。

**流程**：检查幂等键 -> 重新执行候选语义校验 -> 事务写入 candidate -> 同一 Node/版本保持单条当前记录 -> 失败回滚 -> 不更新 semantic_fts。

### 12.7 `graph_context_get`

**输入**：`repository_id`、`target_commit`、`start_node_ids[]`、`direction`、`depth`、`edge_types[]`、`node_budget`、`edge_budget`、`include[]`。

**输出**：`nodes[]`、`edges[]`、`node_semantics[]`、`evidence[]`、`truncated`、`target_commit`。

**流程**：校验起点和版本 -> 校验深度/边类型/预算 -> 使用确定性递归查询 -> 按 include 回读对象 -> 达到预算则标记 truncated -> 只读不落库。

### 12.8 `node_batch_get`

**输入**：`repository_id`、`target_commit`、`node_ids[]`（可选 `file_path`、`module_id`）。

**输出**：`nodes[]`、`missing_node_ids[]`、`target_commit`。

**流程**：校验版本 -> 批量读取 -> 不拼接其他版本 -> 返回缺失 ID 和节点状态。

### 12.9 `evidence_batch_get`

**输入**：`repository_id`、`target_commit`、`evidence_ids[]`。

**输出**：`evidence[]`、`missing_evidence_ids[]`、`target_commit`。

**流程**：校验版本 -> 批量读取 -> 返回证据元数据和 hash -> 不修改 Evidence。

## 13. Code Mining 调用顺序

`code_facts_validate -> code_facts_commit -> graph_context_get（需要跨模块上下文时） -> edge_validate -> edge_batch_upsert -> node_semantic_validate -> node_semantic_batch_upsert`。

Tool 成功只代表对应物理对象写入成功；Code Mining Skill 仍必须自行更新过程文档、Module/Task Manifest、失败状态和 Coverage 报告。

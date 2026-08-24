# Knowledge Generate Skill 设计 v2：Tool 对齐

## 1. 设计结论

Knowledge Generate Skill 不新增 MCP Tool。它复用当前 Storage MCP 的 7 个只读查询 Tool 完成目录、Context、Mapping、语义、图和 Evidence 读取；`business_mappings_batch_upsert` 仅作为显式授权的可选注册 Tool，不进入默认 MVP 主流程。

设计文档中的 `search`、`query`、`search_paths`、`dict_read`、`biz_mapping` 是业务能力名称，不是当前 MCP 的实际注册名称。Skill 必须使用当前 `tools/list` 返回的真实名称和 schema。

## 2. Tool Mapping

| Skill 阶段 | 实际 MCP Tool | 权限 | MVP |
|---|---|---|---|
| 读取 Scope/Domain/Concept | `business_directory_get` | read | 必须 |
| 读取 Context | `business_context_list` | read | 必须 |
| 读取 Mapping | `business_mapping_list` | read | 必须 |
| 语义词召回 | `semantic_term_search` | read | 必须 |
| 精确节点读取 | `node_batch_get` | read | 必须 |
| 图上下文与路径事实 | `graph_context_get` | read | 必须 |
| Evidence 读取 | `evidence_batch_get` | read | 必须 |
| Mapping 注册/更新 | `business_mappings_batch_upsert` | write | MVP 默认禁用，仅显式授权 |

Skill 不调用 `code_facts_commit`、`edge_batch_upsert`、`node_semantic_batch_upsert`、`business_directory_batch_upsert`、`business_contexts_batch_upsert`、`semantic_fts_rebuild` 或同步/发布 Tool。

## 3. Common Contract

所有 Tool 调用必须绑定：

```json
{
  "repository_id": "string",
  "target_commit": "完整 40 字符 Git SHA"
}
```

Skill 在第一次调用前通过 MCP `tools/list` 确认 Tool 名称和 required schema。任何 Tool 返回的 `repository_id` 或 `target_commit` 与运行上下文不一致，立即返回 `VERSION_MISMATCH`，不得合并结果。

空结果是正常结果，不等价于 Tool 失败。Tool 错误、版本冲突、权限错误、schema 错误和截断必须保持可见。

## 4. Detailed Tool Contracts

### 4.1 `business_directory_get`

请求：

```json
{
  "repository_id": "orders",
  "target_commit": "<40-char-sha>",
  "scope_id": "optional",
  "domain_id": "optional",
  "concept_id": "optional"
}
```

Required：`repository_id`、`target_commit`。

职责：从同一版本读取 Scope -> Domain -> Concept 目录，不挖掘新概念、不修改目录。

返回至少包含：`repository_id`、`target_commit`、`scopes[]`、`domains[]`、`concepts[]`。

### 4.2 `business_context_list`

请求 required：`repository_id`、`target_commit`；optional：`scope_id`、`domain_id`、`concept_id`。

职责：按目录条件读取 Context 候选，按稳定 `context_id` 排序。

返回至少包含：`repository_id`、`target_commit`、`contexts[]`。多候选时由 Skill 返回 `needs_user_selection`，不自动选择。

### 4.3 `business_mapping_list`

请求 required：`repository_id`、`target_commit`、`context_id`；optional：`mapping_ids[]`、`document_type`。

职责：按选定 Context 读取 Mapping，并聚合有序 `steps[]`；只读，不改变 Mapping 状态。

返回至少包含：`repository_id`、`target_commit`、`context_id`、`mappings[]`。每个 Mapping 的 `status`、`source`、`confidence`、`evidence_refs` 必须原样保留。

### 4.4 `semantic_term_search`

请求 required：`repository_id`、`target_commit`、非空 `terms[]`；optional：`concept_id`、`node_ids[]`、`include_statuses[]`、`limit`，其中 `limit` 为 1-100。

职责：在同版本语义索引中召回候选 Node/Semantic，不生成同义词、不修改语义状态。

返回至少包含：`matches[]`、`unmatched_terms[]`、`truncated`、版本字段。命中项至少保留 `query_term`、`normalized_term`、`concept_id`、`node_id`、`semantic_id`、`semantic_status`、`semantic_source`。

### 4.5 `node_batch_get`

请求 required：`repository_id`、`target_commit`、`node_ids[]`；optional：`file_path`。

职责：按稳定 Node ID 精确读取同版本节点，补全语义检索结果，不读取源文件。

返回至少包含：`nodes[]`、`missing_node_ids[]`、版本字段。

### 4.6 `graph_context_get`

请求 required：`repository_id`、`target_commit`、非空 `start_node_ids[]`；optional：`direction`、`depth`、`edge_types[]`、`node_budget`、`edge_budget`、`stop_sub_kinds[]`、`include[]`。

允许的 `direction` 为 `out|in|both`；`depth` 0-10；`node_budget` 1-1000；`edge_budget` 1-2000；`include` 可包含 `node_semantics`、`evidence`。

职责：按确定性策略读取临时子图，不写入图、不推断缺失边。

返回至少包含：`nodes[]`、`edges[]`、`entry_node_ids[]`、`missing_start_node_ids[]`、节点 `depth`、`semantic_summary`、`truncated`、`truncation_reason`、版本字段。边的端点必须属于返回节点集合。

### 4.7 `evidence_batch_get`

请求 required：`repository_id`、`target_commit`、`evidence_ids[]`；optional：`include_snippet`。

职责：读取同版本 Evidence 的源码定位、版本、哈希和摘要；默认 `include_snippet=false`，不允许 Skill 通过本地源码补齐缺失 Evidence。

返回至少包含：`evidence[]`、`missing_evidence_ids[]`、版本字段。

### 4.8 `business_mappings_batch_upsert`（可选）

请求 required：`context`（含 `repository_id`、`target_commit`）、完整 `mappings[]`；optional：`idempotency_key`。

职责：在显式授权时，通过 MCP 校验并幂等注册 Mapping；Skill 不得把“调用成功”解释为人工审批通过。

MVP 默认不调用该 Tool。若启用，必须先通过对应 validate Tool 或等价业务校验，保留 `candidate`/`accepted` 等状态，使用幂等键，并在输出中记录物理提交结果和下一步状态。

## 5. Skill-to-Tool Call Sequences

### Business track

`business_directory_get -> business_context_list -> business_mapping_list -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`

无 Mapping 时仍可生成技术实现候选，但业务规则必须标记为缺少业务映射证据。多 Context 在第二步停止等待确认。

### Technical track

`business_directory_get -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`

只有在需要解释业务边界时才调用 `business_context_list` 和 `business_mapping_list`。技术轨不调用任何写入 Tool。

## 6. Error and Retry Contract

| 类别 | 示例 | Skill 行为 |
|---|---|---|
| 参数错误 | missing required field, empty terms | 不重试，`failed` |
| 版本错误 | repository/commit mismatch | 不重试，`VERSION_MISMATCH` |
| Tool 缺失 | tools/list 无目标 Tool | 不调用替代未注册 Tool，`TOOL_CONTRACT_MISSING` |
| 权限/业务冲突 | mapping validation conflict | 不重试，`failed` |
| 临时服务错误 | I/O、锁、MCP 暂时不可用 | 最多五次，记录每次 attempt |
| 预算截断 | node/edge budget exceeded | 不重试，`partial`，保留截断字段 |
| 空结果 | no match | 成功空数组，不能写成“代码不存在” |

统一 Skill 错误字段：`code`、`message`、`retryable`、`details`。统一 Tool 返回必须保留 `ok`、版本字段、来源和状态字段。

## 7. Input/Output and State Handoff

Skill 中间结果写入自身运行目录：

`<repository_path>/docs/code-context/<repository_id>/<target_commit>/knowledge-generate/`

至少包括 `run-manifest.json`、每个 concept/domain 的结构化结果、`process-log.md` 和 `coverage-report.json|md`。Markdown 文档内容仍先通过 MCP/Skill 返回；是否落盘由 Admin 或外部写入方负责。

状态：`received -> validated -> loaded -> retrieving -> generating -> aggregating -> completed|partial|needs_user_selection|failed`。

## 8. MVP Scope and Deferred Items

MVP 包含 7 个只读 Tool、业务/技术两条生成轨、Evidence 引用、版本隔离、截断传播、失败记录和结构校验。

暂不包含：新的 MCP Tool、直接文件发布、自动审批 Mapping、自动重建语义索引、跨 commit 合并、直接读取源码和 `business_mappings_batch_upsert` 默认写入。

## 9. Contract Changes Required Before Implementation

1. 在 Skill 目录中实现上述 Tool 白名单和 schema 校验。
2. 为 Knowledge Generate 增加 Skill 自有 output contract、business/technical 模板和校验脚本。
3. 确认 Knowledge Generate 是否需要独立的 MCP `knowledge-generate` Tool；当前设计结论为不需要，Skill 自己编排现有只读 Tool。
4. 若启用 Mapping 注册，补充人工授权、validate 前置、幂等和回滚测试。


# Knowledge Generate Skill 契约 v1

> 本契约依据 `E:/AiDoc/docs/rules/skill-creation-tool-alignment-process.md`，以及需求设计文档 `2026-08-02-需求代码映射与调用图漏斗分析框架-design.md` 第 7.6.7 节制定。

## 1. Scope

- Skill：`code-graph-knowledge`
- 目标目录：`docs/skills/code-graph-knowledge/`
- 目标：基于同一仓库、同一 Git commit 下已存在的业务目录、业务映射、Code Mining 产物和代码图谱事实，生成可消费的业务知识或技术知识 Markdown 内容。
- 触发词：`生成业务知识库`、`生成技术文档`、`知识库生成`、`generate business knowledge`、`generate technical documentation`。
- 使用者：产品经理、研发工程师、知识库管理员或调用 Skill 的上层 Agent。
- 本 Skill 不负责：概念挖掘、业务映射审批、代码图谱写入、文件落盘、发布分发和直接访问 SQLite。

## 2. Input Contract

```json
{
  "repository_id": "string",
  "target_commit": "完整 40 字符 Git SHA",
  "run_id": "string",
  "stage": "business|technical",
  "scope_id": "string",
  "domain_id": "string|null",
  "concept_ids": ["string"],
  "context_id": "string|null",
  "template_version": "string",
  "input_artifacts": ["repository-relative path or MCP record id"]
}
```

规则：

1. `repository_id` 和完整 `target_commit` 必填；所有输入工件和 MCP 返回必须属于同一版本边界。
2. `stage=business` 时要求至少一个 `concept_id`；`stage=technical` 时要求 `domain_id`。
3. `input_artifacts` 至少包含对应的 Code Mining manifest/coverage 和业务目录或映射来源。
4. 缺少版本、范围或必需工件时停止，不猜测默认仓库、commit、domain 或 context。

## 3. Output Contract

```json
{
  "ok": true,
  "run_id": "string",
  "repository_id": "string",
  "target_commit": "完整 Git SHA",
  "owner_skill": "code-graph-knowledge",
  "stage": "business|technical|aggregation",
  "status": "completed|partial|needs_user_selection|failed",
  "source": "storage-mcp",
  "confidence": "confirmed|candidate|ai_inferred|unknown",
  "documents": [],
  "mapping_results": [],
  "evidence_refs": [],
  "failures": [],
  "truncated": false,
  "next_action": "return_to_caller|needs_review|retry|stop"
}
```

每个 `documents[]` 项至少包含：`document_id`、`scope_id`、`relative_path`、`format`、`content`、`status`、`confidence`、`evidence_refs`。`content` 是返回给调用方的 Markdown，不代表文件已写入。

## 4. Two Tracks

### 4.1 Business track

输入为已确认或明确标注状态的 concept/context/mapping，输出每个 concept 的：

- `overview.md`
- `business_rules.md`
- `tech_impl.md`
- `test_cases.md`

完成后再聚合 domain 和 business_scope 概览。候选、AI 推断、过期或拒绝的映射必须保留原状态，不得写成已确认业务事实。

### 4.2 Technical track

输入为 Code Mining 的 domain、node、edge、semantic 和 Evidence 产物，输出每个 domain 的：

- `architecture.md`
- `data_model.md`
- `api_interface.md`
- `service_dependency.md`
- `performance.md`
- `error_handling.md`

技术事实必须绑定节点、边、路径或 Evidence；缺失事实标记为 `unverified` 或 `unresolved`，不得从名称推断实现。

## 5. Main Flow

1. 校验输入版本边界、stage、scope 和前置工件。
2. 读取业务目录、context、mapping、Code Mining manifest、coverage 和过程记录。
3. 通过 MCP 读取语义词、节点、图上下文和 Evidence；保持同仓库同 commit。
4. 对每个 concept/domain 生成结构化文档内容和 Evidence 引用。
5. 记录单项成功、失败、候选、截断和重试状态。
6. 仅从成功且状态明确的子结果聚合 domain/business_scope 概览。
7. 返回 manifest 和 Markdown 内容给 Admin 或外部写入方；不执行文件写入或发布。

## 6. Branches and Failure Handling

| 场景 | 返回/处理 |
|---|---|
| 多个 context 且未指定 `context_id` | `needs_user_selection`，返回候选 context，禁止自动选择 |
| 输入工件缺失 | `failed` + `INPUT_ARTIFACT_MISSING` |
| Code Mining 未完成或 coverage 不完整 | `failed` 或 `partial` + `INPUT_ARTIFACT_INCOMPLETE` |
| repository/commit 不一致 | `failed` + `VERSION_MISMATCH` |
| MCP Tool 未注册或 schema 不一致 | `failed` + `TOOL_CONTRACT_MISSING`/`TOOL_SCHEMA_MISMATCH` |
| 达到图节点/边预算 | `partial`，保留 `truncated` 和截断原因 |
| MCP 临时 I/O、锁或服务不可用 | 最多重试五次，每次写入失败记录；仍失败则 `retry`/`failed` |
| schema、权限、版本或映射冲突 | 不自动重试，`failed` |

统一错误至少包含 `code`、`message`、`retryable`、`details`。

## 7. State and Permission Boundary

状态：`received -> validated -> loaded -> retrieving -> generating -> aggregating -> completed|partial|needs_user_selection|failed`。

运行根目录固定为：

`<repository_path>/docs/code-context/<repository_id>/<target_commit>/`

Skill 只消费该目录和已注册 MCP Tool；不得直接打开 SQLite，不得导入 Storage MCP 的 Store/Handler/migration，不得把对话记忆作为唯一中间结果来源。文件落盘和外部发布属于 Admin Skill 或 CI/CD。

## 8. Current MCP Alignment Baseline

当前 Storage MCP 的真实 Tool 注册来自 `src/code_context_storage_mcp/contracts.py` 和 `tool_definitions.py`。与设计文档中的旧命名对齐如下：

| 业务能力 | 设计文档名称 | 当前实际 Tool | 判定 |
|---|---|---|---|
| 业务目录读取 | `dict_read` | `business_directory_get` | 复用，需按当前 schema 调用 |
| context 读取 | 未单列 | `business_context_list` | 复用 |
| mapping 读取 | `biz_mapping` | `business_mapping_list` | 复用；只读 |
| 语义/代码检索 | `search` | `semantic_term_search` + `node_batch_get` | 复用组合能力 |
| 图关系查询 | `query`/`search_paths` | `graph_context_get` | 复用；需保留预算和截断字段 |
| Evidence 读取 | 未单列 | `evidence_batch_get` | 复用 |
| mapping 注册 | `biz_mapping` | `business_mappings_batch_upsert` | 仅在明确授权且写入契约确认后使用 |

当前不存在可直接调用的 `search`、`query`、`search_paths`、`dict_read` 或 `biz_mapping` 同名入口；Skill 不得假设这些名称已注册，也不得为适配旧命名而伪造字段。

## 9. Confirmation Gate

进入参考资料吸收和第二版设计前，需要确认：

1. 本轮只创建 `code-graph-knowledge`，不创建或修改其他 Skill。
2. 接受业务轨和技术轨的输出文件集合及“不直接落盘”边界。
3. 接受 `repository_id + target_commit` 强制隔离和候选状态不可升级规则。
4. 接受按当前实际 Storage MCP Tool 名称复用，不新增同名旧接口。
5. 是否允许 Knowledge Generate 调用 `business_mappings_batch_upsert` 进行 MCP-mediated mapping 注册。


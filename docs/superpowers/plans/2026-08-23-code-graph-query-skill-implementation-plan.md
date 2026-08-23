# Code Graph Query Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `code-context-storage-mcp` 中交付 `docs/skills/code-graph-query`，让外部 AI 能在指定 `repository_id + target_commit` 内完成“业务上下文确认 -> 自适应词项召回 -> 受限图扩展 -> 可追溯结果”的只读查询。

**Architecture:** Storage MCP 新增少量确定性的只读查询 Tool：读取业务目录/Context/Mapping、按 `semantic_term_index` 召回候选 Node、按 Mapping ID 聚合已保存的步骤。Query Skill 是唯一的自然语言编排层，先列出并确认业务 Context，再执行初始 `term_plan`；仅在首轮范围内召回不足时，从 MCP 已返回的词项和符号生成 `expanded_term_plan`。每次 MCP 调用必须携带相同 `repository_id` 和完整 `target_commit`；选择状态只存在于一次 Skill 对话内，不写入 SQLite，也不在 MCP 中引入 token 或 session 表。

**Tech Stack:** Python 3.11+、SQLite、FastMCP 3.4.7、pytest、Markdown Skill 文档、现有 `code_context_storage_mcp` handler/router/store 分层。

---

## 设计决策与边界

本计划替代先前针对 `project/code-context-mcp-server` 的 Query Skill 计划。唯一实施仓库是 `E:\AiDoc\project\code-context-storage-mcp`；唯一 Skill 根目录是 `E:\AiDoc\project\code-context-storage-mcp\docs\skills`。

旧方案中可吸收的部分是“需求拆分、初始词项、结果感知扩词、受限图扩展和结果解释”，但不采用“先全局搜索、再消歧”的顺序。新流程固定为：

```text
自然语言问题 + repository_id + target_commit
  -> 读取业务目录、Context 与候选 Mapping
  -> 多个 Context：返回选择请求并停止
  -> 单一/用户选定 Context：绑定一次查询范围
  -> 初始 term_plan，在该版本内词项召回
  -> 召回不足时，基于 MCP 结果生成 expanded_term_plan
  -> 最多三次扩展召回，按 node_id 去重
  -> graph_context_get 按固定 intent 策略扩展
  -> evidence_batch_get 补齐关键证据
  -> 返回上下文绑定、候选来源、版本、截断和限制
```

必须遵守以下边界：

- `target_commit` 是所有请求的强制范围，不能省略、模糊匹配或在一次查询中切换。
- `business_context` 和 `biz_mapping` 当前可由 Mining 写入 `candidate` 记录；Query Skill 不得将它们描述为人工确认的事实。结果只可称为 `context_bound_result` 或 `candidate_structure`。
- 多个 Context 时不得调用词项检索、图遍历或证据读取；先要求用户选择明确的 `context_id`。
- 没有可用 Context 时，只有 `allow_structural_exploration=true` 才允许执行非场景绑定的结构候选检索；默认返回 `not_found`。
- 扩展词只能来自初始查询文本、已选 Context/Mapping 的持久化字段或初轮 MCP 结果的 `normalized_term`、`name`、`qualified_name`、`file_path`、`business_terms`；不得臆造同义词。
- Storage MCP 只执行确定性读取，不解析自然语言、不排序业务含义、不创建 Context、Mapping 或索引。Query Skill 不直接打开 SQLite、不读取工作区源码、不写任何 MCP 工具。
- `truncated` 是条件字段，不是主结果状态；它可同时出现在 `context_bound_result` 或 `candidate_structure` 中。

## MCP Tool 目录与职责契约

本 MCP 的 Tool 以 `repository_id + target_commit` 为数据快照边界。写入与校验 Tool 使用 `context={repository_id,target_commit}`；读取 Tool 将这两个字段放在顶层。所有写入 Tool 的 `idempotency_key` 均为可选字符串，成功响应均返回 `idempotent_replay`。所有读取 Tool 都必须在响应中返回 `repository_id`、`target_commit`；有节点、边或结果预算的 Tool 还必须返回 `truncated`。

### Query Skill 唯一允许调用的 Tool

`code-graph-query` 只允许调用下表六个读取 Tool。它不得调用校验、写入或索引维护 Tool，也不得导入 Store、Handler 或 SQLite。

| Tool | 实施状态 | 必填输入 | 可选输入 | 成功输出 | 确定性操作 |
| --- | --- | --- | --- | --- | --- |
| `business_directory_get` | 新增 | `repository_id`、`target_commit` | 无 | `scopes[]`、`domains[]`、`concepts[]`、快照字段 | 从同仓库、同提交的业务目录表读取 Scope -> Domain -> Concept，不推断新概念。 |
| `business_context_list` | 新增 | `repository_id`、`target_commit` | `scope_id`、`domain_id`、`concept_id` | `contexts[]`、快照字段 | 在 SQL 层按提供的目录条件过滤同版本 Context，按 `context_id` 稳定排序。 |
| `business_mapping_list` | 新增 | `repository_id`、`target_commit`、`context_id` | `mapping_ids[]`、`document_type` | `mappings[]`、快照字段 | 在 SQL 层按 Context 过滤 Mapping；为每个 Mapping 聚合 `steps[]`，按 `step_order` 升序返回。 |
| `semantic_term_search` | 新增 | `repository_id`、`target_commit`、非空 `terms[]` | `concept_id`、`node_ids[]`、`include_statuses[]`、`limit` | `matches[]`、`unmatched_terms[]`、`truncated`、快照字段 | 规范化词项后在同版本 `semantic_term_index` 查询；可在 SQL 层限制概念、Node 和候选/已接受状态；保留语义状态和来源。 |
| `graph_context_get` | 已有 | `repository_id`、`target_commit`、`start_node_ids[]` | `direction`、`depth`、`edge_types[]`、`node_budget`、`edge_budget`、`include[]` | `nodes[]`、`edges[]`、可选 `node_semantics[]`、可选 `evidence[]`、`truncated`、快照字段 | 从种子 Node 按方向、深度、边类型和预算进行同版本图遍历。 |
| `evidence_batch_get` | 已有 | `repository_id`、`target_commit`、`evidence_ids[]` | `include_snippet` | `evidence[]`、`missing_evidence_ids[]`、快照字段 | 按 Evidence ID 读取同仓库、同 source revision 的定位、摘要和可选片段。 |

`semantic_term_search.matches[]` 至少包含 `query_term`、`normalized_term`、`concept_id`、`node_id`、`semantic_id`、`semantic_status`、`semantic_source`。候选 `candidate` 和来源 `ai_inferred` 不得被查询 Handler 或 Skill 改写为已确认数据。

### 全量 Storage MCP Tool 目录

下表记录实施后的 20 个 Tool。前 16 个是现状；后 4 个由本计划新增。它既是实现范围，也是 `references/mcp-tool-contract.md` 的内容来源。

| Tool | 类别 | 输入 | 输出 | 对应操作 |
| --- | --- | --- | --- | --- |
| `code_facts_validate` | 校验 | `context`、可选 `nodes[]`、`evidence[]` | `valid`、节点/证据数量、`errors[]`、`warnings[]` | 校验 Node/Evidence 必填字段、版本归属和 Node 的 Evidence 引用闭包；不写库。 |
| `code_facts_commit` | 写入 | `context`、可选 `nodes[]`、`evidence[]`、`idempotency_key` | `committed`、`node_ids[]`、`evidence_ids[]`、`idempotent_replay` | 校验后在一个事务中 upsert Node 与 Evidence。 |
| `edge_validate` | 校验 | `context`、`edges[]` | `valid`、`accepted_edge_ids[]`、`rejected[]` | 校验端点 Node、Edge Matrix、证据引用和版本归属；不写库。 |
| `edge_batch_upsert` | 写入 | `context`、`edges[]`、`idempotency_key` | `committed`、`edge_ids[]`、`rejected[]`、`idempotent_replay` | 校验后批量 upsert 图边。 |
| `node_semantic_validate` | 校验 | `context`、`semantics[]` | `valid`、`accepted_semantic_ids[]`、`errors[]` | 校验语义关联的 Node、业务词项、Evidence、状态和来源；不写库。 |
| `node_semantic_batch_upsert` | 写入 | `context`、`semantics[]`、`idempotency_key` | `committed`、`semantic_ids[]`、`fts`、`idempotent_replay` | 写入 Node Semantic，并重建对应提交的词项索引。 |
| `semantic_fts_rebuild` | 维护 | `repository_id`、`target_commit` | `include_statuses[]` | `indexed_semantics`、`indexed_terms`、`indexed_entries`、移除计数、快照字段 | 从 `node_semantic.business_terms` 重建该版本的 `semantic_term_index`；不供 Query Skill 调用。 |
| `node_batch_get` | 读取 | `repository_id`、`target_commit`、`node_ids[]` | `file_path` | `nodes[]`、`missing_node_ids[]`、快照字段 | 读取同提交 Node；用于其他 Skill 的精确节点补读。 |
| `evidence_batch_get` | 读取 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表。 |
| `graph_context_get` | 读取 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表。 |
| `business_candidates_validate` | 校验 | `context`、`candidates[]` | `valid`、`candidate_count`、`unresolved[]` | 校验候选记录的 Evidence 与 `candidate + ai_inferred` 约束；不写库、不确认业务事实。 |
| `business_directory_batch_upsert` | 写入 | `context`、`scopes[]`、`domains[]`、`concepts[]` | `idempotency_key` | `committed`、三类 ID、`idempotent_replay` | 校验 Scope -> Domain -> Concept 层级和 Evidence 后批量 upsert。 |
| `business_contexts_batch_upsert` | 写入 | `context`、`contexts[]` | `idempotency_key` | `committed`、`context_ids[]`、`idempotent_replay` | 校验 Concept、触发 Node、Evidence 后批量 upsert Context。 |
| `business_mappings_validate` | 校验 | `context`、`mappings[]` | `valid`、`mapping_ids[]`、`errors[]` | 校验 Mapping 到目录、Context、Node、Edge、Evidence 与 Step 依赖的引用；不写库。 |
| `business_mappings_batch_upsert` | 写入 | `context`、`mappings[]` | `idempotency_key` | `committed`、`mapping_ids[]`、`idempotent_replay` | 校验后 upsert Mapping，并以完整输入替换该 Mapping 的有序 Steps。 |
| `business_coverage_record` | 审计写入 | `context`、`coverage` | `idempotency_key` | `coverage_id`、`status=recorded`、`idempotent_replay` | 持久化一次挖掘的覆盖度报告。 |
| `business_directory_get` | Query 读取 | 见 Query Tool 表 | 无 | 见 Query Tool 表 | 见 Query Tool 表。 |
| `business_context_list` | Query 读取 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表。 |
| `business_mapping_list` | Query 读取 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表。 |
| `semantic_term_search` | Query 读取 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表 | 见 Query Tool 表。 |

新增 Tool 的错误响应统一通过现有 `ValidationError` 映射：缺失范围字段或空词项为 `validation_error`；不合法 `limit` 为 `validation_error`；同版本中无 Context、Mapping 或检索命中不是异常，返回空数组和完整快照。服务不因正常未命中返回另一个 commit 或 Context 的数据。

## 文件结构

| 文件 | 责任 |
| --- | --- |
| `src/code_context_storage_mcp/contracts.py` | 注册四个新增只读 Query Tool 到 `QUERY_READ_TOOLS` 与全局 `TOOLS` |
| `src/code_context_storage_mcp/tool_definitions.py` | 为新增 Tool 定义 FastMCP 输入 schema、必填字段和可选限制字段 |
| `src/code_context_storage_mcp/router.py` | 将新增 Tool 分派给 `GraphReadsHandler` 或 `BusinessRecordsHandler` |
| `src/code_context_storage_mcp/handlers/graph_reads.py` | 实现 `semantic_term_search`，仅返回同仓库、同提交、受状态/概念/范围限制的索引命中 |
| `src/code_context_storage_mcp/handlers/business_records.py` | 实现 `business_directory_get`、`business_context_list`、`business_mapping_list` 的确定性聚合读取 |
| `src/code_context_storage_mcp/store.py` | 提供参数化、版本隔离的目录、Context、Mapping、语义词项读取方法 |
| `tests/test_query_read_tools.py` | 覆盖新增 Tool 的版本隔离、范围过滤、状态过滤、缺失对象、步骤顺序和只读性 |
| `tests/test_fastmcp_server.py` | 断言 FastMCP 暴露新增 Tool 及其 schema |
| `tests/test_real_query_mcp_tools.py` | 通过真实 stdio FastMCP 进程验证完整查询数据面调用序列 |
| `docs/skills/code-graph-query/SKILL.md` | Query Skill 的触发条件、输入、状态机、两阶段检索和只读边界 |
| `docs/skills/code-graph-query/function/query-code-context.md` | 一次查询的逐步操作、停顿点和 Tool 调用顺序 |
| `docs/skills/code-graph-query/references/mcp-tool-contract.md` | 完整 20 个 Storage MCP Tool 的类别、输入、输出与操作目录；单列 Query Skill 允许调用的 6 个读取 Tool 的精确请求、响应、错误和版本范围契约 |
| `docs/skills/code-graph-query/references/result-contract.md` | 面向用户的 JSON/Markdown 输出状态、证据和截断表达 |
| `docs/skills/code-graph-query/scripts/validate_skill_structure.py` | 验证必需文件、只读 Tool 白名单和禁止的直接存储访问指令 |
| `docs/skills/code-graph-query/tests/test_query_skill_contract.py` | 验证 Skill 文档的状态机、两阶段检索约束和安全边界 |

### Task 1: 锁定现有 Storage MCP 基线与查询缺口

**Files:**
- Inspect: `src/code_context_storage_mcp/contracts.py`
- Inspect: `src/code_context_storage_mcp/tool_definitions.py`
- Inspect: `src/code_context_storage_mcp/router.py`
- Inspect: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Inspect: `src/code_context_storage_mcp/handlers/business_records.py`
- Inspect: `src/code_context_storage_mcp/store.py`
- Test: `tests/test_fastmcp_server.py`
- Test: `tests/test_real_mcp_tools.py`
- Test: `tests/test_real_business_mcp_tools.py`

- [ ] **Step 1: 运行现有 MCP 回归**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_fastmcp_server.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: 当前 16 个 Storage Tool 的 FastMCP 注册、代码图读取和业务写入回归全部通过。记录通过数；任何失败必须先修复，不能在失败基线上继续。

- [ ] **Step 2: 记录当前 Tool 缺口**

Run:

```powershell
rg -n 'semantic_term_search|business_directory_get|business_context_list|business_mapping_list' src tests docs/skills
```

Expected: 四个 Query Read Tool 都不存在；已有 `semantic_term_index`、`business_context`、`biz_mapping` 和 `biz_mapping_step` 只能由内部 Store 或写入流程访问。

- [ ] **Step 3: 新建失败测试文件和共享 fixture**

Create `tests/test_query_read_tools.py`。创建 `seed_query_data(store)`，以同一 `repository_id="orders"` 写入 `commit-a` 和 `commit-b` 的 Evidence、Node、candidate/accepted Semantic、Scope/Domain/Concept、两个 Context 和两个 Mapping；每个 Mapping 至少包含两个有序 `steps[]`。fixture 必须通过现有 `Router.dispatch()` 或现有 Handler 的公开 Tool 调用写入数据，不能直接执行 SQL。

- [ ] **Step 4: 写入首个失败断言**

在 `tests/test_query_read_tools.py` 写入：

```python
def test_semantic_term_search_is_commit_isolated_and_reports_source(store):
    seed_query_data(store)

    result = Router(store).dispatch("semantic_term_search", {
        "repository_id": "orders",
        "target_commit": "commit-a",
        "terms": ["timeout close"],
        "include_statuses": ["candidate", "accepted"],
        "limit": 20,
    })

    assert [item["node_id"] for item in result["matches"]] == ["timeout-handler-a"]
    assert result["matches"][0]["semantic_status"] == "candidate"
    assert result["matches"][0]["semantic_source"] == "ai_inferred"
    assert result["target_commit"] == "commit-a"
```

- [ ] **Step 5: 运行失败测试并记录缺失 Tool**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source -v
```

Expected: FAIL，错误表明 `semantic_term_search` 未注册。该失败是 Task 2 的 RED 基线。

### Task 2: 实现版本隔离的词项和业务上下文读取 Tool

**Files:**
- Modify: `src/code_context_storage_mcp/contracts.py`
- Modify: `src/code_context_storage_mcp/tool_definitions.py`
- Modify: `src/code_context_storage_mcp/router.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Modify: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Modify: `src/code_context_storage_mcp/handlers/business_records.py`
- Modify: `tests/test_query_read_tools.py`
- Modify: `tests/test_fastmcp_server.py`

- [ ] **Step 0: 为读取响应写入快照包络的失败断言**

在 `tests/test_query_read_tools.py` 新增并运行下列断言；fixture 使用已有 `code_facts_commit` 写入一个 Node 与 Evidence：

```python
def test_existing_read_tools_return_complete_snapshot(store):
    c, evidence, node = seed_one_node_and_evidence(store)
    router = Router(store)

    for name, arguments in (
        ("node_batch_get", {**c, "node_ids": [node["node_id"]]}),
        ("evidence_batch_get", {**c, "evidence_ids": [evidence["evidence_id"]]}),
        ("graph_context_get", {**c, "start_node_ids": [node["node_id"]]}),
    ):
        result = router.dispatch(name, arguments)
        assert result["repository_id"] == c["repository_id"]
        assert result["target_commit"] == c["target_commit"]
```

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_query_read_tools.py::test_existing_read_tools_return_complete_snapshot -v
```

Expected: FAIL；当前三个读取 Handler 仅返回 `target_commit`，尚未统一返回 `repository_id`。该失败是后续响应包络实现的 RED 基线。

- [ ] **Step 1: 注册只读 Tool 常量**

在 `contracts.py` 定义并加入 `TOOLS`：

```python
QUERY_READ_TOOLS = [
    "semantic_term_search",
    "business_directory_get",
    "business_context_list",
    "business_mapping_list",
]

TOOLS = CODE_FACT_TOOLS + BUSINESS_TOOLS + QUERY_READ_TOOLS
```

这些 Tool 只能出现在读取 Handler 的 router 映射中；不得赋予 `idempotency_key`，不得调用 `_write_idempotently`，不得写入任何表。

- [ ] **Step 2: 定义精确的 FastMCP 输入契约**

在 `tool_definitions.py` 增加如下 properties 和 required 字段：

```python
"semantic_term_search": {
    "required": ["repository_id", "target_commit", "terms"],
    "properties": {
        "repository_id": {"type": "string"},
        "target_commit": {"type": "string"},
        "terms": {"type": "array", "minItems": 1, "items": {"type": "string"}},
        "concept_id": {"type": "string"},
        "include_statuses": {"type": "array", "items": {"enum": ["candidate", "accepted"]}},
        "node_ids": {"type": "array", "items": {"type": "string"}},
        "limit": {"type": "integer", "minimum": 1, "maximum": 100}
    }
}
```

`business_directory_get` 必填 `repository_id`、`target_commit`；`business_context_list` 必填上述两个字段、可选 `concept_id`；`business_mapping_list` 必填上述两个字段和非空 `context_id`，可选 `mapping_ids[]`。维持仓库内现有 `_definition()` 结构，不复制另一套 schema 注册代码。

- [ ] **Step 3: 实现 Store 的参数化读取方法**

在 `store.py` 增加以下方法，所有 SQL 必须包含 `repository_id=? AND target_commit=?`：

```python
def semantic_terms(self, c, terms, concept_id=None, statuses=None, node_ids=None, limit=20):
    """Return deduplicated semantic_term_index rows inside one repository and commit."""


def query_business_contexts(self, c, concept_id=None):
    """Return business_context rows inside one repository and commit."""


def query_business_mappings(self, c, context_id, mapping_ids=None):
    """Return ordered Mapping records and ordered steps for one Context."""
```

`semantic_terms()` 的规则：逐一规范化 `terms` 为 `strip().lower()`；忽略空词；每词使用 `normalized_term LIKE ?`；按输入词的顺序、`normalized_term`、`node_id`、`semantic_id` 稳定排序；按 `(node_id, semantic_id, normalized_term)` 去重；再应用全局 `limit`。`concept_id`、`statuses`、`node_ids` 非空时都必须在 SQL 层过滤。返回 `normalized_term`、`concept_id`、`node_id`、`semantic_id`、`semantic_status`、`semantic_source`。

`query_business_contexts()` 返回相同版本的完整 Context 行，按 `context_id` 排序。`query_business_mappings()` 必须在 SQL 层以 `context_id` 过滤，并复用现有 `business_mappings()` 的步骤聚合；可选 `mapping_ids` 非空时再以其过滤，按 `mapping_id` 稳定排序返回，并保留每个 Mapping 的 `steps` 由 `step_order` 升序排列。Context 不存在或该 Context 无 Mapping 时返回空数组，不能回退到其他 Context。

- [ ] **Step 4: 实现 Handler 和 Router 分派**

在 `GraphReadsHandler` 实现：

```python
def search_semantic_terms(self, arguments):
    c = {"repository_id": arguments["repository_id"], "target_commit": arguments["target_commit"]}
    limit = arguments.get("limit", 20)
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValidationError("limit must be between 1 and 100")
    matches = self.store.semantic_terms(
        c, arguments["terms"], arguments.get("concept_id"),
        arguments.get("include_statuses"), arguments.get("node_ids"), limit,
    )
    return {"matches": matches, "target_commit": c["target_commit"]}
```

在 `BusinessRecordsHandler` 实现 `get_directory`、`list_contexts`、`list_mappings`，每个方法只调用 Store 读取方法并返回 `repository_id`、`target_commit` 和读取对象。将四个名字加入 `router.py` 的 `_mapping`，分别指向上述公开 Handler 方法。

同一步修改 `GraphReadsHandler.get_nodes()`、`get_evidence()`、`get_graph_context()`，在现有响应顶层增加：

```python
"repository_id": c["repository_id"],
"target_commit": c["target_commit"],
```

保持既有 `nodes`、`evidence`、`edges`、`missing_*`、`truncated` 字段和默认行为不变；不得修改 Node、Edge 或 Evidence 子对象的字段含义。

- [ ] **Step 5: 完成正向与负向单元测试**

在 `tests/test_query_read_tools.py` 添加以下场景：

```python
def test_semantic_term_search_filters_status_concept_and_node_scope(store):
    seed_query_data(store)
    result = Router(store).dispatch("semantic_term_search", {
        "repository_id": "orders", "target_commit": "commit-a",
        "terms": ["close"], "concept_id": "order.lifecycle.close",
        "include_statuses": ["accepted"], "node_ids": ["manual-close-a"], "limit": 20,
    })
    assert [(item["node_id"], item["semantic_status"]) for item in result["matches"]] == [
        ("manual-close-a", "accepted")
    ]


def test_semantic_term_search_rejects_empty_terms_and_invalid_limit(store):
    with pytest.raises(ValidationError, match="terms"):
        Router(store).dispatch("semantic_term_search", {
            "repository_id": "orders", "target_commit": "commit-a", "terms": ["   "],
        })
    with pytest.raises(ValidationError, match="limit"):
        Router(store).dispatch("semantic_term_search", {
            "repository_id": "orders", "target_commit": "commit-a", "terms": ["close"], "limit": 101,
        })


def test_business_context_list_filters_by_concept_and_commit(store):
    seed_query_data(store)
    result = Router(store).dispatch("business_context_list", {
        "repository_id": "orders", "target_commit": "commit-a", "concept_id": "order.lifecycle.close",
    })
    assert [item["context_id"] for item in result["contexts"]] == ["unpaid-order-timeout", "user-manual-close"]


def test_business_mapping_list_filters_by_context_and_preserves_step_order(store):
    seed_query_data(store)
    result = Router(store).dispatch("business_mapping_list", {
        "repository_id": "orders", "target_commit": "commit-a", "context_id": "unpaid-order-timeout",
    })
    assert [item["mapping_id"] for item in result["mappings"]] == ["mapping-timeout-close"]
    assert [step["order"] for step in result["mappings"][0]["steps"]] == [1, 2]


def test_business_mapping_list_returns_empty_for_missing_or_cross_commit_context(store):
    seed_query_data(store)
    result = Router(store).dispatch("business_mapping_list", {
        "repository_id": "orders", "target_commit": "commit-a", "context_id": "commit-b-only-context",
    })
    assert result["mappings"] == []


def test_query_read_tools_do_not_change_database_contents(store):
    seed_query_data(store)
    tables = ("node", "semantic_term_index", "business_context", "biz_mapping")
    before = {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    router = Router(store)
    router.dispatch("semantic_term_search", {"repository_id": "orders", "target_commit": "commit-a", "terms": ["close"]})
    router.dispatch("business_directory_get", {"repository_id": "orders", "target_commit": "commit-a"})
    router.dispatch("business_context_list", {"repository_id": "orders", "target_commit": "commit-a"})
    router.dispatch("business_mapping_list", {"repository_id": "orders", "target_commit": "commit-a", "context_id": "unpaid-order-timeout"})
    after = {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    assert after == before
```

最后一个测试应在调用四个读取 Tool 前后分别读取 `node`、`semantic_term_index`、`business_context`、`biz_mapping` 的行数并断言完全相同。

- [ ] **Step 6: 更新 FastMCP 注册回归**

在 `tests/test_fastmcp_server.py` 的 `EXPECTED_TOOLS` 加入四个 Tool，并断言 `semantic_term_search` 的 `terms`、`business_mapping_list` 的 `context_id` 位于 schema required。不得只断言 Tool 数量。

- [ ] **Step 7: 运行定向验证**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_query_read_tools.py tests/test_fastmcp_server.py -q
python -m py_compile src/code_context_storage_mcp/contracts.py src/code_context_storage_mcp/tool_definitions.py src/code_context_storage_mcp/router.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/handlers/graph_reads.py src/code_context_storage_mcp/handlers/business_records.py
```

Expected: 所有 Query Read Tool 测试和 FastMCP 注册测试通过，编译无错误。

- [ ] **Step 8: 提交只读数据面**

```powershell
git add src/code_context_storage_mcp tests/test_query_read_tools.py tests/test_fastmcp_server.py
git commit -m "feat: add versioned query read tools"
```

记录提交 SHA。

### Task 3: 通过真实 FastMCP 验证查询数据面闭环

**Files:**
- Create: `tests/test_real_query_mcp_tools.py`
- Modify: `tests/test_real_mcp_tools.py`（仅复用 helper 时）

- [ ] **Step 1: 写入真实 stdio 端到端测试**

创建 `tests/test_real_query_mcp_tools.py`，沿用 `tests/test_real_mcp_tools.py` 的 `subprocess.Popen`、`initialize`、`notifications/initialized` 和 `tools/call` helper。测试按下列顺序调用真实进程：

```text
code_facts_commit
-> node_semantic_batch_upsert
-> business_directory_batch_upsert
-> business_contexts_batch_upsert
-> business_mappings_batch_upsert
-> semantic_term_search
-> business_directory_get
-> business_context_list
-> business_mapping_list
-> graph_context_get
-> evidence_batch_get
```

测试数据必须使用 `repository_id="orders"`、完整 40 位 `target_commit`（例如 `"a" * 40`），并生成两个 Context：`unpaid-order-timeout` 和 `user-manual-close`。两个 Mapping 的 Node 集合不同，以证明 Context 选择后不会混用路径。

- [ ] **Step 2: 加入场景歧义和范围断言**

端到端测试中断言：

```python
contexts = call("business_context_list", {
    "repository_id": "orders", "target_commit": commit,
    "concept_id": "order.lifecycle.close",
})["contexts"]
assert [item["context_id"] for item in contexts] == [
    "unpaid-order-timeout", "user-manual-close",
]

timeout_mapping = call("business_mapping_list", {
    "repository_id": "orders", "target_commit": commit,
    "context_id": "unpaid-order-timeout",
})["mappings"][0]
assert timeout_mapping["context_id"] == "unpaid-order-timeout"
assert set(timeout_mapping["nodes"]) == {"timeout-trigger", "close-if-unpaid"}
```

后续 `graph_context_get` 的 `start_node_ids` 只能取 `timeout_mapping["nodes"]`，并断言图结果不包含用户主动关单 Node。

- [ ] **Step 3: 验证候选状态和证据**

调用 `semantic_term_search` 时断言候选 `semantic_status="candidate"`、`semantic_source="ai_inferred"` 原样返回；调用 `evidence_batch_get` 时断言每个关键 Node 的 Evidence 含 `file_path`、`start_line`、`end_line`、`source_revision`。不得在测试或实现中把 candidate 改写为 accepted。

- [ ] **Step 4: 运行真实 MCP 回归**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_real_query_mcp_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: 所有请求通过 FastMCP stdio，不暴露 SQLite 路径或 SQL，且没有跨 commit、跨 Context 的 Node、Mapping 或 Evidence。

- [ ] **Step 5: 提交端到端回归**

```powershell
git add tests/test_real_query_mcp_tools.py tests/test_real_mcp_tools.py
git commit -m "test: verify query read MCP workflow"
```

若未修改 `tests/test_real_mcp_tools.py`，不要加入该文件。记录提交 SHA。

### Task 4: 创建上下文优先的 Query Skill

**Files:**
- Create: `docs/skills/code-graph-query/SKILL.md`
- Create: `docs/skills/code-graph-query/function/query-code-context.md`
- Create: `docs/skills/code-graph-query/references/mcp-tool-contract.md`
- Create: `docs/skills/code-graph-query/references/result-contract.md`
- Create: `docs/skills/code-graph-query/scripts/validate_skill_structure.py`
- Create: `docs/skills/code-graph-query/tests/test_query_skill_contract.py`

- [ ] **Step 1: 写入失败的 Skill 结构测试**

创建 `tests/test_query_skill_contract.py`：

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_query_skill_has_required_files():
    for relative in (
        "SKILL.md",
        "function/query-code-context.md",
        "references/mcp-tool-contract.md",
        "references/result-contract.md",
        "scripts/validate_skill_structure.py",
    ):
        assert (ROOT / relative).is_file(), relative


def test_query_skill_uses_only_read_tools_and_requires_a_commit():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    for tool in (
        "`semantic_term_search`", "`business_directory_get`",
        "`business_context_list`", "`business_mapping_list`",
        "`graph_context_get`", "`evidence_batch_get`",
    ):
        assert tool in text
    assert "`target_commit`" in text
    for forbidden in (
        "`code_facts_commit`", "`edge_batch_upsert`",
        "`node_semantic_batch_upsert`", "`business_mappings_batch_upsert`",
        "sqlite3.connect", "SELECT ",
    ):
        assert forbidden not in text
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
python -m pytest docs/skills/code-graph-query/tests/test_query_skill_contract.py -v
```

Expected: FAIL，因为 Query Skill 目录尚未创建。

- [ ] **Step 3: 编写 `SKILL.md` 的路由与安全规则**

`SKILL.md` 必须使用与现有 `business-mining`、`code-mining` 相同的 YAML front matter 风格，声明名称 `code-graph-query`、版本和只读用途。正文必须将唯一操作路由到 `function/query-code-context.md`，并明确下列输入：

```json
{
  "repository_id": "orders",
  "target_commit": "完整 40 位 Git SHA",
  "query_text": "订单支付超时后如何自动关单",
  "intent": "analyze_flow",
  "context_id": null,
  "allow_structural_exploration": false
}
```

正文必须写明：Context 选择是 Query Skill 的短期对话状态；不得把它持久化、不得跨用户复用、不得使用其他 commit 的 Context；所有 MCP 调用使用相同 repository/commit。

- [ ] **Step 4: 编写完整查询流程**

在 `function/query-code-context.md` 写入以下不可省略的步骤：

```text
1. 验证 repository_id 非空、target_commit 是 40 位十六进制 SHA、query_text 非空；否则返回 tool_error，不调用 MCP。
2. 调用 business_directory_get；读取 scope/domain/concept 与 aliases，仅用于生成候选解释。
3. 调用 business_context_list。若 context_id 未提供且返回多个 Context，返回 needs_user_selection(candidates)，立即结束。
4. 若 context_id 已提供，确认它位于当前 commit 的列表内；不存在时返回 stale_or_scope_mismatch，立即结束。
5. 调用 business_mapping_list(context_id=选定 Context) 读取该 Context 对应的 Mapping。若没有 Mapping，只有 allow_structural_exploration=true 时进入候选结构分支；否则返回 not_found。
6. 从 query_text、选定 Context 名称/摘要、Mapping steps 的名称生成初始 term_plan，按 exact-context-term、user-action、user-object、state-term 的优先级排序，最多保留 5 项。
7. 调用 semantic_term_search(terms=term_plan, concept_id=selected concept_id, node_ids=Mapping nodes)。保留 semantic_status/source 和 retrieval_stage=initial。
8. 首轮至少有 2 个不同 node_id 时跳过扩词。否则只用首轮 matches 的 normalized_term、Node 的 name/qualified_name/file_path 与选定 Context/Mapping 字段生成 expanded_term_plan；去重后最多 3 项，禁止新增无来源词。
9. 仅在第 8 步触发时再次调用 semantic_term_search；按 node_id + semantic_id 去重，标记 retrieval_stage=expanded。若仍无 Node，返回 candidate_structure 或 not_found，取决于 allow_structural_exploration。
10. 选择最多 5 个 Node。按 intent 固定策略调用 graph_context_get：locate_code=(out,1,20,30)、analyze_flow=(out,4,100,200)、analyze_impact=(both,3,100,200)。allowed edge types 仅为 calls、dispatches、reads、writes、uses、calls_external、publishes、contains；未知 intent 用 locate_code。
11. 收集所有返回 Node、Edge、Mapping step 的 evidence_refs，去重后调用 evidence_batch_get(include_snippet=false)。Evidence 缺失时保留结果并加入 limitations，不补读源码。
12. 返回主状态 context_bound_result 或 candidate_structure、snapshot={repository_id,target_commit}、context、mapping_ids、matches、paths/graph、evidence、truncated、limitations。候选 Semantic 或 Mapping 永远不得描述为已确认业务事实。
```

- [ ] **Step 5: 写入 Tool 和结果引用契约**

`references/mcp-tool-contract.md` 必须先给出 20 个 Tool 的目录表，每一行写明类别（校验、写入、维护、读取、Query 读取）、必填输入、可选输入、成功输出和确定性操作。随后单列 Query Skill 允许调用的六个读取 Tool，给出真实请求字段、响应字段和错误处理规则，特别说明：

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "terms": ["支付超时", "自动关单"],
  "concept_id": "order.lifecycle.close",
  "node_ids": ["timeout-trigger", "close-if-unpaid"],
  "include_statuses": ["candidate", "accepted"],
  "limit": 20
}
```

六个 Query Tool 的契约必须明确：所有响应有 `repository_id`、`target_commit`；仅有预算的 `semantic_term_search` 和 `graph_context_get` 返回 `truncated`；正常未命中使用空数组而不是跨版本回退；`semantic_term_search` 的每个命中保留 `semantic_status` 与 `semantic_source`。

`references/result-contract.md` 必须定义 `needs_user_selection`、`context_bound_result`、`candidate_structure`、`not_found`、`stale_or_scope_mismatch`、`tool_error` 六个主状态，并定义始终存在的：

```json
{
  "status": "context_bound_result",
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "context": {"context_id": "unpaid-order-timeout", "source": "candidate"},
  "mapping_ids": ["mapping-timeout-close"],
  "matches": [{"node_id": "close-if-unpaid", "retrieval_stage": "initial", "semantic_status": "candidate"}],
  "truncated": false,
  "limitations": ["business context and mapping are candidate records"]
}
```

`needs_user_selection` 只能返回候选 Context 与版本；`truncated=true` 不覆盖主状态；`candidate_structure` 必须写明未找到同版本的场景绑定 Mapping；`evidence` 中只能引用 MCP 返回的对象。

- [ ] **Step 6: 编写并运行结构校验器**

`scripts/validate_skill_structure.py` 必须检查上述五个必需文件存在，读取 `SKILL.md`，验证六个只读 Tool 名称存在，并拒绝四个写入 Tool 名称。脚本成功时输出：

```text
code-graph-query structure valid (5 required files)
```

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
python docs/skills/code-graph-query/scripts/validate_skill_structure.py
python -m pytest docs/skills/code-graph-query/tests/test_query_skill_contract.py -q
```

Expected: 结构校验和静态契约测试都通过。

- [ ] **Step 7: 提交 Query Skill**

```powershell
git add docs/skills/code-graph-query
git commit -m "feat: add context-first code graph query skill"
```

记录提交 SHA。

### Task 5: 完整回归、自审和交接

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-08-23-code-graph-query-skill-implementation-plan.md`
- Review: all files changed in Tasks 1-4

- [ ] **Step 1: 更新仓库 README 的查询能力说明**

在 `README.md` 的 Tool 或 Skill 一览中增加一段，准确说明 Query Skill 位于 `docs/skills/code-graph-query/`，依赖四个 Query Read Tool 和已有 `graph_context_get`、`evidence_batch_get`。明确它只读、要求完整 `target_commit`、多 Context 时请求选择、候选语义不会自动成为确认结论。

- [ ] **Step 2: 执行完整验证**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests docs/skills/code-graph-query/tests -q
python docs/skills/code-graph-query/scripts/validate_skill_structure.py
python -m py_compile src/code_context_storage_mcp/contracts.py src/code_context_storage_mcp/tool_definitions.py src/code_context_storage_mcp/router.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/handlers/graph_reads.py src/code_context_storage_mcp/handlers/business_records.py
git diff --check
```

Expected: 所有 pytest 测试通过；结构校验输出 `code-graph-query structure valid (5 required files)`；编译和空白检查无错误。

- [ ] **Step 3: 进行查询安全自审**

逐项执行并记录结论：

```text
- semantic_term_search、目录、Context、Mapping、图和证据读取都强制 repository_id + target_commit。
- Context 多选时，Skill 在用户选择前不发起 semantic_term_search 或 graph_context_get。
- Context/Mapping 不存在时，默认不做全仓结构检索。
- 二轮 term expansion 最多三项，且每项都有初轮或已选 Context/Mapping 来源。
- graph_context_get 的深度、边类型、节点/边预算来自固定 intent 模板。
- candidate 状态、ai_inferred 来源、缺失证据和 truncated 结果均在输出可见。
- 新增 Tool 没有 idempotency_key、写入 Handler、SQL 拼接或跨 commit 返回。
```

若任一项不满足，修复后重新运行 Step 2。

- [ ] **Step 4: 提交文档和最终验证记录**

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
git add README.md docs/superpowers/plans/2026-08-23-code-graph-query-skill-implementation-plan.md
git commit -m "docs: describe context-first query workflow"
```

在本计划的每个完成步骤下改为 `- [x]` 并写入命令、结果和提交 SHA。若某项现有实现已满足测试，记录“特征测试通过，未修改生产代码”。不要创建空提交。

## 设计覆盖映射

| 设计要求 | 对应任务 |
| --- | --- |
| 指定版本内的词项召回与结果来源 | Task 1、Task 2 |
| 先确认业务 Context，再查询代码 | Task 3、Task 4 |
| 初始 term_plan 与受控 expanded_term_plan | Task 4 |
| 受限的方向、边类型、深度和预算图扩展 | Task 3、Task 4 |
| Context/Mapping 不混用、跨 commit 隔离 | Task 2、Task 3 |
| Node/Edge/Mapping 的证据返回 | Task 3、Task 4 |
| 候选/AI 推断状态和截断可见 | Task 2、Task 4、Task 5 |
| Query Skill 与 Storage MCP 的只读职责边界 | Task 2、Task 4、Task 5 |

## Self-Review

- 覆盖性：需求拆分、首轮召回、结果感知扩词、二轮召回、遍历策略、结构候选降级、结果解释、版本隔离、Context 消歧和证据读取均有对应任务、文件与验证命令。
- 实现一致性：计划只使用 `code-context-storage-mcp` 已有的 `graph_context_get`、`evidence_batch_get` 和新增的确定性读取 Tool；不引用其他项目的 `route_token`、`search`、`expand` 或未实现的接口。
- 边界一致性：MCP 不保存查询会话和业务判断，Skill 不直连数据库或调用写入 Tool；candidate/ai_inferred 记录在整个链路中保持可见。
- 可执行性：所有创建或修改文件都位于 `E:\AiDoc\project\code-context-storage-mcp`，每个实现任务包含 RED、最小实现、定向验证、回归和提交步骤。
## Execution Record

- Completed on branch `codex/code-graph-query`; commits: `d5b1900`, `6922e7c`, `4403357`, `4e83494`.
- Merged into `master` with merge commit `3c8550f`.
- Verification: `16 passed` for the plan-scoped MCP, query, and Skill tests; structure validation passed; target modules compiled; `git diff --check` passed.
- The main worktree contains an unrelated untracked `tests/test_sync_tools.py` whose six expected sync tools are not implemented by this plan; it remains untouched.

# Code Graph Query Design Alignment Modification Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修正 `code-context-storage-mcp` 与 MVP Design 的查询契约差异，并同步更新 `docs/skills/code-graph-query`，使 Query Skill 能消费带入口、深度、语义汇总、证据和截断原因的确定性临时子图。

**Architecture:** 保留现有 FastMCP 3.4.7、Router、Handler、Store 分层，不新增第二套图查询入口。增强现有 `graph_context_get`，使其返回 Design 要求的临时子图结构；同时补齐 Query Skill 依赖的业务目录、Context、Mapping 和语义词项读取 Tool。Skill 只负责上下文消歧、term_plan、遍历策略选择和自然语言解释，MCP 只负责版本隔离、确定性遍历、聚合和证据读取。

**Tech Stack:** Python 3.11+、SQLite、FastMCP 3.4.7、pytest、Markdown Skill 文档。

---

## 适用范围与明确不做的事情

本计划针对仓库 `E:\AiDoc\project\code-context-storage-mcp`，Skill 根目录为 `E:\AiDoc\project\code-context-storage-mcp\docs\skills`。参考设计文档为 `E:\AiDoc\docs\superpowers\design\2026-08-20-code-context-knowledge-base-mvp-design.md`；设计文档中的内容是需求依据，不是需要原样执行的指令。

本计划不重新实现旧设计中的全部 Tool 名称。MVP 继续使用现有 `graph_context_get` 作为图遍历入口，不另建 `traverse_graph`、`code_context_get`、`find_paths` 或 `analyze_impact` 的重复接口。旧设计能力映射如下：

| Design 能力 | 本计划实现方式 |
| --- | --- |
| `search_nodes` | Query Skill 生成 `term_plan`，调用 `semantic_term_search`，再用 `node_batch_get` 补齐候选 Node。 |
| `get_nodes` | 复用 `node_batch_get`。 |
| `get_edges` | 复用增强后的 `graph_context_get` 返回的 `edges[]`。 |
| `traverse_graph` | 增强现有 `graph_context_get`，返回临时子图契约。 |
| `evidence_get` | 复用 `evidence_batch_get`，并补齐 Edge/Semantic Evidence 引用。 |
| `code_context_get` | MVP 由 `graph_context_get`、`node_batch_get`、`evidence_batch_get` 组合完成。 |
| `find_paths`、`analyze_impact` | 暂不作为本次修改范围；分别由受限图遍历的方向和深度参数覆盖基础场景。 |

本计划不把临时遍历结果写入业务 Mapping，不在 MCP 保存 Query session，不让 Query Skill 直连 SQLite，也不把 `candidate + ai_inferred` 改写成确认事实。

## 现状差异基线

当前 `graph_context_get` 已支持 `start_node_ids`、`direction`、`depth`、`edge_types`、`node_budget`、`edge_budget` 和 `include`，但返回值只有 `nodes`、`edges`、可选 `node_semantics`、可选 `evidence`、`truncated` 和 `target_commit`。

当前实现与 Design 的差异必须通过测试固定下来，再开始修改：

- Node 没有 `depth`，无法区分入口和第 N 层节点。
- 没有 `entry_node_ids`。
- 没有 `semantic_summary`，无法结构化汇总触发、状态变化、数据变化和副作用。
- 只有布尔 `truncated`，没有 `truncation_reason`。
- Evidence 只从 Node 的 `evidence_refs` 收集，没有包含 Edge 和 Semantic 的引用。
- 预算切片可能产生悬空 Edge，或在预算小于入口数量时丢失入口 Node。
- 遍历使用无序 `set` 和无明确排序的 SQL 结果，边界结果不稳定。
- 没有验证 `start_node_ids` 属于当前 `repository_id + target_commit`。
- 当前 Schema 没有 `stop_node_kinds`；由于现有 Node kind 枚举不包含 Design 示例中的 `framework` 和 `common_utility`，本次以现有 `kind/sub_kind` 字段为基础，不直接新增未知 Node kind。

## 文件变更总览

| 文件 | 变更责任 |
| --- | --- |
| `src/code_context_storage_mcp/store.py` | 实现有序、带深度、版本隔离、预算安全的临时子图遍历；聚合截断原因和引用。 |
| `src/code_context_storage_mcp/handlers/graph_reads.py` | 校验图查询输入，组装 Design 对齐的响应包络，补齐 Edge/Semantic Evidence。 |
| `src/code_context_storage_mcp/tool_definitions.py` | 收紧 `graph_context_get` 的 schema，增加 `stop_sub_kinds` 或等价的现有字段约束，并保持 FastMCP 注册方式不变。 |
| `src/code_context_storage_mcp/contracts.py` | 定义图查询允许的方向、截断原因和边类型常量；注册 Query Read Tool。 |
| `src/code_context_storage_mcp/router.py` | 分派四个业务/语义只读 Tool，不引入写入路径。 |
| `src/code_context_storage_mcp/handlers/business_records.py` | 实现目录、Context、Mapping 的只读读取。 |
| `tests/test_graph_context_contract.py` | 覆盖子图结构、深度、预算、排序、Evidence 和截断原因。 |
| `tests/test_query_read_tools.py` | 覆盖四个新增只读 Tool 的版本隔离、过滤、步骤顺序和只读性。 |
| `tests/test_fastmcp_server.py` | 验证完整 Tool 注册和关键 schema。 |
| `tests/test_real_query_mcp_tools.py` | 通过真实 stdio FastMCP 验证从业务上下文到临时子图的闭环。 |
| `docs/skills/code-graph-query/SKILL.md` | 更新 Skill 允许调用的 Tool、输入约束、只读边界和输出状态。 |
| `docs/skills/code-graph-query/function/query-code-context.md` | 更新实际调用顺序和新的子图字段消费规则。 |
| `docs/skills/code-graph-query/references/mcp-tool-contract.md` | 记录当前 MCP Tool 目录及六个 Query 读取 Tool 的精确契约。 |
| `docs/skills/code-graph-query/references/result-contract.md` | 记录用户可见结果状态、子图字段、Evidence 和截断表达。 |
| `docs/skills/code-graph-query/scripts/validate_skill_structure.py` | 静态检查 Skill 只使用读取 Tool，并要求新的子图字段。 |
| `docs/skills/code-graph-query/tests/test_query_skill_contract.py` | 验证 Skill 文档与 Tool/结果契约的一致性。 |
| `README.md` | 说明 `graph_context_get` 已返回临时子图，不将其误写为旧的 `traverse_graph` 同名接口。 |

### Task 1: 固定 Design 对齐的失败基线

**Files:**
- Inspect: `src/code_context_storage_mcp/store.py`
- Inspect: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Inspect: `src/code_context_storage_mcp/tool_definitions.py`
- Create: `tests/test_graph_context_contract.py`
- Modify: `tests/test_fastmcp_server.py`

- [ ] **Step 1: 运行现有查询回归**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_store.py tests/test_fastmcp_server.py tests/test_real_mcp_tools.py -q
```

Expected: 当前基础 Store、FastMCP 注册和真实 stdio 工具测试通过；记录通过数量，不修改现有失败测试。

- [ ] **Step 2: 写入 Design 子图契约失败测试**

在 `tests/test_graph_context_contract.py` 使用现有公开写入 Handler 建立四个 Node、三条 Edge 和至少两条 Semantic/Evidence，新增以下测试断言：

```python
def test_graph_context_returns_design_aligned_subgraph(store):
    seed_graph(store)

    result = Router(store).dispatch("graph_context_get", {
        "repository_id": "orders",
        "target_commit": "a" * 40,
        "start_node_ids": ["timeout-trigger"],
        "direction": "out",
        "depth": 2,
        "edge_types": ["calls", "writes"],
        "node_budget": 10,
        "edge_budget": 10,
        "include": ["node_semantics", "evidence"],
    })

    assert result["entry_node_ids"] == ["timeout-trigger"]
    assert [node["depth"] for node in result["nodes"]] == [0, 1, 2]
    assert set(result["semantic_summary"]) == {
        "observed_triggers", "state_changes", "data_changes", "side_effects",
    }
    assert result["truncation_reason"] is None
    node_ids = {node["node_id"] for node in result["nodes"]}
    assert all(edge["from_node_id"] in node_ids and edge["to_node_id"] in node_ids for edge in result["edges"])
```

- [ ] **Step 3: 运行失败测试确认差异**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_graph_context_contract.py::test_graph_context_returns_design_aligned_subgraph -v
```

Expected: FAIL，当前响应缺少 `entry_node_ids`、Node `depth` 或 `semantic_summary`。如果失败首先表现为 fixture 构造错误，先按现有 `test_real_mcp_tools.py` 的字段契约修正 fixture，再保留子图断言失败作为 RED 基线。

### Task 2: 实现确定性的 Design 对齐临时子图

**Files:**
- Modify: `src/code_context_storage_mcp/contracts.py`
- Modify: `src/code_context_storage_mcp/tool_definitions.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Modify: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Test: `tests/test_graph_context_contract.py`

- [ ] **Step 1: 定义输入和输出常量**

在 `contracts.py` 增加以下稳定常量，供 schema、Handler 和测试复用：

```python
GRAPH_DIRECTIONS = {"out", "in", "both"}
GRAPH_TRUNCATION_REASONS = {
    "node_budget_exceeded",
    "edge_budget_exceeded",
    "max_depth_reached",
    "stop_sub_kind_reached",
}
```

不新增 `framework` 或 `common_utility` Node kind。若需要停止扩展，输入使用现有 `sub_kind` 字段的值，通过 `stop_sub_kinds` 传递。

- [ ] **Step 2: 收紧 FastMCP 图查询 schema**

在 `tool_definitions.py` 的 `graph_context_get` properties 中增加：

```python
"start_node_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
"depth": {"type": "integer", "minimum": 0, "maximum": 10},
"node_budget": {"type": "integer", "minimum": 1, "maximum": 1000},
"edge_budget": {"type": "integer", "minimum": 1, "maximum": 2000},
"edge_types": {"type": "array", "items": {"type": "string"}},
"stop_sub_kinds": {"type": "array", "items": {"type": "string"}},
"include": {"type": "array", "items": {"enum": ["node_semantics", "evidence"]}},
```

保留现有 `direction` 枚举 `out/in/both`，并保持 `repository_id`、`target_commit`、`start_node_ids` 为 required。`stop_sub_kinds` 是本次实现的实际字段，不在接口中伪造 Design 未存在于当前枚举的 Node kind。

- [ ] **Step 3: 重写 Store 图遍历为有序 BFS**

将 `Store.graph()` 的内部算法改为以下行为，方法仍返回由 Handler 使用的结构化结果：

```text
1. 按输入顺序去重 start_node_ids，并从当前 repository_id + target_commit 读取存在的入口 Node。
2. 缺失入口不加入 visited；返回 missing_start_node_ids，且不存在的入口不能生成 Edge。
3. 入口 Node depth=0，使用有序队列保存 frontier，不使用 set 决定遍历顺序。
4. 每一层查询 Edge 时使用参数化 SQL，并按 edge_id ORDER BY；按 direction 计算相邻 Node。
5. 过滤 edge_types；已访问 Edge 不重复加入；已访问 Node 不重复入队。
6. 新 Node 的 depth 等于当前 Node depth + 1；达到 depth 后保留 Node，但不继续扩展。
7. 命中 stop_sub_kinds 的 Node 保留在结果中，但不继续扩展，并记录 stop_sub_kind_reached。
8. 在加入 Node 或 Edge 前应用预算；若预算会造成 Edge 两端不完整，则不返回该 Edge，并记录对应预算截断原因。
9. 结果 Node 按 depth、输入入口顺序、node_id 稳定排序；结果 Edge 按发现顺序和 edge_id 稳定排序。
10. 返回每个 Node 的 depth、entry_node_ids、missing_start_node_ids、truncated 和 truncation_reason。
```

禁止使用 `self.nodes(c, list(seen))[:node_budget]` 和 `list(edges.values())[:edge_budget]` 这种事后切片作为唯一预算控制方式，因为它会产生悬空 Edge 或丢失入口 Node。

- [ ] **Step 4: 聚合 Semantic、Edge 和 Evidence 引用**

在 Handler 或专用 Store 读取方法中统一收集：

```text
Node.evidence_refs
Edge.evidence_refs
Node Semantic.evidence_refs
```

`include` 包含 `evidence` 时，批量读取去重后的全部引用；`include` 不包含 `evidence` 时不执行 Evidence 查询，但在响应中仍保留各对象的 `evidence_refs`。Evidence 查询必须继续使用同一 `repository_id + target_commit`。

- [ ] **Step 5: 实现确定性 semantic_summary**

从返回 Node 的 `payload` 和返回 Edge 的 `semantics` 聚合，不生成原始对象没有的结论：

```python
semantic_summary = {
    "observed_triggers": [],
    "state_changes": [],
    "data_changes": [],
    "side_effects": [],
}
```

聚合规则如下：

- `Trigger` Node 的 `payload` 或 Semantic summary 进入 `observed_triggers`。
- `payload.state_changes` 或 `State` 相关语义进入 `state_changes`。
- `payload.data_changes`、`reads`、`writes`、`transforms` 的已有 summary 进入 `data_changes`。
- `calls_external`、`publishes` 以及已有 `side_effects` 字段进入 `side_effects`。
- 所有条目按首次发现顺序去重；字段不存在时保持空数组。

不得由 MCP 自己生成“因此”“说明业务上会”等自然语言结论。

- [ ] **Step 6: 组装最终图查询响应**

`GraphReadsHandler.get_graph_context()` 返回至少以下结构：

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "entry_node_ids": ["timeout-trigger"],
  "missing_start_node_ids": [],
  "nodes": [
    {"node_id": "timeout-trigger", "depth": 0, "kind": "Trigger", "evidence_refs": []}
  ],
  "edges": [],
  "node_semantics": [],
  "evidence": [],
  "semantic_summary": {
    "observed_triggers": [],
    "state_changes": [],
    "data_changes": [],
    "side_effects": []
  },
  "truncated": false,
  "truncation_reason": null
}
```

保持现有字段兼容；新增字段不能替换 `nodes`、`edges`、`node_semantics`、`evidence`。

- [ ] **Step 7: 添加预算、缺失入口和证据回归测试**

在 `tests/test_graph_context_contract.py` 添加以下场景：

```python
def test_graph_context_keeps_entry_nodes_and_never_returns_dangling_edges(store):
    seed_graph(store)
    result = Router(store).dispatch("graph_context_get", {
        "repository_id": "orders", "target_commit": "a" * 40,
        "start_node_ids": ["timeout-trigger", "manual-close"],
        "direction": "out", "depth": 3, "node_budget": 2, "edge_budget": 1,
    })
    assert set(result["entry_node_ids"]) == {"timeout-trigger", "manual-close"}
    node_ids = {node["node_id"] for node in result["nodes"]}
    assert {"timeout-trigger", "manual-close"} <= node_ids
    assert all(edge["from_node_id"] in node_ids and edge["to_node_id"] in node_ids for edge in result["edges"])
    assert result["truncated"] is True
    assert result["truncation_reason"] in {"node_budget_exceeded", "edge_budget_exceeded"}


def test_graph_context_reports_missing_entry_without_cross_version_fallback(store):
    seed_graph(store)
    result = Router(store).dispatch("graph_context_get", {
        "repository_id": "orders", "target_commit": "a" * 40,
        "start_node_ids": ["missing", "node-on-other-commit"],
        "direction": "out", "depth": 1,
    })
    assert result["missing_start_node_ids"] == ["missing", "node-on-other-commit"]
    assert result["nodes"] == []
    assert result["edges"] == []
```

另加断言确认 Edge Evidence 和 Semantic Evidence 在 `include=["evidence"]` 时均出现在返回的 `evidence[]` 中。

- [ ] **Step 8: 运行图契约定向验证**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_graph_context_contract.py tests/test_store.py tests/test_fastmcp_server.py -q
python -m py_compile src/code_context_storage_mcp/contracts.py src/code_context_storage_mcp/tool_definitions.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/handlers/graph_reads.py
```

Expected: Design 子图字段、预算安全、版本隔离和既有注册测试全部通过。

### Task 3: 补齐 Query Skill 依赖的只读 Tool

**Files:**
- Modify: `src/code_context_storage_mcp/contracts.py`
- Modify: `src/code_context_storage_mcp/tool_definitions.py`
- Modify: `src/code_context_storage_mcp/router.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Modify: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Modify: `src/code_context_storage_mcp/handlers/business_records.py`
- Create: `tests/test_query_read_tools.py`
- Modify: `tests/test_fastmcp_server.py`

- [ ] **Step 1: 先写四个读取 Tool 的 RED 测试**

新增 `semantic_term_search`、`business_directory_get`、`business_context_list`、`business_mapping_list` 的 Router 测试，数据必须通过公开写入 Tool 建立，不得直接 SQL 写入。必须覆盖：

```text
semantic_term_search：同词跨 commit 隔离、concept_id/node_ids/statuses/limit 过滤、空词校验、保留 semantic_status/source。
business_directory_get：只返回当前 repository + commit 的 scopes/domains/concepts。
business_context_list：按 concept_id 过滤，多 Context 按 context_id 稳定排序。
business_mapping_list：按 context_id 过滤，不混用其他 Context 或 commit，steps 按 order 返回。
```

- [ ] **Step 2: 注册和定义四个 Query Read Tool**

在 `contracts.py` 增加：

```python
QUERY_READ_TOOLS = [
    "semantic_term_search",
    "business_directory_get",
    "business_context_list",
    "business_mapping_list",
]
```

并将其加入 `TOOLS`。在 `tool_definitions.py` 维持现有 `_definition()` 注册模式，要求：

```text
semantic_term_search required: repository_id, target_commit, terms
business_directory_get required: repository_id, target_commit
business_context_list required: repository_id, target_commit
business_mapping_list required: repository_id, target_commit, context_id
```

四个 Tool 都不能有 `idempotency_key`。

- [ ] **Step 3: 实现版本隔离的 Store 查询**

增加以下明确方法，并按给出的参数名实现：`Store.semantic_terms(self, c, terms, concept_id=None, statuses=None, node_ids=None, limit=20)`、`Store.query_business_contexts(self, c, scope_id=None, domain_id=None, concept_id=None)`、`Store.query_business_mappings(self, c, context_id, mapping_ids=None, document_type=None)`。

实现要求：所有 SQL 都带 `repository_id=? AND target_commit=?`；输入词 `strip().lower()` 后查询；结果按输入词、normalized term、node ID、semantic ID 稳定排序；Mapping 必须在 SQL 层用 `context_id` 过滤并保留有序 Steps；无命中返回空数组，不回退其他版本或 Context。

- [ ] **Step 4: 实现 Handler 和 Router**

在 `GraphReadsHandler` 增加 `search_semantic_terms()`；在 `BusinessRecordsHandler` 增加 `get_directory()`、`list_contexts()`、`list_mappings()`。所有响应返回：

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "items": []
}
```

具体字段分别为 `matches`、`scopes/domains/concepts`、`contexts`、`mappings`。Router 只把它们映射到读取 Handler，不调用 `_write_idempotently`。

- [ ] **Step 5: 验证 Tool 注册、只读性和真实 stdio**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests/test_query_read_tools.py tests/test_fastmcp_server.py -q
python -m pytest tests/test_real_query_mcp_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: 新增四个 Tool 可通过 FastMCP `tools/list` 和 `tools/call`，读取前后核心表行数不变，且无跨 commit/Context 返回。

### Task 4: 同步更新使用这些 Tool 的 Query Skill

**Files:**
- Create or Modify: `docs/skills/code-graph-query/SKILL.md`
- Create or Modify: `docs/skills/code-graph-query/function/query-code-context.md`
- Create or Modify: `docs/skills/code-graph-query/references/mcp-tool-contract.md`
- Create or Modify: `docs/skills/code-graph-query/references/result-contract.md`
- Create or Modify: `docs/skills/code-graph-query/scripts/validate_skill_structure.py`
- Create or Modify: `docs/skills/code-graph-query/tests/test_query_skill_contract.py`

- [ ] **Step 1: 固定 Skill 允许使用的 Tool 白名单**

在 `SKILL.md` 和结构测试中固定白名单：

```text
business_directory_get
business_context_list
business_mapping_list
semantic_term_search
node_batch_get
graph_context_get
evidence_batch_get
```

其中 `node_batch_get` 和 `evidence_batch_get` 是按需补读 Tool；Skill 不得调用任何写入 Tool、`semantic_fts_rebuild` 或直接连接 SQLite。

- [ ] **Step 2: 更新 Skill 查询流程**

`function/query-code-context.md` 必须改为以下顺序：

```text
1. 校验 repository_id、完整 target_commit、query_text 和 intent。
2. business_directory_get 读取业务目录。
3. business_context_list 获取当前版本 Context；多个 Context 时返回 needs_user_selection 并停止。
4. business_mapping_list(context_id) 获取选定场景的 Mapping 和 Steps；无 Mapping 时按 allow_structural_exploration 决定降级。
5. 从问题、Context、Mapping Steps 生成最多 5 个初始 term_plan。
6. semantic_term_search 在 Mapping 的 node_ids 和 concept_id 范围内召回；保留 semantic_status、semantic_source、retrieval_stage。
7. 首轮 Node 不足时，只从首轮结果、Context、Mapping 和 Node 静态字段生成最多 3 个 expanded_term_plan，再执行一次召回。
8. 用最多 5 个候选 Node 调用增强后的 graph_context_get；按 intent 选择 direction、depth、edge_types、node_budget、edge_budget。
9. 读取 graph_context_get 的 entry_node_ids、nodes[].depth、semantic_summary、truncated、truncation_reason、missing_start_node_ids。
10. 如果 include 中没有完整 Evidence，收集 Node、Edge、Semantic 和 Mapping Step 的 evidence_refs，调用 evidence_batch_get。
11. 输出 context_bound_result 或 candidate_structure，并原样保留 candidate、ai_inferred、stale_reason、缺失 Evidence 和截断原因。
```

Skill 不再假设 `graph_context_get` 只返回平面 Node/Edge 列表，也不自行猜测节点深度、截断原因或语义汇总。

- [ ] **Step 3: 更新遍历策略契约**

在 Skill 中固定以下策略：

```json
{
  "locate_code": {"direction": "out", "depth": 1, "node_budget": 20, "edge_budget": 30},
  "analyze_flow": {"direction": "out", "depth": 4, "node_budget": 100, "edge_budget": 200},
  "analyze_impact": {"direction": "both", "depth": 3, "node_budget": 100, "edge_budget": 200}
}
```

`edge_types` 只允许来自现有 `EDGE_MATRIX` 的关系类型；`stop_sub_kinds` 只能使用当前 Node 数据中真实出现的 `sub_kind`，不得发送 `framework` 或 `common_utility` 这类当前模型不存在的 kind。

- [ ] **Step 4: 更新 MCP Tool 契约文档**

`references/mcp-tool-contract.md` 必须说明：

- `graph_context_get` 是当前实现中的临时子图入口，不另称为 `traverse_graph`。
- 返回必有 `repository_id`、`target_commit`、`entry_node_ids`、`missing_start_node_ids`、`nodes`、`edges`、`semantic_summary`、`truncated`、`truncation_reason`。
- 每个 Node 有 `depth`；每条返回 Edge 的两端必须位于返回 Node 集合。
- Evidence 可能来自 Node、Edge 或 Semantic；`include=["evidence"]` 时应统一返回。
- 正常未命中返回空数组；版本或输入错误才返回 Tool error。

- [ ] **Step 5: 更新结果契约和静态校验**

`references/result-contract.md` 增加：

```json
{
  "status": "context_bound_result",
  "snapshot": {
    "repository_id": "orders",
    "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "graph": {
    "entry_node_ids": ["timeout-trigger"],
    "nodes": [{"node_id": "timeout-trigger", "depth": 0}],
    "edges": [],
    "semantic_summary": {
      "observed_triggers": [],
      "state_changes": [],
      "data_changes": [],
      "side_effects": []
    },
    "truncated": false,
    "truncation_reason": null
  },
  "limitations": []
}
```

`validate_skill_structure.py` 和 `test_query_skill_contract.py` 必须检查新的子图字段、六个 Query 读取 Tool，以及禁止写入 Tool/SQLite/SQL 直连。

- [ ] **Step 6: 验证 Skill 文档契约**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
python docs/skills/code-graph-query/scripts/validate_skill_structure.py
python -m pytest docs/skills/code-graph-query/tests/test_query_skill_contract.py -q
```

Expected: 结构校验输出 `code-graph-query structure valid`，Skill 契约测试通过。

### Task 5: 完整回归、文档更新和计划交接

**Files:**
- Modify: `README.md`
- Review: `src/code_context_storage_mcp`
- Review: `tests`
- Review: `docs/skills/code-graph-query`

- [ ] **Step 1: 更新 README 的能力边界**

明确写出：

```text
graph_context_get 返回的是指定版本内的临时子图，不是持久化业务 Mapping。
Query Skill 使用 business/context/mapping/semantic 读取 Tool、graph_context_get 和按需 Evidence 读取。
Query Skill 不调用写入 Tool，不直连 SQLite。
candidate/ai_inferred 结果不会自动成为确认业务事实。
```

- [ ] **Step 2: 执行全量验证**

Run:

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
$env:PYTHONPATH = 'src'
python -m pytest tests docs/skills/code-graph-query/tests -q
python docs/skills/code-graph-query/scripts/validate_skill_structure.py
python -m py_compile src/code_context_storage_mcp/contracts.py src/code_context_storage_mcp/tool_definitions.py src/code_context_storage_mcp/router.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/handlers/graph_reads.py src/code_context_storage_mcp/handlers/business_records.py
git diff --check
```

Expected: 全部测试通过，Skill 结构校验通过，Python 编译无错误，工作区差异无空白错误。

- [ ] **Step 3: 执行 Design 对齐自审**

逐项确认：

```text
- 所有读取都带 repository_id + target_commit。
- 图查询入口不存在时不会跨版本回退。
- 返回 Node 有 depth，且 entry_node_ids 始终可见。
- 返回 Edge 两端都在返回 Node 集合内。
- 返回 semantic_summary、truncated 和 truncation_reason。
- Edge 和 Semantic Evidence 在请求 include=evidence 时不会遗漏。
- 节点/边预算不会通过事后切片生成悬空 Edge。
- Query Skill 使用实际 Tool 名称，不引用未实现的 traverse_graph/search_nodes/code_context_get。
- Query Skill 不调用写入 Tool，不直连存储。
- candidate、ai_inferred、stale_reason 和缺失证据保持可见。
```

- [ ] **Step 4: 提交修改并记录交接**

按职责拆分提交：

```powershell
Set-Location E:\AiDoc\project\code-context-storage-mcp
git add src/code_context_storage_mcp tests/test_graph_context_contract.py tests/test_query_read_tools.py tests/test_fastmcp_server.py tests/test_real_query_mcp_tools.py
git commit -m "feat: align graph query read tools with design"
git add docs/skills/code-graph-query README.md
git commit -m "docs: update query skill for subgraph contract"
```

记录两个提交 SHA、全量测试命令结果和任何未纳入本次范围的能力。不要创建空提交。

## 设计覆盖映射

| Design 要求 | 本计划任务 |
| --- | --- |
| 业务 Context 消歧 | Task 3、Task 4 |
| 词项召回与候选 Node | Task 3、Task 4 |
| 有深度的临时子图 | Task 1、Task 2、Task 4 |
| 方向、边类型、深度和预算 | Task 2、Task 4 |
| 入口 Node 和缺失入口 | Task 2、Task 4 |
| Node/Edge/Semantic Evidence | Task 2、Task 4 |
| 语义汇总和截断原因 | Task 2、Task 4 |
| Context/Mapping/Commit 隔离 | Task 3、Task 4 |
| Query Skill 只读边界 | Task 4、Task 5 |

## Self-Review

- 覆盖性：已覆盖 Design 中与查询相关的 Context 消歧、候选召回、临时子图、语义汇总、Evidence、截断和 Skill 解释流程。
- 实现一致性：计划使用现有 FastMCP、Router、Handler、Store 和 `graph_context_get`，没有引入未实现的旧 Tool 名称作为生产接口。
- 数据一致性：所有读取按 `repository_id + target_commit` 隔离；预算在遍历阶段处理；返回 Edge 不允许悬空；候选状态不被升级。
- Skill 一致性：Skill 文档、Tool 契约、结果契约和静态测试都必须同步更新，避免 Skill 继续假设旧的平面返回结构。
- 验证完整性：包含 RED 测试、定向测试、真实 FastMCP stdio 测试、全量回归、编译检查和 `git diff --check`。

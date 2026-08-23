# Storage MCP Layered Refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Storage MCP 重构为“协议层、工具定义层、路由与领域 Handler、服务层、SQLite Store”分层结构，并修复倒排索引、提交隔离、幂等性和 JSON-RPC 错误协议缺陷。

**Architecture:** 保持现有 MCP Tool 名称、请求字段、响应业务字段、SQLite 数据库和 Mining Skill 的调用方式不变。`server.py` 只处理 JSON-RPC stdio 生命周期；工具定义由静态注册表提供；路由器按领域调用 Handler；Handler 负责请求编排；`Store` 仅执行持久化；语义倒排和幂等键由独立服务保证版本和请求边界。

**Tech Stack:** Python 3.11、标准库 `sqlite3`、JSON-RPC 2.0 over stdio、pytest、SQLite migrations。

---

## Scope and Compatibility Rules

- 公开 Tool 名称保持不变：`code_facts_validate`、`code_facts_commit`、`edge_validate`、`edge_batch_upsert`、`node_semantic_validate`、`node_semantic_batch_upsert`、`semantic_fts_rebuild`、`node_batch_get`、`evidence_batch_get`、`graph_context_get`，以及全部 `business_*` Tool。
- 现有 Skill 仍以 `tools/call` 调用 MCP，不能导入或调用 SQLite Store。
- 所有读取都必须以 `(repository_id, target_commit)` 为范围；不可由 `node_id` 反推任意提交。
- Node、Edge、Evidence、Semantic、Business 的字段验证规则继续来自现有 `validators.py`；本次不改变领域 schema。
- Tool 失败时，外层 JSON-RPC 的 `error.code` 必须是数字；业务错误码、重试语义和字段详情位于 `error.data`。

## Planned File Structure

| 文件 | 责任 |
| --- | --- |
| `src/code_context_storage_mcp/server.py` | 仅处理 `initialize`、`tools/list`、`tools/call`、stdio 收发和 JSON-RPC 响应序列化。 |
| `src/code_context_storage_mcp/tool_definitions.py` | 工具名称、说明、JSON Schema 的唯一注册表。 |
| `src/code_context_storage_mcp/router.py` | Tool 名称到 Handler 的显式映射和统一调度。 |
| `src/code_context_storage_mcp/handlers/code_facts.py` | Node/Evidence、Edge、Node Semantic 的 validate/commit/upsert 编排。 |
| `src/code_context_storage_mcp/handlers/graph_reads.py` | Node、Evidence、图上下文、语义倒排重建读取/派生数据编排。 |
| `src/code_context_storage_mcp/handlers/business_records.py` | Business Mining 持久化与校验 Tool 编排。 |
| `src/code_context_storage_mcp/services/idempotency.py` | 请求范围化的幂等键计算与请求内容冲突识别。 |
| `src/code_context_storage_mcp/services/semantic_index.py` | 语义词项索引的重建、计数和查询条件。 |
| `src/code_context_storage_mcp/store.py` | SQLite 连接、迁移、事务、行序列化和领域表读写；不包含 Tool 名称分派。 |
| `src/code_context_storage_mcp/errors.py` | 领域异常和到 JSON-RPC 标准数字错误码的转换。 |
| `migrations/003_semantic_index_and_idempotency.sql` | 修复语义索引主键、添加请求范围化幂等记录，并保留可重复执行的迁移语义。 |
| `tests/test_protocol.py` | JSON-RPC 生命周期和错误响应测试。 |
| `tests/test_semantic_index.py` | 多节点同词项、提交隔离、状态重建测试。 |
| `tests/test_idempotency.py` | Tool/仓库/提交/请求体隔离及冲突测试。 |
| `tests/test_handlers.py` | Tool 路由与 Handler 行为测试。 |

### Task 1: Lock Down the Existing Public Contract

**Files:**
- Create: `tests/test_protocol.py`
- Modify: `tests/test_tools.py`
- Modify: `docs/logs/code-mining-storage-tools-actual-contract.md`

- [x] **Step 1: Enumerate the current public Tool catalog in a failing regression test.**

```python
from code_context_storage_mcp.tool_definitions import TOOL_DEFINITIONS


def test_tool_catalog_preserves_all_mining_tools():
    assert set(TOOL_DEFINITIONS) == {
        "code_facts_validate", "code_facts_commit", "edge_validate",
        "edge_batch_upsert", "node_semantic_validate",
        "node_semantic_batch_upsert", "semantic_fts_rebuild",
        "node_batch_get", "evidence_batch_get", "graph_context_get",
        "business_candidates_validate", "business_directory_batch_upsert",
        "business_contexts_batch_upsert", "business_mappings_validate",
        "business_mappings_batch_upsert", "business_coverage_record",
    }
```

**Completion confirmation:** 回归测试已添加到 `tests/test_tools.py`，待下一步记录注册表不存在导致的 `ImportError`。

- [x] **Step 2: Run the regression test and verify the expected initial failure.**

Run: `$env:PYTHONPATH = "src"; python -m pytest tests/test_tools.py::test_tool_catalog_preserves_all_mining_tools -q`

Expected: FAIL with `ModuleNotFoundError: No module named 'code_context_storage_mcp.tool_definitions'`.

Initial execution note: without `PYTHONPATH=src`, pytest failed earlier with `ModuleNotFoundError: No module named 'code_context_storage_mcp'`; this is a test command environment defect, not the expected product failure.

Completion confirmation: `$env:PYTHONPATH = "src"; python -m pytest tests/test_tools.py::test_tool_catalog_preserves_all_mining_tools -q` failed as expected with `ModuleNotFoundError: No module named 'code_context_storage_mcp.tool_definitions'`.

- [x] **Step 3: Capture the compatibility baseline in the contract document.**

Add this exact section to `docs/logs/code-mining-storage-tools-actual-contract.md`:

```markdown
## Layered-refactor compatibility baseline

The Storage MCP public surface is the Tool name plus its `inputSchema` and the JSON object encoded in the successful MCP text content. Internal Python module locations are not public. The refactor must preserve all listed Mining Tools and their request fields.
```

**Completion confirmation:** 文档列出兼容性定义，后续任务不得删改 Tool 名。

- [x] **Step 4: Commit the contract test and documentation baseline.**

Run:

```powershell
git add tests/test_tools.py docs/logs/code-mining-storage-tools-actual-contract.md
git commit -m "test: lock storage MCP public tool catalog"
```

Expected: 一个只包含契约基线的提交。

Completion confirmation: committed as `233125b` (`test: lock storage MCP public tool catalog`).

### Task 2: Separate Tool Definitions from the Transport

**Files:**
- Create: `src/code_context_storage_mcp/tool_definitions.py`
- Modify: `src/code_context_storage_mcp/server.py`
- Test: `tests/test_tools.py`

- [x] **Step 1: Implement a declarative Tool registry before moving dispatch logic.**

```python
# src/code_context_storage_mcp/tool_definitions.py
TOOL_DEFINITIONS: dict[str, dict] = {
    "code_facts_validate": {
        "name": "code_facts_validate",
        "description": "Validate node and evidence facts without persisting them.",
        "inputSchema": {
            "type": "object",
            "required": ["context"],
            "properties": {
                "context": {
                    "type": "object",
                    "required": ["repository_id", "target_commit"],
                    "properties": {
                        "repository_id": {"type": "string"},
                        "target_commit": {"type": "string"},
                    },
                },
                "nodes": {"type": "array", "items": {"type": "object"}},
                "evidence": {"type": "array", "items": {"type": "object"}},
                "idempotency_key": {"type": "string"},
            },
        },
    },
}
```

Populate the registry with every existing branch in the old `schema(name)` function. Do not infer schemas from handler code.

**Completion confirmation:** 每个旧 Tool 对应 `tool_definitions.py` 注册表条目，`inputSchema` 保留原必填字段和枚举约束。

- [x] **Step 2: Change `tools/list` to read the registry.**

```python
from .tool_definitions import TOOL_DEFINITIONS

def list_tools() -> dict:
    return {"tools": list(TOOL_DEFINITIONS.values())}
```

Replace the old list comprehension that calls `schema(name)` with `list_tools()`.

**Completion confirmation:** `tools/list` 直接返回 `list(TOOL_DEFINITIONS.values())`，`schema()` 条件链已删除。

- [x] **Step 3: Run contract and existing MCP tests.**

Run: `python -m pytest tests/test_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q`

Expected: PASS; `tools/list` 返回全部既有 Tool。

Completion confirmation: `$env:PYTHONPATH = "src"; python -m pytest tests/test_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q` returned `7 passed`.

- [x] **Step 4: Commit the tool registry extraction.**

Run:

```powershell
git add src/code_context_storage_mcp/tool_definitions.py src/code_context_storage_mcp/server.py tests/test_tools.py
git commit -m "refactor: centralize storage MCP tool definitions"
```

Expected: server 不再拥有 Tool schema 条件链。

Completion confirmation: committed as `3e148c4` (`refactor: centralize storage MCP tool definitions`).

### Task 3: Repair the Semantic Index Data Model First

**Files:**
- Create: `migrations/003_semantic_index_and_idempotency.sql`
- Create: `src/code_context_storage_mcp/services/__init__.py`
- Create: `src/code_context_storage_mcp/services/semantic_index.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Create: `tests/test_semantic_index.py`

- [x] **Step 1: Write failing tests for same-term retention and target-commit isolation.**

```python
def test_rebuild_keeps_two_semantics_for_the_same_term(store):
    store.atomic_semantics([
        semantic("s-1", "n-1", "payment", "repo", "commit-a"),
        semantic("s-2", "n-2", "payment", "repo", "commit-a"),
    ])
    rebuilt = SemanticIndex(store).rebuild("repo", "commit-a")
    assert rebuilt["indexed_entries"] == 2
    assert {row["semantic_id"] for row in SemanticIndex(store).search("repo", "commit-a", "payment")} == {"s-1", "s-2"}


def test_search_never_returns_another_target_commit(store):
    store.atomic_semantics([
        semantic("s-a", "n-a", "payment", "repo", "commit-a"),
        semantic("s-b", "n-b", "payment", "repo", "commit-b"),
    ])
    SemanticIndex(store).rebuild("repo", "commit-a")
    SemanticIndex(store).rebuild("repo", "commit-b")
    assert [row["semantic_id"] for row in SemanticIndex(store).search("repo", "commit-a", "payment")] == ["s-a"]
```

Define the local `semantic()` fixture with every mandatory `node_semantic` field, and insert matching nodes in the fixture because the schema has foreign-key-like business validation requirements.

**Completion confirmation:** 这两个测试在旧模型下失败：同词项只保留最后一条，或查询混入另一个提交。

- [x] **Step 2: Run semantic-index tests to record the two failures.**

Run: `python -m pytest tests/test_semantic_index.py -q`

Expected: FAIL on both tests before migration and service implementation。

- [x] **Step 3: Add a migration with an entry-level uniqueness key.**

```sql
CREATE TABLE IF NOT EXISTS semantic_term_index (
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  normalized_term TEXT NOT NULL,
  concept_id TEXT,
  node_id TEXT NOT NULL,
  semantic_id TEXT NOT NULL,
  semantic_status TEXT NOT NULL,
  semantic_source TEXT NOT NULL,
  PRIMARY KEY (repository_id, target_commit, normalized_term, concept_id, node_id, semantic_id)
);
CREATE INDEX IF NOT EXISTS semantic_term_index_lookup
  ON semantic_term_index(repository_id, target_commit, normalized_term, semantic_status);
```

Do not reuse `semantic_fts` as a one-row-per-term store. Keep it untouched for backward database compatibility, but route all new rebuild and search behavior through `semantic_term_index`.

**Completion confirmation:** 多个 Node/Semantic 可使用同一 normalized term，不会相互覆盖。

- [x] **Step 4: Implement semantic index rebuild and commit-scoped search.**

```python
class SemanticIndex:
    def __init__(self, store: Store):
        self.store = store

    def search(self, repository_id: str, target_commit: str, term: str, limit: int = 20) -> list[dict]:
        return self.store.semantic_term_search(repository_id, target_commit, term, limit)
```

`Store.semantic_term_rebuild()` 必须在同一 SQLite 事务中：删除指定 `(repository_id, target_commit)` 的旧索引行、读取指定提交且状态在 `candidate/accepted` 的 `node_semantic`、逐个 `business_terms` 写入 `semantic_term_index`。`Store.semantic_term_search()` 的 `WHERE` 必须包含 `repository_id=? AND target_commit=? AND normalized_term LIKE ?`。

**Completion confirmation:** 索引重建与读取方法不接收 Tool 名，不产生 JSON-RPC 响应。

- [x] **Step 5: Run focused and adjacent Store tests.**

Run: `python -m pytest tests/test_semantic_index.py tests/test_store.py -q`

Expected: PASS; 同词项双记录和提交隔离均被断言。

- [x] **Step 6: Commit the semantic-index repair.**

Run:

```powershell
git add migrations/003_semantic_index_and_idempotency.sql src/code_context_storage_mcp/services src/code_context_storage_mcp/store.py tests/test_semantic_index.py
git commit -m "fix: preserve semantic index entries by commit"
```

Expected: 可重复运行迁移，旧数据库打开后自动具备新索引表。

### Task 4: Make Idempotency Request-Bound

**Files:**
- Modify: `migrations/003_semantic_index_and_idempotency.sql`
- Create: `src/code_context_storage_mcp/services/idempotency.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Create: `tests/test_idempotency.py`

- [ ] **Step 1: Write failing tests for scope isolation and payload collision.**

```python
def test_same_client_key_is_independent_per_tool_and_commit(registry):
    registry.record("code_facts_commit", "repo", "commit-a", "key-1", {"nodes": ["n-1"]}, {"ok": 1})
    assert registry.lookup("edge_batch_upsert", "repo", "commit-a", "key-1", {"edges": ["e-1"]}) is None
    assert registry.lookup("code_facts_commit", "repo", "commit-b", "key-1", {"nodes": ["n-1"]}) is None


def test_same_scope_and_key_with_different_payload_is_rejected(registry):
    registry.record("code_facts_commit", "repo", "commit-a", "key-1", {"nodes": ["n-1"]}, {"ok": 1})
    with pytest.raises(IdempotencyConflict):
        registry.lookup("code_facts_commit", "repo", "commit-a", "key-1", {"nodes": ["n-2"]})
```

**Completion confirmation:** 旧的裸 `idempotency.key` 模型无法表达这两种语义。

- [ ] **Step 2: Run idempotency tests and verify failure.**

Run: `python -m pytest tests/test_idempotency.py -q`

Expected: FAIL because `IdempotencyRegistry` and `IdempotencyConflict` do not exist。

- [ ] **Step 3: Define request-scoped persistence and canonical payload hashing.**

```sql
CREATE TABLE IF NOT EXISTS idempotency_request (
  tool_name TEXT NOT NULL,
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  client_key TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  result_json TEXT NOT NULL,
  PRIMARY KEY (tool_name, repository_id, target_commit, client_key)
);
```

```python
def payload_sha256(arguments: dict) -> str:
    encoded = json.dumps(arguments, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
```

The arguments passed to the hash must exclude only `idempotency_key`; no other request field may be omitted.

**Completion confirmation:** 范围键固定为 Tool、仓库、提交、调用方 key；不同请求体不能静默重放旧结果。

- [ ] **Step 4: Replace every write Handler’s old `Store.idem/save_idem` call.**

```python
replay = self.idempotency.lookup(tool_name, context["repository_id"], context["target_commit"], key, arguments)
if replay is not None:
    return {**replay, "idempotent_replay": True}
result = commit()
self.idempotency.record(tool_name, context["repository_id"], context["target_commit"], key, arguments, result)
return {**result, "idempotent_replay": False}
```

Apply this sequence to code facts, edges, semantics, business directory, business contexts, business mappings and business coverage writes.

**Completion confirmation:** 不再存在 `Store.idem()` 或 `Store.save_idem()` 的业务调用。

- [ ] **Step 5: Run idempotency, tool, and real MCP tests.**

Run: `python -m pytest tests/test_idempotency.py tests/test_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q`

Expected: PASS; 旧正常重放仍返回 `idempotent_replay: true`。

- [ ] **Step 6: Commit the idempotency repair.**

Run:

```powershell
git add migrations/003_semantic_index_and_idempotency.sql src/code_context_storage_mcp/services/idempotency.py src/code_context_storage_mcp/store.py tests/test_idempotency.py
git commit -m "fix: scope storage MCP idempotency requests"
```

Expected: 不同 Tool、提交和请求体不会共享幂等结果。

### Task 5: Extract Domain Handlers and a Router

**Files:**
- Create: `src/code_context_storage_mcp/handlers/__init__.py`
- Create: `src/code_context_storage_mcp/handlers/code_facts.py`
- Create: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Create: `src/code_context_storage_mcp/handlers/business_records.py`
- Create: `src/code_context_storage_mcp/router.py`
- Modify: `src/code_context_storage_mcp/server.py`
- Create: `tests/test_handlers.py`

- [ ] **Step 1: Write failing router dispatch tests.**

```python
def test_router_dispatches_code_fact_tools_to_code_fact_handler(router, monkeypatch):
    called = []
    monkeypatch.setattr(router.code_facts, "commit", lambda name, args: called.append((name, args)) or {"committed": True})
    assert router.dispatch("code_facts_commit", {"context": context()}) == {"committed": True}
    assert called == [("code_facts_commit", {"context": context()})]


def test_router_rejects_unknown_tool(router):
    with pytest.raises(ValidationError, match="unknown tool"):
        router.dispatch("not_a_tool", {})
```

**Completion confirmation:** 旧 `handle()` 是单函数条件链，无法满足对象级 Handler 分派断言。

- [ ] **Step 2: Run router tests to verify initial failure.**

Run: `python -m pytest tests/test_handlers.py -q`

Expected: FAIL with missing `ToolRouter`。

- [ ] **Step 3: Implement the explicit router mapping.**

```python
class ToolRouter:
    def __init__(self, store: Store):
        self.code_facts = CodeFactsHandler(store)
        self.graph_reads = GraphReadsHandler(store)
        self.business_records = BusinessRecordsHandler(store)
        self.routes = {
            "code_facts_validate": self.code_facts.validate_facts,
            "code_facts_commit": self.code_facts.commit_facts,
            "edge_validate": self.code_facts.validate_edges,
            "edge_batch_upsert": self.code_facts.upsert_edges,
            "node_semantic_validate": self.code_facts.validate_semantics,
            "node_semantic_batch_upsert": self.code_facts.upsert_semantics,
            "semantic_fts_rebuild": self.graph_reads.rebuild_semantic_index,
            "node_batch_get": self.graph_reads.get_nodes,
            "evidence_batch_get": self.graph_reads.get_evidence,
            "graph_context_get": self.graph_reads.get_graph_context,
        }

    def dispatch(self, tool_name: str, arguments: dict) -> dict:
        try:
            return self.routes[tool_name](arguments)
        except KeyError as exc:
            raise ValidationError("unknown tool", "unknown_tool") from exc
```

Add all six Business tools to `routes`; use the handler methods named after their behavior, not a shared long `if/elif` branch.

**Completion confirmation:** `router.py` is the only name-to-handler dispatch location.

- [ ] **Step 4: Move existing validation and transaction orchestration without changing behavior.**

For example, migrate facts commit logic as:

```python
def commit_facts(self, arguments: dict) -> dict:
    context = require_context(arguments["context"])
    nodes, evidence = arguments.get("nodes", []), arguments.get("evidence", [])
    validate_fact_batch(nodes, evidence, context)
    return self._write_idempotently("code_facts_commit", context, arguments, lambda: self.store.atomic_facts(nodes, evidence))
```

Keep `validate_node`、`validate_edge`、`validate_semantic`、`validate_business_*` as the source of schema rules. Handler 不能直接写 SQL。

**Completion confirmation:** 原 `server.handle()` 的业务分支全部迁移至三个 Handler，且 Handler 只调用 validator、service、store。

- [ ] **Step 5: Replace `server.handle()` with `ToolRouter.dispatch()`.**

```python
router = ToolRouter(store)
result = router.dispatch(tool_name, arguments)
```

Delete `schema()` and the old procedural `handle()` after all existing tests are green.

**Completion confirmation:** `server.py` 无领域校验和 SQL 事务编排。

- [ ] **Step 6: Run Handler and all existing tool tests.**

Run: `python -m pytest tests/test_handlers.py tests/test_tools.py tests/test_business_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q`

Expected: PASS; 实际 stdio MCP 仍返回原有成功结果对象。

- [ ] **Step 7: Commit Handler extraction.**

Run:

```powershell
git add src/code_context_storage_mcp/handlers src/code_context_storage_mcp/router.py src/code_context_storage_mcp/server.py tests/test_handlers.py
git commit -m "refactor: route storage MCP tools through domain handlers"
```

Expected: Code Facts、Graph Reads、Business Records 的变更互不需要修改同一长函数。

### Task 6: Make the Transport a Standards-Compliant MCP Boundary

**Files:**
- Create: `src/code_context_storage_mcp/errors.py`
- Modify: `src/code_context_storage_mcp/server.py`
- Modify: `tests/test_protocol.py`

- [ ] **Step 1: Write failing JSON-RPC error contract tests.**

```python
def test_unknown_method_uses_json_rpc_method_not_found_code(client):
    response = client.request({"jsonrpc": "2.0", "id": 1, "method": "missing"})
    assert response["error"]["code"] == -32601
    assert response["error"]["data"]["domain_code"] == "method_not_found"


def test_validation_error_uses_invalid_params_and_domain_data(client):
    response = client.request({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "node_batch_get", "arguments": {}}})
    assert response["error"]["code"] == -32602
    assert response["error"]["data"]["domain_code"] == "validation_error"
    assert response["error"]["data"]["retryable"] is False
```

**Completion confirmation:** 旧实现在 `error.code` 返回字符串，测试应失败。

- [ ] **Step 2: Run protocol tests and capture the failure.**

Run: `python -m pytest tests/test_protocol.py -q`

Expected: FAIL because the returned code is a string such as `method_not_found` or `validation_error`。

- [ ] **Step 3: Implement explicit error translation.**

```python
def jsonrpc_error(request_id: object, exc: Exception) -> dict:
    if isinstance(exc, ValidationError):
        code, message = -32602, "Invalid params"
    elif isinstance(exc, UnknownMethodError):
        code, message = -32601, "Method not found"
    else:
        code, message = -32603, "Internal error"
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": code,
            "message": message,
            "data": {
                "domain_code": getattr(exc, "code", "internal_error"),
                "retryable": getattr(exc, "retryable", False),
                "details": getattr(exc, "details", {}),
            },
        },
    }
```

Use `-32600` for malformed request envelopes, `-32601` for unknown JSON-RPC methods, `-32602` for invalid Tool arguments and unknown Tool names, and `-32603` for unexpected exceptions.

**Completion confirmation:** 业务调用方可读到原领域错误码，但 JSON-RPC 客户端可按协议可靠处理错误。

- [ ] **Step 4: Keep the MCP lifecycle explicit and side-effect free at import time.**

```python
class StorageMCPServer:
    def __init__(self, store: Store):
        self.store = store
        self.router = ToolRouter(store)

    def process(self, request: dict) -> dict | None:
        method = request.get("method")
        request_id = request.get("id")
        if method == "notifications/initialized":
            return None
        if method == "initialize":
            return initialize_response(request_id)
        if method == "tools/list":
            return success_response(request_id, {"tools": list(TOOL_DEFINITIONS.values())})
        if method == "tools/call":
            params = request.get("params", {})
            result = self.router.dispatch(params.get("name", ""), params.get("arguments", {}))
            return tool_success_response(request_id, result)
        raise UnknownMethodError(method)
```

`main()` 只创建 `Store`、创建 `StorageMCPServer`、逐行读取 stdin、调用 `process()`、将非 `None` 的响应写 stdout，并在 `finally` 关闭 Store。

**Completion confirmation:** 服务端对象可在单元测试中直接构造，不需要子进程才能测协议分支。

- [ ] **Step 5: Run protocol, real MCP, and package compilation checks.**

Run:

```powershell
python -m pytest tests/test_protocol.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
python -m compileall -q src
```

Expected: PASS; `compileall` 无输出且退出码为 0。

- [ ] **Step 6: Commit the protocol boundary.**

Run:

```powershell
git add src/code_context_storage_mcp/errors.py src/code_context_storage_mcp/server.py tests/test_protocol.py
git commit -m "refactor: isolate storage MCP JSON-RPC transport"
```

Expected: transport 测试不依赖任何具体 Mining Tool 的持久化细节。

### Task 7: Verify Mining Skill Compatibility and Document the New Internal Boundary

**Files:**
- Modify: `docs/skills/code-mining/references/mcp-tool-contract.md`
- Modify: `docs/skills/business-mining/references/mcp-tool-contract.md`
- Modify: `README.md`
- Test: `docs/skills/code-mining/tests/test_mcp_wrappers.py`
- Test: `docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py`
- Test: `tests/test_real_mcp_tools.py`
- Test: `tests/test_real_business_mcp_tools.py`

- [ ] **Step 1: Add an explicit Skill-to-MCP boundary statement to both Skill contracts.**

Add this exact text to each contract:

```markdown
## MCP boundary

The skill invokes Storage MCP only through `tools/call`. It must not import `code_context_storage_mcp.store`, handler modules, migrations, or SQLite files. Tool names, input schemas, and successful response objects are the compatibility boundary; the server's router and handler modules are internal implementation details.
```

**Completion confirmation:** Skill 文档明确禁止绕过 MCP 直接访问物理层。

- [ ] **Step 2: Add a README architecture section.**

```markdown
## MCP implementation layers

`server.py` owns JSON-RPC stdio transport. `tool_definitions.py` owns public tool schemas. `router.py` dispatches to `handlers/` grouped as code facts, graph reads, and business records. Handlers validate and orchestrate stores/services. `store.py` owns SQLite persistence only. Mining skills are external MCP clients and never access SQLite directly.
```

**Completion confirmation:** 新贡献者可从 README 找到模块边界。

- [ ] **Step 3: Run both Skill adapters against the real MCP server.**

Run:

```powershell
python -m pytest docs/skills/code-mining/tests/test_mcp_wrappers.py docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py -q
python -m pytest tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: PASS; Code Mining 与 Business Mining 均通过 stdio MCP 完成原有读写流程。

- [ ] **Step 4: Run the full regression suite from a clean temporary database path.**

Run:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
python -m pytest -q
```

Expected: PASS; 不使用已有 `.data` 中的历史数据库作为测试前提。

- [ ] **Step 5: Inspect the final ownership boundaries.**

Run:

```powershell
rg -n "def schema|def handle\(|INSERT OR REPLACE INTO semantic_fts|def idem\(|def save_idem\(" src tests
rg -n "code_context_storage_mcp\.(store|handlers)|sqlite3" docs/skills
```

Expected: 第一条无旧 `schema`、旧 `handle`、旧索引写入和裸幂等方法；第二条只允许文档中的边界说明，Skill 脚本不得直接导入 Store 或 `sqlite3`。

- [ ] **Step 6: Commit documentation and final verification state.**

Run:

```powershell
git add README.md docs/skills/code-mining/references/mcp-tool-contract.md docs/skills/business-mining/references/mcp-tool-contract.md
git commit -m "docs: describe storage MCP layering boundary"
git status --short
```

Expected: 最终 `git status --short` 无输出；若有未跟踪测试产物，先确认其来源后只删除本次测试生成的临时文件。

## Final Acceptance Checklist

- [ ] `tools/list` 从唯一的 `TOOL_DEFINITIONS` 注册表返回所有既有 Tool。
- [ ] `server.py` 不再包含 Tool schema 条件链、领域校验条件链、SQL 事务或原始 SQLite 操作。
- [ ] 每个 Tool 都由显式 `ToolRouter` 映射到一个领域 Handler。
- [ ] 同一术语在相同仓库和提交中关联的多个语义记录都会被索引并可查询。
- [ ] 任何语义搜索都要求并使用 `target_commit`，不会混入另一提交。
- [ ] 幂等结果只能由相同 Tool、仓库、提交、调用方 key、请求体重放；相同范围下不同请求体明确失败。
- [ ] 所有 JSON-RPC 错误的 `error.code` 是数字，业务错误详情位于 `error.data`。
- [ ] Code Mining 和 Business Mining 仍只通过 MCP Tool 与物理层交互。
- [ ] `python -m pytest -q` 与 `python -m compileall -q src` 均通过。

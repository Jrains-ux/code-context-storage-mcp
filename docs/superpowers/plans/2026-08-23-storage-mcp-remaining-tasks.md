# Storage MCP Remaining Tasks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在已完成语义索引修复的基础上，完成 Storage MCP 的请求范围化幂等、领域 Handler/Router 分层、标准 JSON-RPC 传输边界和 Mining Skill 兼容性验证。

**Architecture:** `server.py` 只负责 JSON-RPC stdio 生命周期；`tool_definitions.py` 负责公开 Tool 契约；`router.py` 将 Tool 映射到 Code Facts、Graph Reads、Business Records Handler；Handler 负责校验和编排 service/store；`store.py` 只负责 SQLite 持久化。Code Mining 与 Business Mining 只能通过 MCP `tools/call` 访问 Storage MCP。

**Tech Stack:** Python 3.11+, SQLite, pytest, JSON-RPC over stdio, MCP Tool contract.

---

## 执行前置条件

当前基线为提交 `7c839ef`：`fix: preserve semantic index entries by commit`。

执行前确认：

```powershell
git status --short --branch
$env:PYTHONPATH = "src"
python -m pytest -q
```

预期基线：`24 passed`。不要重复实现 Task 3 的 `SemanticIndex`、`semantic_term_index` 或 `003_semantic_index_and_idempotency.sql`。

交接文档 `docs/handoffs/2026-08-23-storage-mcp-layered-refactor-handoff.md` 属于既有未跟踪文件，执行时保留，不要删除或覆盖。

## Task 4: Make Idempotency Request-Bound

**Files:**

- Modify: `migrations/003_semantic_index_and_idempotency.sql`
- Create: `src/code_context_storage_mcp/services/idempotency.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Modify: `src/code_context_storage_mcp/server.py` or the Handler files created in Task 5 if Task 5 is already started
- Create: `tests/test_idempotency.py`

- [ ] **Step 1: Write failing tests for scope isolation and payload collision.**

```python
def test_same_client_key_is_independent_per_tool_and_commit(registry):
    registry.record(
        "code_facts_commit", "repo", "commit-a", "key-1",
        {"nodes": ["n-1"]}, {"ok": 1},
    )
    assert registry.lookup(
        "edge_batch_upsert", "repo", "commit-a", "key-1", {"edges": ["e-1"]}
    ) is None
    assert registry.lookup(
        "code_facts_commit", "repo", "commit-b", "key-1", {"nodes": ["n-1"]}
    ) is None


def test_same_scope_and_key_with_different_payload_is_rejected(registry):
    registry.record(
        "code_facts_commit", "repo", "commit-a", "key-1",
        {"nodes": ["n-1"]}, {"ok": 1},
    )
    with pytest.raises(IdempotencyConflict):
        registry.lookup(
            "code_facts_commit", "repo", "commit-a", "key-1",
            {"nodes": ["n-2"]},
        )
```

**Completion confirmation:** 测试明确覆盖 Tool、仓库、提交三层范围隔离，以及同一范围和 client key 下请求体冲突。

- [ ] **Step 2: Run the focused tests and record the expected failure.**

Run:

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_idempotency.py -q
```

Expected: FAIL，因为 `IdempotencyRegistry` 和 `IdempotencyConflict` 尚不存在。若出现导入路径错误，先修正测试环境的 `PYTHONPATH`，不要修改业务断言。

- [ ] **Step 3: Implement canonical payload hashing and persistence.**

在 `services/idempotency.py` 中定义：

```python
def payload_sha256(arguments: dict) -> str:
    encoded = json.dumps(
        arguments,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
```

实现 `IdempotencyConflict` 和 `IdempotencyRegistry`：

- `lookup(tool_name, repository_id, target_commit, client_key, arguments)`：无记录返回 `None`；同 payload 返回已保存结果；同范围不同 payload 抛出 `IdempotencyConflict`。
- `record(tool_name, repository_id, target_commit, client_key, arguments, result)`：写入 `idempotency_request`。
- payload 只排除 `idempotency_key`，不得遗漏 `context`、业务数组或其他请求字段。
- 通过 Store 提供事务化的读写 API，不在 service 中直接创建 SQLite 连接。

SQL 表必须保持以下主键：

```sql
PRIMARY KEY (tool_name, repository_id, target_commit, client_key)
```

**Completion confirmation:** 同一 Tool、仓库、提交和 client key 的请求体哈希被持久化；不同请求体不会静默复用旧结果。

- [ ] **Step 4: Replace all write paths using the old idempotency API.**

所有写入路径统一采用：

```python
replay = self.idempotency.lookup(
    tool_name,
    context["repository_id"],
    context["target_commit"],
    key,
    arguments,
)
if replay is not None:
    return {**replay, "idempotent_replay": True}
result = commit()
self.idempotency.record(
    tool_name,
    context["repository_id"],
    context["target_commit"],
    key,
    arguments,
    result,
)
return {**result, "idempotent_replay": False}
```

覆盖：`code_facts_commit`、`edge_batch_upsert`、`node_semantic_batch_upsert`、`business_directory_batch_upsert`、`business_contexts_batch_upsert`、`business_mappings_batch_upsert`、`business_coverage_record`。完成后不得再有业务代码调用 `Store.idem()` 或 `Store.save_idem()`。

- [ ] **Step 5: Run idempotency and existing MCP tests.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_idempotency.py tests/test_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: PASS；同范围正常重放仍返回 `idempotent_replay: true`，冲突请求抛出明确领域异常。

- [ ] **Step 6: Commit the idempotency repair.**

```powershell
git add migrations/003_semantic_index_and_idempotency.sql src/code_context_storage_mcp/services/idempotency.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/server.py tests/test_idempotency.py
git commit -m "fix: scope storage MCP idempotency requests"
```

**Completion confirmation:** 记录提交 SHA，并确认 `git status --short` 只包含执行前已存在的未跟踪交接文件（若无新增文件）。

## Task 5: Extract Domain Handlers and a Router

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
    monkeypatch.setattr(
        router.code_facts,
        "commit",
        lambda name, args: called.append((name, args)) or {"committed": True},
    )
    assert router.dispatch("code_facts_commit", {"context": context()}) == {"committed": True}
    assert called == [("code_facts_commit", {"context": context()})]


def test_router_rejects_unknown_tool(router):
    with pytest.raises(ValidationError, match="unknown tool"):
        router.dispatch("not_a_tool", {})
```

- [ ] **Step 2: Run the router tests and record the initial failure.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_handlers.py -q
```

Expected: FAIL because `ToolRouter` and Handler modules do not exist.

- [ ] **Step 3: Implement explicit Tool-to-Handler mapping.**

`ToolRouter` 至少包含以下映射：

```python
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
```

将六个 Business Tool 映射到 `BusinessRecordsHandler`。未知 Tool 必须抛出 `ValidationError("unknown tool", "unknown_tool")`，不得重新引入 `if/elif` 名称分派链。

- [ ] **Step 4: Migrate validation and transaction orchestration without changing results.**

Handler 只调用 validator、service 和 Store。以 Code Facts 为例：

```python
def commit_facts(self, arguments: dict) -> dict:
    context = require_context(arguments["context"])
    nodes = arguments.get("nodes", [])
    evidence = arguments.get("evidence", [])
    validate_fact_batch(nodes, evidence, context)
    return self._write_idempotently(
        "code_facts_commit",
        context,
        arguments,
        lambda: self.store.atomic_facts(nodes, evidence),
    )
```

保持 `validate_node`、`validate_edge`、`validate_semantic`、`validate_business_*` 为 schema 规则唯一来源；Handler 不得直接执行 SQL。

- [ ] **Step 5: Replace procedural server dispatch with `ToolRouter.dispatch()`.**

`server.py` 中的 `tools/call` 路径只保留：

```python
router = ToolRouter(store)
result = router.dispatch(tool_name, arguments)
```

删除旧业务 `handle()` 条件链前，先确保所有 Handler 测试和现有工具测试通过。

- [ ] **Step 6: Run Handler and existing Tool tests.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_handlers.py tests/test_tools.py tests/test_business_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: PASS；stdio MCP 的成功结果对象保持不变。

- [ ] **Step 7: Commit Handler extraction.**

```powershell
git add src/code_context_storage_mcp/handlers src/code_context_storage_mcp/router.py src/code_context_storage_mcp/server.py tests/test_handlers.py
git commit -m "refactor: route storage MCP tools through domain handlers"
```

## Task 6: Make the Transport a Standards-Compliant MCP Boundary

**Files:**

- Create: `src/code_context_storage_mcp/errors.py`
- Modify: `src/code_context_storage_mcp/server.py`
- Create or modify: `tests/test_protocol.py`

- [ ] **Step 1: Write failing JSON-RPC error contract tests.**

```python
def test_unknown_method_uses_json_rpc_method_not_found_code(client):
    response = client.request({"jsonrpc": "2.0", "id": 1, "method": "missing"})
    assert response["error"]["code"] == -32601
    assert response["error"]["data"]["domain_code"] == "method_not_found"


def test_validation_error_uses_invalid_params_and_domain_data(client):
    response = client.request({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "node_batch_get", "arguments": {}},
    })
    assert response["error"]["code"] == -32602
    assert response["error"]["data"]["domain_code"] == "validation_error"
    assert response["error"]["data"]["retryable"] is False
```

- [ ] **Step 2: Run protocol tests and record the initial failure.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_protocol.py -q
```

Expected: FAIL because the current response exposes string values such as `method_not_found` or `validation_error` in `error.code`.

- [ ] **Step 3: Implement explicit JSON-RPC error translation.**

在 `errors.py` 中实现数字错误码转换：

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

使用 `-32600` 表示非法 JSON-RPC 请求封套，`-32601` 表示未知方法，`-32602` 表示 Tool 参数或 Tool 名称错误，`-32603` 表示未预期异常。

- [ ] **Step 4: Introduce a directly testable `StorageMCPServer`.**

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
            result = self.router.dispatch(
                params.get("name", ""), params.get("arguments", {})
            )
            return tool_success_response(request_id, result)
        raise UnknownMethodError(method)
```

`main()` 只负责创建 Store 和 Server、读取 stdin、调用 `process()`、输出非 `None` 响应并在 `finally` 中关闭 Store。导入模块不得产生数据库或进程副作用。

- [ ] **Step 5: Run protocol, real MCP and compilation checks.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_protocol.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
python -m compileall -q src
```

Expected: PASS，且 `compileall` 无输出并返回码为 0。

- [ ] **Step 6: Commit the protocol boundary.**

```powershell
git add src/code_context_storage_mcp/errors.py src/code_context_storage_mcp/server.py tests/test_protocol.py
git commit -m "refactor: isolate storage MCP JSON-RPC transport"
```

## Task 7: Verify Mining Skill Compatibility and Document the Boundary

**Files:**

- Modify: `docs/skills/code-mining/references/mcp-tool-contract.md`
- Modify: `docs/skills/business-mining/references/mcp-tool-contract.md`
- Modify: `README.md`
- Test: `docs/skills/code-mining/tests/test_mcp_wrappers.py`
- Test: `docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py`
- Test: `tests/test_real_mcp_tools.py`
- Test: `tests/test_real_business_mcp_tools.py`

- [ ] **Step 1: Add the MCP-only boundary statement to both Skill contracts.**

将以下内容加入两个 Skill contract：

```markdown
## MCP boundary

The skill invokes Storage MCP only through `tools/call`. It must not import `code_context_storage_mcp.store`, handler modules, migrations, or SQLite files. Tool names, input schemas, and successful response objects are the compatibility boundary; the server's router and handler modules are internal implementation details.
```

- [ ] **Step 2: Document the implementation layers in `README.md`.**

```markdown
## MCP implementation layers

`server.py` owns JSON-RPC stdio transport. `tool_definitions.py` owns public tool schemas. `router.py` dispatches to `handlers/` grouped as code facts, graph reads, and business records. Handlers validate and orchestrate stores/services. `store.py` owns SQLite persistence only. Mining skills are external MCP clients and never access SQLite directly.
```

- [ ] **Step 3: Run both Skill adapters and real MCP tests.**

```powershell
$env:PYTHONPATH = "src"
python -m pytest docs/skills/code-mining/tests/test_mcp_wrappers.py docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py -q
python -m pytest tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

Expected: PASS；Code Mining 和 Business Mining 都通过 stdio MCP 完成原有读写流程。

- [ ] **Step 4: Run the complete regression suite from a clean test configuration.**

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "src"
python -m pytest -q
```

Expected: PASS；测试不得依赖 `.data` 下已有历史数据库。

- [ ] **Step 5: Inspect the final ownership boundaries.**

```powershell
rg -n "def schema|def handle\(|INSERT OR REPLACE INTO semantic_fts|def idem\(|def save_idem\(" src tests
rg -n "code_context_storage_mcp\.(store|handlers)|sqlite3" docs/skills
```

Expected：第一条命令无旧 schema、旧 Handler、旧语义覆盖写入和旧裸幂等 API；第二条命令只命中文档中的边界说明，Skill 脚本不得直接导入 Store、Handler、migration 或 `sqlite3`。

- [ ] **Step 6: Commit documentation and record final verification.**

```powershell
git add README.md docs/skills/code-mining/references/mcp-tool-contract.md docs/skills/business-mining/references/mcp-tool-contract.md
git commit -m "docs: describe storage MCP layering boundary"
git status --short
```

Expected：工作树无本次任务新增未提交文件；执行前已存在的交接文档若仍未跟踪，必须保留并在最终报告中说明。

## Final Acceptance Checklist

- [ ] `server.py` 只负责 JSON-RPC 传输，不包含 Tool schema 条件链、领域校验或 SQL 编排。
- [ ] 所有 Tool 都通过显式 `ToolRouter` 映射到领域 Handler。
- [ ] 同一词项在同一仓库和提交下的多个语义记录都可被索引和查询。
- [ ] 所有语义查询都包含 `target_commit`，不会混入其他提交。
- [ ] 幂等键范围固定为 Tool、仓库、提交、client key，请求体冲突会明确失败。
- [ ] JSON-RPC `error.code` 始终为 `-32600`、`-32601`、`-32602` 或 `-32603` 之一，领域信息位于 `error.data`。
- [ ] Code Mining 和 Business Mining 只通过 MCP Tool 与 Storage MCP 交互。
- [ ] `python -m pytest -q` 和 `python -m compileall -q src` 均通过。

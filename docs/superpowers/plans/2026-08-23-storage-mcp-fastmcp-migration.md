# Storage MCP FastMCP Migration Implementation Plan

> For agentic workers: REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** 将 Storage MCP 的手写 JSON-RPC stdio 入口迁移到独立 fastmcp 框架，同时保持 Tool 名称、输入 Schema、成功响应对象、幂等行为和 Mining Skill adapter 兼容。

**Architecture:** FastMCP 只负责 MCP Tool 注册、协议生命周期和 stdio transport；ToolRouter 继续负责显式 Tool-to-Handler 路由；现有 Domain Handler、幂等服务和 SQLite Store 保持职责不变。手写 StorageMCPServer.process() 和 stdin 主循环被 FastMCP 入口替换，业务代码不依赖 FastMCP 私有对象。

**Tech Stack:** Python 3.11+, fastmcp==3.4.7（先锁定已验证版本）、pytest、SQLite、现有 ToolRouter/Handlers/Store。

**Persistence Design:** Store 重构为领域实体边界，但不引入 SQLAlchemy 等 ORM。实体使用标准库 dataclass，validators 继续负责业务校验，Store 负责实体与 SQLite row/JSON column 之间的映射；FastMCP 的 Tool 参数模型不直接进入 Store。

---

## Current State and Constraints

- 基线提交为 b2b7c89，全量测试基线为 30 passed。
- 当前 server.py 手写 initialize、tools/list、tools/call 和逐行 stdin JSON-RPC 循环。
- 当前 router.py、handlers/、services/idempotency.py 和 store.py 已完成分层，不应因迁移框架把业务逻辑移回 Server。
- 当前公开 Tool 数量为 16，契约由 contracts.py 和 tool_definitions.py 定义。
- Mining Skill 通过 python -m code_context_storage_mcp.server --database ... 启动 stdio MCP；启动命令和成功响应对象必须保持兼容。
- 不迁移数据库、不修改迁移 SQL、不改 Tool 名称、不改变业务结果字段。
- 不使用 FastMCP 私有字段或私有 transport 实现；先以 fastmcp==3.4.7 的公开 API 写契约测试。

## File Map

- Modify: pyproject.toml，增加锁定的 FastMCP 运行时依赖。
- Create: src/code_context_storage_mcp/fastmcp_server.py，封装 FastMCP 实例、Tool 注册和 Router 调用适配。
- Modify: src/code_context_storage_mcp/server.py，改为 FastMCP 应用装配和 stdio 启动入口。
- Modify: src/code_context_storage_mcp/tool_definitions.py，保留现有 16 个 Tool Schema 作为公开契约，并适配 FastMCP 注册 API。
- Modify: src/code_context_storage_mcp/errors.py，定义 FastMCP 调用层的领域错误转换规则。
- Create: src/code_context_storage_mcp/entities.py，定义代码事实、图关系、语义记录和 Business 记录的领域实体。
- Modify: src/code_context_storage_mcp/store.py，将通用 dict/table 写入路径收敛为实体写入和实体读取 API。
- Create: tests/test_entities.py，覆盖实体构造、序列化和 Store round-trip。
- Create/Modify: tests/test_fastmcp_server.py，覆盖注册、Router 分派、stdio 和错误行为。
- Modify: tests/test_protocol.py、tests/test_real_mcp_tools.py、tests/test_real_business_mcp_tools.py。
- Modify: 两个 Skill contract 文档和 README.md。

## Task 1: Lock Dependency and Characterize FastMCP

**Files:** pyproject.toml, tests/test_fastmcp_server.py

- [ ] Step 1: Verify baseline.

Run:

    git status --short --branch
    $env:PYTHONPATH = "src"
    python -m pytest -q

Expected: 当前分支和既有 docs/handoffs/ 状态保持不变，测试为 30 passed。

Completion confirmation: 在计划中记录实际 status 和测试数量。

- [ ] Step 2: Add the pinned dependency.

在 pyproject.toml 的 [project].dependencies 增加：

    "fastmcp==3.4.7",

不要额外直接声明 mcp，让 FastMCP 管理其兼容的 MCP SDK 依赖。

Completion confirmation: 运行时直接 MCP 框架依赖只有 fastmcp==3.4.7。

- [ ] Step 3: Install and verify the public API.

Run:

    python -m pip install -e .
    python -c "from fastmcp import FastMCP; print(FastMCP.__name__)"
    python -c "import importlib.metadata as m; print(m.version('fastmcp'))"

Expected: 输出 FastMCP 和 3.4.7。若环境无法安装，标记为 blocked，不修改业务代码。

- [ ] Step 4: Write the first failing registration test.

Create tests/test_fastmcp_server.py:

    from code_context_storage_mcp.fastmcp_server import create_mcp_server

    EXPECTED_TOOLS = {
        "code_facts_validate", "code_facts_commit", "edge_validate",
        "edge_batch_upsert", "node_semantic_validate",
        "node_semantic_batch_upsert", "semantic_fts_rebuild",
        "node_batch_get", "evidence_batch_get", "graph_context_get",
        "business_candidates_validate", "business_directory_batch_upsert",
        "business_contexts_batch_upsert", "business_mappings_validate",
        "business_mappings_batch_upsert", "business_coverage_record",
    }

    def test_fastmcp_registers_all_storage_tools():
        server = create_mcp_server(object())
        names = {tool.name for tool in server.get_tools().values()}
        assert names == EXPECTED_TOOLS

Run:

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_fastmcp_server.py::test_fastmcp_registers_all_storage_tools -q

Expected: FAIL because fastmcp_server.py does not exist. 记录实际失败信息。

- [ ] Step 5: Commit dependency characterization.

    git add pyproject.toml tests/test_fastmcp_server.py
    git commit -m "build: add FastMCP runtime dependency"

Completion confirmation: 记录 commit SHA。

## Task 2.5: Refactor Store Around Domain Entities

**Files:** src/code_context_storage_mcp/entities.py, src/code_context_storage_mcp/store.py, tests/test_entities.py, 现有 Handler 测试

实体设计约束：

- 使用 Python 标准库 dataclass，不让实体依赖 FastMCP、SQLite connection 或 validators。
- Entity 字段使用显式类型；JSON 列使用 dict/list 类型；实体提供 to_record() 和 from_record()，只处理字段名与 JSON 编码，不做跨实体业务校验。
- 第一批实体必须覆盖现有 Store 持久化边界：EvidenceRecord、NodeRecord、EdgeRecord、SemanticRecord、BusinessScopeRecord、BusinessDomainRecord、BusinessConceptRecord、BusinessDirectoryRecord、BusinessContextRecord、BusinessMappingRecord、BusinessMappingStepRecord、BusinessCoverageRecord。
- MappingRecord 以 steps: tuple[BusinessMappingStepRecord, ...] 表达有序子记录；Store 负责 mapping 与 mapping_step 的同一事务写入。
- 不把所有数据库表抽象为泛型 Entity[str, dict]；领域名称必须出现在 Store API 和测试中。

- [ ] Step 1: Write failing entity round-trip tests.

Create tests/test_entities.py with representative records:

    def test_node_record_round_trips_json_fields():
        node = NodeRecord(
            node_id="n-1", repository_id="repo", target_commit="commit",
            kind="Behavior", name="run", qualified_name="C#run",
            file_path="src/C.java", start_line=1, end_line=2,
            language="java", payload={"declaring_type": "C", "parameter_types": [], "return_type": "void"},
            evidence_refs=("ev-1",), signature="void run()", sub_kind="method",
        )
        restored = NodeRecord.from_record(node.to_record())
        assert restored == node
        assert restored.evidence_refs == ("ev-1",)

    def test_mapping_record_round_trips_ordered_steps():
        mapping = BusinessMappingRecord(
            mapping_id="m-1", repository_id="repo", target_commit="commit",
            biz_id="biz-1", scope_id="scope-1", domain_id="domain-1",
            concept_id="concept-1", context_id="context-1", document_type="flow",
            title="title", requirement="requirement", summary="summary",
            preconditions=(), trigger={}, state_changes=(), data_changes=(),
            side_effects=(), nodes=(), edges=(), evidence_refs=(),
            status="candidate", source="ai_inferred", created_at="now", updated_at="now",
            steps=(BusinessMappingStepRecord(step_id="step-1", order=1, node_ids=("n-1",), edge_ids=(), evidence_refs=(), source_read_refs=(), depends_on=()),),
        )
        assert BusinessMappingRecord.from_record(mapping.to_record()) == mapping

The test may use the exact dataclass constructor defined in the implementation, but must assert that tuple/list normalization and JSON field round-trips are deterministic.

Completion confirmation: 测试明确实体的持久化形状，不依赖 SQLite 数据库已有历史数据。

- [ ] Step 2: Implement typed entities.

In entities.py define the eleven named dataclasses. Required identifier/version fields are explicit; structured fields use dict/list/tuple types matching the current validators and migrations. Implement a shared private JSON-field conversion helper only for serialization, and keep public methods explicit per entity:

    record = entity.to_record()
    entity = Entity.from_record(record)

from_record() must accept SQLite-style row dicts with *_json keys and to_record() must produce the existing Store input keys, so migration does not change column names or SQL migrations.

Completion confirmation: All current persisted Code Facts and Business records have typed entity classes and deterministic conversion methods.

- [ ] Step 3: Write failing Store API tests.

Add tests that require domain-named Store methods:

    store.save_evidence(EvidenceRecord(...))
    store.save_node(NodeRecord(...))
    store.save_edge(EdgeRecord(...))
    store.save_semantic(SemanticRecord(...))
    assert store.get_nodes(context, ["n-1"])[0] == node

For aggregates, require atomic methods to accept entity collections:

    store.save_code_facts((node,), (evidence,))
    store.save_business_mapping(mapping)

The tests must also assert that the existing Handler result objects and idempotency replay behavior remain unchanged after Store returns entities internally.

Run:

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_entities.py -q

Expected: FAIL because the typed entity classes and domain Store methods do not yet exist.

Completion confirmation: 记录初始失败点，不修改测试绕过缺失 API。

- [ ] Step 4: Implement entity-based Store APIs behind compatibility wrappers.

Add domain-named Store methods for writes and reads. Their responsibilities are:

    save_code_facts(nodes, evidence) -> one transaction
    save_edges(edges) -> one transaction
    save_semantics(semantics) -> one transaction
    save_business_directory(scopes, domains, concepts) -> one transaction
    save_business_contexts(contexts) -> one transaction
    save_business_mapping(mapping) -> mapping plus ordered steps transaction
    save_business_coverage(coverage) -> one transaction
    get_nodes(context, ids, file_path=None) -> list[NodeRecord]
    get_evidence(context, ids) -> list[EvidenceRecord]
    get_business_directory(context) -> BusinessDirectoryRecord aggregate

Use existing _insert only as a private SQL primitive during this migration. Handlers must call the typed Store APIs, not _insert, table names, idem(), save_idem(), or dict-shaped generic persistence APIs. Keep read-only graph/index queries returning typed records internally, then convert to the existing response dicts at the Handler boundary so public Tool responses do not change.

Completion confirmation: Store owns SQLite and JSON column conversion; Handler owns response shaping; no FastMCP import exists in entities.py or store.py.

- [ ] Step 5: Migrate handlers to typed Store methods.

Replace calls such as:

    self.store.atomic_facts(nodes, evidence)

with:

    self.store.save_code_facts(
        tuple(NodeRecord.from_record(item) for item in nodes),
        tuple(EvidenceRecord.from_record(item) for item in evidence),
    )

Apply the equivalent conversion for edges, semantics, Business directory, contexts, mappings, and coverage. Preserve validators as the single business-rule source and preserve every existing response field.

Completion confirmation: Existing Handler and real MCP tests still exercise the same inputs and outputs, while writes pass typed entities to Store.

- [ ] Step 6: Run entity and adjacent persistence tests.

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_entities.py tests/test_store.py tests/test_tools.py tests/test_business_tools.py tests/test_idempotency.py -q

Expected: PASS; entity round-trip, transaction atomicity, idempotency replay and existing Tool results all remain correct.

Completion confirmation: 记录准确测试数量和任何兼容 wrapper 的保留理由。

- [ ] Step 7: Commit the Store entity refactor.

    git add src/code_context_storage_mcp/entities.py src/code_context_storage_mcp/store.py src/code_context_storage_mcp/handlers tests/test_entities.py tests/test_store.py tests/test_tools.py tests/test_business_tools.py
    git commit -m "refactor: introduce typed storage entities"

Completion confirmation: 记录 commit SHA。

## Task 2: Implement the FastMCP Adapter

**Files:** src/code_context_storage_mcp/fastmcp_server.py, src/code_context_storage_mcp/tool_definitions.py, tests/test_fastmcp_server.py

- [ ] Step 1: Add Router delegation test.

追加：

    def test_fastmcp_tool_calls_router(monkeypatch):
        store = object()
        server = create_mcp_server(store)
        called = []
        monkeypatch.setattr(
            server.router,
            "dispatch",
            lambda name, arguments: called.append((name, arguments)) or {"ok": True},
        )
        result = server.call_tool(
            "node_batch_get",
            {"repository_id": "r", "target_commit": "c", "node_ids": []},
        )
        assert result == {"ok": True}
        assert called == [(
            "node_batch_get",
            {"repository_id": "r", "target_commit": "c", "node_ids": []},
        )]

如果 FastMCP 公开调用 API 是 async，测试使用 asyncio.run() 或 pytest async fixture；不得调用私有 manager。

- [ ] Step 2: Implement create_mcp_server(store).

目标结构：

    def create_mcp_server(store):
        mcp = FastMCP("code-context-storage-mcp")
        router = ToolRouter(store)
        for definition in TOOL_DEFINITIONS.values():
            register_tool(mcp, router, definition)
        mcp.router = router
        return mcp

register_tool() 必须使用 FastMCP 3.4.7 公开注册 API，并保留每个 definition 的 name、description 和 inputSchema。如果该 API 只能从 Python 类型标注生成 Schema，则为 16 个 Tool 创建显式 typed wrapper，并增加测试逐项对比 tools/list 与 TOOL_DEFINITIONS；不能接受丢失 context、target_commit 或 idempotency_key 的隐式 Schema。

每个 wrapper 的业务调用只能是：

    return router.dispatch(tool_name, arguments or {})

不要在适配层导入 Handler 或 Store。

- [ ] Step 3: Verify focused adapter tests.

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_fastmcp_server.py -q

Expected: PASS，注册名称、Schema 和 Router delegation 均通过。记录测试数量和实际使用的 FastMCP 公开 API。

- [ ] Step 4: Commit adapter.

    git add src/code_context_storage_mcp/fastmcp_server.py src/code_context_storage_mcp/tool_definitions.py tests/test_fastmcp_server.py
    git commit -m "refactor: register storage tools with FastMCP"

Completion confirmation: 记录 commit SHA。

## Task 3: Replace the Hand-Written stdio Entry Point

**Files:** src/code_context_storage_mcp/server.py, src/code_context_storage_mcp/errors.py, tests/test_fastmcp_server.py, tests/test_protocol.py

- [ ] Step 1: Add a subprocess round-trip test.

测试必须用 Skill 相同的启动命令，发送 initialize、tools/list、空节点查询，并断言：
- initialize 返回 protocolVersion；
- tools/list 返回全部 16 个 Tool；
- tools/call 的成功文本 JSON 保留 target_commit。

- [ ] Step 2: Replace server.py with a thin launcher.

目标形状：

    def main(argv=None):
        parser = argparse.ArgumentParser()
        parser.add_argument("--database", default=".data/context.db")
        store = Store(parser.parse_args(argv).database)
        try:
            create_mcp_server(store).run(transport="stdio")
        finally:
            store.close()

使用 FastMCP 3.4.7 已确认的公开 stdio runner。删除手写 JSON 解析循环、initialize_response()、tool_success_response() 和 StorageMCPServer.process()。Server 不得出现 Tool dispatch、SQL 或业务校验。

- [ ] Step 3: Preserve error behavior.

为 unknown Tool、缺少 node_batch_get 参数、IdempotencyConflict 添加测试。保持领域代码：

    unknown_tool          -> retryable=false
    validation_error      -> retryable=false
    version_mismatch      -> retryable=false
    idempotency_conflict -> retryable=false
    internal_error       -> retryable=false

FastMCP 的错误包装不得向 Skill 泄漏 Python traceback 或 SQLite 内部细节；成功响应中的领域 JSON 对象必须保持原样。

- [ ] Step 4: Run protocol tests.

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_fastmcp_server.py tests/test_protocol.py -q

Expected: PASS。记录准确测试数量和错误 envelope。

- [ ] Step 5: Commit transport migration.

    git add src/code_context_storage_mcp/server.py src/code_context_storage_mcp/errors.py tests/test_fastmcp_server.py tests/test_protocol.py
    git commit -m "refactor: run storage MCP through FastMCP stdio"

Completion confirmation: 记录 commit SHA。

## Task 4: Preserve Mining Skill Compatibility and Document the Boundary

**Files:** tests/test_real_mcp_tools.py, tests/test_real_business_mcp_tools.py, 两个 Skill contract 文档, README.md

- [ ] Step 1: Run real MCP tests without changing the command.

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q

Expected: PASS；启动命令仍为 python -m code_context_storage_mcp.server --database ...。记录 Code Mining 和 Business Mining 的通过数量。

- [ ] Step 2: Add Tool Schema compatibility assertions.

调用 tools/list 后逐项比较 name、required 字段和 properties key：

    for actual in response["result"]["tools"]:
        expected = TOOL_DEFINITIONS[actual["name"]]
        assert actual["inputSchema"]["required"] == expected["inputSchema"]["required"]
        assert set(actual["inputSchema"]["properties"]) == set(
            expected["inputSchema"]["properties"]
        )

同时比较 Tool 名称集合和成功响应对象字段，防止 FastMCP 自动 Schema 丢失 context、target_commit、idempotency_key 或业务字段。

- [ ] Step 3: Update documentation.

两个 Skill contract 增加：

    The Storage MCP implementation uses FastMCP internally. This is not part of the Skill contract. Skills must depend only on MCP tools/list and tools/call, stable Tool schemas, and successful response objects.

README.md 增加：

    server.py owns FastMCP stdio transport. tool_definitions.py owns the public Tool contract. router.py dispatches to domain handlers. Handlers validate and orchestrate services. store.py owns SQLite persistence only.

- [ ] Step 4: Commit compatibility and docs.

    git add tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py docs/skills/code-mining/references/mcp-tool-contract.md docs/skills/business-mining/references/mcp-tool-contract.md README.md
    git commit -m "test: preserve Storage MCP compatibility under FastMCP"

Completion confirmation: 记录 commit SHA。

## Task 5: Full Regression and Boundary Scan

- [ ] Step 1: Run focused regression.

    $env:PYTHONPATH = "src"
    python -m pytest tests/test_idempotency.py tests/test_handlers.py tests/test_protocol.py tests/test_tools.py tests/test_business_tools.py -q

Expected: PASS，幂等 replay、payload conflict、Handler 路由和协议错误均不回归。记录通过数量。

- [ ] Step 2: Run Skill adapters and real MCP tests.

    $env:PYTHONPATH = "src"
    python -m pytest docs/skills/code-mining/tests/test_mcp_wrappers.py docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q

Expected: PASS。

- [ ] Step 3: Run complete suite and compile check.

    $env:PYTHONDONTWRITEBYTECODE = "1"
    $env:PYTHONPATH = "src"
    python -m pytest -q
    python -m compileall -q src

Expected: 所有测试通过，compileall 返回码为 0。记录准确测试数量和编译结果。

- [ ] Step 4: Inspect ownership boundaries.

    rg -n "json\.loads\(|sys\.stdin|tools/call|def handle\(|def schema\(|sqlite3|INSERT|UPDATE|DELETE" src/code_context_storage_mcp
    rg -n "code_context_storage_mcp\.(store|handlers)|sqlite3" docs/skills

Expected：手写 stdin JSON-RPC 只存在于测试或不再存在于生产 server；Tool 注册/分派位于 FastMCP adapter 和 router；SQL/sqlite3 只在 store；Skill 脚本不直接导入 Store、Handler、migration 或 sqlite3。

- [ ] Step 5: Check final status.

    git status --short --branch
    git log -5 --oneline

Expected：FastMCP 迁移全部已提交，只保留执行前已有的无关文件（例如 docs/handoffs/）。记录最终 commit SHA。

## Acceptance Checklist

- [ ] 运行时使用 fastmcp==3.4.7，生产 server.py 不再手写 stdin JSON-RPC 循环。
- [ ] tools/list 仍暴露全部 16 个 Tool。
- [ ] Tool required fields 和 property keys 与 TOOL_DEFINITIONS 兼容。
- [ ] tools/call 始终经由 ToolRouter.dispatch()。
- [ ] Handler、幂等和 Store 的职责及行为不变。
- [ ] unknown Tool、validation、version mismatch、idempotency conflict 均不泄漏内部异常且不可重试。
- [ ] Code Mining 和 Business Mining 真实 MCP 测试通过，启动命令不变。
- [ ] python -m pytest -q 和 python -m compileall -q src 均通过。

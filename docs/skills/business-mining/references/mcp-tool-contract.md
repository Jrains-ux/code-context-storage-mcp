# Business Mining MCP Tool Contract

Business Mining never accesses SQLite or physical graph tables directly.

`scripts/run_mcp_tool.py` sends one JSON-RPC request to the executable configured by
`BUSINESS_MINING_MCP_COMMAND`. The value must be a JSON command array. The adapter
permits only the nine tools in this document, rejects malformed JSON-RPC responses,
and writes the MCP `result` to the requested output file. Missing configuration is a
retryable runtime failure, not permission to access SQLite directly.

`mcp-parameter-contract.json` is the Skill-owned parameter marker. It defines the
allowed tool names, required request paths, optional top-level fields, and expected
result fields. The adapter rejects a missing required request path before launching
the MCP process. The Storage MCP remains the authority for nested record schemas,
cross-record references, version scope, and business invariants.

| Tool | Input | Output | Server flow |
|---|---|---|---|
| `graph_context_get` | repository, commit, seeds, budgets, include flags | Node/Edge/Semantic/Evidence context | validate scope -> deterministic graph read |
| `node_batch_get` / `evidence_batch_get` | repository, commit, identifiers | matching physical records | validate scope -> deterministic read |
| `business_candidates_validate` | `context`、候选数组 | `valid`、候选数、`unresolved` | 校验同仓库/提交、Evidence 引用及 `candidate + ai_inferred`；不写入数据库 |
| `business_directory_batch_upsert` | `context`、`scopes`、`domains`、`concepts`、可选 `idempotency_key` | Scope/Domain/Concept ID 与回放标志 | 校验候选来源和 Evidence -> 校验 Scope/Domain/Concept 层级 -> 单事务 upsert |
| `business_contexts_batch_upsert` | `context`、`contexts`、可选 `idempotency_key` | Context ID 与回放标志 | 读取同提交 Concept 与 Trigger Node -> 校验归属、Evidence 和触发 Node -> 单事务 upsert |
| `business_mappings_validate` | `context`、完整 `mappings` | `valid`、Mapping ID、错误数组 | 读取同提交目录/Context/Node/Edge/Evidence -> 校验 Scope->Domain->Concept->Context 层级、步骤、派生索引、Evidence 闭包和 `source_read_refs` |
| `business_mappings_batch_upsert` | `context`、完整 `mappings`、可选 `idempotency_key` | Mapping ID、提交状态、回放标志 | 先执行相同校验 -> 单事务 upsert Mapping 并替换其有序步骤 |
| `business_coverage_record` | `context`、含 `coverage_id` 的 coverage、可选 `idempotency_key` | Coverage ID、`recorded`、回放标志 | 校验版本范围 -> 持久化覆盖率 JSON |

Tool names are implemented Business-layer server contracts. The tools do not split Tasks, schedule Agents, read source, create physical nodes/edges, approve candidates, or manage `semantic_fts`/`business_fts`. `source_read_refs` are structurally required at MCP write time; each Task-owned `tasks/<task_id>/source-read-plan.json` and immutable `git show` enforcement remain the Skill-local validator responsibility.

## MCP boundary

The skill invokes Storage MCP only through `tools/call`. It must not import `code_context_storage_mcp.store`, handler modules, migrations, or SQLite files. Tool names, input schemas, and successful response objects are the compatibility boundary; the server's router and handler modules are internal implementation details.

The Storage MCP implementation uses FastMCP internally. This is not part of the Skill contract. Skills must depend only on MCP `tools/list` and `tools/call`, stable Tool schemas, and successful response objects.

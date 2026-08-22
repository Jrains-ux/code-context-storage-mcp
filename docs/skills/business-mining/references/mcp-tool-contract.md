# Business Mining MCP Tool Contract

Business Mining never accesses SQLite or physical graph tables directly.

| Tool | Input | Output | Server flow |
|---|---|---|---|
| `graph_context_get` | repository, commit, seeds, budgets, include flags | Node/Edge/Semantic/Evidence context | validate scope -> deterministic graph read |
| `node_batch_get` / `evidence_batch_get` | repository, commit, identifiers | matching physical records | validate scope -> deterministic read |
| `business_candidates_validate` | candidate artifact | valid/errors/unresolved | schema -> evidence/reference validation |
| `business_directory_batch_upsert` | scopes, domains, concepts, terms | per-record IDs/results | validate -> idempotent transaction |
| `business_contexts_batch_upsert` | contexts | per-record IDs/results | validate directory ownership -> transaction |
| `business_mappings_validate` | complete mappings | valid/errors | validate steps, graph references, evidence closure |
| `business_mappings_batch_upsert` | validated mappings | per-record IDs/results | validate -> idempotent transaction |
| `business_coverage_record` | scoped coverage report | record ID/status | validate scope -> persist report metadata |

Tool names are the required Business-layer server contract. Until the server implements them, Business Mining may produce and validate artifacts but cannot mark persistence complete. The tools do not split Tasks, schedule Agents, read source, create physical nodes/edges, approve candidates, or manage `semantic_fts`/`business_fts`.

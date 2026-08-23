# Code Context Storage MCP

This project is the storage boundary for the code-context knowledge base. Skills
call MCP tools; they do not access SQLite directly.

SQLite is used as a relational store. The code graph is represented by `node`
and `edge` tables and traversed with deterministic recursive queries. SQLite is
not a native graph database, but this model is sufficient for the MVP and keeps
transactions, constraints, and local portability simple.

## Run

```powershell
$env:PYTHONPATH = "src"
python -m code_context_storage_mcp.server --database .data/context.db
```

The process speaks line-delimited JSON-RPC over stdin/stdout. Use `tools/list`
to inspect the MCP contract.

## Verify

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests -v
python docs/skills/business-mining/scripts/validate_skill_structure.py
```

## Tables

`node`, `edge`, `evidence`, `node_semantic`, `semantic_fts`, and the control
table `analysis_runs`. `semantic_fts` is a derived index and is rebuilt from
accepted `node_semantic` records; it is never an independent source of truth.

Business Mining adds directory, context, mapping, ordered mapping-step, and
coverage tables. The mapping rows reference existing Node/Edge identifiers;
they do not make SQLite a dedicated graph database. `business_fts` is not
created or maintained by Business Mining.

## MCP implementation layers

`server.py` owns FastMCP stdio transport. `tool_definitions.py` owns public tool schemas. `router.py` dispatches to `handlers/` grouped as code facts, graph reads, and business records. Handlers validate and orchestrate stores/services. `store.py` owns SQLite persistence only. Mining skills are external MCP clients and never access SQLite directly.

## Query Skill

The context-first, read-only query workflow is documented in
`docs/skills/code-graph-query/`. It uses `business_directory_get`,
`business_context_list`, `business_mapping_list`, and `semantic_term_search`,
alongside the existing `graph_context_get` and `evidence_batch_get` tools.
Every query must provide the complete `target_commit` together with
`repository_id`. When more than one business Context matches, the Skill asks the
user to select one before searching terms or traversing the graph. Candidate
Context, Mapping, and Semantic records remain explicitly candidate data and are
never presented as confirmed business conclusions. `graph_context_get` returns a
version-bound temporary subgraph, including entry IDs, per-node depth, semantic
summary, evidence, and truncation reason; it is not a persistent business Mapping
or a `traverse_graph` alias. The Skill uses the business/context/mapping/semantic
read tools, `node_batch_get`, `graph_context_get`, and `evidence_batch_get` only.
It never calls write tools or opens SQLite directly.

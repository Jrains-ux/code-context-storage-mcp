# Code Context Storage MCP

This project is the storage boundary for the code-context knowledge base. Skills
call MCP tools; they do not access SQLite directly.

SQLite is used as a relational store. The code graph is represented by `node`
and `edge` tables and traversed with deterministic recursive queries. SQLite is
not a native graph database, but this model is sufficient for the MVP and keeps
transactions, constraints, and local portability simple.

## Run

```powershell
python -m code_context_storage_mcp.server --database .data/context.db
```

The process speaks line-delimited JSON-RPC over stdin/stdout. Use `tools/list`
to inspect the MCP contract.

## Tables

`node`, `edge`, `evidence`, `node_semantic`, `semantic_fts`, and the control
table `analysis_runs`. `semantic_fts` is a derived index and is rebuilt from
accepted `node_semantic` records; it is never an independent source of truth.

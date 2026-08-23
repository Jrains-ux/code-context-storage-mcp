# MCP Tool Contract

Code Mining never accesses physical tables directly.

`scripts/mcp_commit_adapter.py` sends JSON-RPC requests to the executable configured
by `CODE_GRAPH_MCP_COMMAND`. The bridge must return one JSON-RPC response on stdout.
Missing configuration is a retryable runtime failure, not permission to write tables
directly.

| Tool | Required behavior |
| --- | --- |
| `code_facts_validate` | Validates references, identities, and storage fields before commit. |
| `code_facts_commit` | Atomically validates and writes `node` and `evidence` for one source-file batch. |
| `edge_validate` | Validates edges and the kind-to-kind relation matrix without writing. |
| `edge_batch_upsert` | Atomically validates and writes an edge batch. |
| `node_semantic_validate` | Validates candidate AI-inferred semantics without writing. |
| `node_semantic_batch_upsert` | Writes only `status=candidate` semantics from Code Mining and automatically rebuilds derived `semantic_fts` for the repository and commit. |
| `graph_context_get` | Reads graph context for cross-module analysis. |
| `node_batch_get` | Reads version-isolated nodes by IDs. |
| `evidence_batch_get` | Reads immutable evidence metadata by IDs. |

## MCP boundary

The skill invokes Storage MCP only through `tools/call`. It must not import `code_context_storage_mcp.store`, handler modules, migrations, or SQLite files. Tool names, input schemas, and successful response objects are the compatibility boundary; the server's router and handler modules are internal implementation details.

The Storage MCP implementation uses FastMCP internally. This is not part of the Skill contract. Skills must depend only on MCP `tools/list` and `tools/call`, stable Tool schemas, and successful response objects.

# Business Mining MCP Usage

## Boundary

Business Mining calls Storage MCP only through `scripts/run_mcp_tool.py`. It never
opens SQLite, reads physical tables, or invokes a Code Mining write tool.

The allowed tools are:

```text
graph_context_get
node_batch_get
evidence_batch_get
business_candidates_validate
business_directory_batch_upsert
business_contexts_batch_upsert
business_mappings_validate
business_mappings_batch_upsert
business_coverage_record
```

The authoritative request parameter marker is
[mcp-parameter-contract.json](mcp-parameter-contract.json). The MCP server validates
all nested business records and references after the adapter validates request shape.

## Configure The MCP Command

Set `BUSINESS_MINING_MCP_COMMAND` to a JSON array, not a shell command string. All
calls for one mining run must use the same database or remote MCP endpoint so writes
from a prior stage remain visible to later stages.

```powershell
$env:PYTHONPATH = "E:\AiDoc\project\code-context-storage-mcp\src"
$env:BUSINESS_MINING_MCP_COMMAND = '["python", "-m", "code_context_storage_mcp.server", "--database", "E:\AiDoc\work\business-mining.db"]'
```

In a deployed environment, replace the local Python command with the configured MCP
bridge command. The adapter starts that command once per request and communicates by
standard input/output using one JSON-RPC message.

## Create A Request

Each request file contains one JSON-RPC `tools/call` object. Do not embed source code,
SQLite paths, task scheduling instructions, or a mutable worktree path in the request.

Example: read a graph neighborhood for a completed Code Mining Node.

```json
{
  "jsonrpc": "2.0",
  "id": "business-inventory-001",
  "method": "tools/call",
  "params": {
    "name": "graph_context_get",
    "arguments": {
      "repository_id": "order-service",
      "target_commit": "0123456789abcdef0123456789abcdef01234567",
      "start_node_ids": ["node:order:close"],
      "direction": "both",
      "depth": 2,
      "node_budget": 100,
      "edge_budget": 200,
      "include": ["node_semantics", "evidence"]
    }
  }
}
```

For every business write tool, pass the version scope inside `arguments.context`:

```json
{
  "context": {
    "repository_id": "order-service",
    "target_commit": "0123456789abcdef0123456789abcdef01234567"
  },
  "contexts": [
    {
      "context_id": "context:order-timeout-close",
      "concept_id": "concept:close-order",
      "repository_id": "order-service",
      "target_commit": "0123456789abcdef0123456789abcdef01234567",
      "name": "Unpaid order timeout",
      "summary": "Close an unpaid order after its timeout trigger.",
      "trigger_node_ids": ["node:order:timeout-consumer"],
      "evidence_refs": ["evidence:order:timeout-consumer"],
      "status": "candidate",
      "source": "ai_inferred"
    }
  ],
  "idempotency_key": "business-run-001-contexts"
}
```

## Invoke And Persist The Response

```powershell
python docs/skills/business-mining/scripts/run_mcp_tool.py `
  --request <request.json> `
  --output <response.result.json>
```

The output file contains the MCP `result`, not the JSON-RPC envelope. A successful
write response must contain `committed=true` or `status="recorded"`; a successful
validation response must contain `valid=true`. Preserve both request and result under
the current Business Mining Task artifact directory and append the tool name, paths,
timestamp, result summary, and idempotency replay state to `process-log.md`.

## Required Invocation Order

Use only the stages needed by the current run, but preserve their dependencies:

```text
1. graph_context_get / node_batch_get / evidence_batch_get
2. business_candidates_validate
3. business_directory_batch_upsert
4. business_contexts_batch_upsert
5. business_mappings_validate
6. business_mappings_batch_upsert
7. business_coverage_record
```

The graph reads may repeat during investigation. Directory persistence must precede
Context persistence; Context persistence must precede Mapping validation and write.
Never call `business_mappings_batch_upsert` without first receiving `valid=true` from
the same-commit `business_mappings_validate` request.

## Failure Handling

Exit code `2` means the adapter rejected configuration, tool name, argument object, or
a required parameter path before contacting MCP. Exit code `1` means the MCP command
failed or returned an invalid/error JSON-RPC response. Save the failed request and
error output, mark only that stage failed, and retry it at most five times according
to `run-manifest.json`. Do not bypass the adapter or write the database directly.

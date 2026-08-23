# Result Contract

The top-level status is one of `needs_user_selection`, `context_bound_result`,
`candidate_structure`, `not_found`, `stale_or_scope_mismatch`, or `tool_error`.

Every result includes:

```json
{
  "status": "context_bound_result",
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "context": {"context_id": "unpaid-order-timeout", "source": "candidate"},
  "mapping_ids": ["mapping-timeout-close"],
  "matches": [{"node_id": "close-if-unpaid", "retrieval_stage": "initial", "semantic_status": "candidate"}],
  "graph": {
    "entry_node_ids": ["timeout-trigger"],
    "missing_start_node_ids": [],
    "nodes": [{"node_id": "timeout-trigger", "depth": 0}],
    "edges": [],
    "semantic_summary": {
      "observed_triggers": [], "state_changes": [],
      "data_changes": [], "side_effects": []
    },
    "truncated": false,
    "truncation_reason": null
  },
  "evidence": [],
  "truncated": false,
  "limitations": ["business context and mapping are candidate records"]
}
```

`needs_user_selection` contains only same-commit Context candidates and the snapshot;
it never contains semantic or graph results. `candidate_structure` explicitly says
that no same-commit business binding was found. `not_found` means the selected scope
had no usable result. `stale_or_scope_mismatch` means the requested Context or
Mapping is not available in the requested snapshot. `tool_error` is reserved for
invalid input or an MCP failure.

`truncated=true` is an independent condition and never replaces the main status.
Evidence contains only objects returned by MCP. Missing IDs are listed in
limitations, and missing snippets are not reconstructed from source.

`graph_context_get` is a read-only, version-bound temporary subgraph operation.
It does not persist a Query session or modify business Mapping records.

# MCP Tool Contract

All seven tools are read-only. Each request contains the exact common fields
`repository_id` and `target_commit`; responses echo both fields. Empty arrays mean
no match and are valid results.

| Tool | Required | Optional | Result and boundary |
| --- | --- | --- | --- |
| `business_directory_get` | `repository_id`, `target_commit` | `scope_id`, `domain_id`, `concept_id` | `scopes`, `domains`, `concepts`; directory only |
| `business_context_list` | `repository_id`, `target_commit` | `scope_id`, `domain_id`, `concept_id` | `contexts`; preserve ordered candidates |
| `business_mapping_list` | `repository_id`, `target_commit`, `context_id` | `mapping_ids`, `document_type` | `mappings` with ordered `steps`; preserve status/source/confidence/evidence |
| `semantic_term_search` | `repository_id`, `target_commit`, non-empty `terms` | `concept_id`, `node_ids`, `include_statuses`, `limit` 1-100 | `matches`, `unmatched_terms`, `truncated`; preserve semantic status/source |
| `node_batch_get` | `repository_id`, `target_commit`, `node_ids` | `file_path` | `nodes`, `missing_node_ids`; stored nodes only |
| `graph_context_get` | `repository_id`, `target_commit`, non-empty `start_node_ids` | `direction`, `depth` 0-10, `edge_types`, `node_budget` 1-1000, `edge_budget` 1-2000, `stop_sub_kinds`, `include` | `nodes`, `edges`, entry/missing IDs, per-node depth, `semantic_summary`, `truncated`, `truncation_reason` |
| `evidence_batch_get` | `repository_id`, `target_commit`, `evidence_ids` | `include_snippet` | `evidence`, `missing_evidence_ids`; no local source fallback |

Allowed graph directions are `out`, `in`, and `both`. Returned edge endpoints must
belong to the returned node set. Tool errors are surfaced as `code`, `message`,
`retryable`, and `details`; no replacement tool is guessed.


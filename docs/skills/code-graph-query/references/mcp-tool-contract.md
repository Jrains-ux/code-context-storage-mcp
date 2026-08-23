# MCP Tool Contract

| Tool | Category | Required input | Optional input | Output |
| --- | --- | --- | --- | --- |
| `code_facts_validate` | validation | context | nodes, evidence | not permitted by this Skill |
| `code_facts_commit` | write | context | nodes, evidence, idempotency_key | not permitted by this Skill |
| `edge_validate` | validation | context, edges | none | not permitted by this Skill |
| `edge_batch_upsert` | write | context, edges | idempotency_key | not permitted by this Skill |
| `node_semantic_validate` | validation | context, semantics | none | not permitted by this Skill |
| `node_semantic_batch_upsert` | write | context, semantics | idempotency_key | not permitted by this Skill |
| `semantic_fts_rebuild` | maintenance | repository_id, target_commit | include_statuses | not permitted by this Skill |
| `node_batch_get` | Query read | repository_id, target_commit, node_ids | file_path | nodes and missing IDs |
| `evidence_batch_get` | Query read | repository_id, target_commit, evidence_ids | include_snippet | evidence and missing IDs |
| `graph_context_get` | Query read | repository_id, target_commit, start_node_ids | direction, depth, edge_types, node_budget, edge_budget, stop_sub_kinds, include | version-bound temporary subgraph |
| `business_candidates_validate` | validation | context, candidates | none | not permitted by this Skill |
| `business_directory_batch_upsert` | write | context, scopes, domains, concepts | idempotency_key | not permitted by this Skill |
| `business_contexts_batch_upsert` | write | context, contexts | idempotency_key | not permitted by this Skill |
| `business_mappings_validate` | validation | context, mappings | none | not permitted by this Skill |
| `business_mappings_batch_upsert` | write | context, mappings | idempotency_key | not permitted by this Skill |
| `business_coverage_record` | audit write | context, coverage | idempotency_key | not permitted by this Skill |
| `business_directory_get` | Query read | repository_id, target_commit | scope_id, domain_id, concept_id | scopes, domains, concepts |
| `business_context_list` | Query read | repository_id, target_commit | scope_id, domain_id, concept_id | contexts |
| `business_mapping_list` | Query read | repository_id, target_commit, context_id | mapping_ids, document_type | mappings with ordered steps |
| `semantic_term_search` | Query read | repository_id, target_commit, terms | concept_id, node_ids, include_statuses, limit | matches, unmatched terms, truncated |

All seven permitted Query read tools return `repository_id` and `target_commit`. Empty
results are normal and remain within the requested commit. `semantic_term_search`
and `graph_context_get` also return `truncated` because they have budgets.
`graph_context_get` additionally returns `entry_node_ids`,
`missing_start_node_ids`, per-Node `depth`, `semantic_summary`, and
`truncation_reason`. Every returned Edge endpoint belongs to the returned Node set.

Example semantic request:

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "terms": ["payment timeout", "automatic close"],
  "concept_id": "order.lifecycle.close",
  "node_ids": ["timeout-trigger", "close-if-unpaid"],
  "include_statuses": ["candidate", "accepted"],
  "limit": 20
}
```

Validation errors use `tool_error` at the Skill boundary. A normal no-match response
uses empty arrays and a complete snapshot, never a different commit or an exception.

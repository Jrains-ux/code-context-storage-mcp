---
name: code-graph-query
version: 1.0.0
description: Query versioned code context through a context-first, read-only graph workflow.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Code Graph Query

Use this skill when an external AI needs to answer a repository code question from
stored business context, semantic terms, graph relations, and evidence. The skill is
read-only. It never opens SQLite, reads working-tree source, or calls a persistence
tool. Its only permitted MCP tools are `business_directory_get`,
`business_context_list`, `business_mapping_list`, `semantic_term_search`,
`search_nodes`, `traverse_graph`, `find_paths`, `analyze_impact`,
`code_context_get`, `node_batch_get`, `graph_context_get`, and
`evidence_batch_get`.

## Catalog

Canonical Query tools are `get_nodes`, `evidence_get`, `code_context_get`,
`search_nodes`, `get_edges`, `traverse_graph`, `find_paths`, and
`analyze_impact`. `get_nodes` is a facade for `node_batch_get`; `evidence_get`
is a facade for `evidence_batch_get`. `code_context_get` is an independent
layered read and must not be described as an alias for `graph_context_get`.
The legacy batch names remain compatible. Every response preserves `candidate`,
`ai_inferred`, `truncated`, and `truncation_reason` without promotion.

## Input

The request must contain a non-empty `repository_id`, a complete 40-character
`target_commit` Git SHA, and non-empty `query_text`:

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "query_text": "How does an unpaid order close after payment timeout?",
  "intent": "analyze_flow",
  "context_id": null,
  "allow_structural_exploration": false
}
```

Every MCP call uses exactly the same repository and commit. Context selection is
short-lived state inside one skill conversation only; it is never persisted or
reused with another commit.

## Routing

The only operation is described in
[function/query-code-context.md](function/query-code-context.md). That operation
must complete context binding before searching semantic terms or traversing the
graph. Candidate Context, Mapping, and Semantic records are evidence-linked
candidate structures, not confirmed business facts.

## Hard Rules

- Call `business_directory_get` and `business_context_list` before code search.
- If no `context_id` is supplied and multiple Context records match, return
  `needs_user_selection` immediately. Do not search terms or graph edges first.
- Reject missing, empty, or non-40-character `target_commit` before any MCP call.
- Use `business_mapping_list` only for the selected Context and the same commit.
- Run initial term retrieval with the selected concept and Mapping node IDs when
  available. Expand terms only from returned MCP fields and selected Context or
  Mapping fields; never invent synonyms.
- Expand at most three terms and perform at most three expansion rounds. De-duplicate
  by `node_id` and `semantic_id`.
- Use fixed intent budgets for `graph_context_get`: `locate_code` is `(out, 1, 20,
  30)`, `analyze_flow` is `(out, 4, 100, 200)`, and `analyze_impact` is `(both, 3,
  100, 200)`, where the tuple is direction, depth, node budget, and edge budget.
  Allowed edge types are `calls`, `dispatches`, `reads`, `writes`, `uses`,
  `calls_external`, `publishes`, and `contains`.
- Collect and de-duplicate Evidence IDs from Nodes, Edges, and Mapping steps, then
  call `evidence_batch_get` with `include_snippet=false`. Never read source files to
  fill a missing Evidence record.
- `graph_context_get` returns a version-bound temporary subgraph. Preserve its
  `entry_node_ids`, `missing_start_node_ids`, per-Node `depth`, `semantic_summary`,
  `truncated`, and `truncation_reason` exactly as returned.
- Preserve `candidate`, `accepted`, and `ai_inferred` exactly as returned. Always
  expose `truncated` and limitations. Candidate or `ai_inferred` records never
  become confirmed business facts automatically.

## Required Resources

- [function/query-code-context.md](function/query-code-context.md)
- [references/mcp-tool-contract.md](references/mcp-tool-contract.md)
- [references/result-contract.md](references/result-contract.md)
- [scripts/validate_skill_structure.py](scripts/validate_skill_structure.py)

Formal query tools are snapshot-bound through `execution_context`, which carries
`repository_id`, `snapshot_id`, `source_revision`, and `config_version`.
`business_mapping_list` returns `accepted` mappings by default; with
`include_candidates=true`, candidate records are returned separately as
`candidate_structure`. `traverse_graph`, `find_paths`, `analyze_impact`, and
`code_context_get` are read-only and may return `temporary_graph`,
`truncated`, and `truncation_reasons`. A `score` is matched-term count, not a
confidence value.

# Query Code Context

1. Validate `repository_id`, `target_commit`, and `query_text`. The commit must be
   an exact 40-character hexadecimal SHA. On failure return `tool_error` without an
   MCP call.
2. Call `business_directory_get` with the same repository and commit. Use its
   scope, domain, concept, and alias-like names only to explain candidate matches.
3. Call `business_context_list` with the same repository and commit. If no explicit
   `context_id` exists and there is more than one result, return
   `needs_user_selection` with the candidates and stop.
4. If an explicit Context is absent from the current result, return
   `stale_or_scope_mismatch` and stop. Never bind a Context from another commit.
5. Call `business_mapping_list` with the selected `context_id`. If no Mapping is
   found, return `not_found` unless `allow_structural_exploration=true`; in that
   case continue with a clearly marked candidate structural result.
6. Build an initial `term_plan` from the query, selected Context names and summary,
   and Mapping step names. Prefer exact context terms, user actions, user objects,
   and state terms. Keep at most five terms.
7. Call `search_nodes` with the initial terms and the bound `execution_context`.
   Older clients may use `semantic_term_search` with the initial terms, selected concept, Mapping
   node IDs, and statuses `candidate` and `accepted`. Mark returned matches with
   `retrieval_stage=initial`; preserve semantic status and source.
8. If the first round returns fewer than two distinct node IDs, derive an
   `expanded_term_plan` only from normalized terms, Node names, qualified names,
   file paths, and selected Context or Mapping fields returned by MCP. De-duplicate
   and keep at most three terms.
9. Call `semantic_term_search` for the expansion only when step 8 was triggered.
   De-duplicate by node and semantic ID and mark these matches
   `retrieval_stage=expanded`. If no Node is found, return `candidate_structure` or
   `not_found` according to `allow_structural_exploration`.
10. Select at most five Nodes, using `node_batch_get` when candidate details are
    incomplete, and call `traverse_graph` using the fixed intent
    strategy from the Skill. Pass the selected Node IDs, fixed allowed edge types,
    and the relevant budgets.
11. Gather Evidence IDs from all returned Nodes, Edges, and Mapping steps. Call
    `evidence_batch_get` once with `include_snippet=false`. Missing Evidence remains
    visible in limitations; do not access source code directly.
12. Return the result contract. A bound answer is `context_bound_result`; a
    structural fallback is `candidate_structure`. Include the snapshot, Context,
    Mapping IDs, matches, graph, Evidence, truncation, and limitations. The graph
    is the temporary subgraph returned by MCP; do not infer missing depths,
    semantic summaries, or truncation reasons locally. `find_paths` and
    `analyze_impact` are read-only helpers; `code_context_get` combines confirmed
    mappings, candidate structure, and a temporary graph without writing.

The short-term context selection is Query Skill orchestration state. It is not a
persisted confirmation record in Storage MCP. A candidate, stale, or rejected
mapping must remain labeled as such in the returned result and must not be
reported as a confirmed business fact.

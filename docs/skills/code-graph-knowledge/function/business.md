# Business Knowledge Route

Route order is `business_directory_get -> business_context_list -> business_mapping_list -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`.

Validate the repository and complete commit before the first call. Read the
directory for the requested scope and concepts, then list contexts. If the caller
did not provide `context_id` and more than one context matches, stop with
`needs_user_selection` and return the sorted candidates. Never choose one by name.

For a selected context, read mappings and preserve mapping status, source,
confidence, ordered steps, node IDs, edge IDs, and `evidence_refs`. A context with
no mapping may still produce technical candidate documents, but business rules
must say that the business mapping is missing and must not claim confirmation.

Search only terms supplied by the selected directory, context, mapping, or caller.
Fetch matched nodes, traverse graph context using fixed budgets, and fetch the
deduplicated evidence IDs from mappings, nodes, edges, and semantics. Preserve
missing evidence as `unresolved` and preserve graph truncation as `partial`.

Generate four documents per concept using the local templates:

- `overview.md`
- `business_rules.md`
- `tech_impl.md`
- `test_cases.md`

Aggregate only successful documents with explicit status. The result is Markdown
content plus a manifest; this route does not create files or publish them.

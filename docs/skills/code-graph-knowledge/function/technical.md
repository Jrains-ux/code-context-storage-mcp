# Technical Knowledge Route

Route order is `business_directory_get -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`. Context and mapping reads are
optional and are used only when a technical explanation needs business boundaries.

Require a complete Code Mining manifest and coverage artifact for the same
`repository_id` and `target_commit`. An incomplete mining run returns
`INPUT_ARTIFACT_INCOMPLETE`; a missing artifact returns
`INPUT_ARTIFACT_MISSING`. Do not infer implementation from names alone.

For every selected domain, generate six documents using local templates:

- `architecture.md`
- `data_model.md`
- `api_interface.md`
- `service_dependency.md`
- `performance.md`
- `error_handling.md`

Bind technical claims to node IDs, edge IDs, paths, and evidence references.
Preserve cross-module paths and all graph budget fields. Missing evidence is
`unverified` or `unresolved`; candidate and `ai_inferred` records remain visibly
candidate. Return content and the run manifest only. The caller owns persistence
and publication.

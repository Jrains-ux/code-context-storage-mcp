---
name: code-graph-knowledge
version: 1.0.0
description: Generate version-bound business and technical knowledge from stored code-graph context, mappings, semantics, nodes, graph paths, and evidence.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Code Graph Knowledge

Use this skill when an agent must generate business knowledge or technical
documentation from the versioned Storage MCP knowledge base. It returns Markdown
content and a structured run manifest to the caller. It does not write files,
publish documents, infer a missing commit, or inspect working-tree source.

## Boundary

Every request must provide a non-empty `repository_id` and a complete 40-character
`target_commit`. Every call must use that exact pair, and every returned record must
be checked against it. The skill uses only these seven read-only MCP tools:

`business_directory_get`, `business_context_list`, `business_mapping_list`,
`semantic_term_search`, `node_batch_get`, `graph_context_get`, and
`evidence_batch_get`.

The generated result is returned in memory. A caller or administrator may persist
the `documents`, `run-manifest.json`, process log, and coverage report separately.
The skill never opens SQLite, imports storage implementation modules, reads source
files, or invokes persistence and publication tools.

## Input

```json
{
  "repository_id": "orders",
  "target_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "run_id": "run-2026-08-23-001",
  "stage": "business|technical",
  "scope_id": "orders",
  "domain_id": null,
  "concept_ids": [],
  "context_id": null,
  "template_version": "1.0.0",
  "input_artifacts": ["docs/code-context/.../code-mining/run-manifest.json"]
}
```

Reject missing scope/domain inputs, missing artifacts, malformed commits, and
cross-version records before MCP retrieval. For `business`, each concept needs a
selected context or an explicit `needs_user_selection` outcome. For `technical`,
the Code Mining manifest and coverage artifact must be complete.

## Routing

- Business generation follows [function/business.md](function/business.md).
- Technical generation follows [function/technical.md](function/technical.md).
- MCP schemas are defined in [references/mcp-tool-contract.md](references/mcp-tool-contract.md).
- Returned manifests and documents follow [references/output-contract.md](references/output-contract.md).

## State and evidence

The state machine is `received -> validated -> loaded -> retrieving -> generating
-> aggregating -> completed|partial|needs_user_selection|failed`.

Only successful, explicitly statused sub-results may be aggregated. Candidate and
`ai_inferred` records remain candidates; they never become confirmed facts. Every
claim must retain `evidence_refs`; a missing or unresolved reference is labelled
`unverified` or `unresolved`. `truncated` and its reason are always exposed.

## Failure handoff

Failures include `code`, `message`, `retryable`, `details`, and `next_action`.
Temporary MCP I/O failures may be retried up to five times. Parameter, schema,
permission, version, and mapping-conflict failures are not retried. Missing input
artifacts, incomplete coverage, ambiguous contexts, unregistered tools, and budget
truncation stop or downgrade the run according to the route documents.


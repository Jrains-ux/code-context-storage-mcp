# MCP Protocol Errors and Publish Hardening Follow-up

## Scope Decision

The approved v1 contract and design define seven read tools and do not define `ingest` or `confirm`. They are out of scope for the current contract version; no current tool claims to provide them.

Queries resolve one published `snapshot_catalog` row through the repository active pointer. An explicit `snapshot_id` is accepted by query tools and must belong to the requested repository and `target_commit`. Every query response carries `execution_context` with `repository_id`, `source_revision`, `snapshot_id`, `config_version`, `tool_version`, and `query_trace_id`.

## Implemented Findings

- Published-query boundary: fixed by `Store.resolve_published_snapshot` and query handler envelopes.
- Publish race: fixed by the transactional active-pointer CAS in `Store.publish_snapshot`; parent mismatch is `CAS_VERSION_MISMATCH` and does not mutate active state.
- Idempotency race: fixed by migration 006 and `claim_idempotency` using `BEGIN IMMEDIATE`; states are `running`, `succeeded`, and `failed`, with payload conflicts isolated by the existing composite key.
- Error shape: fixed by `serialize_domain_error` and the FastMCP boundary. Known domain errors expose stable code, retryability, details, and execution context; unknown methods remain `-32601`.
- Query metadata: fixed with shared `truncation_reasons` and `degradation_reasons` arrays alongside boolean fields.
- Pytest collection: current repository already collects deterministically (`84 passed, 1 skipped` baseline); no package marker change was necessary.

## Verification

Focused protocol, execution-context, publish, idempotency, error, and metadata tests pass. The full suite is the final merge gate.

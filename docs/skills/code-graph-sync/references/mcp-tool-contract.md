# MCP Tool Contract

The six control-plane tools use these public fields:

| Tool | Required input | Purpose |
| --- | --- | --- |
| `update` | `context`, `operation_id`, `baseline_commit`, `target_commit`, `changes`, `scope`, `config_version` | Accept a versioned A/M/D/R manifest |
| `detect_conflicts` | `context`, `operation_id` | Read conflicts, stale mappings, and dependency closure |
| `check_coverage` | `context`, `operation_id` | Evaluate this run's `manifest_id` against an optional `threshold` |
| `publish` | `context`, `operation_id`, `run_id`, `manifest_id` | Atomically publish a validated manifest with CAS |
| `job` | `context`, `operation_id` | Read, retry, or cancel analysis execution |
| `status` | `context` | Read an operation or current revision status |

`context` contains `repository_id` and `target_commit`. `update` accepts optional
`idempotency_key`; `publish` accepts `manifest_id`, `run_id`, optional
`expected_parent_snapshot_id`, and an idempotency key. The manifest, run, scope,
config version, target commit, and every artifact item must agree. Idempotent
payload mismatch uses `IDEMPOTENCY_CONFLICT`. Publish gate failure uses
`SYNC_GATE_BLOCKED`; a stale parent uses `CAS_VERSION_MISMATCH`; truncated
dependency closure uses `INCOMPLETE_CLOSURE`.

The Skill may also use existing fact, semantic, graph, and Evidence tools listed in
`SKILL.md`. It never calls SQLite or Git as an MCP dependency.

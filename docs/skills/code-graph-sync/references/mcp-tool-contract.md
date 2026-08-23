# MCP Tool Contract

The six control-plane tools use these public fields:

| Tool | Required input | Purpose |
| --- | --- | --- |
| `update` | `context`, `operation_id`, `baseline_commit`, `target_commit`, `changes`, `scope`, `config_version` | Accept a versioned A/M/D/R manifest |
| `detect_conflicts` | `context`, `operation_id` | Read conflicts, stale mappings, and dependency closure |
| `check_coverage` | `context`, `operation_id` | Evaluate coverage against an optional `threshold` |
| `publish` | `context`, `operation_id` | Create an immutable snapshot after gates pass |
| `job` | `context`, `operation_id` | Read operation execution status |
| `status` | `context` | Read an operation or current revision status |

`context` contains `repository_id` and `target_commit`. `update` accepts optional
`idempotency_key`; `publish` accepts it as well. Idempotent payload mismatch uses
`IDEMPOTENCY_CONFLICT`. Publish gate failure uses `SYNC_GATE_BLOCKED`.

The Skill may also use existing fact, semantic, graph, and Evidence tools listed in
`SKILL.md`. It never calls SQLite or Git as an MCP dependency.

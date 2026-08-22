# Business Mining Input Contract

Input root:

```text
<repository_path>/docs/code-context/<repository_id>/<target_commit>/
```

Required identity fields are `repository_id`, a full `target_commit`, and selected `module_id` values. All Code Mining artifacts and MCP graph facts must match these fields.

For each selected Module, Business Mining requires its Code Mining Module Manifest, Task Manifests, process logs, decision-ledger/node-analysis output, edge-analysis output, semantic output, and coverage report. These prove completion, retries, and known gaps. It additionally reads `node`, `edge`, `evidence`, and `node_semantic` from MCP; those are the authoritative IDs used in business records.

Business Mining may read read-only context from other completed modules at the same commit. It records each input module in its Task Manifest and never changes ownership.

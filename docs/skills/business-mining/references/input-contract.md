# Business Mining Input Contract

Input root:

```text
<repository_path>/docs/code-context/<repository_id>/<target_commit>/
```

Required identity fields are `repository_id`, a full `target_commit`, and selected `module_id` values. All Code Mining artifacts and MCP graph facts must match these fields.

For each selected Module, Business Mining requires its Code Mining Module Manifest, Task Manifests, process logs, decision-ledger/node-analysis output, edge-analysis output, semantic output, and coverage report. These prove completion, retries, and known gaps. It additionally reads `node`, `edge`, `evidence`, and `node_semantic` from MCP; those are the authoritative IDs used in business records.

Business Mining may read read-only context from other completed modules at the same commit. It records each input module in its Task Manifest and never changes ownership.

Each Business Task must then create `business-mining/tasks/<task_id>/source-read-plan.json` from its candidate Context and graph subgraph. It must read every planned complete source file using `git show <target_commit>:<repository-relative-path>`, record the command and observation in `business-mining/process-log.md`, and create a matching completed `business-mining/source-investigation/<investigation_id>.json`. The task remains incomplete when any planned file is unread. Source reads are for business interpretation only and cannot create physical Node/Edge records.

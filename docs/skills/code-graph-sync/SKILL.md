---
name: code-graph-sync
version: 1.0.0
description: Synchronize versioned code graph context through the Sync control plane.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Code Graph Sync

Use this skill when an external AI needs to synchronize stored code context for a
repository revision. The skill orchestrates source-change detection, `update`,
semantic refresh, closure checks, conflict detection, coverage gates, `publish`,
`job`, and `status`. It never opens SQLite, reads or writes the working tree, or
executes Git commands directly. Git and source analysis belong to the bootstrap
pipeline that supplies the change manifest and analysis results.

Its permitted MCP tools are `update`, `detect_conflicts`, `check_coverage`,
`publish`, `job`, `status`, `code_facts_validate`, `code_facts_commit`,
`edge_validate`, `edge_batch_upsert`, `node_semantic_validate`,
`node_semantic_batch_upsert`, `graph_context_get`, `node_batch_get`,
`evidence_batch_get`, and `semantic_fts_rebuild`.

Every call must preserve the same `repository_id` and complete `target_commit`.
The control plane owns task state and immutable snapshot metadata; the Skill owns
routing and orchestration only.

## Required Resources

- [function/workflow.md](function/workflow.md)
- [references/mcp-tool-contract.md](references/mcp-tool-contract.md)
- [references/result-contract.md](references/result-contract.md)
- [scripts/validate_skill_structure.py](scripts/validate_skill_structure.py)

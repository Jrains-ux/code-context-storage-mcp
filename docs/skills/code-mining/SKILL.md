---
name: code-mining
version: 2.0.0
description: Use when an existing Bootstrap run has a valid module Manifest and AI-executable Node Definition Rules, and one-file-at-a-time AI analysis must produce code facts, relationships, and candidate node semantics with auditable decision coverage. Do not use it to discover node rules, approve semantics, or write semantic full-text indexes.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Code Mining

## Scope

Use this skill after Mining Skill has validated the current Bootstrap handoff and requested one module. Code Mining selects that module from the Global Manifest and materializes its own Module Manifest; it may not change the module boundary or move files between modules. A serial AI child agent then reads one complete file at a time and creates Nodes, Evidence, a decision ledger, edges, and candidate semantics.

Do not use it to discover rules, directly access storage tables, or accept/reject semantics. Code Mining submits `node_semantic(status=candidate)`; Storage MCP automatically derives `semantic_fts` after a successful semantic upsert. Code Mining must never write the derived index directly.

## Routing

This skill has one operation: mine one module. Read [function/mine-module.md](function/mine-module.md).

## Required Resources

- [templates/task-manifest.json](templates/task-manifest.json)
- [templates/task-plan.json](templates/task-plan.json)
- [templates/edge-analysis-plan.json](templates/edge-analysis-plan.json)
- [templates/ai-analysis-result.json](templates/ai-analysis-result.json)
- [references/node-schema-contract.md](references/node-schema-contract.md)
- [references/semantic-contract.md](references/semantic-contract.md)
- [references/edge-contract.md](references/edge-contract.md)
- [references/mcp-tool-contract.md](references/mcp-tool-contract.md)
- [scripts/validate_artifacts.py](scripts/validate_artifacts.py)
- [templates/node-analysis.json](templates/node-analysis.json)
- [templates/process-log.md](templates/process-log.md)
- [scripts/validate_node_analysis.py](scripts/validate_node_analysis.py)
- [scripts/initialize_module_manifest.py](scripts/initialize_module_manifest.py)
- [scripts/apply_ai_analysis_result.py](scripts/apply_ai_analysis_result.py)

## Output Location

Write artifacts only under `<repository_path>/docs/code-context/<repository_id>/<target_commit>/code-mining/`. Read Bootstrap handoff artifacts only from the sibling `bootstrap/` directory. Mining Skill is the external orchestrator: Code Mining returns its module status to Mining and never invokes Business Mining or writes `mining/**` or `business-mining/**`. Business Mining consumes Module/Task Manifests, decision ledgers, analysis results, process logs, failure records, and coverage reports from this directory read-only. See [Skill Output Contract](../../skill-output-contract.md).

## Gotchas

- Completion is a hard gate: when a review finds any blocking gap, repeat review -> fix -> regression until every blocking gap is resolved. Do not report the Skill as complete after a partial repair.
- Read source only with `git show <target_commit>:<relative-path>`; never use mutable working-tree content.
- Node discovery is AI-owned but rule-bound. AI must create Nodes only under confirmed Node Definition Rules and must record a decision for every identified source candidate.
- Every stage must write a durable process handoff artifact before the next stage begins. Later Agents read the process log and stage artifacts; they must not rely on prior conversation memory.
- `code-mining/process-log.md` records run/module aggregation and completion. `code-mining/artifacts/<module_id>/<file_id>/process-log.md` records the file-stage handoff; neither replaces the other.
- Every AI edge is `active`, `ai_inferred`, and `is_heuristic=true`; it must satisfy the relation matrix and cite evidence.
- A file is not complete until node extraction, edge analysis, and candidate semantic generation all succeed.

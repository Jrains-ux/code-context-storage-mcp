---
name: business-mining
version: 1.0.0
description: Use after Code Mining has completed one or more modules to turn versioned code facts and its durable analysis artifacts into evidence-linked business scope, domain, concept, context, and candidate biz_mapping records. Do not use it to discover physical nodes or edges, alter module boundaries, approve candidates, or access database tables directly.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Business Mining

## Scope

Business Mining starts only when Mining Skill has confirmed all selected Code Mining modules completed at one commit. It consumes both Code Mining handoffs: its Module/Task Manifests, decision ledgers, file analysis artifacts, process logs, failures, and coverage reports; and the same-commit physical facts read through MCP: `node`, `edge`, `evidence`, and `node_semantic`.

It writes only under `<repository_path>/docs/code-context/<repository_id>/<target_commit>/business-mining/` and uses MCP only for read-only graph context and business-layer validation/persistence. It does not create Node/Edge records, update physical payloads, define Node Rules, change modules, write `semantic_fts`, or mark a business mapping `accepted`.

## Routing

This skill has one operation: mine business knowledge for selected completed Modules. Read [function/mine-business.md](function/mine-business.md).

## Required Resources

- [templates/run-manifest.json](templates/run-manifest.json)
- [templates/module-manifest.json](templates/module-manifest.json)
- [templates/task-manifest.json](templates/task-manifest.json)
- [templates/business-candidates.json](templates/business-candidates.json)
- [templates/concepts.json](templates/concepts.json)
- [templates/contexts.json](templates/contexts.json)
- [templates/mappings.json](templates/mappings.json)
- [templates/coverage-report.json](templates/coverage-report.json)
- [templates/process-log.md](templates/process-log.md)
- [templates/source-read-plan.json](templates/source-read-plan.json)
- [templates/source-investigation.json](templates/source-investigation.json)
- [references/input-contract.md](references/input-contract.md)
- [references/mcp-tool-contract.md](references/mcp-tool-contract.md)
- [references/mcp-parameter-contract.json](references/mcp-parameter-contract.json)
- [references/mcp-usage.md](references/mcp-usage.md)
- [scripts/validate_artifacts.py](scripts/validate_artifacts.py)
- [scripts/validate_skill_structure.py](scripts/validate_skill_structure.py)
- [scripts/run_mcp_tool.py](scripts/run_mcp_tool.py)

## Hard Rules

- Use Code Mining artifacts for completeness and failure gaps; use MCP facts for physical object references. Neither source replaces the other.
- Each stage writes JSON plus an append-only process-log entry before another Agent uses it. Conversation memory is not a handoff.
- A business conclusion must cite evidence. AI-created records use `source=ai_inferred` and `status=candidate`.
- Module is an execution and coverage boundary, not a business boundary. Contexts and mappings may span modules at the same commit.
- Each Task must write `tasks/<task_id>/source-read-plan.json` before inference, then read every planned complete immutable file only with `git show <target_commit>:<path>`. Each read must create a completed `source-investigation/<investigation_id>.json` and append `process-log.md`; a Task cannot complete until every planned file and every mapping step is traceable to a completed investigation and Evidence. Tasks never share or overwrite source plans.
- `business-mining/run-manifest.json` records only local Business Mining stages and references `mining/run-manifest.json`; Mining retains authoritative cross-Skill state.
- Source inspection cannot create Node or Edge facts, alter `node.payload`, or replace the target commit with working-tree content. A missing physical relation is written to `unresolved_physical_fact_gaps` for Code Mining.
- A Task is a business candidate/context/subgraph, never a mechanical file split. Run at most one child Agent at a time; retry failures at most five times.
- Completion is prohibited until validation, persistence, process logs, and coverage reports succeed.

## Gotchas

- A Code Mining module with stored Nodes but no completed manifest or coverage report is an incomplete input, not a completed module.
- A shared method does not prove shared business Context. Keep context-specific triggers, conditions, and steps separate.
- Do not invent a missing Edge after inspecting source. Record an unresolved physical-fact gap for Code Mining.
- `steps[]` is the sole business-process source in a mapping; top-level nodes and edges are derived lookup indexes only.

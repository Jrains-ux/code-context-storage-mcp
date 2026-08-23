---
name: mining
version: 1.0.0
description: Use after Bootstrap produces a valid immutable handoff to orchestrate Code Mining before Business Mining across selected modules. Do not use it to extract code facts, infer business mappings, or change upstream artifacts.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Mining

## Scope

Mining owns the cross-Skill lifecycle under `mining/**`. It reads the Bootstrap handoff read-only, dispatches Code Mining for selected modules, validates their durable results, then dispatches Business Mining only for completed selected modules. It never writes `bootstrap/**`, `code-mining/**`, or `business-mining/**`.

## Routing

This skill has one operation: run the mining lifecycle. Read [function/run-mining.md](function/run-mining.md).

## Required Resources

- [templates/run-manifest.json](templates/run-manifest.json)
- [templates/process-log.md](templates/process-log.md)
- [templates/coverage-report.json](templates/coverage-report.json)
- [scripts/validate_run_manifest.py](scripts/validate_run_manifest.py)
- [scripts/validate_skill_structure.py](scripts/validate_skill_structure.py)

## Hard Rules

- Inputs are `repository_path`, `repository_id`, full `target_commit`, `bootstrap_directory`, `selected_modules`, `code_mining_config`, `business_mining_config`, and mode `full`, `code_only`, `business_only`, or `resume`.
- `business_only` requires completed Code Mining manifests and coverage for every selected module. `resume` retains the same `run_id` and full immutable `target_commit`; a revision change is a new run.
- State transitions are `pending`, `bootstrap_validated`, `code_mining_running`, `code_mining_completed`, `business_mining_running`, `completed`, `failed`, and `blocked`.
- A required Code Mining failure blocks Business Mining. An unresolved commit or artifact ownership contract fails the run before dispatch.
- Every stage appends an entry to `mining/process-log.md` before its successor starts. Retries target only the failed stage and cannot exceed the configured maximum.

## Gotchas

- The top-level run manifest is authoritative only for cross-Skill state; the worker manifests retain their local execution detail.
- A completed business result cannot compensate for an incomplete selected Code Mining module.
- All handoffs are read-only and must identify the identical full `target_commit`.

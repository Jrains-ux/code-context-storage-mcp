---
name: code-graph-bootstrap
version: 2.0.0
description: Use when a local repository needs an initial full code-analysis inventory for a branch or commit, or needs to discover AI-executable Node Definition Rules before Code Mining. It fixes the Git revision, discovers modules and source files with scripts, creates two-level manifests, and can produce confirmed Node Definition Rules. Do not use it to extract nodes or edges, update an existing graph incrementally, ingest data, or publish a snapshot.
tools: Read, Write, Edit, Bash, Grep, Glob, Agent
---

# Code Graph Bootstrap

## Scope

Use this skill for a first full inventory or a fresh re-inventory of a local repository at one immutable Git commit.

Do not use it for these cases:

- Extracting `node`, `edge`, `evidence`, or `node_semantic` artifacts. Mining subagents own that work.
- Incrementally applying A/M/D/R changes to an existing inventory.
- Importing artifacts into storage or publishing a code-graph snapshot.
- Extracting nodes from source files. `setting_up` discovers rules; Code Mining executes them.

Typical triggers:

- "Build a complete code-analysis manifest for this repository."
- "Re-inventory this branch and show any files Mining could not process."

## Shared Contract

- Resolve a branch or tag to `target_commit` before scanning. All manifests in one run use that commit.
- The file inventory is script-owned. Module boundaries are AI-proposed from inventory/build evidence and validator-owned after materialization; do not accept an AI plan with omitted, duplicate, ambiguous, or unassigned files.
- Module boundaries are AI-proposed from inventory/build evidence and validator-owned after materialization. Every file must be assigned exactly once, or remain explicitly ambiguous/unassigned and block completion.
- Each in-scope file has exactly one owning module and exactly one file status in its module manifest.
- Mining subagents may read any module to understand cross-module dependencies, but may write only their assigned module manifest and its artifact directory.
- A file may transition only from `pending` to `completed` or `failed`. A failed file requires `failure_reason`.
- A module is `completed` only when all owned files are `completed`; otherwise it is `failed` if any file failed, or `pending`.
- The global run is `completed` only when every module is completed. No file may be silently skipped.
- A confirmed Node Definition Rule must be AI-executable: it declares a language, candidate object, one of the six node kinds, a fine-grained sub-kind, creation/exclusion conditions, required direct facts, uncertainty policy, and evidence.
- `setting_up` may inspect representative source samples to discover rules, but it must not create `node`, `edge`, `evidence`, or `node_semantic` records.

## Routing

Choose exactly one operation:

| User intent | Operation | Read |
| --- | --- | --- |
| Create or resume a full repository file inventory | `bootstrap` | [function/bootstrap.md](function/bootstrap.md) |
| Discover or update the machine-executable rules used to find nodes before Code Mining | `setting_up` | [function/setting_up.md](function/setting_up.md) |

Do not combine the two operations unless the user explicitly asks for both. `setting_up` requires an existing valid Bootstrap run directory.

## Required Local Resources

- [templates/global-manifest.json](templates/global-manifest.json)
- [templates/module-manifest.json](templates/module-manifest.json)
- [templates/module-plan.json](templates/module-plan.json)
- [references/manifest-contract.md](references/manifest-contract.md)
- [scripts/validate_manifests.py](scripts/validate_manifests.py)
- [templates/node-rules.json](templates/node-rules.json)
- [references/node-rule-contract.md](references/node-rule-contract.md)
- [scripts/validate_node_rules.py](scripts/validate_node_rules.py)

The validation scripts use only Python 3 standard-library modules. Run them with `python`, not PowerShell.

## Gotchas

- Do not record a movable branch name as the only version identity. Resolve it to an immutable commit first.
- Do not place file lists in the global manifest. The module manifest is the sole source of truth for owned files and file statuses.
- Do not mark a module complete from an agent's narrative. Derive it from the file statuses.
- Do not block a Mining subagent from reading another module. Restrict writes, not read access, so cross-module relationships remain discoverable.
- Do not emit prose-only rules. Every confirmed rule must pass `validate_node_rules.py` before Code Mining may consume it.
- Do not let `setting_up` infer a rule from a filename alone. Use filenames to select samples, then require source, build, or configuration evidence for confirmation.

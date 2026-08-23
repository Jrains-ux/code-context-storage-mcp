---
name: code-graph-eval
description: Run black-box version-bound evaluation of code graph search, query, and confirm protocol paths.
---

# Code Graph Evaluation

Use this skill to evaluate a published code-graph interface against a versioned
golden set. It is black-box: it invokes MCP tools only and does not inspect
implementation files or persistence internals.

The runner evaluates `search`, `query`, and `confirm` cases through the tool
names bound by each golden case. Every request carries `repository_id` and
`target_commit`. A missing tool or unavailable confirmation path is recorded as
`unsupported` or `degraded`; it is never converted into a successful result.

Read [function/run-evaluation.md](function/run-evaluation.md) and the three
contracts in `references/` before execution.

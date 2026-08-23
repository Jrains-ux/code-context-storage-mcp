# Code Context Skill Output Contract

All analysis artifacts for a repository revision are written under:

```text
<repository_path>/docs/code-context/<repository_id>/<target_commit>/
```

`target_commit` is a full immutable SHA. The paths below are owned by one Skill only:

```text
bootstrap/
  global-manifest.json
  settings/node-rules.json
  coverage-report.json|md
code-mining/
  modules/<module_id>/manifest.json
  modules/<module_id>/tasks/<task_id>/manifest.json
  artifacts/<module_id>/<file_id>/...
  process-log.md                         # run/module aggregation handoff
  artifacts/<module_id>/<file_id>/process-log.md # file-stage handoff
  coverage-report.json|md
mining/
  run-manifest.json
  process-log.md
  coverage-report.json|md
business-mining/
  run-manifest.json
  module-manifests/<module_id>.json
  tasks/<task_id>/manifest.json
  tasks/<task_id>/source-read-plan.json
  candidates/ concepts/ contexts/ mappings/
  source-investigation/<investigation_id>.json
  process-log.md
  coverage-report.json|md
```

Bootstrap writes only `bootstrap/**`; Mining writes only `mining/**`; Code Mining writes only `code-mining/**`; Business Mining writes only `business-mining/**`. A later Skill reads upstream artifacts read-only.

Ownership is exclusive: `mining/**` is the only cross-Skill lifecycle area, `code-mining/process-log.md` is the run/module completion report while each file has its own artifact log, and each Business Task owns its own source plan. For example, these are invalid:

- Mining Skill writes `bootstrap/global-manifest.json`.
- Two Business Tasks share or overwrite one root `business-mining/source-read-plan.json`.
- A file-level Code Mining process log replaces the required module/global completion report.

Business Mining consumes both Code Mining handoff categories:

1. The durable artifacts: Module/Task Manifests, decision ledgers, Node/Edge/Semantic analysis results, logs, failures, and coverage reports.
2. The authoritative graph facts from MCP: `node`, `edge`, `evidence`, and `node_semantic` for the same repository and commit.

Storage facts do not prove Code Mining coverage, and process artifacts do not replace physical object references. JSON is required for manifests, statuses, structured results, and coverage; Markdown is reserved for reports and process logs that reference their JSON inputs/outputs.

For every Business Mining Task, `business-mining/tasks/<task_id>/source-read-plan.json` is the complete immutable-source read scope. Each planned file must have a completed `business-mining/source-investigation/<investigation_id>.json` created from exactly `git show <target_commit>:<repository-relative-path>`, and a corresponding process-log entry. A Task is not complete until all its planned files are completed and every `biz_mapping.steps[]` references a completed investigation and Evidence.

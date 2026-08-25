# Code Context Skill 输出契约

## 1. 目的

Bootstrap、Code Mining 和 Business Mining 必须使用同一份可审计的运行目录。Skill 的结构化输出不得只留在 Agent 对话、临时目录或未约束的任意 `output_dir`。

## 2. 固定根目录

对仓库 `<repository_path>`、仓库标识 `<repository_id>` 和完整 Git commit `<target_commit>`，唯一运行根目录为：

```text
<repository_path>/docs/code-context/<repository_id>/<target_commit>/
```

`target_commit` 必须是完整 SHA。不同 commit 不得复用同一目录；同一 commit 的恢复运行只能在既有目录中继续，并保留已有失败和过程记录。

`docs/code-context/` 是分析工件目录，不属于目标 commit 的源码输入。所有源码证据仍只从 `git show <target_commit>:<path>` 读取。

## 3. 目录所有权

```text
docs/code-context/<repository_id>/<target_commit>/
├── bootstrap/
│   ├── global-manifest.json
│   ├── coverage-report.json
│   ├── coverage-report.md
│   └── settings/node-rules.json
├── code-mining/
│   ├── modules/<module_id>/manifest.json
│   ├── modules/<module_id>/tasks/<task_id>/manifest.json
│   ├── artifacts/<module_id>/<file_id>/...
│   ├── process-log.md
│   └── coverage-report.json|md
└── business-mining/
    ├── run-manifest.json
    ├── module-manifests/<module_id>.json
    ├── tasks/<task_id>/manifest.json
    ├── candidates/...
    ├── concepts/...
    ├── contexts/...
    ├── paths/...
    ├── mappings/...
    ├── source-investigation/...
    ├── process-log.md
    └── coverage-report.json|md
```

| Owner | May write | Must consume |
|---|---|---|
| Bootstrap | `bootstrap/**` | repository inventory and target commit |
| Code Mining | `code-mining/**` | `bootstrap/global-manifest.json`, `bootstrap/settings/node-rules.json` |
| Business Mining | `business-mining/**` | Bootstrap manifests/rules and Code Mining manifests, artifacts, reports, plus graph facts through MCP |

No skill may overwrite another Skill's directory. Cross-skill data is consumed read-only.

## 4. Required handoff

Business Mining must consume both categories of Code Mining output:

1. **Durable run artifacts**: Module Manifest, Task Manifest, file status, retry/failure reason, process log, coverage report, node-analysis result, edge-analysis result, and candidate semantic result.
2. **Persisted graph facts through MCP**: `node`, `edge`, `evidence`, and `node_semantic(candidate)` for the same repository and commit.

The durable artifacts establish analysis completeness and failure gaps. MCP facts are the authoritative physical graph objects used by mappings. A Business Mining run cannot treat a module as complete solely because records happen to exist in storage.

## 5. File-level rules

- JSON is the mandatory format for status, manifests, structured analysis, candidate records, and coverage metrics.
- Markdown is allowed only for human-readable reports and append-only process logs; it must reference the corresponding JSON artifacts.
- Every structured output includes `repository_id`, `target_commit`, owner Skill, producing stage, status, and input artifact paths or IDs.
- All paths stored in artifacts are repository-relative except the single `repository_path` in the Bootstrap manifest.
- A failed stage writes its structured failure record before retrying. A retry creates a new attempt artifact; it does not silently replace previous evidence.

## 6. Completion and publication

The `docs/code-context/...` artifacts are working and audit outputs, not publication of a source snapshot. Analysis completion requires each owning Skill's manifests and coverage reports to pass validation. Only accepted business mappings may later drive `business_fts`; neither Bootstrap nor Code Mining nor Business Mining writes that index directly.

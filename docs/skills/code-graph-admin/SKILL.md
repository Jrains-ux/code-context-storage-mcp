---
name: code-graph-admin
description: 当用户需要管理代码图谱状态、检查同步冲突或覆盖率、查看发布快照状态，或明确要求重建语义索引时使用；不用于业务代码查询、代码图谱构建、增量分析、快照删除/切换、stale 映射写入、健康检查或数据导出。
tools: Read, Bash, Grep, Glob
---

# Code Graph Admin

## description

这个 Skill 是代码上下文知识库的运维控制面。它只对固定的
`repository_id + target_commit` 编排已注册的 MCP Tool，负责识别管理意图、补齐参数、执行检查、保留不确定性并解释结果。

应触发的用户原话包括：

- “查看 repo-a 在 commit-123 的代码图谱同步状态。”
- “检查这次同步有没有冲突、stale mapping 和覆盖率问题。”
- “明确重建 repo-a 在 commit-123 的语义 FTS 索引。”

不得触发的相似场景包括：

- “查询关单流程对应的代码调用链。”这是 `code-graph-query` 的职责。
- “从源码初始化代码图谱。”这是 `code-graph-bootstrap` 的职责。
- “同步 Git 变更并重新分析文件。”这是 `code-graph-sync` 的职责；本 Skill 只检查已存在的同步操作。
- “删除或切换历史快照、清理 stale 映射、健康检查或导出 JSON/CSV。”当前 MCP 没有这些 Tool，本 Skill 必须返回 `unsupported`，不能模拟执行。

本 Skill 不直连 SQLite，不执行 Git，不读取工作区源码，不调用未注册 Tool，也不把 `candidate`、`ai_inferred`、`stale` 或缺失 Evidence 自动说成已确认事实。

## 前置条件

1. 读取 [references/mcp-tool-contract.md](references/mcp-tool-contract.md)，确认当前 Tool 名称和 required 字段。
2. 确认请求包含非空的 `repository_id` 和完整的 `target_commit`。
3. `job`、`detect_conflicts` 和 `check_coverage` 需要非空 `operation_id`；`status` 可在没有 `operation_id` 时查询当前版本状态。
4. 重建索引前确认用户明确要求执行有持久化副作用的 `semantic_fts_rebuild`。
5. 执行 `python docs/skills/code-graph-admin/scripts/validate_skill_structure.py`，失败时不得继续调用 MCP。

## 主流程

详细路由和错误处理见 [function/admin-workflow.md](function/admin-workflow.md)。

### Tool 白名单

本 Skill 只能调用以下五个已注册 Tool：

- `status`
- `job`
- `detect_conflicts`
- `check_coverage`
- `semantic_fts_rebuild`

### 统一上下文

每次调用都传递同一个上下文：

```json
{
  "repository_id": "<repository>",
  "target_commit": "<immutable revision>"
}
```

禁止跨 `repository_id` 或 `target_commit` 拼接状态、冲突、覆盖率、快照和索引统计。

### 结果规则

结果必须保留 MCP 的原始状态、`error`、`retryable`、`truncated` 和来源 Tool。只有 `check_coverage.passed == true`、无冲突、无 stale 映射且未截断时，才能给出“可发布”解释；只有 MCP 返回 `status: published` 时才能说已发布。

## 异常处理

| 失败场景 | 处理策略 |
|---|---|
| 缺少 `repository_id` 或 `target_commit` | 停止调用并要求补齐，不猜测版本 |
| 需要任务的操作缺少 `operation_id` | 停止调用并要求补齐 |
| 操作不存在 | 返回 MCP 的 `not_found` 错误和 `retryable`，不重试不可重试错误 |
| `detect_conflicts` 返回 stale 或缺失 Evidence | 标记 `blocked`，原样展示对象和证据缺口 |
| 依赖闭包被截断 | 标记 `truncated`/`blocked`，不能解释为完整检查通过 |
| MCP Tool 未注册或 schema 不一致 | 返回 `unsupported`/`contract_error`，停止后续调用 |
| 用户请求快照删除、切换、stale 清理、健康检查或导出 | 返回 `unsupported`，明确当前 MCP 未提供对应能力 |
| 用户要求重建索引但未明确授权 | 先请求确认，不调用 `semantic_fts_rebuild` |

## Gotchas

- `status` 的 `snapshot_id` 只表示该同步操作关联的快照，不代表存在快照目录管理能力。
- `detect_conflicts` 是检查 Tool，不是 stale 映射清理 Tool；返回 stale ID 不能被当成清理已完成。
- `check_coverage` 通过只表示当前同步门禁通过，不等于 `publish` 已执行。
- `semantic_fts_rebuild` 会刷新派生索引；只有用户明确要求时才能调用，且结果不能替代源语义记录。
- 任何候选、AI 推断、过期、缺失 Evidence 或截断结果都必须在输出中保持可见。

## 输出

输出按以下顺序组织：操作名称、`repository_id`、`target_commit`、operation_id（如有）、调用的 Tool、MCP 原始关键字段、状态解释、阻塞原因和下一步建议。完整字段定义见 [references/result-contract.md](references/result-contract.md)。
# Sync control-plane invariant

Administrative operations must preserve analysis-run, artifact-manifest, staging
snapshot, and active-pointer boundaries. Direct writes to `published` snapshots are
invalid; publication must pass manifest validation and parent CAS in one SQLite
transaction. Error responses expose a stable domain code and structured details.
The current Admin boundary does not implement snapshot list/switch/delete, stale mapping cleanup, health check, or JSON/CSV export. These operations are explicit `unsupported` responses.

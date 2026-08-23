# Code Graph Admin Skill 设计 v2

## 1. 目标

创建 `code-graph-admin` Skill，作为代码上下文知识库的运维控制面。Skill 通过已注册的 MCP Tool 检查固定仓库版本的同步状态、冲突、stale 映射和覆盖率，并在用户明确要求时重建语义 FTS 索引。

本版本只编排目标 MCP 项目当前已经注册且有测试证据的 Tool，不修改 MCP 生产代码，不虚构设计文档中尚未实现的运维接口。

## 2. 适用范围

### 支持

- 查看指定 `repository_id + target_commit` 的同步状态：`status`
- 查看指定同步任务状态：`job`
- 检查同步冲突、stale 映射和依赖闭包：`detect_conflicts`
- 检查覆盖率和发布门禁：`check_coverage`
- 用户明确要求时重建语义索引：`semantic_fts_rebuild`

### 不支持

- 快照目录、切换、删除和历史清理
- stale 映射重新确认或清理
- 通用健康检查
- JSON/CSV 导出
- 直接修改节点、边、业务映射或业务语义
- 直接访问 SQLite、Git 或工作区源码

对未支持操作返回结构化 `unsupported` 结果，并列出缺少的 MCP Tool；不得模拟成功。

## 3. 调用边界

所有状态和只读检查调用都必须携带完整的 `repository_id` 与 `target_commit`，并在结果中保留这两个字段。需要同步任务的操作还必须携带 `operation_id`。`semantic_fts_rebuild` 是有持久化副作用的操作，只能在用户明确要求重建或刷新索引时调用。

Skill 只负责自然语言意图识别、参数补齐、操作路由、结果聚合和解释。MCP 负责 schema 校验、版本隔离、确定性查询和存储操作。

## 4. Tool 映射

| Skill 操作 | MCP Tool | 输入 | 关键输出 | 判断 |
| --- | --- | --- | --- | --- |
| 查看版本状态 | `status` | `context`，可选 `operation_id` | `status`、`snapshot_id`、`error`、`retryable` | 复用 |
| 查看任务状态 | `job` | `context`、`operation_id` | `status`、`error`、`retryable` | 复用 |
| 检查冲突 | `detect_conflicts` | `context`、`operation_id` | `conflicts`、`stale_mappings`、`dependency_closure`、`truncated` | 复用 |
| 检查覆盖率 | `check_coverage` | `context`、`operation_id`、可选 `threshold` | `coverage`、`threshold`、`passed`、`truncated` | 复用 |
| 重建语义索引 | `semantic_fts_rebuild` | `repository_id`、`target_commit`、可选 `include_statuses` | `indexed_semantics`、`indexed_terms`、`indexed_entries`、移除统计 | 复用 |
| 快照管理 | 无 | - | `unsupported` | 不新增入口 |
| stale 处置 | 无写入 Tool | - | `unsupported` 或只读检查结果 | 不越界 |
| 健康检查 | 无 | - | `unsupported` | 不新增入口 |
| 数据导出 | 无 | - | `unsupported` | 不新增入口 |

## 5. 路由与流程

1. 解析用户意图，识别操作类型。
2. 校验仓库上下文；缺少 `repository_id` 或 `target_commit` 时暂停并要求补齐。
3. 对 `job`、`detect_conflicts`、`check_coverage` 校验 `operation_id`。
4. 调用 MCP Tool，保持同一仓库和 commit，不跨版本拼接结果。
5. 汇总结果，显式展示 `candidate`、`stale`、缺失 Evidence、`truncated`、`degraded` 和错误状态。
6. 只有在 `check_coverage.passed == true` 且无冲突或截断时，才能描述为可发布；不能把 `status=published` 之外的状态表述为已发布。

## 6. 状态和错误

Skill 保留 MCP 的 `absent`、`accepted`、`blocked`、`ready_to_publish`、`published` 和 `unsupported` 状态。MCP 错误必须原样保留 `error` 与 `retryable`，不能吞掉错误或自动重试不可重试错误。

遇到以下情况必须停止当前操作并返回原因：上下文不完整、任务不存在、版本不一致、同步门禁失败、存在 stale 映射、依赖闭包被截断、Tool 未注册或 MCP 返回不可重试错误。

## 7. 输出契约

Skill 输出为结构化 Markdown/JSON 混合结果：先给出操作和上下文，再给出 MCP 原始关键字段，最后给出基于字段的解释和下一步建议。所有结果必须携带来源 Tool；不确定性和不支持状态可见。

## 8. 文件布局

```text
docs/skills/code-graph-admin/
├── SKILL.md
├── function/admin-workflow.md
├── references/mcp-tool-contract.md
├── references/result-contract.md
├── scripts/validate_skill_structure.py
└── tests/test_skill_contract.py
```

## 9. 验收标准

- Skill 只引用当前 `tools/list` 中注册的五个 Tool。
- 每个 required 字段与当前 schema 一致。
- Skill 不直连 SQLite、Git 或工作区源码。
- 不支持的 Admin 操作不会被伪装为成功。
- 上下文、状态、错误、stale 和截断字段在文档与测试中使用完全一致的名称。
- 结构校验、Skill 契约测试、项目测试、Python 编译检查和 `git diff --check` 通过。

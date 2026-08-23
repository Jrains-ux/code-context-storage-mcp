# Result Contract

## Common Result Fields

控制面结果在 operation 已知时应保留：

| 字段 | 语义 |
|---|---|
| `repository_id` | 仓库隔离键 |
| `target_commit` | 读取或检查的固定源码版本 |
| `operation_id` | 同步操作标识，可能为 `null` |
| `status` | `absent`、`accepted`、`blocked`、`ready_to_publish` 或 `published` |
| `truncated` | 结果或依赖闭包是否被截断 |
| `error` | 结构化错误或 `null` |
| `retryable` | 错误是否允许调用方重试 |

## Check Results

`detect_conflicts` 的关键字段：

- `conflicts`：冲突项，包括 stale node、stale edge、missing Evidence 等。
- `stale_mappings`：因源码变化而需重新确认的 Mapping ID；出现时不能说清理已完成。
- `dependency_closure`：本次检查得到的节点和边集合。
- `truncated`：闭包不完整时为 `true`，必须标记阻塞。

`check_coverage` 的关键字段：

- `coverage`：`files`、`nodes`、`edges`、`evidence`、`semantics` 覆盖率。
- `threshold`：实际使用的门槛。
- `passed`：服务端发布门禁判定。
- `truncated`：依赖检查是否被截断。

`status` 和 `job` 的关键字段：`status`、`snapshot_id`、`error`、`retryable`。只有 `status=published` 才能描述为已发布。

## Index Rebuild Results

`semantic_fts_rebuild` 返回版本上下文及索引统计，例如 `indexed_semantics`、`indexed_terms`、`indexed_entries`、`removed_entries` 和 `removed_stale_entries`。这些数字只说明派生索引状态，不等于语义记录已被人工确认。

## Uncertainty Rules

`candidate`、`ai_inferred`、`stale`、缺失 Evidence、`truncated` 和 `degraded` 必须原样保留并显式展示。不得把候选结果、AI 推断或部分闭包自动表达为 confirmed fact。未注册能力使用 `status=unsupported`，不能伪造空列表或成功结果。
### Current Admin Boundary

The registered Admin surface is limited to orchestration of existing MCP tools. `snapshot_list`, `snapshot_switch`, `snapshot_delete`, `stale_mapping_cleanup`, `health_check`, `export_json`, and `export_csv` return the structured `unsupported` result with `UNSUPPORTED_OPERATION`; callers must not infer direct database access.

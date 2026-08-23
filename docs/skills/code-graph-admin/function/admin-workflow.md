# Admin Workflow

## 1. 识别操作

将请求归一为以下操作之一：

| 用户意图 | 调用 | 前置参数 |
|---|---|---|
| 查看版本/当前同步状态 | `status` | `repository_id`、`target_commit`；可选 `operation_id` |
| 查看同步任务 | `job` | `repository_id`、`target_commit`、`operation_id` |
| 检查冲突和 stale 映射 | `detect_conflicts` | `repository_id`、`target_commit`、`operation_id` |
| 检查覆盖率/发布门禁 | `check_coverage` | `repository_id`、`target_commit`、`operation_id`；可选 `threshold` |
| 重建语义 FTS | `semantic_fts_rebuild` | `repository_id`、`target_commit`；可选 `include_statuses`，且需明确确认 |

以下操作当前不支持：快照删除、快照切换、健康检查、JSON/CSV 导出、stale 映射清理。对这些请求返回：

```json
{
  "status": "unsupported",
  "operation": "<requested operation>",
  "reason": "当前 MCP 未注册对应 Tool",
  "available_tools": ["status", "job", "detect_conflicts", "check_coverage", "semantic_fts_rebuild"]
}
```

## 2. 校验上下文

先确认 `repository_id` 和 `target_commit` 都是非空字符串。构造唯一上下文并在本次流程中复用：

```json
{"repository_id": "repo-a", "target_commit": "commit-123"}
```

不得从其他仓库或 commit 补齐字段。`job`、`detect_conflicts` 和 `check_coverage` 缺少 `operation_id` 时停止；`status` 没有 operation_id 时允许查询该版本最新状态。

## 3. 执行检查

- `status`：读取状态和 `snapshot_id`。`published` 才表示已发布；`absent` 表示当前没有关联同步操作或快照。
- `job`：读取指定 operation 的状态；原样保留 `error` 和 `retryable`。
- `detect_conflicts`：读取 `conflicts`、`stale_mappings`、`dependency_closure` 和 `truncated`。任一冲突、stale 映射或截断都标记为阻塞。
- `check_coverage`：读取 `coverage`、`threshold`、`passed` 和 `truncated`。只有 `passed=true` 且检查没有冲突/stale/截断时，才能解释为满足发布门禁。
- `semantic_fts_rebuild`：仅在用户明确确认后调用。报告索引前后统计和版本上下文；说明 FTS 是派生索引，不是新的事实来源。

## 4. 结果聚合

输出必须包含：

1. 操作和完整版本上下文。
2. 实际调用的 Tool 名称。
3. MCP 原始状态、关键字段、错误和可重试性。
4. `candidate`、`ai_inferred`、`stale`、缺失 Evidence、`truncated` 或 `degraded` 标记。
5. 仅基于结果字段的状态解释和下一步建议。

## 5. 失败和停止

上下文缺失、Tool 未注册、schema 不匹配、任务不存在或不可重试 MCP 错误时停止当前流程。不要自动调用写入 Tool，不要为了“完成”而调用未注册的快照或导出接口。
### Unsupported Operations

Unsupported Admin operations must return `status: unsupported`, `retryable: false`, `error.code: UNSUPPORTED_OPERATION`, and `next_action: return_to_caller`.

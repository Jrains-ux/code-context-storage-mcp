# MCP Tool Contract

来源：`src/code_context_storage_mcp/tool_definitions.py`、`handlers/sync.py`、`handlers/graph_reads.py`，版本范围为当前目标项目工作区的 FastMCP `3.4.7`。

## Common Context

除 `semantic_fts_rebuild` 外，控制面 Tool 使用：

```json
{"repository_id": "string", "target_commit": "string"}
```

`repository_id` 和 `target_commit` 都是 required。`target_commit` 必须与所有同一流程调用保持一致。

## Registered Tool Mapping

| Tool | Required fields | Optional fields | Side effect |
|---|---|---|---|
| `status` | `context` | `operation_id` | 只读 |
| `job` | `context, operation_id` | `idempotency_key` 由 schema 暴露但不用于查询 | 只读 |
| `detect_conflicts` | `context, operation_id` | `threshold`, `idempotency_key` 由公共 schema 暴露 | 只读检查 |
| `check_coverage` | `context, operation_id` | `threshold`, `idempotency_key` 由公共 schema 暴露 | 只读检查 |
| `semantic_fts_rebuild` | `repository_id, target_commit` | `include_statuses`，取值为 `candidate` 或 `accepted` | 写入派生 FTS |

调用参数必须以当前 FastMCP `tools/list` 为最终事实来源；本文件不能替代运行时 schema。

## Tool-specific Notes

- `status` 可选 `operation_id`；没有 operation_id 时查询当前上下文的最新同步操作。
- `job`、`detect_conflicts`、`check_coverage` 必须使用已存在且属于同一 context 的 `operation_id`。
- `check_coverage.threshold` 必须在 `0..1` 之间，默认值由服务端决定。
- `semantic_fts_rebuild.include_statuses` 只能包含 `candidate`、`accepted`；它刷新派生索引，不创建或确认业务事实。

## Forbidden Assumptions

当前未注册以下 Tool，不得在 Skill 中调用或假设其返回字段：快照列表/切换/删除、stale 映射确认/清理、健康检查、JSON/CSV 导出。

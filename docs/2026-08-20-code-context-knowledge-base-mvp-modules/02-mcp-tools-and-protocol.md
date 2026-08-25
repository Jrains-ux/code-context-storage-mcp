# 02 MCP 工具与统一协议

## 原文范围

第 4.1-4.4 节。

## 工具分组

- 代码检索：`search_nodes`、`get_nodes`、`get_edges`、`traverse_graph`、`find_paths`、`analyze_impact`、`evidence_get`、`code_context_get`。
- 业务映射：目录查询、`business_mapping_search/get/expand/reverse`、`search_paths`、`confirm`。
- 构建发布：`ingest`、`update`、`detect_conflicts`、`check_coverage`、`publish`、`job/status`、`evidence_verify`、`push`。

## 必须保持的契约

状态操作使用 `request_id`、`operation_id`、仓库、快照、配置和 tool version。查询响应必须返回同一快照下的 `execution_context`。`truncated` 与 `degraded` 独立表达，降级结果不能升级为可信业务结论。

错误至少覆盖：`SNAPSHOT_NOT_PUBLISHED`、`SNAPSHOT_STALE`、`CONTEXT_REQUIRED`、`TRAVERSAL_BUDGET_EXCEEDED`、`ARTIFACT_CONFLICT`、`EVIDENCE_REQUIRED`、`CAS_VERSION_MISMATCH`、`SEMANTIC_EXPANSION_INCOMPLETE`。

## 目录映射（仅按目录）

候选目录：`src/code_context_storage_mcp/handlers`、`src/code_context_storage_mcp/services`；契约测试候选位置：`tests/blackbox`。

## E2E 重点

每个工具至少覆盖成功、参数缺失/越界、快照不一致、重复 operation_id、截断和降级；确认工具只做确定性读取/组装，不把临时遍历结果写入业务映射。

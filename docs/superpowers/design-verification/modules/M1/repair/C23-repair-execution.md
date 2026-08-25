# C23 Repair Execution
status: passed

## Changes

### src/code_context_storage_mcp/handlers/graph_reads.py
- **行 55** — `get_nodes` 方法的 `ValidationError` 构造追加第二个参数 `"CONTEXT_REQUIRED"`，使错误码从默认 `"validation_error"` 变为设计要求的 `"CONTEXT_REQUIRED"`。

### tests/test_protocol.py
- **行 20-26** — `test_invalid_node_batch_get_arguments_return_error_result` 更新断言：不再 `pytest.raises(ToolError)`，改为检查返回的 error result dict 中 `status == "failed"` 且 `error.code == "CONTEXT_REQUIRED"`。此更新属修复计划 §3.3 批准范围。
- 移除了未使用的 `ToolError` import。

## Verification

| Step | Command | Exit | Timestamp | Result |
|---|---|---|---|---|
| C23 重测 | `python -m pytest tests/test_m1_domain_errors.py::test_context_required_raised_for_missing_read_context -v` | 0 | 2026-08-25 12:26:xx | PASSED (1 passed) |
| 最小回归 | `python -m pytest tests/test_m1_domain_errors.py tests/test_protocol.py tests/test_handlers.py tests/test_query_read_tools.py tests/blackbox/test_query_intent_refinement_e2e.py -v` | 1 | 2026-08-25 12:27:33 | 20 passed, 1 pre-existing unrelated failure |

## Regression

- **test_m1_domain_errors.py**: 6/6 PASSED
- **test_protocol.py**: 2/2 PASSED
- **test_handlers.py**: 4/4 PASSED
- **test_query_read_tools.py**: 4/5 PASSED — `test_semantic_term_search_is_commit_isolated_and_reports_source` FAILED（pre-existing, 与 C23 无关，涉及 `semantic_term_search` 的 seed 数据匹配，不在本轮修复范围内）
- **blackbox/test_query_intent_refinement_e2e.py**: 4/4 PASSED

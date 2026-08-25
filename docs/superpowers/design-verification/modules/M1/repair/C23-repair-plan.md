# C23 Repair Plan

- task: REPAIR-PLAN-M1-C23（M1 模块 C23 失败修复计划）
- status: planned
- date: 2026-08-25
- repo root: `E:\AiDoc\project\code-context-storage-mcp`
- cwd: `E:\AiDoc\project\code-context-storage-mcp`

## 1. 根因分析

**一句话根因：** `get_nodes` 方法（`graph_reads.py:55`）在缺 repository_id/target_commit 时抛出的 `ValidationError` 缺少第二个参数 `code`，导致错误码降级为默认值（`"validation_error"`），而非设计要求的 `"CONTEXT_REQUIRED"`。

**证据链：**

1. **失败断言**（`tests/test_m1_domain_errors.py:68`）：`assert exc.value.code == "CONTEXT_REQUIRED"` — 期望错误码为 `CONTEXT_REQUIRED`。
2. **实际抛出点**（`graph_reads.py:54-55`）：
   ```python
   if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
       raise ValidationError("missing required node_batch_get parameters")
   ```
   `ValidationError` 仅传入 message，未传入 `code` 参数，导致 `code` 字段为默认值。
3. **正确模式对照**（同文件两处）：
   - `_snapshot_execution`（行 14）：`raise ValidationError("repository_id and target_commit are required", "CONTEXT_REQUIRED")`
   - `get_evidence`（行 64）：`raise ValidationError("repository_id and target_commit are required", "CONTEXT_REQUIRED")`
   
   这两处都显式传入了 `"CONTEXT_REQUIRED"` 作为 code。

4. **设计依据**：test-plan §3 C23 描述——`"ToolRouter(store).dispatch("node_batch_get", {"node_ids": []})"` 缺 repository_id/target_commit 时应抛 `CONTEXT_REQUIRED`（D-008 错误码契约）。

## 2. 影响面分析

### 2.1 `get_nodes` 的调用方

- `ToolRouter.dispatch` → `get_nodes`：所有 `node_batch_get` 工具调用均经此入口。当前调用方为 tests/test_protocol.py（`test_invalid_node_batch_get_arguments_return_error_result`）及 blackbox 测试。

### 2.2 同文件其他 handler 错误语义一致性核查

`graph_reads.py` 中每个 handler 的上下文缺失校验模式如下：

| 方法 | 行号 | 校验逻辑 | 错误码 | 是否需核查 |
|---|---|---|---|---|
| `_snapshot_execution` | 14 | `not repository_id or not target_commit` | `"CONTEXT_REQUIRED"` ✅ | — |
| `get_nodes` | 54-55 | `not arguments.get("repository_id") or not arguments.get("target_commit")` | **缺失** ❌ | **需修复** |
| `get_evidence` | 63-64 | `not arguments.get("repository_id") or not arguments.get("target_commit")` | `"CONTEXT_REQUIRED"` ✅ | — |
| `get_graph_context` | 87-88 | `not repository_id or not target_commit` | 无显式 code（仅 message） | **需核查** |
| `search_semantic_terms` | 35-36 | `not repository_id or not target_commit` | 无显式 code（仅 message） | **需核查** |

**发现：** `get_graph_context`（行 87-88）和 `search_semantic_terms`（行 35-36）也缺少 `"CONTEXT_REQUIRED"` code。但这两个方法的校验逻辑与其他参数绑定在一起（如 `start_node_ids`、`terms`），且当前无对应 test-case 断言其 code。**本次修复范围限定为 C23 明确要求的 `get_nodes`，其余两个方法的核查记录为观察项，不在本轮修复范围内。**

### 2.3 已有测试受影响分析

- `tests/test_protocol.py::test_invalid_node_batch_get_arguments_return_error_result`：测试 `node_batch_get` 空参场景，断言的是统一错误出口（`errors.serialize_domain_error`）而非 domain code。需确认其断言是否依赖当前错误码。

## 3. 修复方案

### 3.1 修改点

**文件：** `src/code_context_storage_mcp/handlers/graph_reads.py`
**函数：** `get_nodes`（行 53-55）
**修改内容：** 在 `ValidationError` 构造中添加第二个参数 `"CONTEXT_REQUIRED"`

**伪代码（修改前）：**
```python
def get_nodes(self, arguments):
    if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
        raise ValidationError("missing required node_batch_get parameters")
```

**伪代码（修改后）：**
```python
def get_nodes(self, arguments):
    if not arguments.get("repository_id") or not arguments.get("target_commit") or "node_ids" not in arguments:
        raise ValidationError("missing required node_batch_get parameters", "CONTEXT_REQUIRED")
```

**变更量：** 一行末尾追加 `, "CONTEXT_REQUIRED"`

### 3.2 行为回归风险

| 风险项 | 评估 | 缓解措施 |
|---|---|---|
| message 文案改变 | **无** — message 字符串不变 | — |
| error.code 值改变 | **有** — 从默认值变为 `"CONTEXT_REQUIRED"` | 跑 `test_protocol.py` 回归 |
| serialize 输出改变 | **有** — transport error.data.domain_code 从 `"validation_error"` 变为 `"CONTEXT_REQUIRED"` | 跑 `test_protocol.py` 回归 |
| retryable 改变 | **无** — `CONTEXT_REQUIRED` 在 `DOMAIN_ERROR_CODES` 中 retryable=False，默认值同为 False | — |
| details/execution_context | **无影响** — 仅改 code，不影响后续逻辑 | — |

### 3.3 可能受影响的现有测试

1. **`tests/test_protocol.py::test_invalid_node_batch_get_arguments_return_error_result`** — 该测试 dispatch `node_batch_get` 缺参数，断言统一错误出口。需核查其是否断言了特定错误码；若其断言 `code == "validation_error"` 或 transport 层匹配，则需同步更新为 `"CONTEXT_REQUIRED"`。
2. **`tests/test_handlers.py`** 中任何间接调用 `get_nodes` 的用例需确认无错误码硬编码。
3. **`tests/test_query_read_tools.py`** — 需确认是否含 `node_batch_get` 错误码断言。

## 4. 验证命令

### 4.1 C23 重测（精确）

```bash
cd E:\AiDoc\project\code-context-storage-mcp
python -m pytest tests/test_m1_domain_errors.py::test_context_required_raised_for_missing_read_context -v
```

### 4.2 最小回归集

```bash
cd E:\AiDoc\project\code-context-storage-mcp

# 核心回归：直接使用 get_nodes / dispatch 的测试
python -m pytest tests/test_m1_domain_errors.py tests/test_protocol.py tests/test_handlers.py -v

# 可选扩展回归：查询读取链路
python -m pytest tests/test_query_read_tools.py -v

# 完整 M1 回归（如需）
python -m pytest tests/test_m1_domain_errors.py tests/test_m1_phase0_contracts.py tests/test_m1_execution_envelope.py tests/test_m1_integration_payload_security.py tests/test_protocol.py tests/test_handlers.py tests/test_error_contract.py tests/test_execution_context.py tests/test_fastmcp_errors.py tests/test_query_read_tools.py -v
```

### 4.3 回归判定标准

- C23 用例 `exc.value.code == "CONTEXT_REQUIRED"` 通过 → 修复生效
- 上述回归集全部通过 → 无回归
- 特别关注 `test_protocol.py` 的 `test_invalid_node_batch_get_arguments_return_error_result`，若其断言了旧错误码则需一并修改

## 5. 回归范围

### 5.1 可能受影响的 blackbox 用例

- `tests/blackbox/test_query_intent_refinement_e2e.py` — 该文件是 C23 的 real_project 佐证，歧义 context 场景触发同码。修复后该用例应保持通过（其断言的是最终语义而非默认码）。
- `tests/blackbox/test_stale_event_evidence_verify_e2e.py` — 不直接调用 `get_nodes`，不受影响。

### 5.2 确认无回归的方法

1. 运行上述最小回归集，确认全部 pass
2. 运行 `python -m pytest tests/blackbox/test_query_intent_refinement_e2e.py -v`（C23 佐证）
3. 确认无其他文件导入 `get_nodes` 并依赖其旧错误码

## 6. 停止条件

以下任一情况应停止修复并标记 **blocked**：

1. 修复后 C23 仍以相同根因失败（两次修复循环后仍 FAIL）
2. 修复发现 `get_nodes` 的错误码变更导致非可控范围外的行为变更（如影响 M2 的 publish/resolve 逻辑）
3. 发现 `CONTEXT_REQUIRED` 码在 `DOMAIN_ERROR_CODES` 中未注册或 retryable 标志不符合设计（当前已确认注册且 retryable=False，此条件应不触发）
4. `test_protocol.py` 的断言依赖旧错误码且其断言涉及不可修改范围（如 `docs/design/` 中的硬编码契约）

---

## 7. 修复后结论

- **根因一句话：** `graph_reads.py:55` 的 `get_nodes` 方法抛 `ValidationError` 时缺少第二个参数 `"CONTEXT_REQUIRED"`，导致错误码降级为默认值而非设计要求的 `CONTEXT_REQUIRED`。
- **修改点清单：** `src/code_context_storage_mcp/handler

s/graph_reads.py` 第 55 行，`ValidationError` 构造追加 `", "CONTEXT_REQUIRED"` 参数
- **重测命令：**
  ```bash
  cd E:\AiDoc\project\code-context-storage-mcp
  python -m pytest tests/test_m1_domain_errors.py::test_context_required_raised_for_missing_read_context tests/test_m1_domain_errors.py tests/test_protocol.py tests/test_handlers.py tests/test_query_read_tools.py -v
  ```

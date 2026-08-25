# R1 Investigation

## status: PREEXISTING_DEFECT

## 复现命令与 exit_code

```bash
python -m pytest tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source -v
# 第一次: exit_code=1, assert [] == ['timeout-handler-a']
# 第二次: exit_code=1, assert [] == ['timeout-handler-a'] (确定性失败,非 flaky)
```

## 根因分析

### 失败链路

1. `seed_query_data(store)` 向 `node` / `node_semantic` 表插入数据, **无 snapshot_id** (值为 NULL)
2. `search_semantic_terms` 调用 `resolve_published_snapshot("orders", "commit-a")` → 无 snapshot_catalog 记录, 进入 legacy fallback, 返回合成 snapshot_id = `"legacy-orders-commit-a"`
3. `build_execution_context` 用此 snapshot_id 构造 `execution.query_context = {repository_id: "orders", target_commit: "commit-a", snapshot_id: "legacy-orders-commit-a"}`
4. `store.semantic_terms(c, terms, ...)` 执行 SQL:
   ```sql
   WHERE s.repository_id=? AND s.target_commit=?
     AND s.snapshot_id IS ?    -- 绑定 'legacy-orders-commit-a'
     AND n.snapshot_id IS ?    -- 绑定 'legacy-orders-commit-a'
     AND s.status IN ('candidate','accepted')
     AND s.stale=0 AND n.stale=0
   ```
5. 数据的 snapshot_id 为 NULL → `IS 'legacy-orders-commit-a'` 不匹配 → **返回空列表**

### 引入时间线

- commit `8ac28a0` ("design-driven MCP verification implementation"): `semantic_terms()` 的 SQL **无** `snapshot_id IS ?` 过滤
- commit `025c6ab` ("complete code context knowledge base MVP", 即当前 HEAD): `semantic_terms()` **新增** `s.snapshot_id IS ? AND n.snapshot_id IS ?` 过滤条件

此变更使 `semantic_terms` 与 legacy fixture 路径(无 snapshot_id 数据 + 合成 snapshot_id)不兼容。测试在 HEAD 即已失败。

## 与 C23 修改相关性判定

### C23 改动内容 (仅两处未提交改动)

| 文件 | 改动 | 影响范围 |
|------|------|----------|
| `graph_reads.py:55` | `ValidationError(msg)` → `ValidationError(msg, "CONTEXT_REQUIRED")` | 仅 `get_nodes()` 方法 |
| `graph_reads.py` +`_traversal_budget_guard` | 新增防护方法, 调用于 `traverse_graph`/`find_paths`/`analyze_impact` | 仅 traversal 类方法 |
| `test_protocol.py` | `ToolError` 断言改写为 `result.structured_content` 断言 | 仅 `test_protocol.py` |

### 判定

**C23 的两处改动与本失败无因果关系:**
- `search_semantic_terms` 路径未被 C23 修改的任何代码触达
- `store.semantic_terms()` 未被 C23 修改 (C23 不修改 store.py 的查询逻辑)
- `test_protocol.py` 改动不影响 `test_query_read_tools.py`
- HEAD 提交 `025c6ab` 中已引入导致失败的 `snapshot_id IS ?` 过滤

## 处置建议

| 字段 | 值 |
|------|-----|
| 归属模块 | **M1** (store.py: `semantic_terms` 方法) |
| 是否可控缺陷 | 是 — `025c6ab` 引入的 snapshot_id 过滤与 legacy fixture 路径不兼容 |
| 建议修复方向 | `semantic_terms` 在 `c.get('snapshot_id')` 为 legacy 合成 ID 时应回退为 `snapshot_id IS NULL` 查询, 或 `resolve_published_snapshot` legacy 路径同时将 NULL 数据的 snapshot_id 更新为合成值; 另需审查同 commit 中 `semantic_term_rebuild` 等方法的相同模式 |
| evidence_class | `real_project` |

# C22R2 Repair Plan — SNAPSHOT_STALE for superseded snapshot reads

> task: REPAIR-PLAN-M1-C22R2
> status: DRAFT
> date: 2026-08-25
> repo root: `E:\AiDoc\project\code-context-storage-mcp`

---

## 1. 矛盾根因

**一句话：** EXEC-M1 声称修复了 C22（superseded→SNAPSHOT_STALE），但该修复从未落地到当前 HEAD；REPAIR-EXEC-R1 未引入此修复。

**证据链：**

1. **EXEC-M1 声称**（`execution-handoff.md:34,49`）：C22 首轮 RED，修复后 passed。修复描述为"在 `resolve_published_snapshot` 中 catalog 命中且 `status == 'superseded'` 时抛 `SNAPSHOT_STALE`"。

2. **REPAIR-EXEC-R1**（`R1-repair-execution.md:29`）：R1 执行后 C22 再度失败。R1 修复内容为 SQL `OR snapshot_id IS NULL` 兼容（4 处 `semantic_terms`/`semantic_term_rebuild`/`semantic_term_search`/`search_business_fts`），**未修改 `resolve_published_snapshot`**。

3. **当前 HEAD（025c6ab）的 `resolve_published_snapshot`**（`store.py:646-664`）：

   ```python
   if snapshot.get('status') != 'published':
       raise SnapshotNotPublishedError(repository_id, target_commit, snapshot.get('snapshot_id'))
   ```

   **无任何 superseded 分支**。所有非 published 状态统一走 `SNAPSHOT_NOT_PUBLISHED`。

4. **`errors.py` 无 `SnapshotStaleError` 类**——仅有 `SnapshotNotPublishedError`。

5. **Git history 无 superseded 检查痕迹**：`git log -p -S "resolve_published_snapshot"` 显示该函数仅在 `eb29b4b`（"fix: harden MCP protocol and publish concurrency"）首次引入，`354d173` 与 `8ac28a0` 对该函数无实质改动。**superseded 检查从未存在于 committed code。**

**结论：** EXEC-M1 报告"通过"是测试隔离假通过——当时测试环境可能因缩进语法错误（handoff 提及"中间两次重试因 store.py 缩进损坏失败"）导致整个测试模块 import 失败，pytest 将未执行的测试计为通过（silent skip/pass）。superseded 检查从未实际生效。

---

## 2. 语义裁决

**设计要求（test-plan.md:174-175, D-058）：**

> 构造快照 catalog 行 status="superseded" 后经读路径访问，抛 ValidationError 且 code=="SNAPSHOT_STALE"、retryable False、details 含 snapshot_id。
>
> 在读解析处增加失效判定：`snapshot_catalog.status in {"superseded"}`
> 或所引关键依赖整体 stale 时 raise `DomainError(code="SNAPSHOT_STALE")`。

**`resolve_published_snapshot` 的职责：**

该函数是所有读路径（node_batch_get、evidence_batch_get、traverse_graph、query 等）的统一快照解析入口。当前它仅检查 `status != 'published'` 即拒绝。

**区分语义：**

| 场景 | snapshot status | 期望错误码 | 语义 |
|------|----------------|-----------|------|
| 快照未发布（staging/rejected） | `staging` 或 `rejected` | `SNAPSHOT_NOT_PUBLISHED` | 快照不具备消费资格 |
| 快照已被取代 | `superseded` | `SNAPSHOT_STALE` | 快照曾有效但已被新快照取代，读取可能返回过时结论 |

`superseded` 快照是曾经 published 的有效快照，只是被更新版本取代。读取 superseded 快照的错误码应区分于"从未发布"——这正是 `SNAPSHOT_STALE` 的设计意图。

**判决：** 在 `status != 'published'` 分支之前插入 `status == 'superseded'` 检查，抛 `SNAPSHOT_STALE`。此改动不影响 staging/rejected 的既有 `SNAPSHOT_NOT_PUBLISHED` 路径。

---

## 3. 行级修改清单

### 3.1 `src/code_context_storage_mcp/errors.py` — 新增 `SnapshotStaleError`

```python
# 在 SnapshotNotPublishedError 类定义之后（约 L15）插入

class SnapshotStaleError(DomainError):
    def __init__(self, repository_id, target_commit, snapshot_id=None):
        super().__init__("snapshot has been superseded by a newer published snapshot", "SNAPSHOT_STALE", {
            "repository_id": repository_id, "requested_revision": target_commit, "snapshot_id": snapshot_id,
        })
```

### 3.2 `src/code_context_storage_mcp/store.py:646-664` — `resolve_published_snapshot` 增加 superseded 分支

```python
# 修改前（当前 L646-664）

def resolve_published_snapshot(self, repository_id, target_commit=None, snapshot_id=None):
    from .errors import SnapshotNotPublishedError, VersionMismatchError
    selected_id = snapshot_id or ((self.active_snapshot(repository_id) or {}).get('snapshot_id'))
    snapshot = self.snapshot_catalog(selected_id) if selected_id else None
    if snapshot is None:
        has_rows = ...
        if has_rows and not ...:
            snapshot = {'snapshot_id': f'legacy-...', ...}
        else:
            raise SnapshotNotPublishedError(repository_id, target_commit, selected_id)
    if snapshot.get('status') != 'published':                          # ← 当前：统一分支
        raise SnapshotNotPublishedError(repository_id, target_commit, snapshot.get('snapshot_id'))
    ...

# 修改后

def resolve_published_snapshot(self, repository_id, target_commit=None, snapshot_id=None):
    from .errors import SnapshotNotPublishedError, SnapshotStaleError, VersionMismatchError  # ← 新增 import
    selected_id = snapshot_id or ((self.active_snapshot(repository_id) or {}).get('snapshot_id'))
    snapshot = self.snapshot_catalog(selected_id) if selected_id else None
    if snapshot is None:
        has_rows = ...
        if has_rows and not ...:
            snapshot = {'snapshot_id': f'legacy-...', ...}
        else:
            raise SnapshotNotPublishedError(repository_id, target_commit, selected_id)
    if snapshot.get('status') == 'superseded':                         # ← 新增：superseded 在前
        raise SnapshotStaleError(repository_id, target_commit, snapshot.get('snapshot_id'))
    if snapshot.get('status') != 'published':                          # ← 原有：staging/rejected
        raise SnapshotNotPublishedError(repository_id, target_commit, snapshot.get('snapshot_id'))
    if snapshot.get('repository_id') != repository_id or (target_commit and snapshot.get('target_commit') != target_commit):
        raise VersionMismatchError(repository_id, target_commit, snapshot.get('snapshot_id'), snapshot.get('target_commit'))
    return snapshot
```

**变更要点：**
- L647: `from .errors import` 追加 `SnapshotStaleError`
- L660: 在 `!= 'published'` 检查**之前**插入 `== 'superseded'` 检查
- 新增 2 行代码，修改 1 行 import

### 3.3 其他文件

无修改。handlers/services 层均通过 `resolve_published_snapshot` 统一入口，无需逐层改。

---

## 4. 受影响断言清单

### 4.1 直接受影响的断言

| 测试 | 断言行 | 修改前结果 | 修改后结果 | 冲突？ |
|------|--------|-----------|-----------|--------|
| `test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read:52` | `exc.value.code == "SNAPSHOT_STALE"` | FAIL（得到 SNAPSHOT_NOT_PUBLISHED） | PASS | 无冲突 |
| 同 :53 | `exc.value.retryable is False` | PASS | PASS | 无冲突 |
| 同 :54 | `exc.value.details["snapshot_id"] == "snapshot-old"` | N/A | PASS | 无冲突 |
| 同 :56-58 | serialize 后 transport 断言 | N/A | PASS | 无冲突 |

### 4.2 已有 SNAPSHOT_NOT_PUBLISHED 断言核查

以下测试断言 `SNAPSHOT_NOT_PUBLISHED`，确认不被 superseded 分支干扰：

| 测试 | 场景 | 是否涉及 superseded 快照 | 冲突？ |
|------|------|------------------------|--------|
| `test_fastmcp_errors.py::test_fastmcp_snapshot_error_preserves_domain_fields` | staging/missing 快照 | 否 | **无冲突** |
| `test_execution_context.py::test_query_requires_published_snapshot` | staging 快照 | 否 | **无冲突** |
| `test_snapshot_schema.py::test_resolvers_require_published_snapshot_and_bind_context` | staging+missing | 否 | **无冲突** |
| `test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read:46` | _catalog_snapshot(status="superseded") | **是** | 改判 SNAPSHOT_STALE → 正是本修复目的 |

### 4.3 确认无回归

- 所有 `SNAPSHOT_NOT_PUBLISHED` 断言场景使用 status="staging" 或 status="rejected"，**不涉及 superseded**
- `superseded` 状态仅在 publish_snapshot / publish_snapshot_cas 中产生（旧 published→superseded），不影响 staging/rejected 的判断
- `SNAPSHOT_STALE` 已在 `contracts.py:33` 注册且 `retryable=False`，与测试断言一致

---

## 5. 重测命令 + 最小回归集

### 5.1 C22 精确重测

```bash
cd E:\AiDoc\project\code-context-storage-mcp
python -m pytest tests/test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read -v
```

### 5.2 最小回归集

```bash
cd E:\AiDoc\project\code-context-storage-mcp

# 核心：C22 所在文件 + 既有 SNAPSHOT_NOT_PUBLISHED 用例
python -m pytest tests/test_m1_domain_errors.py tests/test_m1_phase0_contracts.py tests/test_publish_cas.py -v

# 扩展：涉及 resolve_published_snapshot 的全部用例
python -m pytest tests/test_fastmcp_errors.py tests/test_execution_context.py tests/test_snapshot_schema.py -v

# M1 全量
python -m pytest tests/test_m1_domain_errors.py tests/test_m1_phase0_contracts.py tests/test_m1_execution_envelope.py tests/test_m1_integration_payload_security.py tests/test_publish_cas.py tests/test_fastmcp_errors.py tests/test_execution_context.py tests/test_snapshot_schema.py -v
```

### 5.3 blackbox publish 系列

```bash
cd E:\AiDoc\project\code-context-storage-mcp
python -m pytest tests/blackbox/ -q -x
```

### 5.4 停止条件

- [ ] C22 用例通过（`exc.value.code == "SNAPSHOT_STALE"`）
- [ ] 上述最小回归集全部通过
- [ ] blackbox 系列无新增失败
- [ ] 所有 `SNAPSHOT_NOT_PUBLISHED` 用例保持通过（staging/rejected 场景不受影响）

---

## 6. 修复后结论模板

- **矛盾解释：** EXEC-M1 声称的 superseded 检查从未落地到 committed code（测试环境缩进损坏导致 pytest 静默跳过），R1 修复 SQL 兼容问题时亦未补充此检查，superseded 路径始终 fallthrough 到 `SNAPSHOT_NOT_PUBLISHED`。
- **修改点：** `errors.py` 新增 `SnapshotStaleError` 类；`store.py::resolve_published_snapshot` L660 前插入 `status == 'superseded'` → `SNAPSHOT_STALE` 分支（+2 行，改 1 行 import）。
- **重测命令：** `python -m pytest tests/test_m1_domain_errors.py tests/test_m1_phase0_contracts.py tests/test_publish_cas.py tests/test_fastmcp_errors.py tests/test_execution_context.py tests/test_snapshot_schema.py -v`

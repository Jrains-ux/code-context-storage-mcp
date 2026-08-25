# R1 Repair Plan — snapshot_id IS ? 与 legacy fixture 不兼容

> status: DRAFT
> 根因: HEAD 025c6ab 新增 `snapshot_id IS ?` 过滤，legacy fixture 路径数据为 NULL，合成 snapshot_id 无法匹配

---

## 1. 根因确认 — 4 函数判定表

### 1.1 snapshot_id 语义分类

| 来源 | snapshot_id 值 | 说明 |
|------|---------------|------|
| 真实快照目录 (snapshot_catalog) | UUID/字符串，如 `"snap-001"` | publish_snapshot 写入，查询精确匹配 |
| Legacy 回退 (resolve_published_snapshot) | 合成 `"legacy-{repo}-{commit}"` | 无 snapshot_catalog 时的兼容路径 |
| 测试/fixture 直接插入 | `NULL` | 绕过快照系统，直接 INSERT |

### 1.2 逐函数判定

#### `semantic_terms()` — `store.py:181-203` ❌ 有问题

```sql
-- 行 194, 当前写法
WHERE s.repository_id=? AND s.target_commit=?
  AND s.snapshot_id IS ? AND n.snapshot_id IS ?  -- 绑定 legacy 合成 ID
```

- **问题**: `IS 'legacy-orders-commit-a'` 无法匹配 `NULL` 数据
- **后果**: 零命中，测试确定性失败
- **调用方**: `query_service.py:78` → `build_execution_context` 传入 `c.get('snapshot_id')`
- **同模式读函数对比**: `business_directory()` (行 759), `business_contexts()` (行 767), `query_business_mappings_by_status()` (行 804) 均使用 `(snapshot_id=? OR snapshot_id IS NULL)` — **不一致**

#### `semantic_term_rebuild()` — `store.py:154-174` ⚠️ 同模式但低风险

```sql
-- 行 159, 164
scope = 'repository_id=? AND target_commit=? AND snapshot_id IS ?'
... WHERE ... AND s.snapshot_id IS ? AND n.snapshot_id IS ?
```

- **问题**: 同样使用 `IS ?`，但仅被 `rebuild_fts()` 调用且 `snapshot_id=None`
- **实际运行**: `IS NULL` ✅ 能匹配 NULL 数据
- **潜在风险**: 若未来以非 None snapshot_id 调用（如迁移后增量 rebuild），将仅索引该 snapshot 的数据
- **判定**: 当前无失败，但模式不一致，应同步修正

#### `semantic_term_search()` — `store.py:175-180` ⚠️ 同模式但低风险

```sql
-- 行 179
WHERE ... AND snapshot_id IS ? AND semantic_status='accepted' ...
```

- **问题**: 同样使用 `IS ?`，且硬编码 `semantic_status='accepted'`
- **实际运行**: 被 `SemanticIndex.search()` 调用，`snapshot_id=None` 时回退到 `active_snapshot`
- **与测试无关**: 测试数据 status 为 `candidate`，此函数仅返回 `accepted`
- **判定**: 当前无失败，但 `IS ?` 模式与写路径不一致

#### `search_business_fts()` — `store.py:129-145` ❌ 有问题

```python
# 行 136
if c.get('snapshot_id'): clauses.append('snapshot_id=?'); args.append(c['snapshot_id'])
```

- **问题**: 使用 `snapshot_id=?` (非 `IS ?`)，同样无法匹配 `NULL` 行
- **后果**: 当 `c['snapshot_id'] = 'legacy-...'` 时，business_fts 查询返回空
- **影响路径**: `query_service.py:60` → `store.search_business_fts(context, ...)` — 主查询的 FTS 过滤失败
- **判定**: 虽非 R1 直接失败点，但与 `semantic_terms` 同一 commit 引入的不一致

---

## 2. 修复方案论证

### 方案 A: store 层兼容 — `OR snapshot_id IS NULL`

**改动**: 4 个函数的 SQL 均添加 `OR snapshot_id IS NULL` 回退条件

**论证**:

| 维度 | 评估 |
|------|------|
| 设计文档 §9.1 "禁止跨快照拼接" | **不削弱**: `OR NULL` 仅在 legacy 路径触发（无 snapshot_catalog），此时所有数据本就属于同一逻辑快照；当有真实快照时，`resolve_published_snapshot` 返回精确 ID，不会产生跨快照混合 |
| 不掩盖真实快照隔离缺陷 | **通过**: 真实快照场景下 `resolve_published_snapshot` 已有 `VersionMismatchError` 防护；`OR NULL` 仅作为 legacy 兼容兜底 |
| 改动最小 | **通过**: 仅修改 4 处 SQL 字符串，无新增函数/类 |
| 一致性 | **通过**: 与 `business_directory()`, `business_contexts()`, `query_business_mappings_by_status()` 的 `(snapshot_id=? OR snapshot_id IS NULL)` 模式统一 |

### 方案 B: fixture/测试层修正

**改动**: `seed_query_data` 及所有 helper 注入真实 snapshot_id

**论证**:

| 维度 | 评估 |
|------|------|
| 设计文档 | **可能削弱**: 若 fixture 使用真实 snapshot_id 但底层数据无 snapshot_catalog，仍走 legacy 路径 |
| 不掩盖缺陷 | **通过**: 强制测试使用快照系统 |
| 改动最小 | **❌**: 需修改 5 个 helper 函数 + 所有调用处 + `store._insert` 的快照写入逻辑 |
| 一致性 | 需要为测试创建完整的 snapshot_catalog 基础设施 |

### 方案 C: `_snapshot_filter` 模式统一

**改动**: `semantic_terms` 改用 `_snapshot_filter` 辅助方法

**论证**: `_snapshot_filter` (行 39-43) 采用动态策略——先检查是否存在该 snapshot_id 的行，有则精确匹配，无则放宽。但这引入运行时 DB 查询开销，且与 `business_directory` 等函数的 `OR NULL` 模式不一致。

### ✅ 选定方案: **方案 A — store 层兼容**

理由: 最小改动、与已有读路径模式一致、不削弱设计语义、不掩盖缺陷。

---

## 3. 修改清单

### 3.1 `store.py` — 4 处修改

#### 3.1.1 `semantic_terms()` 行 194

```python
# 修改前 (行 194)
WHERE s.repository_id=? AND s.target_commit=? AND s.snapshot_id IS ? AND n.snapshot_id IS ? AND s.status IN (''' + status_marks + ''') AND s.stale=0 AND n.stale=0'''

# 修改后
WHERE s.repository_id=? AND s.target_commit=? AND (s.snapshot_id IS ? OR s.snapshot_id IS NULL) AND (n.snapshot_id IS ? OR n.snapshot_id IS NULL) AND s.status IN (''' + status_marks + ''') AND s.stale=0 AND n.stale=0'''
```

#### 3.1.2 `semantic_term_rebuild()` 行 159, 162-164

```python
# 修改前 (行 159)
scope='repository_id=? AND target_commit=? AND snapshot_id IS ?'

# 修改后
scope='repository_id=? AND target_commit=? AND (snapshot_id IS ? OR snapshot_id IS NULL)'

# 修改前 (行 162-164)
WHERE s.repository_id=? AND s.target_commit=? AND s.snapshot_id IS ? AND n.snapshot_id IS ? AND s.status IN ({placeholders}) AND s.stale=0 AND n.stale=0

# 修改后
WHERE s.repository_id=? AND s.target_commit=? AND (s.snapshot_id IS ? OR s.snapshot_id IS NULL) AND (n.snapshot_id IS ? OR n.snapshot_id IS NULL) AND s.status IN ({placeholders}) AND s.stale=0 AND n.stale=0
```

> 注意: `scope` 变量用于 DELETE 计数 (行 160-161, 172)，需同步修改以保持前后计数一致。

#### 3.1.3 `semantic_term_search()` 行 179

```python
# 修改前 (行 179)
rows=self.db.execute("SELECT ... WHERE repository_id=? AND target_commit=? AND snapshot_id IS ? AND semantic_status='accepted' ...")

# 修改后
rows=self.db.execute("SELECT ... WHERE repository_id=? AND target_commit=? AND (snapshot_id IS ? OR snapshot_id IS NULL) AND semantic_status='accepted' ...")
```

#### 3.1.4 `search_business_fts()` 行 136

```python
# 修改前 (行 136)
if c.get('snapshot_id'): clauses.append('snapshot_id=?'); args.append(c['snapshot_id'])

# 修改后
if c.get('snapshot_id'): clauses.append('(snapshot_id=? OR snapshot_id IS NULL)'); args.append(c['snapshot_id'])
```

### 3.2 无其他文件修改

- 测试文件不做修改（修复后现有断言应全部通过）
- handlers/services 层无需修改

### 3.3 受影响断言清单

| 测试文件 | 测试函数 | 断言行 | 影响 |
|----------|---------|--------|------|
| `test_query_read_tools.py` | `test_semantic_term_search_is_commit_isolated_and_reports_source:130` | `assert [item["node_id"] for item in result["matches"]] == ["timeout-handler-a"]` | 修复后通过（从 `[]` 变为正确结果） |
| `test_query_read_tools.py` | `test_semantic_term_search_is_commit_isolated_and_reports_source:131` | `assert result["matches"][0]["semantic_status"] == "candidate"` | 修复后通过 |
| `test_query_read_tools.py` | `test_semantic_term_search_is_commit_isolated_and_reports_source:134` | `assert ...["matches"] == []` (COMMIT_B 查询) | 修复后仍通过（COMMIT_B 数据的 node_id 不匹配 COMMIT_A 查询） |
| `test_query_read_tools.py` | `test_query_reads_do_not_mutate_storage:168` | `router.dispatch("semantic_term_search", ...)` | 修复后返回正确结果，不影响 mutate 检查 |
| `test_semantic_index.py` | `test_rebuild_keeps_two_semantics_for_the_same_term:59` | `assert rebuilt["indexed_entries"] == 2` | 修复后仍通过（`snapshot_id=None`，`IS NULL` 匹配） |
| `test_semantic_index.py` | `test_search_never_returns_another_target_commit:77` | `assert ... == ["s-a"]` | 修复后仍通过 |

---

## 4. 验证命令

### 4.1 失败用例精确重测

```bash
cd E:\AiDoc\project\code-context-storage-mcp
python -m pytest tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source -v
```

**判定标准**: exit_code=0, `assert ["timeout-handler-a"]` 通过

### 4.2 最小回归集

```bash
python -m pytest tests/test_m1_phase0_contracts.py tests/test_m1_integration_payload_security.py tests/test_m1_execution_envelope.py tests/test_m1_domain_errors.py tests/test_query_read_tools.py tests/test_semantic_index.py -v
```

### 4.3 扩展回归（含 business_fts 相关）

```bash
python -m pytest tests/test_query_read_tools.py tests/test_semantic_index.py tests/test_m1_*.py tests/test_g2_propagation_reference_matrix.py -v
```

### 4.4 全量回归

```bash
python -m pytest tests/ -v
```

---

## 5. 停止条件

- [ ] 失败用例 `test_semantic_term_search_is_commit_isolated_and_reports_source` 通过
- [ ] `test_m1_*.py` 全部通过
- [ ] `test_query_read_tools.py` 全部通过
- [ ] `test_semantic_index.py` 全部通过
- [ ] `test_g2_propagation_reference_matrix.py` 通过
- [ ] `python -m pytest tests/ -v` 无新增失败

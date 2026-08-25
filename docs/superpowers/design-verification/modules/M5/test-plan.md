# M5 Test Plan

- task: PLAN-M5（M5 增量更新与 stale 传播恢复 测试计划；writing-plans 角色，只读分析 + 本文件唯一写入）
- status: planned
- date: 2026-08-25
- repo root（下文所有相对路径的根）: `E:\AiDoc\project\code-context-storage-mcp`
- cwd（全部 pytest 命令的工作目录）: `E:\AiDoc\project\code-context-storage-mcp`
- test_runner: `python -m pytest`（pytest 9.0.3；pyproject.toml 已设 `--import-mode=importlib`、`pythonpath=["src","tests"]`）
- 覆盖设计 ID: D-044, D-045, D-046(a..e), D-048(consistency_events 字段), D-040(重匹配部分), D-043(stale 传播中 business_fts 重建)
- 前置文档: 00-design-inventory.md (rev2)、01-module-review.md (passed)、02-dependency-graph.md（M5 完成门槛）
- M4 移交: M4 passed（execution-handoff.md confirmed）
- 用例总数: 42（既有复跑 14 + 新增 28；新增中 D-046 SPLIT 5 项各 1 case、pre-existing 修复相关 4 case、D-044 审计链 6 case、D-045 stale 标记 5 case、D-048 consistency 字段 3 case、D-040 重匹配 2 case、D-043 business_fts stale 重建 2 case、隔离/边界 1 case）

## 0. 结论速览

| 设计 ID | 既有证据 | 新增用例 | 备注 |
|---|---|---|---|
| D-044 stale_events 不可变审计链 | C01, C02 | C03..C08 | 既有 C02 为 pre-existing 失败（stale_event_response），需修复 |
| D-045 A/M/D/R stale 标记传播 | C09, C10, C11 | C12..C16 | — |
| D-046(a) public 变更→g2 传播激活 | C17 | C18 | 既有 C17 为 pre-existing 失败（g2_a_01），需修复 |
| D-046(b) staging→g2 不激活 | — | C19 | NO TEST FOUND 新增 |
| D-046(c) audit→g2 不激活 | — | C20 | NO TEST FOUND 新增 |
| D-046(d) g2 传播链路 source 不变+只发出新增/修改依赖节点 | — | C21 | NO TEST FOUND 新增 |
| D-046(e) provenance_old 为 null | — | C22 | NO TEST FOUND 新增 |
| D-048 consistency_events 字段完整性 | — | C23, C24, C25 | NO TEST FOUND 新增 |
| D-040 重匹配（M5 部分） | — | C26, C27 | NO TEST FOUND 新增 |
| D-043 business_fts stale 传播中重建 | C28, C29 | C30, C31 | — |
| D-045 隔离/边界 | C32, C33, C34 | C35, C36, C37 | — |
| D-044/D-045 综合链路 | C38, C39, C40, C41, C42 | — | 既有 blackbox |

图例：类别 = 正向 / 负向 / 边界 / 隔离；证据类 = protocol（协议级，in-memory client 或纯函数）/ synthetic（合成 fixture，仅证状态机与原子性）/ real_project（Blackbox MCP client，含 stdio 子进程）。

## 1. Pre-existing 失败修复输入（M1 移交，必须纳入修复循环）

### P1: test_g2_a_01_public_update_returns_complete_six_layer_matrix

- **文件**: `tests/blackbox/test_g2_propagation_readback_e2e.py:156`
- **归属**: M5 D-046 g2 传播
- **当前状态**: 失败
- **根因分析方向**:
  - **候选 A（优先）**: `_update()` 调用的 `update` tool 不返回 `reference_matrix` / `derived_index_results` / `active_snapshot_unchanged` 等字段。检查 `sync_service.update()` 或 `handlers/sync.py` 的 update 处理逻辑，确认 update tool 的返回值契约是否与 test 断言一致。若 update tool 不做传播计算（仅做差异记录），则 test 断言的字段结构需要对齐到 update 实际返回。
  - **候选 B**: `_baseline()` 构建的 snapshot 在 `update` 后无法正确关联到 `reference_matrix` 输出。检查 `propagate_stale_atomic` 调用路径——update handler 是否在每次 update 时自动触发传播，还是仅在 detect_conflicts 阶段触发。
- **选择理由**: 候选 A 优先，因为 test 断言的字段名（`reference_matrix`、`derived_index_results`）需要与 update tool 返回的 schema 一致。若 update tool 返回的字段名不同，需先确认契约再修复 test 或 src。
- **修复方向（执行时确认）**: 先运行 test 捕获精确失败输出；分析 update handler 返回结构；修复方向为 (1) 若 update 返回字段名不同——修改 test 适配；(2) 若 update 未触发传播——需在 update handler 增加传播调用或修改 test 调用正确的 tool。

### P2: test_stale_event_response_has_consistency_fields

- **文件**: `tests/blackbox/test_public_consistency_observability_e2e.py:43`
- **归属**: M5 D-044 / D-048 consistency_events 字段
- **当前状态**: 失败
- **根因分析方向**:
  - **候选 A（优先）**: `stale_event` tool 返回的 event 对象缺少 `old_snapshot_id`、`new_snapshot_id`、`changed_paths`、`dependency_type`、`replacement_refs`、`resolved_at`、`dismissed`、`status` 中的某些字段。检查 `store.stale_event_projection()` 返回的字段集合（store.py:420-427），确认是否包含这些字段。当前 projection 返回的字段为 event 表原始列 + JSON 解析后的 changed_paths/replacement_refs/affected_objects，不包含 `old_snapshot_id`（实际字段名为 `source_snapshot_id`）、`new_snapshot_id`（实际为 `target_snapshot_id`）、`resolved_at`、`dismissed`、`status`。
  - **候选 B**: test 断言的字段名与实现不一致（字段名映射偏差）。如 `old_snapshot_id` vs `source_snapshot_id`、`new_snapshot_id` vs `target_snapshot_id`。
- **选择理由**: 候选 A+B 组合。先确认 stale_event_projection 返回的实际字段名，再修复 test 中的字段名映射。若实现缺少某些字段（如 `resolved_at`、`dismissed`、`status`），需评估是否为设计要求的 consistency_events 字段并决定修复 src 或记录差异。
- **修复方向（执行时确认）**: (1) 修复 test 中的字段名映射（`old_snapshot_id`→`source_snapshot_id` 等）；(2) 若 `resolved_at`/`dismissed`/`status` 为设计要求但在 stale_event 表中不存在，需在 store 中增加这些字段或在 execution-handoff 记录差异。

## 2. D-048 consistency_events 字段完整性清单

D-048 要求 confirmation_audit/query_trace/evaluation_runs 元数据表字段完整。在 M5 范围内，stale_event 返回的 consistency 相关字段清单如下：

**必须出现的字段（stale_event_response）**:

| 字段名 | 类型 | 说明 | 当前实现状态 |
|---|---|---|---|
| `event_id` | string | 事件唯一标识 | ✅ 存在 |
| `operation_id` | string | 操作 ID | ✅ 存在 |
| `repository_id` | string | 仓库 ID | ✅ 存在 |
| `baseline_commit` | string | 基线 commit | ✅ 存在 |
| `target_commit` | string | 目标 commit | ✅ 存在 |
| `source_snapshot_id` | string | 源快照 ID（D-048 设计可能命名为 `old_snapshot_id`） | ✅ 存在（字段名 `source_snapshot_id`） |
| `target_snapshot_id` | string | 目标快照 ID（D-048 设计可能命名为 `new_snapshot_id`） | ✅ 存在（字段名 `target_snapshot_id`） |
| `change_kind` | string | 变更类型 | ✅ 存在 |
| `file_path` | string | 文件路径 | ✅ 存在 |
| `previous_file_path` | string | 重命名前路径 | ✅ 存在 |
| `reason` | string | 原因 | ✅ 存在 |
| `dependency_type` | string | 依赖类型 | ✅ 存在 |
| `changed_paths` | list | 变更路径列表 | ✅ 存在（JSON 解析） |
| `replacement_refs` | list | 替换引用 | ✅ 存在（JSON 解析） |
| `affected_objects` | list | 受影响对象 | ✅ 存在（JSON 解析） |
| `fingerprint` | string | 指纹（SHA256） | ✅ 存在 |
| `object_type` | string | 对象类型 | ✅ 存在 |
| `object_id` | string | 对象 ID | ✅ 存在 |
| `event_version` | int | 事件版本 | ✅ 存在 |

**D-048 设计要求但当前 stale_event 表中不存在的字段**:

| 字段名 | 设计来源 | 当前实现 | 修复方向 |
|---|---|---|---|
| `consistency_status` | D-048 | 不存在 | 需在 stale_event 表增加或在 projection 中派生 |
| `stale_detection_source` | D-048 | 不存在（等价于 `dependency_type`） | 评估是否需新增字段或映射到现有字段 |
| `consistency_timestamp` | D-048 | 不存在（等价于 `created_at`） | 评估是否需重命名或新增 |
| `cross_source_conflicts` | D-048 | 不存在 | 需在 update/detect_conflicts 阶段收集并返回 |
| `report_id` | D-048 | 不存在 | 需关联到 evaluation_run 或 confirmation_audit |
| `snapshot_id` | D-048 | 不存在（等价于 `target_snapshot_id`） | 评估是否需新增冗余字段 |

**修复策略**: P2 修复时先对齐字段名映射（`old_snapshot_id`→`source_snapshot_id` 等），再评估 `consistency_status`/`stale_detection_source`/`consistency_timestamp`/`cross_source_conflicts`/`report_id` 是否为 M5 强制要求。若为强要求，需在 store.py 增加字段；若为 M6 范围（confirmation_audit/evaluation_runs），在 execution-handoff 标注为 M6 承接项。

## 3. D-046 SPLIT 项处理

D-046 在 01-module-review S-5 中被标记为 SPLIT-NEEDED，拆分为五个独立验证项。每项至少一条 case：

| SPLIT 项 | 设计含义 | case | 证据类 |
|---|---|---|---|
| (a) public 变更→g2 传播激活发出 | public 状态的 node/semantic 变更必须触发 g2 传播并发出 stale_event | C17(既有)/C18(新增) | real_project |
| (b) staging→g2 不激活 | staging 状态的 node/semantic 变更不触发 g2 传播 | C19 | synthetic |
| (c) audit→g2 不激活 | audit 状态的 node/semantic 变更不触发 g2 传播 | C20 | synthetic |
| (d) g2 传播链路 source 不变+只发出新增/修改依赖节点 | g2 传播时 source_snapshot_id 保持不变；affected_objects 仅含直接依赖节点（不含源节点自身） | C21 | synthetic |
| (e) provenance_old 为 null | g2 传播事件中 provenance_old 字段为 null（新事件无历史溯源） | C22 | protocol |

## 4. 设计 ID -> 用例映射总表

| Case | 设计 ID | 子项 | 类别 | 证据类 | 新增? | 命令目标（pytest nodeid / 文件） |
|---|---|---|---|---|---|---|
| C01 | D-044 | stale_events 表不可变：insert 后无法 update/delete | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event |
| C02 | D-044 | stale_event 返回含 affected_objects/fingerprint | 正向 | real_project | 否 | tests/blackbox/test_public_consistency_observability_e2e.py::test_stale_event_response_has_consistency_fields |
| C03 | D-044 | stale_event_create 后 projection 字段完整（event_id/operation_id/repository_id/baseline_commit/target_commit/source_snapshot_id/target_snapshot_id/change_kind/file_path/previous_file_path/reason/dependency_type/changed_paths/replacement_refs/affected_objects/fingerprint/object_type/object_id/event_version） | 正向 | protocol | 是 | tests/test_m5_stale_audit_chain.py::test_stale_event_projection_has_all_fields |
| C04 | D-044 | stale_event fingerprint 由 projection 字段 SHA256 计算，字段不变则 fingerprint 不变 | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event（fingerprint 断言行） |
| C05 | D-044 | stale_event_read 返回 events 数组，每个 event 含 fingerprint + affected_objects | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix（stale_event_read 断言行） |
| C06 | D-044 | stale_event_update/stale_event_delete 不可用（不可变） | 负向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g3_a_01_public_event_fingerprint_is_stable_and_mutation_tools_are_unsupported |
| C07 | D-044 | stale_events 表按 operation_id 查询返回完整事件链 | 正向 | real_project | 是 | tests/test_m5_stale_audit_chain.py::test_stale_events_by_operation_id_returns_complete_chain |
| C08 | D-044 | 多次 update 产生多个 stale_event，每个 event 独立且 fingerprint 唯一 | 正向 | protocol | 是 | tests/test_m5_stale_audit_chain.py::test_multiple_updates_produce_unique_stable_fingerprints |
| C09 | D-045 | update(M) 后 node.stale=1, stale_reason=change.reason | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_default_reads_exclude_stale_and_old_snapshot_is_trace_only |
| C10 | D-045 | update(D) 后 edge.stale=1 | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix（node.stale 断言行） |
| C11 | D-045 | update(M) 后 node_semantic.stale=1 + status='candidate' | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event |
| C12 | D-045 | update(M) 后 biz_mapping.status='candidate' + decision_status='candidate' | 正向 | protocol | 是 | tests/test_m5_stale_marking.py::test_biz_mapping_demoted_to_candidate_after_update |
| C13 | D-045 | stale 标记后默认搜索不返回 stale 对象 | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_b_01_public_default_searches_exclude_untrusted_rows |
| C14 | D-045 | old_snapshot_id 查询返回 old_evidence_trace_only=True | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_default_reads_exclude_stale_and_old_snapshot_is_trace_only |
| C15 | D-045 | node_semantic 降级后 semantic_fts 默认搜索不返回 | 正向 | protocol | 是 | tests/test_m5_stale_marking.py::test_semantic_fts_excludes_stale_after_node_demotion |
| C16 | D-045 | biz_mapping 降级后 business_fts 默认搜索不返回 | 正向 | protocol | 是 | tests/test_m5_stale_marking.py::test_business_fts_excludes_stale_after_mapping_demotion |
| C17 | D-046(a) | public 变更→g2 传播激活发出（既有，pre-existing 失败） | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix |
| C18 | D-046(a) | public 变更→g2 传播后 reference_matrix 六层完整 | 正向 | real_project | 是 | tests/test_m5_g2_split.py::test_public_change_triggers_g2_propagation_with_six_layer_matrix |
| C19 | D-046(b) | staging 状态 node 变更→g2 不激活（无 stale_event 产生） | 负向 | synthetic | 是 | tests/test_m5_g2_split.py::test_staging_change_does_not_trigger_g2_propagation |
| C20 | D-046(c) | audit 状态 node 变更→g2 不激活 | 负向 | synthetic | 是 | tests/test_m5_g2_split.py::test_audit_change_does_not_trigger_g2_propagation |
| C21 | D-046(d) | g2 传播链路：source_snapshot_id 不变 + affected_objects 仅含依赖节点 | 正向 | protocol | 是 | tests/test_m5_g2_split.py::test_g2_propagation_preserves_source_and_only_affects_dependencies |
| C22 | D-046(e) | g2 传播事件中 provenance_old 字段为 null | 正向 | protocol | 是 | tests/test_m5_g2_split.py::test_g2_propagation_event_provenance_old_is_null |
| C23 | D-048 | stale_event 返回含 consistency_status 字段 | 正向 | real_project | 是 | tests/test_m5_consistency_fields.py::test_stale_event_response_includes_consistency_status |
| C24 | D-048 | stale_event 返回含 stale_detection_source 字段 | 正向 | real_project | 是 | tests/test_m5_consistency_fields.py::test_stale_event_response_includes_stale_detection_source |
| C25 | D-048 | stale_event 返回含 consistency_timestamp 字段 | 正向 | real_project | 是 | tests/test_m5_consistency_fields.py::test_stale_event_response_includes_consistency_timestamp |
| C26 | D-040(重匹配) | 代码文件变更后 entry_rules 重新匹配产生新候选 | 正向 | synthetic | 是 | tests/test_m5_entry_rematch.py::test_code_change_triggers_entry_rules_rematch |
| C27 | D-040(重匹配) | 代码未变更时 entry_rules 不重新匹配 | 隔离 | synthetic | 是 | tests/test_m5_entry_rematch.py::test_no_code_change_skips_entry_rules_rematch |
| C28 | D-043 | stale 传播后 business_fts 中受影响 mapping 项被删除 | 正向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event（business_fts 断言行） |
| C29 | D-043 | stale 传播后 business_fts_rebuild 可重建受影响项 | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix（derived_index_results 断言行） |
| C30 | D-043 | business_fts rebuild 后 indexed_entries 反映最新状态 | 正向 | real_project | 是 | tests/test_m5_business_fts_stale.py::test_business_fts_rebuild_reflects_post_stale_state |
| C31 | D-043 | staging 变更不影响 business_fts（仅 public 变更触发） | 隔离 | synthetic | 是 | tests/test_m5_business_fts_stale.py::test_staging_change_does_not_affect_business_fts |
| C32 | D-044/D-045 | invalid reference matrix（缺层）→ARTIFACT_CONFLICT + 无 stale_event 产生 | 负向 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g3_invalid_matrix_rolls_back_and_event_is_not_mutable |
| C33 | D-044 | semantic_index snapshot isolation：old_snapshot 读 vs new_snapshot 读 | 隔离 | protocol | 否 | tests/test_g2_propagation_reference_matrix.py::test_g2_semantic_index_projection_is_snapshot_isolated |
| C34 | D-045 | update 无变更→无 stale_event | 边界 | real_project | 是 | tests/test_m5_stale_boundary.py::test_update_with_no_changes_produces_no_stale_event |
| C35 | D-045 | 重命名无 replacement_refs→EVIDENCE_REQUIRED（原子拒绝） | 负向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_c_01_public_rename_without_replacement_evidence_is_atomic_rejection |
| C36 | D-045 | CAS 失败不改变 active snapshot + stale 标记不生效 | 隔离 | real_project | 否 | tests/blackbox/test_consistency_mvp_gates_e2e.py::test_publish_cas_failure_does_not_change_active_snapshot |
| C37 | D-044 | stale_event_read by operation_id 返回空数组（无事件） | 边界 | real_project | 是 | tests/test_m5_stale_boundary.py::test_stale_event_read_empty_for_no_changes |
| C38 | D-044/D-045 | 完整链路：ingest→publish→update→stale_event_read→semantic_term_search 验证 stale 过滤 | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix |
| C39 | D-044/D-045 | 完整链路：ingest→publish→update→evidence_verify→EVIDENCE_REQUIRED | 正向 | real_project | 否 | tests/blackbox/test_stale_event_evidence_verify_e2e.py::test_stale_event_and_evidence_verify_are_public |
| C40 | D-045 | R(rename) 变更→stale 标记 + replacement_refs 正确记录 | 正向 | real_project | 否 | tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix（R change 断言行） |
| C41 | D-045 | D(delete) 变更→stale 标记 + affected_objects 包含被删节点 | 正向 | real_project | 是 | tests/test_m5_stale_marking.py::test_delete_change_marks_affected_nodes_stale |
| C42 | D-044 | cancel/resume 不产生额外 stale_event（job 操作不影响事件链） | 隔离 | real_project | 否 | tests/blackbox/test_g1c_cancel_resume_cas_e2e.py::test_g1c_failure_resume_cancel_and_replay_are_publicly_bound |

## 5. 用例明细（命令 / 断言要点 / 失败分类方法）

通用约定：
- 所有命令 cwd = `E:\AiDoc\project\code-context-storage-mcp`；超时 600s/套件。
- "断言要点"列出最小充分断言集；executing agent 可加严不得放宽。
- 失败分类方法统一见 §7；各用例仅补充其特有的失败判读。

### D-044 stale_events 不可变审计链（§6.8 L1306-1318）

- **C01** `python -m pytest tests/test_g2_propagation_reference_matrix.py::test_g2_atomic_propagation_has_six_layer_matrix_and_complete_event -v`
  - 断言要点：propagate_stale_atomic 返回 reference_matrix 六层完整；stale_event_projection 返回 source_snapshot_id=="old-snapshot" + target_snapshot_id=="new-snapshot" + affected_objects==预期 + fingerprint SHA256 匹配。
- **C02** `python -m pytest tests/blackbox/test_public_consistency_observability_e2e.py::test_stale_event_response_has_consistency_fields -v`
  - 断言要点：stale_event 返回 events 非空；event 含 old_snapshot_id/new_snapshot_id/changed_paths/dependency_type/replacement_refs/resolved_at/dismissed/status 字段。
  - **注意**: 此为 pre-existing 失败，需先执行 P2 修复。
- **C03**（新增）`python -m pytest tests/test_m5_stale_audit_chain.py::test_stale_event_projection_has_all_fields -v`
  - 断言要点：stale_event_projection 返回 dict 包含全部 19 个必须字段（event_id/operation_id/repository_id/baseline_commit/target_commit/source_snapshot_id/target_snapshot_id/change_kind/file_path/previous_file_path/reason/dependency_type/changed_paths/replacement_refs/affected_objects/fingerprint/object_type/object_id/event_version）。
  - 失败判读：字段缺失 → 可控缺陷（store.py projection 遗漏）。
- **C04** C01 子断言，不单独执行。
- **C05** C17 子断言，不单独执行。
- **C06** `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py::test_g3_a_01_public_event_fingerprint_is_stable_and_mutation_tools_are_unsupported -v`
  - 断言要点：stale_event_update/stale_event_delete 返回 error；事件 fingerprint 不变。
- **C07**（新增）`python -m pytest tests/test_m5_stale_audit_chain.py::test_stale_events_by_operation_id_returns_complete_chain -v`
  - 断言要点：两次 update(operation_id="op-chain") 后 stale_events("op-chain") 返回 2 个 event；每个 event 的 operation_id=="op-chain"；event 按 created_at 排序。
  - 失败判读：事件链不完整 → 可控缺陷（stale_events 查询遗漏）。
- **C08**（新增）`python -m pytest tests/test_m5_stale_audit_chain.py::test_multiple_updates_produce_unique_stable_fingerprints -v`
  - 断言要点：3 次不同 update 产生 3 个 event；fingerprint 两两不同；每个 fingerprint 为 SHA256 格式（64 字符十六进制）。
  - 失败判读：fingerprint 碰撞或格式错误 → 可控缺陷。

### D-045 A/M/D/R stale 标记传播（§9.4 L1657-1661）

- **C09** `python -m pytest tests/test_g2_propagation_reference_matrix.py::test_g2_default_reads_exclude_stale_and_old_snapshot_is_trace_only -v`
  - 断言要点：propagate_stale_atomic 后 semantic_term_search("close") 返回空（stale 被过滤）；old_snapshot 查询返回 old_evidence_trace_only=True。
- **C10** C17 子断言，不单独执行。
- **C11** C01 子断言，不单独执行。
- **C12**（新增）`python -m pytest tests/test_m5_stale_marking.py::test_biz_mapping_demoted_to_candidate_after_update -v`
  - 断言要点：propagate_stale_atomic 后 biz_mapping status=='candidate' + decision_status=='candidate' + stale_reason 非空。
  - 失败判读：biz_mapping 未降级 → 可控缺陷。
- **C13** `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_b_01_public_default_searches_exclude_untrusted_rows -v`
  - 断言要点：stale 后 semantic_term_search 返回 matches==[]；business_mapping_list 返回 mappings==[]。
- **C14** C09 子断言，不单独执行。
- **C15**（新增）`python -m pytest tests/test_m5_stale_marking.py::test_semantic_fts_excludes_stale_after_node_demotion -v`
  - 断言要点：node_semantic 降级后 semantic_term_search(include_statuses=["accepted"]) 返回空；semantic_term_search(include_statuses=["candidate"]) 返回非空。
  - 失败判读：FTS 未过滤 stale → 可控缺陷。
- **C16**（新增）`python -m pytest tests/test_m5_stale_marking.py::test_business_fts_excludes_stale_after_mapping_demotion -v`
  - 断言要点：biz_mapping 降级后 search_business_fts 返回空（默认不返回 candidate/stale）。
  - 失败判读：business_fts 未过滤 stale → 可控缺陷。

### D-046(a) public 变更→g2 传播激活（§9.4 L1659 + §8.4）

- **C17** `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix -v`
  - 断言要点：update 后 reference_matrix 六层完整（node/edge/node_semantic/semantic_fts/biz_mapping/business_fts）；affected 含预期对象；derived_index_results.semantic_fts 含 rebuilt_pairs；stale_event_read 返回 events 非空。
  - **注意**: 此为 pre-existing 失败，需先执行 P1 修复。
- **C18**（新增）`python -m pytest tests/test_m5_g2_split.py::test_public_change_triggers_g2_propagation_with_six_layer_matrix -v`
  - 断言要点：published snapshot 上的 public node 变更→update→reference_matrix 六层完整；semantic_fts.affected_terms 非空；biz_mapping.affected 非空。
  - 失败判读：public 变更未触发传播 → 可控缺陷。

### D-046(b) staging→g2 不激活

- **C19**（新增）`python -m pytest tests/test_m5_g2_split.py::test_staging_change_does_not_trigger_g2_propagation -v`
  - 断言要点：staging 状态的 node 变更→update→reference_matrix 中 affected 为空或无 stale_event 产生。
  - 失败判读：stale 变更触发了传播 → 可控缺陷（需在 update handler 增加状态检查）。

### D-046(c) audit→g2 不激活

- **C20**（新增）`python -m pytest tests/test_m5_g2_split.py::test_audit_change_does_not_trigger_g2_propagation -v`
  - 断言要点：audit 状态的 node 变更→update→reference_matrix 中 affected 为空或无 stale_event 产生。
  - 失败判读：audit 变更触发了传播 → 可控缺陷。

### D-046(d) g2 传播链路 source 不变+只发出新增/修改依赖节点

- **C21**（新增）`python -m pytest tests/test_m5_g2_split.py::test_g2_propagation_preserves_source_and_only_affects_dependencies -v`
  - 断言要点：g2 传播事件中 source_snapshot_id 与 baseline_snapshot_id 一致；affected_objects 不含源节点自身（仅含依赖节点）。
  - 失败判读：source_snapshot_id 变化或 affected_objects 包含源节点 → 可控缺陷。

### D-046(e) provenance_old 为 null

- **C22**（新增）`python -m pytest tests/test_m5_g2_split.py::test_g2_propagation_event_provenance_old_is_null -v`
  - 断言要点：g2 传播产生的 stale_event 中 provenance_old 字段为 null（或不存在）。
  - 失败判读：provenance_old 非 null → 可控缺陷。

### D-048 consistency_events 字段完整性（§6.9 L1322-1330）

- **C23**（新增）`python -m pytest tests/test_m5_consistency_fields.py::test_stale_event_response_includes_consistency_status -v`
  - 断言要点：stale_event 返回的 event 含 consistency_status 字段（值为 "stale"/"confirmed"/"pending" 之一）。
  - 失败判读：字段缺失 → 需在 store.py 增加 consistency_status 派生逻辑。
- **C24**（新增）`python -m pytest tests/test_m5_consistency_fields.py::test_stale_event_response_includes_stale_detection_source -v`
  - 断言要点：stale_event 返回的 event 含 stale_detection_source 字段（值为 dependency_type 的同义映射或独立字段）。
  - 失败判读：字段缺失 → 需在 store.py 增加 stale_detection_source 字段。
- **C25**（新增）`python -m pytest tests/test_m5_consistency_fields.py::test_stale_event_response_includes_consistency_timestamp -v`
  - 断言要点：stale_event 返回的 event 含 consistency_timestamp 字段（值为 ISO8601 时间戳，与 created_at 一致或独立）。
  - 失败判读：字段缺失 → 需在 store.py 增加 consistency_timestamp 字段。

### D-040 重匹配（M5 部分，§5.2 L616-620）

- **C26**（新增）`python -m pytest tests/test_m5_entry_rematch.py::test_code_change_triggers_entry_rules_rematch -v`
  - 断言要点：代码文件变更后，按 entry_rules 重新匹配产生新候选 node；新候选 node 的 file_path 符合 entry_rule 的 path + selector。
  - 失败判读：重匹配未触发 → 可控缺陷（需在 sync_service 中增加 entry_rules 重扫逻辑）。
- **C27**（新增）`python -m pytest tests/test_m5_entry_rematch.py::test_no_code_change_skips_entry_rules_rematch -v`
  - 断言要点：代码未变更时 entry_rules 不重新匹配（无新候选产生）。
  - 失败判读：无变更仍触发重匹配 → 可控缺陷（性能浪费）。

### D-043 business_fts stale 传播中重建（§6.5 L1190-1240）

- **C28** C01 子断言，不单独执行。
- **C29** C17 子断言，不单独执行。
- **C30**（新增）`python -m pytest tests/test_m5_business_fts_stale.py::test_business_fts_rebuild_reflects_post_stale_state -v`
  - 断言要点：stale 传播后 business_fts_rebuild 返回 indexed_entries 减少（受影响 mapping 被排除）；rebuild 后 indexed_entries 反映最新 accepted 状态。
  - 失败判读：rebuild 未反映 stale 状态 → 可控缺陷。
- **C31**（新增）`python -m pytest tests/test_m5_business_fts_stale.py::test_staging_change_does_not_affect_business_fts -v`
  - 断言要点：staging 变更后 business_fts 内容不变（无新条目、无删除）。
  - 失败判读：stale 变更影响了 business_fts → 可控缺陷。

### 隔离/边界用例

- **C32** `python -m pytest tests/test_g2_propagation_reference_matrix.py::test_g3_invalid_matrix_rolls_back_and_event_is_not_mutable -v`
  - 断言要点：invalid matrix→ARTIFACT_CONFLICT；stale_event_projection 返回 None；node.stale 保持 0。
- **C33** `python -m pytest tests/test_g2_propagation_reference_matrix.py::test_g2_semantic_index_projection_is_snapshot_isolated -v`
  - 断言要点：old_snapshot 和 new_snapshot 各自的 semantic_term_search 独立返回；derived_index_results.snapshot_id==target_snapshot_id。
- **C34**（新增）`python -m pytest tests/test_m5_stale_boundary.py::test_update_with_no_changes_produces_no_stale_event -v`
  - 断言要点：update(changes=[])→stale_events 返回空数组。
  - 失败判读：空变更产生事件 → 可控缺陷。
- **C35** `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_c_01_public_rename_without_replacement_evidence_is_atomic_rejection -v`
  - 断言要点：rename 无 replacement_refs→error.code=="EVIDENCE_REQUIRED"。
- **C36** `python -m pytest tests/blackbox/test_consistency_mvp_gates_e2e.py::test_publish_cas_failure_does_not_change_active_snapshot -v`
  - 断言要点：CAS 失败后 active_snapshot 不变。
- **C37**（新增）`python -m pytest tests/test_m5_stale_boundary.py::test_stale_event_read_empty_for_no_changes -v`
  - 断言要点：stale_event_read(operation_id="nonexistent") 返回 events==[]。
  - 失败判读：空查询返回错误而非空数组 → 可控缺陷。
- **C38** C17 子断言，不单独执行。
- **C39** `python -m pytest tests/blackbox/test_stale_event_evidence_verify_e2e.py::test_stale_event_and_evidence_verify_are_public -v`
  - 断言要点：stale_event total>=1；evidence_verify(missing)→EVIDENCE_REQUIRED。
- **C40** C17 子断言，不单独执行。
- **C41**（新增）`python -m pytest tests/test_m5_stale_marking.py::test_delete_change_marks_affected_nodes_stale -v`
  - 断言要点：D(delete) 变更→node.stale=1；affected_objects 包含被删节点。
  - 失败判读：delete 未标记 stale → 可控缺陷。
- **C42** `python -m pytest tests/blackbox/test_g1c_cancel_resume_cas_e2e.py::test_g1c_failure_resume_cancel_and_replay_are_publicly_bound -v`
  - 断言要点：cancel/resume 不产生额外 stale_event。

## 6. 新增测试文件（由 executing agent 创建，均位于 tests/ 下）

| 文件 | 承载用例 | 说明 |
|---|---|---|
| `tests/test_m5_stale_audit_chain.py` | C03, C07, C08 | D-044 审计链：projection 字段完整性、事件链查询、fingerprint 唯一性 |
| `tests/test_m5_stale_marking.py` | C12, C15, C16, C41 | D-045 stale 标记传播：biz_mapping 降级、FTS 过滤、delete 标记 |
| `tests/test_m5_g2_split.py` | C18, C19, C20, C21, C22 | D-046 SPLIT 五项：public 触发、staging 不触发、audit 不触发、source 不变、provenance_old=null |
| `tests/test_m5_consistency_fields.py` | C23, C24, C25 | D-048 consistency_events 字段完整性 |
| `tests/test_m5_entry_rematch.py` | C26, C27 | D-040 重匹配（M5 部分） |
| `tests/test_m5_business_fts_stale.py` | C30, C31 | D-043 business_fts stale 重建 |
| `tests/test_m5_stale_boundary.py` | C34, C37 | 隔离/边界：空变更、空查询 |

允许修改范围（修复循环内）：`src/code_context_storage_mcp/**`、`tests/**`、验证工作区临时目录。禁止修改：`.git/`、`docs/design/`、以及真实项目运行期数据库/Git 状态（00-design-inventory read_only_paths）。

## 7. 执行顺序与套件级命令

串行执行（02-dependency-graph.md：最大并发=1），顺序即下表；每步失败即进入 §8 循环，修复后从该步续跑。

| 步 | 命令（cwd=repo root） | 超时 | 覆盖 |
|---|---|---|---|
| 0 | `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix tests/blackbox/test_public_consistency_observability_e2e.py::test_stale_event_response_has_consistency_fields -v` | 600s | P1+P2 pre-existing 失败修复验证 |
| 1 | `python -m pytest tests/test_m5_stale_audit_chain.py tests/test_m5_stale_marking.py tests/test_m5_g2_split.py tests/test_m5_consistency_fields.py tests/test_m5_entry_rematch.py tests/test_m5_business_fts_stale.py tests/test_m5_stale_boundary.py -v` | 600s | 全部新增用例（C03/C07/C08/C12/C15/C16/C18..C22/C23..C27/C30/C31/C34/C37/C41） |
| 2 | `python -m pytest tests/test_g2_propagation_reference_matrix.py -v` | 600s | 既有协议层用例（C01/C04/C09/C11/C14/C32/C33） |
| 3 | `python -m pytest tests/blackbox/test_g2_propagation_readback_e2e.py tests/blackbox/test_public_consistency_observability_e2e.py tests/blackbox/test_stale_event_evidence_verify_e2e.py tests/blackbox/test_g1c_cancel_resume_cas_e2e.py tests/blackbox/test_consistency_mvp_gates_e2e.py -v` | 600s | 既有黑盒用例（C02/C05/C06/C10/C13/C17/C35/C36/C38/C39/C40/C42） |

清理要求：
- 所有新增用例一律使用 pytest `tmp_path` fixture，禁止在 repo root、src/、docs/ 下落任何临时文件/数据库；Store 一律 try/finally close（沿用现有测试风格）。
- 失败证据仅写入 `docs/superpowers/design-verification/modules/M5/evidence/<case>.log`（这是计划指定的证据区，属允许写范围）；除此之外不得新建工作区文件。
- 执行结束不得遗留 `.worktrees/` 新条目、artifacts/ 增量、或对 migrations/ 的未记录改动；如修复需要新迁移文件，必须在 execution-handoff 登记。
- 真实项目运行期视为只读：禁止为通过测试篡改 `.git`、docs/design、既有数据库内容（00-inventory Scope 约束）。

## 8. 失败循环规则（review -> fix -> verify -> review）

1. 某 case 首次失败：原样保存该 case 的完整 pytest 输出至 `modules/M5/evidence/<case>.log`（含命令行、退出码、断言差异），不得只存摘录。
2. 分类（二选一，写入 execution-handoff）：
   - **可控缺陷**：缺陷位于允许修改范围（src/code_context_storage_mcp/**、tests/**、验证工作区）。处置 = 按 §4 各用例"实现前置/修复方向"实施修复（修复本身由后续 executing agent 执行，本计划仅描述），然后重跑该 case 所在步骤直至绿。预期首轮可控缺陷候选：P1（update 返回字段不匹配）、P2（字段名映射偏差）、C19/C20（staging/audit 状态检查缺失）、C23/C24/C25（consistency 字段缺失）、C26（entry_rules 重匹配未触发）。
   - **外部阻塞**：失败源于允许范围之外的依赖（环境缺 Python/fastmcp、文件锁、权限、read_only 路径约束冲突等）。处置 = 按 §9 blocked 格式记录并停止该线，不得绕过 read_only 边界"修环境"。
3. 每轮修复必须附带：改动文件清单 + 修改动机 + 对应 case ID；修复引入的新行为若与其他模块相关（尤其 M1 的错误码契约、M6 的 confirm 审计），在 handoff 中标注影响面。
4. 禁止的"修复"：删除或弱化断言使其空转；跳过用例（xfail/skip）除非在该 case 条目中有明确偏差裁决支持并记录；修改 docs/design 使实现"符合"设计。
5. 循环终止条件：该 case 连续两次修复后仍以同因失败 → 升级为需人工决策项（暂停点），在 handoff 记录已尝试动作与假设。

## 9. 完成门槛与 blocked 判定

**M5 passed 条件（全部满足，同 02-dependency-graph.md gate 条件逐条对照）：**

1. **g2 传播参照矩阵一致**：D-046 的 C17/C18 全部 passed；reference_matrix 六层完整（node/edge/node_semantic/semantic_fts/biz_mapping/business_fts）。
2. **stale 事件字段完整**：D-044 的 C01/C03/C05/C06/C07/C08 全部 passed；stale_event_projection 返回全部必须字段 + fingerprint 稳定 + 不可变。
3. **增量重播幂等**：D-045 的 C09/C10/C11/C12/C13/C14/C15/C16 全部 passed；A/M/D/R 变更正确标记 stale + 默认搜索过滤 stale 对象。
4. **超时 5min**（gate 参照矩阵一致的子项）：D-046(a) 的 C17/C18 在 600s 内完成；D-046(b..e) 的 C19..C22 在 600s 内完成。
5. **D-046 SPLIT 五项全绿**：C17/C18 + C19 + C20 + C21 + C22 全部 passed；public 触发、staging/audit 不触发、source 不变、provenance_old=null 逐项有结论。
6. **D-048 consistency_events 字段全绿**：C23/C24/C25 全部 passed（或记录为已知差异）。
7. **D-040 重匹配全绿**：C26/C27 全部 passed（或记录为已知差异）。
8. **D-043 business_fts stale 重建全绿**：C28/C29/C30/C31 全部 passed。
9. **Pre-existing 修复完成**：P1（test_g2_a_01）和 P2（test_stale_event_response）在步骤 0 修复后变为 passed。
10. §7 四步全部退出码 0；42 个 case 中最终状态为 passed 的数量 = 42 −（显式 blocked 数）。
11. 无未解释遗漏：每个设计 ID（D-044/D-045/D-046(a..e)/D-048/D-040(重匹配)/D-043(stale)）在映射表中至少有一个非 blocked 的 passed case 支撑；D-046 五个 SPLIT 子项各有独立 passed case。
12. evidence/ 目录含全部曾失败 case 的 .log；execution-handoff.md 记录：每轮修复清单、M4 移交确认、观察项。
13. 清理核查：`git status --porcelain` 相对验证开始时的差异仅包含 handoff 登记过的文件；无临时库/日志残留在 src/、tests/ 之外。

**blocked 判定（须同时具备四要素，缺一不算有效 blocked）：**
- 复现证据：evidence/<case>.log 中的原始失败输出；
- 已尝试动作：至少一轮 §8 可控缺陷修复尝试的具体改动与结果；
- 影响：阻塞哪些 case/设计 ID、对后继模块（M6 的 confirm 审计、M7 的 Skill 编排、Stage 5 E2E）的传播面；
- 解除条件：可操作的外部动作（如"批准 store.py 增加 consistency_status 字段"、"裁决 provenance_old 字段的实现选择"）。

**何时整模块标 blocked：** D-046(a) gate 用例（C17/C18）或 D-044 核心 gate 用例（C01/C03）任一无法在允许范围内修复，或外部阻塞涉及 read_only_paths 内文件。此时依 02-dependency-graph.md 失败传播规则，M6/M7 与 E2E 一并 blocked，不得带病放行。

## 10. M4 移交项确认

| 移交项 | M5 计划处理 |
|---|---|
| M4 passed（execution-handoff.md confirmed） | M5 依赖 M4 的映射语义已验证；biz_mapping stale 降级、business_fts stale 过滤直接复用 M4 的 C51/C52 验证结果。 |
| D-042 SPLIT trigger_type 六枚举（M4 C45/C46 已验证） | M5 无需额外验证；trigger 结构在 stale 传播中不变。 |
| D-042 SPLIT related_mappings 对象结构（M4 C47 已验证） | M5 无需额外验证；related_mappings 在 stale 传播中不变。 |
| D-040 entry_rules schema（M4 C33/C34/C35 已验证） | M5 仅验证 D-040 重匹配部分（C26/C27），schema 验证由 M4 完成。 |

## 11. 需重点关注场景

1. **P1 test_g2_a_01 修复（D-046(a) gate）**：此为 M5 最关键的 pre-existing 失败。根因可能为 update tool 不返回 reference_matrix/derived_index_results 字段。executing agent 需先运行 test 捕获精确失败输出，再分析 sync_service.update() 返回结构。若 update tool 确实不返回这些字段，需评估是否在 update handler 增加传播计算（影响范围较大，需回归 M2 的幂等/CAS 测试）或修改 test 适配实际返回。

2. **P2 test_stale_event_response 修复（D-044/D-048 字段契约）**：字段名映射偏差（old_snapshot_id vs source_snapshot_id）为低风险修复。但 resolved_at/dismissed/status 字段可能需要在 stale_event 表中新增列。executing agent 需评估：(1) 若仅为字段名映射——修改 test；(2) 若需新增列——需新增 migration 文件并在 execution-handoff 登记。

3. **D-046 SPLIT staging/audit 不激活（C19/C20）**：需确认 update handler 在处理 staging/audit 状态的 node 时是否跳过传播计算。若当前实现对所有状态一视同仁触发传播，需在 update handler 增加状态检查逻辑。此修复影响范围较小（仅 update 路径），但需回归 D-046(a) 确保 public 变更仍触发。

4. **D-048 consistency_events 字段（C23/C24/C25）**：consistency_status/stale_detection_source/consistency_timestamp 可能需要在 store.py 的 stale_event_projection 中派生。若实现选择不新增字段（保持现有 projection），应在 execution-handoff 记录为已知差异并标注 M6 承接。

5. **D-040 重匹配（C26/C27）**：entry_rules 重匹配逻辑可能未在 sync_service 中实现。executing agent 需检查 sync_service.impact_closure() 是否包含 entry_rules 重扫逻辑。若未实现，需在 sync_service 中增加（影响范围：M4 的 entry_rules schema 测试需回归确认不受影响）。

6. **既有用例复跑兼容性**：步骤 2 复跑 test_g2_propagation_reference_matrix.py。此文件使用 Store 直接调用（非 stdio client），executing agent 需确认新增测试文件中可复用相同的 Store 模式（try/finally close）。

## 12. 回归风险评估

| 修复项 | 影响范围 | 回归风险 | 回归测试 |
|---|---|---|---|
| P1 update 返回字段修复 | sync_service.update() 或 test 适配 | 中——若修改 sync_service 返回结构，需回归 M2 的幂等/CAS/concurrency 测试 | 步骤 3 blackbox 全量 |
| P2 字段名映射修复 | test 适配或 store.py projection | 低——仅修改 test 或增加 projection 字段 | 步骤 2+3 |
| C19/C20 staging/audit 状态检查 | sync_service.update() | 中——需确认不误拦 public 变更 | D-046(a) gate（C17/C18） |
| C23/C25 consistency 字段 | store.py stale_event_projection | 低——仅增加 projection 字段，不影响现有字段 | 步骤 2+3 |
| C26/C27 entry_rules 重匹配 | sync_service.impact_closure() | 中——需确认不影响现有 closure 计算 | 步骤 2 |
| C12/C15/C16 stale 标记 | store.py propagate_stale_atomic | 低——既有测试已覆盖核心路径 | 步骤 2+3 |

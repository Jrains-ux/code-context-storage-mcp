# Module Coverage Review

- task: CV-001（覆盖复检，只读分析；本文件为唯一写入产物）
- design: `docs/design/2026-08-20-code-context-knowledge-base-mvp-design.md`
- inventory: `docs/superpowers/design-verification/00-design-inventory.md`
- repo root（下表所有相对路径的根）: `E:\AiDoc\project\code-context-storage-mcp`
- date: 2026-08-25

status: passed

判定依据：D-001..D-054 全部 54 条均有唯一 Primary module 归属（M1-M7）；所有发现的遗漏、无测试子项与模糊点均已在 Findings 中显式列出并解释，无静默省略。存在 7 处 NO TEST FOUND 子项标注与 4 条 SPLIT-NEEDED（见 Findings），不构成整条目缺失。

## Checklist (D-001..D-054)

图例：Duplicate?/Missing? 列取值 N=否；Y 时注明对象。`NO TEST FOUND` 仅用于行内无法给出任何测试路径的子项。

| ID | Primary | Consumers | Coverage proof | Duplicate? | Missing? | Result |
|---|---|---|---|---|---|---|
| D-001 | M1 | ingest 写入校验、get_nodes/graph reads、blackbox fixtures | tests\test_snapshot_schema.py; tests\test_entities.py; tests\blackbox\test_ingest_complete_artifacts_e2e.py | N | N | OK |
| D-002 | M1 | store 边矩阵校验、get_edges、ingest 拒绝分支 | tests\test_snapshot_schema.py; tests\test_entities.py; tests\test_g2_propagation_reference_matrix.py (REFERENCE_MATRIX_INVALID→ARTIFACT_CONFLICT); tests\test_real_mcp_tools.py (relation_key); tests\blackbox\test_ingest_complete_artifacts_e2e.py | N | N（空白默认拒绝经 store.py:433-483 + g2 matrix 用例验证） | OK |
| D-003 | M1 | semantic_index/query_service、g2 重建链路 | tests\test_semantic_index.py; tests\test_store.py; tests\test_g2_propagation_reference_matrix.py (semantic_source 状态) | N | N | OK |
| D-004 | M1/M5 | search_nodes 召回、semantic_term_search | tests\test_semantic_index.py; tests\blackbox\test_g2_propagation_readback_e2e.py | N（与 D-046 互补：本条管结构与派生属性，D-046 管变更触发） | N | OK |
| D-005 | M1 | node/edge/node_semantic/biz_mapping 写入、evidence_get/verify | tests\blackbox\test_code_graph_evidence_e2e.py; tests\test_store.py; tests\test_snapshot_schema.py | N | N | OK |
| D-006 | M1 | 全部 MCP tool 入口（fastmcp_server/router） | tests\test_protocol.py; tests\blackbox\test_mcp_protocol_envelope_v2_e2e.py; tests\test_execution_context.py (operation_id/manifest_id 字段) | N | N | OK |
| D-007 | M1 | 所有查询响应消费方（graph/business/evidence reads） | tests\test_execution_context.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (同快照一致性断言 L117-139); tests\blackbox\test_query_consistency_degraded_e2e.py (truncated 与 degraded 并存) | N | N | OK |
| D-008 | M1 | 统一错误出口 errors.py/fastmcp_server.py | CAS_VERSION_MISMATCH: tests\test_error_contract.py, tests\test_publish_cas.py; SNAPSHOT_NOT_PUBLISHED: tests\test_fastmcp_errors.py, tests\test_snapshot_schema.py; CONTEXT_REQUIRED: tests\blackbox\test_query_intent_refinement_e2e.py; EVIDENCE_REQUIRED: tests\blackbox\test_stale_event_evidence_verify_e2e.py; ARTIFACT_CONFLICT: tests\test_g2_propagation_reference_matrix.py; **NO TEST FOUND**: SNAPSHOT_STALE / TRAVERSAL_BUDGET_EXCEEDED / SEMANTIC_EXPANSION_INCOMPLETE（src 仅在 contracts.py DOMAIN_ERROR_CODES 注册，全仓无 raise 点、无用例） | N | Y（上述 3 个错误码） | SPLIT-NEEDED |
| D-009 | M1/M2 | publish 门禁、查询读取过滤 | tests\test_store.py; tests\test_publish_cas.py; tests\blackbox\test_publish_atomicity_e2e.py; rejected 分支: tests\blackbox\test_mcp_build_tools_contract_e2e.py | N | Y（superseded 转换全仓测试零命中，见 Findings §1 O-4） | OK |
| D-010 | M1 | Phase0 验收基线 | tests\test_phase_acceptance_fixture.py; tests\fixtures\phase_0_4_fixture.py | N | N | OK |
| D-011 | M2 | Bootstrap/Sync 控制面、publish 前置 | tests\blackbox\test_artifact_ingest_publish_e2e.py; tests\blackbox\test_ingest_complete_artifacts_e2e.py; tests\test_handlers.py | N | N | OK |
| D-012 | M2/M5 | Sync Skill 编排、stale 传播输入 | tests\test_sync_impact_closure.py; tests\test_sync_service.py; tests\test_sync_tools.py; base_commit 增量语义: tests\blackbox\test_bootstrap_publish_real_e2e.py | N（与 D-045 互补：本条算闭包，D-045 管标记传播） | N | OK |
| D-013 | M2 | publish 阻断、Skill detect_conflicts 调用方 | tests\blackbox\test_mcp_build_tools_contract_e2e.py (detect_conflicts+rejected); tests\test_sync_tools.py; tests\test_fastmcp_server.py | N | N | OK |
| D-014 | M2 | publish 发布策略门禁 | tests\test_sync_publish_gates.py; tests\blackbox\test_mcp_build_tools_contract_e2e.py; tests\blackbox\test_bootstrap_publish_real_e2e.py | N | N | OK |
| D-015 | M2 | 快照 active 指针、并发发布 | tests\test_publish_cas.py; tests\blackbox\test_publish_concurrency_e2e.py; tests\blackbox\test_publish_atomicity_e2e.py; tests\blackbox\test_g1c_cancel_resume_cas_e2e.py | N（与 D-021 的 CAS 部分互补） | N | OK |
| D-016 | M2 | Skill 控制面轮询、评测任务查询 | tests\blackbox\test_consistency_mvp_gates_e2e.py ("status" 工具调用); tests\blackbox\test_bootstrap_publish_real_e2e.py (job_id); tests\blackbox\test_skill_control_planes_e2e.py | N | N（实现工具名为 job/status/job_cancel/job_resume，见 fastmcp_server.py 白名单） | OK |
| D-017 | M2 | stale 恢复前置、Admin 健康、评测前置 | tests\blackbox\test_stale_event_evidence_verify_e2e.py; tests\blackbox\test_evidence_verify_query_e2e.py; tests\blackbox\test_mcp_build_tools_contract_e2e.py | N | N | OK |
| D-018 | M7 | Knowledge 分发消费方 | tests\blackbox\test_mcp_evidence_push_e2e.py; tests\test_publication_adapters.py (GitLab/RAGFlow/feishu 协议级模拟); tests\blackbox\test_skill_control_planes_e2e.py | N | N（协议级模拟符合 §10 非目标边界，见 §3 V-1） | OK |
| D-019 | M2 | 任务恢复、进度展示、发布校验 | tests\test_store.py; tests\test_execution_context.py; tests\test_sync_recovery.py; tests\test_g1c_cancel_resume_cas.py; tests\fixtures\sync_publish_fixture.py | N | 部分：run_type 枚举与“同 target_commit 重试更新原记录”仅由幂等重放用例间接覆盖（tests\blackbox\test_consistency_mvp_gates_e2e.py idempotent_replay），无 run_type 直测 | OK |
| D-020 | M2 | ingest 校验、publish 完整性检查 | tests\blackbox\test_artifact_ingest_publish_e2e.py; tests\blackbox\test_ingest_complete_artifacts_e2e.py; tests\test_sync_publish_gates.py; tests\test_publication_service.py | N | N | OK |
| D-021 | M2 | ingest/publish/confirm 幂等入口 | tests\test_idempotency.py; tests\test_idempotency_concurrency.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (replay 稳定+payload 冲突显式); tests\blackbox\test_publish_atomicity_e2e.py | N | N | OK |
| D-022 | M2 | Sync/Bootstrap 长任务恢复 | tests\blackbox\test_failure_checkpoint_recovery_e2e.py; tests\test_g1c_cancel_resume_cas.py + tests\blackbox\test_g1c_cancel_resume_cas_e2e.py; tests\test_sync_recovery.py | N | N | OK |
| D-023 | M3 | Query Skill 词法召回、traceability harness | tests\test_query_analysis_tools.py (match_reasons/traversal_policy/规范化); tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\blackbox\test_real_project_graph_bootstrap_e2e.py | N | N | OK |
| D-024 | M3 | code_context_get 聚合、Skill 读节点边 | tests\test_query_read_tools.py; tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (get_nodes/get_edges 同快照断言) | N | N | OK |
| D-025 | M3 | Query Skill 遍历编排 | tests\test_graph_context_contract.py (max_depth/truncation_reason); tests\test_query_analysis_tools.py (traversal_policy/allowed_edge_types); tests\blackbox\test_query_mapping_graph_e2e.py (max_nodes/max_depth) | N | 部分：“临时子图默认不落库”无负向持久化断言（见 §1 O-7/D-061 建议） | OK |
| D-026 | M3 | Query Skill 截断处理 | tests\test_graph_context_contract.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (node_budget=1 截断复现 L170-180); tests\test_query_metadata.py | N | 注记：TRAVERSAL_BUDGET_EXCEEDED 错误码未实现为异常，以 truncated 机制替代（见 §1 NO TEST FOUND 第1点与 §4 S-1） | OK |
| D-027 | M3 | Query Skill 路径问答 | tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\blackbox\test_query_traceability_e2e.py; tests\test_tools.py; tests\test_fastmcp_server.py | N | N | OK |
| D-028 | M3 | 影响分析（Query/Admin 导出） | tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\test_query_analysis_tools.py; tests\test_real_query_mcp_tools.py (direction 字段) | N | Y：incoming/outgoing/both 三方向取值在全部测试中零命中（**NO TEST FOUND**，方向参数断言缺失） | SPLIT-NEEDED |
| D-029 | M3 | evidence_get 深挖链路 | tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\blackbox\test_code_graph_evidence_e2e.py | N | N | OK |
| D-030 | M3 | Query Skill 聚合入口 | tests\test_graph_context_contract.py; tests\blackbox\test_mcp_code_tools_contract_e2e.py; tests\blackbox\query_traceability_harness.py | N | 注记：三类引用（已确认/临时/未确认候选）区分断言依赖 include_candidates 参数路径，专项强度中等 | OK |
| D-031 | M4 | Query Skill 目录导航消歧 | tests\blackbox\test_mcp_business_tools_contract_e2e.py; tests\blackbox\test_business_catalog_mapping_e2e.py; tests\test_business_directory_contract.py | N | N | OK |
| D-032 | M4 | Mining 目录提交、Generate 回读 | tests\blackbox\test_mcp_business_tools_contract_e2e.py (dict_write/dict_read); tests\blackbox\test_business_catalog_mapping_e2e.py; tests\test_business_directory_contract.py | N | N | OK |
| D-033 | M4 | Query Skill 业务召回入口 | tests\blackbox\test_business_catalog_mapping_e2e.py (search→get 链路); tests\blackbox\test_mcp_business_tools_contract_e2e.py; tests\blackbox\test_query_mapping_graph_e2e.py | N | N | OK |
| D-034 | M4 | Query Skill/知识生成的事实聚合 | tests\blackbox\test_business_catalog_mapping_e2e.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (business_mapping_get 同快照) | N | N | OK |
| D-035 | M4 | Query 扩展能力/规则/集成 | tests\blackbox\test_business_catalog_mapping_e2e.py (business_mapping_expand); tests\blackbox\test_mcp_business_tools_contract_e2e.py | N | 注记：最大深度/数量上限与 accepted-only 过滤断言未见专项用例 | OK |
| D-036 | M4 | 反查（审计/导出/影响说明） | tests\blackbox\test_mcp_business_tools_contract_e2e.py (reverse); tests\blackbox\query_traceability_harness.py; tests\blackbox\test_mcp_protocol_contract_e2e.py | N | N | OK |
| D-037 | M4 | Query Skill 已确认路径读取 | tests\blackbox\test_business_catalog_mapping_e2e.py; tests\blackbox\test_business_catalog_real_project_e2e.py; tests\blackbox\test_mcp_business_tools_contract_e2e.py | N | N | OK |
| D-038 | M4/M6 | Mining/Knowledge 确认流、confirmation_audit | tests\test_business_tools.py; tests\blackbox\test_mcp_business_tools_contract_e2e.py; tests\blackbox\test_business_catalog_mapping_e2e.py (confirmation_audit); src services\module07_service.py EVIDENCE_REQUIRED 分支由 blackbox test_knowledge_generate_e2e.py 触达 | N | 注记：confirm 专属 CAS_VERSION_MISMATCH 用例未独立成文件（CAS 机制由 publish 侧 test_publish_cas.py 覆盖同一错误码契约） | OK |
| D-039 | M4 | 目录层级校验、映射 type 一致性 | tests\test_business_directory_contract.py; tests\test_entities.py; tests\blackbox\test_business_catalog_mapping_e2e.py (type=flow) | N | N | OK |
| D-040 | M4/M5 | search_nodes entry 召回、Sync 重扫 | tests\test_business_directory_contract.py (entry_rules 结构); tests\test_business_mapping_contract.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (entry_rules 透传) | N | Y：代码更新后按规则重新匹配产新候选的用例零命中（**NO TEST FOUND**，重匹配语义未测） | SPLIT-NEEDED |
| D-041 | M4 | Query Skill 场景确认交互 | tests\blackbox\test_query_intent_refinement_e2e.py (CONTEXT_REQUIRED); tests\blackbox\test_consistency_contract_e2e.py; tests\blackbox\test_business_catalog_mapping_e2e.py (list_contexts 流) | N | N | OK |
| D-042 | M4 | 映射读写全链路、business_fts 数据源 | tests\test_business_mapping_contract.py (steps/preconditions/state_changes/data_changes/side_effects); tests\test_business_tools.py (depends_on/step_type); tests\blackbox\test_business_catalog_mapping_e2e.py; tests\blackbox\test_consistency_mvp_gates_e2e.py (全字段 upsert) | N | Y：trigger_type 固定结构与 related_mappings 结构在全测试零命中（**NO TEST FOUND** ×2）；四类 document_type 专项约束仅 flow 有隐式覆盖 | SPLIT-NEEDED |
| D-043 | M4/M5 | business_mapping_search 召回源 | tests\blackbox\test_g2_propagation_readback_e2e.py (business_fts/stale_event_read); tests\blackbox\test_business_catalog_mapping_e2e.py; tests\test_g2_propagation_reference_matrix.py | N | 注记：“索引不得自行创建概念/推断 context”负向断言未单独成例 | OK |
| D-044 | M5 | Sync stale 流程、恢复人工确认前置 | tests\test_sync_impact_closure.py (stale_events 链); tests\test_store.py; tests\blackbox\test_stale_event_evidence_verify_e2e.py; tests\blackbox\test_incremental_stale_recovery_e2e.py; tests\blackbox\test_public_consistency_observability_e2e.py | N | N | OK |
| D-045 | M5 | 查询侧 stale 过滤、Admin 重确认 | tests\blackbox\test_sync_stale_e2e.py; tests\blackbox\test_incremental_stale_recovery_e2e.py; tests\test_sync_impact_closure.py; tests\test_business_query_status_contract.py (stale_reason) | N（与 D-044 互补：事件链 vs 对象标记） | N | OK |
| D-046 | M5 | semantic_term_search/business_fts 查询正确性 | tests\test_g2_propagation_reference_matrix.py; tests\blackbox\test_g2_propagation_readback_e2e.py; tests\test_semantic_index.py | N（与 D-004 互补） | N | OK |
| D-047 | M6 | Admin 报告、发布质量参考 | tests\test_evaluation_runner.py (golden set 固定); tests\test_evaluation_metrics.py (freshness/token_cost); tests\blackbox\test_evaluation_runs_e2e.py; tests\blackbox\test_evaluation_admin_knowledge_e2e.py | N | 注记：样本不足→报告标记 unverified 在 src evaluation\metrics.py 有实现标志，但测试未显式断言该分支 | OK |
| D-048 | M6 | 评测/追踪可追溯性消费方 | tests\blackbox\test_evaluation_admin_knowledge_e2e.py (confirmation_audit+evaluation_runs); tests\blackbox\test_query_trace_readback_e2e.py; tests\blackbox\test_query_traceability_trace_e2e.py | N | 注记：“审计不反向修改事实内容”以只读工具形态间接保证，无显式负向用例 | OK |
| D-049 | M7 | Bootstrap/Sync 用户控制面 | tests\blackbox\test_skill_control_planes_e2e.py; tests\blackbox\test_skill_bootstrap_sync_e2e.py; docs\skills\code-graph-sync\tests\test_code_graph_sync_skill_contract.py | N | N | OK |
| D-050 | M3/M7 | traverse/search_nodes 编排消费 | tests\blackbox\test_query_intent_refinement_e2e.py (term_refinement round==2 两轮扩词; degraded+SEMANTIC_PROVIDER_UNAVAILABLE); tests\test_query_analysis_tools.py (受限 traversal_policy 字段); tests\blackbox\test_query_mapping_graph_e2e.py | N | 注记：设计命名 term_plan/expanded_term_plan 以 trace 事件 term_refinement 实现，术语需对齐（§2 A-5） | OK |
| D-051 | M7 | confirm/审计下游、知识分发 | tests\blackbox\test_mining_e2e.py (mining_discover/run); tests\blackbox\test_knowledge_generate_e2e.py; tests\blackbox\test_knowledge_command_policy_e2e.py; docs\skills\business-mining\tests\test_validate_artifacts.py | N | N | OK |
| D-052 | M7 | 运维管理、导出消费方 | tests\blackbox\test_admin_operations_e2e.py (snapshot_cleanup/export/health/index_rebuild); tests\blackbox\test_evaluation_admin_knowledge_e2e.py (snapshot_switch/cleanup); tests\test_admin_unsupported_contract.py; docs\skills\code-graph-admin\tests\test_code_graph_admin_skill_contract.py | N | N | OK |
| D-053 | 全部(M1-M7 协作) | 外部 AI 端到端查询链路 | tests\blackbox\test_query_traceability_e2e.py (+_contracts_/_trace_/_readback_ 变体); tests\blackbox\test_query_mapping_graph_e2e.py; tests\blackbox\test_consistency_contract_e2e.py; tests\blackbox\test_business_catalog_real_project_e2e.py | N | 注记：Stage 5 专用清单文档（05-full-e2e-case-inventory）尚未建立；设计 §7 的 document_id/node_scope 命名与实现参数不一致（§2 A-5） | OK |
| D-054 | 全部 | MVP 验收发布门禁 | tests\blackbox\test_consistency_mvp_gates_e2e.py (一致 published 快照/CAS 失败保 active/幂等/截断); tests\blackbox\test_sync_stale_e2e.py (stale 不作默认结论); tests\blackbox\test_evaluation_runs_e2e.py (评测可追溯快照配置); tests\blackbox\test_stale_event_evidence_verify_e2e.py (证据校验); tests\blackbox\test_query_consistency_degraded_e2e.py (候选性质受限搜索) | N | N | OK |

统计：OK=50；SPLIT-NEEDED=4（D-008/D-028/D-040/D-042）；DUPLICATE=0；MISSING(整条)=0；OUT-OF-SCOPE=0。

## Findings

### 1. Omitted items（inventory 未覆盖的可验证承诺，含 NO TEST FOUND 汇总）

NO TEST FOUND 标注共 7 处，分布在 4 个条目的子要点上；整条无任何证据的条目为 0：
1. D-008 子项 ×3：SNAPSHOT_STALE、TRAVERSAL_BUDGET_EXCEEDED、SEMANTIC_EXPANSION_INCOMPLETE —— 三个码仅在 `src/code_context_storage_mcp/contracts.py` DOMAIN_ERROR_CODES 注册，全仓（src+tests）无 raise 点、无触发用例。
2. D-028 子项 ×1：analyze_impact 的 incoming/outgoing/both 方向取值断言。
3. D-040 子项 ×1：代码更新后按 entry_rules 重新匹配产生新候选（而非改概念）。
4. D-042 子项 ×2：trigger 固定结构（trigger_type 六枚举）、steps.related_mappings 复用结构。

建议新增 ID（归属模块）：
- O-1 / 建议 D-055 (M2)：§9.1 单快照查询隔离——查询固定一个 execution_context.snapshot_id，禁止跨快照拼接；任务失败/取消/CAS 失败时沿用上一 active published 快照。现被 publish_atomicity/concurrency 与 consistency gates 隐式触及，但非独立条目。部分证据：tests\blackbox\test_publish_atomicity_e2e.py、tests\blackbox\test_consistency_mvp_gates_e2e.py。
- O-2 / 建议 D-056 (M2/M6)：§9.3 错误分类重试策略——临时 Git/存储/模型故障在预算内重试并记录 analysis_runs/query_trace；schema/证据/权限/冲突/快照/CAS 错误不得盲目重试。当前无对应条目亦无用例。NO TEST FOUND（整条承诺）。
- O-3 / 建议 D-057 (M1)：§8.1 Integration payload 敏感配置只存受控引用、禁止明文凭据。src 无 credential/api_key/secret 校验，tests 无用例。NO TEST FOUND（整条承诺，实现同样缺失）。
- O-4 / 建议 D-058 (M2)：§9.4/§9.1 superseded 快照只用于追溯、不可静默作为当前结论；旧快照不可变历史只读。字符串 superseded 在 tests 下零命中。NO TEST FOUND（子承诺）。
- O-5 / 建议 D-059 (M6)：§6.9 query_trace 默认不保存完整源码片段。无条目无用例。NO TEST FOUND（子承诺）。
- O-6 / 建议 D-060 (M2/全部)：§10 Phase1–Phase3 阶段验收中的独立承诺，尤其 Phase 3 “旧快照继续可读”。部分被 e2e 隐式覆盖，建议显式化。
- O-7 / 建议 D-061 (M3)：§4.1/§10 Phase2 “traverse_graph 临时子图默认不落库”的负向持久化断言（补强 D-025，防回归）。

### 2. Ambiguous items（模糊条目）

- A-1 §6.3：entry_rules 示例行文本乱码（`entry_types匹配规则示例...` 连排无表格结构），且出现 `package_start_with` 与 §5.2 `package_starts_with` 拼写不一致；实现应以 §5.2 为准并在文档修正。
- A-2 §4.2：confirm 要求“确认主体具备权限”，但权限模型未定义；§10 已将复杂 RBAC 列为非目标。需明确 MVP 最小语义（如仅记录主体+白名单校验），否则无法写出可执行验收。
- A-3 D-018 push：“增量同步”缺少判定标准（增量键、去重规则、失败语义）；且协议级模拟与真实 GitLab/飞书/RAGFlow 契约的差异边界只在 inventory 备注，设计正文应声明。
- A-4 §3.1–3.7 各 Skill 触发词与 `.claude/skills/*` 建议目录属文档约定，不可由本仓库代码验证；建议在 inventory 中显式标 OUT-OF-SCOPE，避免计入覆盖率分母。
- A-5 §7 与实现的术语漂移：设计用 document_id/node_scope，实现对外参数为 mapping_id/context_id/node_ids；两轮召回命名 term_plan/expanded_term_plan 实现为 trace 事件 term_refinement(round)。建议设计或 inventory 增加映射表。

### 3. §10 MVP 非目标违反检查

- V-1 push 外部分发（GitLab/飞书/RAGFlow）：以协议级适配器模拟实现（src services\push_service.py、publication\adapters.py；tests\test_publication_adapters.py），未承诺可靠投递 → 未违反非目标；建议按 A-3 固化边界防止 scope creep。
- V-2 confirm 权限校验：当前实现仅记录主体并要求证据（module07_service EVIDENCE_REQUIRED），无 RBAC → 未违反；但需按 A-2 显式澄清，防止后续误引入复杂工作流。
- V-3 查询期间补图：traverse_graph 结果走响应通道，store 中未发现查询期写图路径；但缺负向锁定测试 → 未发现违反，建议以 O-7/D-061 固化。
- 其余非目标（跨仓库统一图谱、自动接受 AI 业务建模、运行观测混入静态事实）：未发现违反迹象（repository_id 全程隔离；Mining/Knowledge 产物均为 candidate 待确认；payload 校验禁业务结论由 D-001 覆盖）。

### 4. Items needing split（需拆分条目）

- S-1 D-008：8 个错误码捆绑为一条，但其中 3 个码（SNAPSHOT_STALE/TRAVERSAL_BUDGET_EXCEEDED/SEMANTIC_EXPANSION_INCOMPLETE）既无 raise 点也无用例。建议拆为逐码 ID 或至少单列 3 个待实现码，否则“每个错误码至少一条触发用例”的验收不可核对。
- S-2 D-028：analyze_impact 工具存在性与三方向语义耦合一条；方向取值完全无测试。建议拆出“三方向影响分析”独立 ID 补测。
- S-3 D-040：entry_rules 的 schema/匹配 与 “代码更新后重匹配” 是两个可独立验证承诺（M4 vs M5 触发时机不同）。建议拆分并为后者补用例。
- S-4 D-042：biz_mapping 单条承载四组字段+steps 契约+trigger/preconditions 契约+四类 document_type 约束+派生索引，过宽导致 trigger/related_mappings 子契约漏测。建议至少拆为：steps[] 及条件/影响契约、trigger 契约、document_type 四类约束、nodes/edges 派生索引。
- S-5（可选）D-053/D-054 保持整体合理，但依赖尚未建立的 Stage 5 清单（05-full-e2e-case-inventory）落地后回填证据指针。

## Agent evidence

- command: PowerShell 只读静态核查 —— `Get-ChildItem -Recurse -Filter *.py (tests, src)` + 多轮 `Select-String -List` 关键字扫描（54 条关键词族：tool 名、8 错误码、信封字段、stale/biz_mapping/FTS 契约字段、evaluation/admin/skill/push 工具名等）+ Read 抽查（design 全文、00-inventory、errors.py、pyproject.toml、test_error_contract.py、test_consistency_mvp_gates_e2e.py、test_query_intent_refinement_e2e.py）
- cwd: E:\AiDoc\project\code-context-storage-mcp
- exit_code: 0
- timestamp: 2026-08-25T11:20+08:00
- evidence_file: docs\superpowers\design-verification\01-module-review.md（本文件，唯一写入）
- evidence_class: static

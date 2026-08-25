# M4 Test Plan

- task: PLAN-M4（M4 业务目录、映射与场景消歧 测试计划；writing-plans 角色，只读分析 + 本文件唯一写入）
- status: executed
- date: 2026-08-25
- repo root（下文所有相对路径的根）: `E:\AiDoc\project\code-context-storage-mcp`
- cwd（全部 pytest 命令的工作目录）: `E:\AiDoc\project\code-context-storage-mcp`
- test_runner: `python -m pytest`（pytest 9.0.3；pyproject.toml 已设 `--import-mode=importlib`、`pythonpath=["src","tests"]`）
- 覆盖设计 ID: D-031..D-043, D-040(schema 部分)（共 14 条，D-042 拆为 5 个 SPLIT 子项）
- 前置文档: 00-design-inventory.md (rev2)、01-module-review.md (passed)、02-dependency-graph.md（M4 完成门槛）
- M3 移交: M3 passed（execution-handoff.md confirmed）
- 用例总数: 52（其中复跑既有用例 26、新增用例 26；新增中针对 D-042 SPLIT 子项的用例 12、针对 NO TEST FOUND 子项的用例 4）

## 0. 结论速览

| 设计 ID | 既有证据 | 新增用例 | NO TEST FOUND / SPLIT 处理 |
|---|---|---|---|
| D-031 四级目录导航 | C01, C02, C03, C04, C05 | — | — |
| D-032 dict CRUD | C06, C07, C08 | C09 | — |
| D-033 business_mapping_search 召回→回读 | C10, C11 | C12 | — |
| D-034 business_mapping_get 聚合完整性 | C13 | C14 | — |
| D-035 business_mapping_expand 限制 | C15 | C16, C17 | 既有 C15 未验 accepted-only |
| D-036 business_mapping_reverse 反查 | C18, C19 | C20 | — |
| D-037 search_paths 已确认路径 | C21, C22 | — | — |
| D-038 confirm CAS | C23, C24, C25, C26 | C27, C28 | — |
| D-039 目录层级+type 一致性 | C29, C30 | C31, C32 | — |
| D-040 entry_rules schema | C33, C34 | C35 | **NO TEST FOUND 重匹配**：M5 范围，M4 仅验证 schema |
| D-041 CONTEXT_REQUIRED 消歧 | C36, C37 | C38, C39 | — |
| D-042 biz_mapping 契约（SPLIT 五项） | C40(部分), C41, C42 | C43..C50 | **SPLIT**: (a)steps 条件/影响, (b)trigger 六枚举, (c)related_mappings 结构, (d)四类 document_type, (e)nodes/edges 派生索引 |
| D-043 business_fts 索引 | C51 | C52 | — |

图例：类别 = 正向 / 负向 / 边界 / 隔离；证据类 = protocol（协议级，in-memory client 或纯函数）/ synthetic（合成 fixture，仅证状态机与原子性）/ real_project（Blackbox MCP client，含 stdio 子进程）。

## 1. 新增测试文件（由 executing agent 创建，均位于 tests/ 下）

| 文件 | 承载用例 | 说明 |
|---|---|---|
| `tests/test_m4_biz_mapping_split.py` | C43..C50 | D-042 SPLIT 五项：steps 条件/影响、trigger 六枚举、related_mappings 结构、四类 document_type 专项约束、nodes/edges 派生索引 |
| `tests/test_m4_directory_chain.py` | C09, C12, C14, C16, C17, C20, C27, C28, C31, C32, C35, C38, C39, C52 | 四级目录→search→get→expand 链路、expand 深度限制与 accepted-only、反查补充、confirm 补充、CONTEXT_REQUIRED 消歧补充、fts 补充 |

允许修改范围（修复循环内）：`src/code_context_storage_mcp/**`、`tests/**`、验证工作区临时目录。禁止修改：`.git/`、`docs/design/`、以及真实项目运行期数据库/Git 状态（00-design-inventory read_only_paths）。

## 2. 设计 ID -> 用例映射总表

| Case | 设计 ID | 子项 | 类别 | 证据类 | 新增? | 命令目标（pytest nodeid / 文件） |
|---|---|---|---|---|---|---|
| C01 | D-031 | list_scopes 返回全部 scope | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C02 | D-031 | list_domains(scope_id) 过滤 | 正向 | real_project | 否 | 同上 |
| C03 | D-031 | list_concepts(domain_id) 过滤 | 正向 | real_project | 否 | 同上 |
| C04 | D-031 | list_contexts(concept_id) 返回多 context | 正向 | real_project | 否 | 同上 |
| C05 | D-031 | 四级目录 Tool 不直接查代码图（仅返回目录实体） | 隔离 | real_project | 否 | tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success |
| C06 | D-032 | dict_write concept + dict_read concept | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_fts_soft_delete_and_confirmation_audit |
| C07 | D-032 | dict_write remove/deprecated 设置状态 | 正向 | real_project | 否 | 同上 |
| C08 | D-032 | dict_read directory 类型返回完整结构 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding（dict_read 行为隐式覆盖） |
| C09 | D-032 | dict_write 非法 entity_type 被拒绝 | 负向 | real_project | 是 | tests/test_m4_directory_chain.py::test_dict_write_rejects_invalid_entity_type |
| C10 | D-033 | business_mapping_search 无 query 时返回 context 下全部映射 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C11 | D-033 | business_mapping_search 有 query 时走 business_fts 召回 | 正向 | real_project | 否 | tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success（business_mapping_search 行） |
| C12 | D-033 | search→get 链路：search 返回 mapping_id 后 get 聚合完整字段 | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_search_then_get_chain_returns_full_mapping |
| C13 | D-034 | business_mapping_get 返回 steps/nodes/edges/evidence/状态/目录 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C14 | D-034 | business_mapping_get aggregate 返回 status/decision_status/confidence | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_mapping_get_returns_aggregate_fields |
| C15 | D-035 | business_mapping_expand max_steps=1 截断 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C16 | D-035 | business_mapping_expand 不修改原映射（幂等性） | 隔离 | real_project | 是 | tests/test_m4_directory_chain.py::test_mapping_expand_does_not_modify_original |
| C17 | D-035 | business_mapping_expand 只展开 accepted 映射（include_candidates=False 时 candidate 被过滤） | 边界 | real_project | 是 | tests/test_m4_directory_chain.py::test_mapping_expand_only_expands_accepted |
| C18 | D-036 | business_mapping_reverse(node_id) 返回包含该节点的映射 | 正向 | real_project | 否 | tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success（reverse 行） |
| C19 | D-036 | business_mapping_reverse 无匹配返回空 | 边界 | real_project | 否 | tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_cross_repository_unknown_snapshot_is_isolated |
| C20 | D-036 | business_mapping_reverse(edge_id) 反查正确映射 | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_mapping_reverse_by_edge_id |
| C21 | D-037 | search_paths 返回已确认映射的 steps 结构化读取 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding（search_paths 行） |
| C22 | D-037 | search_paths candidate 映射不返回（仅 accepted） | 边界 | real_project | 否 | 同上（confirm 前 search_paths 返回空） |
| C23 | D-038 | confirm 成功：old_version→new_version，status=accepted | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C24 | D-038 | confirm CAS 冲突：expected_version 不匹配时 CAS_VERSION_MISMATCH/CAS_CONFLICT | 正向 | real_project | 否 | tests/test_business_tools.py::test_business_mapping_confirmation_uses_versioned_decision_cas |
| C25 | D-038 | confirm 缺少 evidence_refs 时被拒 | 负向 | protocol | 否 | tests/test_business_tools.py::test_business_mapping_validation_requires_source_reads_and_is_idempotent |
| C26 | D-038 | confirm mapping 不存在时被拒 | 负向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_structured_validation_and_isolation |
| C27 | D-038 | confirm 后 business_mapping_search 返回 status=accepted | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_confirm_reflected_in_subsequent_search |
| C28 | D-038 | confirm 重放不产生第二次状态变更（幂等） | 隔离 | real_project | 是 | tests/test_m4_directory_chain.py::test_confirm_replay_idempotent |
| C29 | D-039 | concept.type 仅允许 flow/capability/rule/integration | 正向 | protocol | 否 | tests/test_business_mapping_contract.py::test_directory_rejects_invalid_concept_type |
| C30 | D-039 | directory_batch_upsert 后 concept.type 在 list_concepts 中一致 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C31 | D-039 | scope→domain→concept 层级引用正确（domain.scope_id==scope.scope_id） | 正向 | protocol | 是 | tests/test_m4_directory_chain.py::test_directory_hierarchy_references_are_consistent |
| C32 | D-039 | concept.type=capability/rule/integration 也能正确写入和读取 | 正向 | protocol | 是 | tests/test_m4_directory_chain.py::test_all_four_concept_types_round_trip |
| C33 | D-040 | entry_rule 必须含 repository_name+path+至少一个 selector | 正向 | protocol | 否 | tests/test_business_mapping_contract.py::test_directory_rejects_entry_rule_without_repository_and_path |
| C34 | D-040 | entry_rule selector package_starts_with/class_name_equals/method_name_equals 有效 | 正向 | protocol | 否 | tests/test_business_directory_contract.py::test_business_directory_round_trips_contract_fields |
| C35 | D-040 | entry_rule 缺少 selector 时被拒 | 负向 | protocol | 是 | tests/test_m4_directory_chain.py::test_entry_rule_requires_at_least_one_selector |
| C36 | D-041 | query 缺少 snapshot_id/source_revision 返回 CONTEXT_REQUIRED | 正向 | real_project | 否 | tests/blackbox/test_query_intent_refinement_e2e.py::test_query_missing_required_fields_is_structured |
| C37 | D-041 | list_contexts 返回多 context 时用户需选择 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding |
| C38 | D-041 | confirm 后后续查询不再触发 CONTEXT_REQUIRED | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_confirm_resolves_ambiguity_for_subsequent_queries |
| C39 | D-041 | list_contexts 缺少 concept_id 时返回 CONTEXT_REQUIRED | 负向 | real_project | 是 | tests/test_m4_directory_chain.py::test_list_contexts_requires_concept_id |
| C40 | D-042 | biz_mapping 必填字段校验（mapping_id/biz_id/scope_id 等 22 字段） | 正向 | protocol | 否 | tests/test_business_mapping_contract.py::test_business_mapping_record_round_trips_decision_status |
| C41 | D-042 | biz_mapping 步骤 step_type 仅允许 7 种枚举 | 正向 | protocol | 否 | tests/test_business_mapping_contract.py::test_mapping_rejects_unknown_step_type |
| C42 | D-042 | biz_mapping 目录层级引用不匹配被拒 | 正向 | protocol | 否 | tests/test_business_tools.py::test_business_mapping_rejects_mismatched_directory_hierarchy |
| C43 | D-042(a) | steps[] 条件契约：depends_on 引用前序 step_id | 正向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_steps_depends_on_references_existing_step |
| C44 | D-042(a) | steps[] 影响契约：step 含 preconditions/state_changes/data_changes/side_effects 子对象 | 正向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_steps_impact_subfields_round_trip |
| C45 | D-042(b) | trigger 固定结构：trigger_type 六枚举验证（http/message/event/schedule/internal_call/manual） | 正向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_trigger_type_six_enumerations_valid |
| C46 | D-042(b) | trigger 非法 trigger_type 被拒 | 负向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_trigger_rejects_invalid_type |
| C47 | D-042(c) | related_mappings 结构：mapping_id+relation_type+meaning 对象数组 | 正向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_related_mappings_object_structure |
| C48 | D-042(d) | 四类 document_type 专项约束：flow 必须有 trigger+steps | 正向 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_flow_type_requires_trigger_and_steps |
| C49 | D-042(d) | 四类 document_type 专项约束：capability 无 trigger 仍合法 | 边界 | protocol | 是 | tests/test_m4_biz_mapping_split.py::test_capability_type_without_trigger_is_valid |
| C50 | D-042(e) | nodes/edges 派生索引由 steps 汇总；与实际 steps 不匹配时被拒 | 正向 | protocol | 否 | tests/test_business_tools.py::test_business_mapping_rejects_non_derived_top_level_indexes |
| C51 | D-043 | business_fts 由已确认 dict/biz_mapping 生成 | 正向 | real_project | 否 | tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_fts_soft_delete_and_confirmation_audit |
| C52 | D-043 | dict 变化后 business_fts rebuild 反映最新状态 | 正向 | real_project | 是 | tests/test_m4_directory_chain.py::test_fts_rebuild_reflects_latest_directory_state |

## 3. 用例明细（命令 / 断言要点 / 失败分类方法）

通用约定：
- 所有命令 cwd = `E:\AiDoc\project\code-context-storage-mcp`；超时 600s/套件。
- "断言要点"列出最小充分断言集；executing agent 可加严不得放宽。
- 失败分类方法统一见 §6；各用例仅补充其特有的失败判读。

### D-031 四级目录导航（§4.2 L423-426 + L464-535）

- **C01** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：list_scopes 返回 scopes[0].scope_id=="order"。
- **C02** 同上
  - 断言要点：list_domains(scope_id="order") 返回 domains[0].domain_id=="order.lifecycle"。
- **C03** 同上
  - 断言要点：list_concepts(domain_id="order.lifecycle") 返回 concepts[0].aliases 非空。
- **C04** 同上
  - 断言要点：list_contexts(concept_id="order.lifecycle.timeout_close") 返回 3 个 context。
- **C05** `python -m pytest tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success -v`
  - 断言要点：list_scopes({}) 缺少 context 参数时返回 error/status。

### D-032 dict CRUD（§4.2 L427-428）

- **C06** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_fts_soft_delete_and_confirmation_audit -v`
  - 断言要点：dict_write(action="deprecated") 返回 status=="deprecated"。
- **C07** 同上
  - 断言要点：deprecated 后 business_fts_rebuild 仍能索引到记录（indexed_entries>=1）。
- **C08** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：dict_read(entity_type="directory") 返回 scopes/domains/concepts 完整结构。
- **C09**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_dict_write_rejects_invalid_entity_type -v`
  - 断言要点：dict_write(entity_type="invalid") 抛 ValidationError；dict_write(entity_type="scope", payload={}) 不抛异常（合法 entity_type）。
  - 失败判读：entity_type 白名单校验缺失 → 可控缺陷。

### D-033 business_mapping_search 召回→回读（§4.2 L429 + §6.5）

- **C10** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：business_mapping_search(context_id="unpaid-order-timeout") 返回 mappings 非空。
- **C11** `python -m pytest tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success -v`
  - 断言要点：business_mapping_search({}) 缺参数时返回 error/status。
- **C12**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_search_then_get_chain_returns_full_mapping -v`
  - 断言要点：search 返回 mapping_id；get(mapping_id) 返回 steps/nodes/edges/evidence_refs/status/document_type 字段齐全；search 结果不含 steps（search 返回摘要），get 返回完整聚合。
  - 失败判读：search→get 链路断裂 → 可控缺陷。

### D-034 business_mapping_get 聚合完整性（§4.2 L430 + L456）

- **C13** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：get 返回 mapping.steps[1].edge_ids 非空；mapping.document_type=="flow"。
- **C14**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_mapping_get_returns_aggregate_fields -v`
  - 断言要点：get 返回含 status/decision_status/confidence/scope_id/domain_id/concept_id/context_id 全部聚合字段。
  - 失败判读：聚合查询遗漏字段 → 可控缺陷。

### D-035 business_mapping_expand 限制（§4.2 L431 + L458）

- **C15** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：expand(max_steps=1) 返回 len(mapping.steps)==1。
- **C16**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_mapping_expand_does_not_modify_original -v`
  - 断言要点：expand 前 get 返回 steps 长度 N；expand(max_steps=1) 后再 get 返回 steps 长度仍为 N；expand 不调用写入。
  - 失败判读：expand 有写副作用 → 可控缺陷。
- **C17**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_mapping_expand_only_expands_accepted -v`
  - 断言要点：未 confirm 的 mapping（status=candidate）+ include_candidates=False 时 expand 返回 mapping=None 或空；confirm 后再 expand 返回完整 steps。
  - 失败判读：expand 未过滤 status → 可控缺陷。

### D-036 business_mapping_reverse 反查（§4.2 L432）

- **C18** `python -m pytest tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_missing_required_fields_are_not_success -v`
  - 断言要点：business_mapping_reverse({}) 缺参数时返回 error/status。
- **C19** `python -m pytest tests/blackbox/test_mcp_business_tools_contract_e2e.py::test_business_cross_repository_unknown_snapshot_is_isolated -v`
  - 断言要点：reverse(node_id="unknown") 返回 mappings=[]。
- **C20**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_mapping_reverse_by_edge_id -v`
  - 断言要点：reverse(edge_id="edge-timeout-close") 返回 mappings 包含 mapping-timeout；reverse(edge_id="unknown-edge") 返回 mappings=[]。
  - 失败判读：edge_id 反查逻辑缺失 → 可控缺陷。

### D-037 search_paths 已确认路径（§4.2 L433 + L460）

- **C21** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：confirm 前 search_paths 返回 mappings=[]；confirm 后 search_paths 返回 mappings 非空。
- **C22** 同上
  - 断言要点：confirm 前 search_paths 返回 mappings==[]（candidate 不返回）。

### D-038 confirm CAS（§4.2 L435 + L462 + §9.2）

- **C23** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：confirm(expected_version=1) 返回 new_version==2。
- **C24** `python -m pytest tests/test_business_tools.py::test_business_mapping_confirmation_uses_versioned_decision_cas -v`
  - 断言要点：confirm(expected_version=1) 后再 confirm(expected_version=1) 抛 ValidationError(code="CAS_CONFLICT")。
- **C25** `python -m pytest tests/test_business_tools.py::test_business_mapping_validation_requires_source_reads_and_is_idempotent -v`
  - 断言要点：mapping 验证缺少 source_read_refs 时被拒。
- **C26** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_structured_validation_and_isolation -v`
  - 断言要点：confirm(mapping_id="missing") 返回 error。
- **C27**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_confirm_reflected_in_subsequent_search -v`
  - 断言要点：confirm 前 search 返回 status=candidate；confirm(status="accepted") 后 search 返回 status=accepted。
  - 失败判读：confirm 后状态未传播到 search → 可控缺陷。
- **C28**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_confirm_replay_idempotent -v`
  - 断言要点：confirm(expected_version=1, status="accepted") 成功；confirm(expected_version=2, status="accepted") 返回 idempotent 或 new_version==2（不产生第三次变更）。
  - 失败判读：confirm 非幂等 → 可控缺陷。

### D-039 目录层级+type 一致性（§5.1 L606-614）

- **C29** `python -m pytest tests/test_business_mapping_contract.py::test_directory_rejects_invalid_concept_type -v`
  - 断言要点：type="unknown" 被 ValidationError(match="concept type") 拒绝。
- **C30** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：list_concepts 返回的 concepts[0].type=="flow" 与写入一致。
- **C31**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_directory_hierarchy_references_are_consistent -v`
  - 断言要点：domain.scope_id 匹配已存在 scope.scope_id；concept.domain_id 匹配已存在 domain.domain_id；不匹配时 ValidationError。
  - 失败判读：层级引用校验缺失 → 可控缺陷。
- **C32**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_all_four_concept_types_round_trip -v`
  - 断言要点：分别写入 type=flow/capability/rule/integration 的 concept；读取后 type 字段一致；全部合法通过。
  - 失败判读：特定 type 被错误拒绝 → 可控缺陷。

### D-040 entry_rules schema（§5.2 L616-620；SPLIT-NEEDED M4 仅验 schema，重匹配归 M5）

- **C33** `python -m pytest tests/test_business_mapping_contract.py::test_directory_rejects_entry_rule_without_repository_and_path -v`
  - 断言要点：缺少 repository_name/path 时 ValidationError(match="entry_rule.repository_name")。
- **C34** `python -m pytest tests/test_business_directory_contract.py::test_business_directory_round_trips_contract_fields -v`
  - 断言要点：entry_rules[0].path=="src/order/CloseService.py"；entry_rules[0].class_name_equals=="CloseService"。
- **C35**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_entry_rule_requires_at_least_one_selector -v`
  - 断言要点：entry_rule 含 repository_name+path 但无任何 selector（package_starts_with/class_name_equals/method_name_equals 均缺）时 ValidationError。
  - 失败判读：selector 非空校验缺失 → 可控缺陷。

### D-041 CONTEXT_REQUIRED 消歧（§5.3 L622-624 + 错误码表）

- **C36** `python -m pytest tests/blackbox/test_query_intent_refinement_e2e.py::test_query_missing_required_fields_is_structured -v`
  - 断言要点：error.code=="CONTEXT_REQUIRED"；details.missing 含 snapshot_id/source_revision。
- **C37** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_catalog_canonical_stdio_flow_and_snapshot_binding -v`
  - 断言要点：list_contexts 返回 3 个 context（多 context 场景）。
- **C38**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_confirm_resolves_ambiguity_for_subsequent_queries -v`
  - 断言要点：confirm(mapping_id) 前 search 返回 candidate_status；confirm 后 search 返回 accepted_status；不再触发 CONTEXT_REQUIRED。
  - 失败判读：confirm 后消歧状态未持久化 → 可控缺陷。
- **C39**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_list_contexts_requires_concept_id -v`
  - 断言要点：list_contexts({}) 缺少 concept_id 时返回 CONTEXT_REQUIRED 或 error；list_contexts(concept_id="x") 返回 contexts 列表。
  - 失败判读：concept_id 必填校验缺失 → 可控缺陷。

### D-042 biz_mapping 契约（§6.4 L734-1188；SPLIT-NEEDED 拆为五项）

#### D-042 整体既有覆盖

- **C40** `python -m pytest tests/test_business_mapping_contract.py::test_business_mapping_record_round_trips_decision_status -v`
  - 断言要点：BusinessMappingRecord.from_record/to_record 往返后 decision_status 一致。
- **C41** `python -m pytest tests/test_business_mapping_contract.py::test_mapping_rejects_unknown_step_type -v`
  - 断言要点：step_type="side_effect_unknown" 被 ValidationError(match="step_type") 拒绝。
- **C42** `python -m pytest tests/test_business_tools.py::test_business_mapping_rejects_mismatched_directory_hierarchy -v`
  - 断言要点：mapping.context_id 指向不同 concept 时 ValidationError(match="directory hierarchy")。

#### D-042(a) steps[] 条件/影响契约

- **C43**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_steps_depends_on_references_existing_step -v`
  - 断言要点：step[1].depends_on=["step[0].step_id"] 合法通过验证；step[1].depends_on=["nonexistent"] 被 ValidationError(match="dependency") 拒绝。
  - 失败判读：depends_on 引用校验缺失 → 可控缺陷。
- **C44**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_steps_impact_subfields_round_trip -v`
  - 断言要点：step 含 preconditions/state_changes/data_changes/side_effects 各至少一条对象（含 evidence_refs）；validate_business_mapping 通过；BusinessMappingStepRecord.from_record 往返后子字段完整。
  - 失败判读：子字段校验遗漏 → 可控缺陷。

#### D-042(b) trigger_type 六枚举固定结构

- **C45**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_trigger_type_six_enumerations_valid -v`
  - 断言要点：逐一构造 trigger={"trigger_type": T, "source": "test"} 对 T ∈ {http, message, event, schedule, internal_call, manual}；validate_business_mapping 通过；round-trip 后 trigger.trigger_type 一致。
  - 失败判读：合法枚举被拒 → 可控缺陷。
- **C46**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_trigger_rejects_invalid_type -v`
  - 断言要点：trigger={"trigger_type": "invalid_type"} 被 ValidationError(match="trigger") 拒绝；trigger={}（无 trigger_type）当前实现通过（设计允许空 trigger），标记为已知差异。
  - 失败判读：trigger_type 枚举校验缺失 → 可控缺陷（需在 validators.py 增加枚举校验）。

#### D-042(c) related_mappings 结构

- **C47**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_related_mappings_object_structure -v`
  - 断言要点：
    - mapping 级 related_mappings=[{"mapping_id":"m2","relation_type":"uses_capability","meaning":"复用"}]：validate_business_mapping 通过；BusinessMappingRecord 往返后 related_mappings 保留对象结构（非字符串化）。
    - step 级 related_mappings=[{"mapping_id":"m2","relation_type":"guarded_by_rule","meaning":"约束"}]：step.related_mappings 保留对象结构。
    - 相关 mapping_id 不存在时应有警告或标记（当前实现仅校验字符串列表，这是已知设计-实现差异）。
  - 失败判读：related_mappings 被序列化为字符串 → 可控缺陷（需修改 validators.py _require_string_list 改为对象校验）。

#### D-042(d) 四类 document_type 专项约束

- **C48**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_flow_type_requires_trigger_and_steps -v`
  - 断言要点：document_type="flow" + trigger={}（空）+ steps=[...] → 当前实现通过（设计建议"flow 通常必须填写 trigger"但未强制）；document_type="flow" + steps=[] → 被 ValidationError(match="steps") 拒绝（设计要求 steps 必填）。
  - 失败判读：steps 为空时 flow 仍通过 → 标记为设计-实现差异（可选加严）。
- **C49**（新增）`python -m pytest tests/test_m4_biz_mapping_split.py::test_capability_type_without_trigger_is_valid -v`
  - 断言要点：document_type="capability" + trigger={} + steps=[...] + preconditions=[...] → 通过；document_type="rule" + state_changes=[] + side_effects=[] → 通过（设计要求 rule 通常 state_changes/side_effects 为空）；document_type="integration" + nodes 含 Integration kind 节点 → 通过。
  - 失败判读：特定 document_type 被错误拒绝 → 可控缺陷。

#### D-042(e) nodes/edges 派生索引

- **C50** `python -m pytest tests/test_business_tools.py::test_business_mapping_rejects_non_derived_top_level_indexes -v`
  - 断言要点：mapping.nodes=[]（与 steps 汇总不一致）→ ValidationError(match="derived indexes")。

### D-043 business_fts 索引（§6.5 L1190-1240）

- **C51** `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py::test_business_fts_soft_delete_and_confirmation_audit -v`
  - 断言要点：business_fts_rebuild 后 indexed_entries>=1；dict deprecated 后 rebuild 仍索引到记录。
- **C52**（新增）`python -m pytest tests/test_m4_directory_chain.py::test_fts_rebuild_reflects_latest_directory_state -v`
  - 断言要点：初始 business_fts_rebuild 返回 indexed_entries=N；dict_write(action="deprecated", entity_type="concept") 后 rebuild 返回 indexed_entries 变化（反映最新状态）。
  - 失败判读：rebuild 未反映最新目录状态 → 可控缺陷。

## 4. 执行顺序与套件级命令

串行执行（02-dependency-graph.md：最大并发=1），顺序即下表；每步失败即进入 §6 循环，修复后从该步续跑。

| 步 | 命令（cwd=repo root） | 超时 | 覆盖 |
|---|---|---|---|
| 1 | `python -m pytest tests/test_m4_biz_mapping_split.py tests/test_m4_directory_chain.py -v` | 600s | 全部新增用例（C09/C12/C14/C16/C17/C20/C27/C28/C31/C32/C35/C38/C39/C43..C49/C52） |
| 2 | `python -m pytest tests/test_business_mapping_contract.py tests/test_business_tools.py tests/test_business_directory_contract.py tests/test_business_query_status_contract.py -v` | 600s | 既有单元/合同层用例（C24/C25/C29/C33/C34/C40/C41/C42/C50） |
| 3 | `python -m pytest tests/blackbox/test_business_catalog_mapping_e2e.py tests/blackbox/test_mcp_business_tools_contract_e2e.py tests/blackbox/test_query_intent_refinement_e2e.py -v` | 600s | 既有黑盒用例（C01..C08/C10/C11/C13/C15/C18/C19/C21..C23/C26/C30/C36/C37/C51） |

清理要求：
- 所有新增用例一律使用 pytest `tmp_path` fixture，禁止在 repo root、src/、docs/ 下落任何临时文件/数据库；Store 一律 try/finally close（沿用现有测试风格）。
- 失败证据仅写入 `docs/superpowers/design-verification/modules/M4/evidence/<case>.log`（这是计划指定的证据区，属允许写范围）；除此之外不得新建工作区文件。
- 执行结束不得遗留 `.worktrees/` 新条目、artifacts/ 增量、或对 migrations/ 的未记录改动；如修复需要新迁移文件，必须在 execution-handoff 登记。
- 真实项目运行期视为只读：禁止为通过测试篡改 `.git`、docs/design、既有数据库内容（00-inventory Scope 约束）。

## 5. 失败循环规则（review -> fix -> verify -> review）

1. 某 case 首次失败：原样保存该 case 的完整 pytest 输出至 `modules/M4/evidence/<case>.log`（含命令行、退出码、断言差异），不得只存摘录。
2. 分类（二选一，写入 execution-handoff）：
   - **可控缺陷**：缺陷位于允许修改范围（src/code_context_storage_mcp/**、tests/**、验证工作区）。处置 = 按 §3 各用例"实现前置/修复方向"实施修复（修复本身由后续 executing agent 执行，本计划仅描述），然后重跑该 case 所在步骤直至绿。预期首轮可控缺陷候选：C46（trigger_type 枚举校验缺失）、C47（related_mappings 对象结构）、C48（flow trigger 强制性）、C35（entry_rule selector 校验）。
   - **外部阻塞**：失败源于允许范围之外的依赖（环境缺 Python/fastmcp、文件锁、权限、read_only 路径约束冲突等）。处置 = 按 §6 blocked 格式记录并停止该线，不得绕过 read_only 边界"修环境"。
3. 每轮修复必须附带：改动文件清单 + 修改动机 + 对应 case ID；修复引入的新行为若与其他模块相关（尤其 M1 的错误码契约、M5 的 stale 传播），在 handoff 中标注影响面。
4. 禁止的"修复"：删除或弱化断言使其空转；跳过用例（xfail/skip）除非在该 case 条目中有明确偏差裁决支持并记录；修改 docs/design 使实现"符合"设计。
5. 循环终止条件：该 case 连续两次修复后仍以同因失败 → 升级为需人工决策项（暂停点），在 handoff 记录已尝试动作与假设。

## 6. 完成门槛与 blocked 判定

**M4 passed 条件（全部满足，同 02-dependency-graph.md gate 条件逐条对照）：**

1. **四级目录导航全绿**：D-031 的 C01..C05 全部 passed；scope→domain→concept→context 逐层过滤正确。
2. **dict CRUD 全绿**：D-032 的 C06..C09 全部 passed；upsert/remove/deprecated 三种操作正确。
3. **映射 search→get→expand 链路全绿**：D-033/C12 + D-034/C14 + D-035/C15..C17 全部 passed；search 召回→get 聚合→expand 截断链路完整。
4. **confirm CAS 全绿**：D-038 的 C23..C28 全部 passed；CAS 冲突/幂等/状态传播正确。
5. **CONTEXT_REQUIRED 消歧全绿**：D-041 的 C36..C39 全部 passed；多 context 返回+确认后不再触发+缺参触发正确。
6. **D-042 SPLIT 五项全绿**：C43..C50 全部 passed；steps 条件/影响、trigger 六枚举、related_mappings 结构、四类 document_type、nodes/edges 派生索引逐项有结论。
7. **business_fts 索引全绿**：D-043 的 C51/C52 全部 passed；索引生成+变化后 rebuild 正确。
8. §4 三步全部退出码 0；52 个 case 中最终状态为 passed 的数量 = 52 −（显式 blocked 数）。
9. 无未解释遗漏：每个设计 ID（D-031..D-043, D-040 schema）在映射表中至少有一个非 blocked 的 passed case 支撑；D-042 五个 SPLIT 子项各有独立 passed case。
10. evidence/ 目录含全部曾失败 case 的 .log；execution-handoff.md 记录：每轮修复清单、M3 移交确认、观察项。
11. 清理核查：`git status --porcelain` 相对验证开始时的差异仅包含 handoff 登记过的文件；无临时库/日志残留在 src/、tests/ 之外。

**blocked 判定（须同时具备四要素，缺一不算有效 blocked）：**
- 复现证据：evidence/<case>.log 中的原始失败输出；
- 已尝试动作：至少一轮 §5 可控缺陷修复尝试的具体改动与结果；
- 影响：阻塞哪些 case/设计 ID、对后继模块（M5 的 stale 传播、M6 的 confirm 审计、M7 的 Skill 编排）的传播面；
- 解除条件：可操作的外部动作（如"批准 validators.py 增加 trigger_type 六枚举校验"、"裁决 related_mappings 字符串列表 vs 对象结构的实现选择"）。

**何时整模块标 blocked：** D-033/D-034/D-038/D-042 核心 gate 用例（C12/C14/C23/C45/C48）任一无法在允许范围内修复，或外部阻塞涉及 read_only_paths 内文件。此时依 02-dependency-graph.md 失败传播规则，M5/M6/M7 与 E2E 一并 blocked，不得带病放行。

## 7. M3 移交项确认

| 移交项 | M4 计划处理 |
|---|---|
| M3 passed（execution-handoff.md confirmed） | M4 依赖 M3 的读路径已验证；business_mapping_get/search/expand 内部调用 M3 的 node/edge 读取已通过 M3 合同测试。 |
| D-025 traverse_graph 不落库（M3 C16/C37/C38 已验证） | M4 无需额外验证；business_mapping_expand 仅调用 mapping_get 不调用 traverse_graph。 |

## 8. 需重点关注场景

1. **D-042 SPLIT trigger_type 六枚举（C45/C46）**：NO TEST FOUND 子项。当前 validators.py:200 仅要求 trigger 是 dict（`_obj(mapping["trigger"], "trigger")`），不校验 trigger_type 字段存在性或枚举值。设计要求 trigger_type ∈ {http, message, event, schedule, internal_call, manual}。executing agent 需在 validators.py 增加 trigger_type 枚举校验逻辑，并在 C46 中验证非法值被拒。若实现选择不校验 trigger_type（保持宽松），应在 execution-handoff 中记录为已知差异。

2. **D-042 SPLIT related_mappings 对象结构（C47）**：NO TEST FOUND 子项。当前 validators.py:203/222 使用 `_require_string_list` 校验 related_mappings，将其视为字符串数组。但设计文档 §6.4 明确要求对象数组 `[{"mapping_id": "...", "relation_type": "...", "meaning": "..."}]`。executing agent 需判断：
   - 若按设计修正：validators.py 改为对象校验，BusinessMappingStepRecord.related_mappings 保持 tuple[str,...] 可能需调整。
   - 若保持实现：在 execution-handoff 记录设计-实现差异，C47 标记为 blocked（设计差异）。
   建议按设计修正（对象结构更符合 D-042 设计意图）。

3. **D-042 SPLIT 四类 document_type 专项约束（C48/C49）**：设计文档对四类 document_type 有不同字段要求（flow 必须有 trigger+steps；capability 不需 trigger；rule 通常 state_changes/side_effects 为空；integration 需至少一个 Integration 节点）。当前 validators.py:206 仅校验 `mapping["document_type"] not in BUSINESS_DOCUMENT_TYPES`（枚举合法性），不校验各类型专属约束。C48/C49 将验证这些约束的当前实现状态。若未实现专项约束，在 execution-handoff 标记为可选加严项。

4. **D-041 CONTEXT_REQUIRED 消歧（C38/C39）**：list_contexts 缺少 concept_id 时的 CONTEXT_REQUIRED 行为需确认。当前 business_records.py:53-58 的 list_contexts 未显式校验 concept_id 必填（参数透传给 store.query_business_contexts）。C39 将验证此行为。

5. **search→get→expand 链路完整性（C12/C14/C16/C17）**：四级目录导航→search 召回→get 聚合→expand 截断是 M4 核心链路。C12 验证 search 返回摘要不含 steps、get 返回完整聚合；C16 验证 expand 幂等性；C17 验证 accepted-only 过滤。executing agent 应关注 business_records.py:141-144 的 mapping_expand 实现是否仅截断 steps 而不修改原映射。

6. **既有用例复跑兼容性**：步骤 2 复跑 test_business_mapping_contract.py + test_business_tools.py + test_business_directory_contract.py。这三个文件依赖 payload() fixture（test_business_tools.py:7-17），executing agent 需确认新增测试文件中可复用该 fixture（已通过 import 引用）。

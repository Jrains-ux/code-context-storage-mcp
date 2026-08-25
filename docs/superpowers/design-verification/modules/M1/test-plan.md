# M1 Test Plan

- task: PLAN-M1（M1 协议与数据契约 测试计划；writing-plans 角色，只读分析 + 本文件唯一写入）
- status: planned
- date: 2026-08-25
- repo root（下文所有相对路径的根）: `E:\AiDoc\project\code-context-storage-mcp`
- cwd（全部 pytest 命令的工作目录）: `E:\AiDoc\project\code-context-storage-mcp`
- test_runner: `python -m pytest`（pytest 9.0.3；pyproject.toml 已设 `--import-mode=importlib`、`pythonpath=["src","tests"]`）
- 覆盖设计 ID: D-001..D-010, D-057（共 11 条）
- 前置文档: 00-design-inventory.md (rev2)、01-module-review.md (passed, Findings S-1/D-057)、02-dependency-graph.md（M1 完成门槛）
- 用例总数: 36（其中复跑既有用例 17、新增用例 19；新增中针对 NO TEST FOUND 子项的用例 5）

## 0. 结论速览

| 设计 ID | 既有证据 | 新增用例 | SPLIT/NO TEST FOUND 处理 |
|---|---|---|---|
| D-001 node schema | C01 | C02, C03 | — |
| D-002 edge schema + 关系矩阵 | C06 | C04, C05 | 空白格默认拒绝补直测（review 引证为 stale 参考矩阵，EDGE_MATRIX 直测此前缺失） |
| D-003 node_semantic | C07, C09 | C08, C12 | 唯一当前记录以主键幂等断言 + 观察项（见 §3 D-003 注记） |
| D-004 semantic_fts 派生索引 | C09, C10, C11 | — | — |
| D-005 evidence | C13, C15 | C14 | — |
| D-006 操作信封 | C16, C18, C19 | C17 | — |
| D-007 execution_context/truncated/degraded | C19 | C20 | truncated 与 degraded 独立返回补直测 |
| D-008 八错误码 | C21, C25, C27 + blackbox 佐证 | C22, C23, C24, C26, C28, C29 | **SPLIT-NEEDED(S-1)：拆为逐码子用例 C21..C29**；3 个无实现码（SNAPSHOT_STALE/TRAVERSAL_BUDGET_EXCEEDED/SEMANTIC_EXPANSION_INCOMPLETE）→ C22/C24/C28 预期首轮 RED，走可控缺陷修复循环 |
| D-009 快照状态机 | C31, C32 | C30 | validate_snapshot_transition 全仓无调用方（静态发现），C30 直测函数锁定状态表 |
| D-010 Phase0 验收 fixture | C33 | C34 | — |
| D-057 Integration 凭据拒绝 | 无（实现与测试均缺失） | C35, C36 | **NO TEST FOUND 整条**：先实现校验再跑用例；或按 §7 显式 blocked |

图例：类别 = 正向 / 负向 / 边界 / 恢复；证据类 = protocol（协议级，in-memory client 或纯函数）/ synthetic（合成 fixture，仅证协议与状态机）/ real_project（真实仓库链路）/ static（静态核查）。

## 1. 新增测试文件（由 executing agent 创建，均位于 tests/ 下）

| 文件 | 承载用例 | 说明 |
|---|---|---|
| `tests/test_m1_phase0_contracts.py` | C02, C03, C04, C05, C08, C12, C14, C30, C34 | validators/store 纯函数与 Store 层单元用例；不依赖网络 |
| `tests/test_m1_execution_envelope.py` | C17, C20 | execution_context.query_response 信封字段完整性 |
| `tests/test_m1_domain_errors.py` | C22, C23, C24, C26(单测半), C28, C29 | 八错误码逐码触发 + 结构化形状/retryable 注册表一致性 |
| `tests/test_m1_integration_payload_security.py` | C35, C36 | D-057 凭据拒绝（依赖 §4.1 的 validators 实现） |

允许修改范围（修复循环内）：`src/code_context_storage_mcp/**`、`tests/**`、验证工作区临时目录。禁止修改：`.git/`、`docs/design/`、以及真实项目运行期数据库/Git 状态（00-design-inventory read_only_paths）。

## 2. 设计 ID -> 用例映射总表

| Case | 设计 ID | 子项 | 类别 | 证据类 | 新增? | 命令目标（pytest nodeid / 文件） |
|---|---|---|---|---|---|---|
| C01 | D-001 | NodeRecord 序列化往返（evidence_refs tuple 保持） | 正向 | protocol | 否 | tests/test_entities.py::test_node_record_round_trips_json_fields |
| C02 | D-001 | 六类 kind 最小 payload 全部通过 validate_node | 正向 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_validate_node_accepts_all_six_kinds_with_minimal_payload |
| C03 | D-001 | 非法 kind 拒绝；payload 缺 kind 必填拒绝；method 类 sub_kind 缺 signature 拒绝 | 负向/边界 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_validate_node_rejects_invalid_kind_missing_payload_and_unsigned_method |
| C04 | D-002 | 合法矩阵对 + 公共字段必填（semantics 三要素/call_sites/AI 边 heuristic+evidence/stale 需 reason） | 正向/边界 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_validate_edge_accepts_legal_pairs_and_enforces_common_fields |
| C05 | D-002 | 关系约束矩阵空白单元格默认拒绝（relation_matrix_violation） | 负向 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_edge_matrix_blank_cell_denies_by_default |
| C06 | D-002/D-008(ARTIFACT_CONFLICT) | 参考矩阵不完整 → ARTIFACT_CONFLICT + 回滚 + 事件不可变 | 负向/恢复 | synthetic | 否 | tests/test_g2_propagation_reference_matrix.py::test_g3_invalid_matrix_rolls_back_and_event_is_not_mutable |
| C07 | D-003 | 仅 candidate 可确认 + expected_version CAS + 证据闭合 | 负向/CAS恢复 | protocol | 否 | tests/test_handlers.py::test_semantic_confirmation_is_candidate_only_and_cas |
| C08 | D-003 | 非 candidate/非 ai_inferred/business_terms 形态非法被拒 | 负向 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_validate_semantic_rejects_non_candidate_non_ai_source_and_malformed_business_terms |
| C09 | D-003/D-004 | candidate 不入默认索引；stale 语义不入索引（状态机×派生索引交界） | 负向 | synthetic | 否 | tests/test_semantic_index.py::test_default_semantic_rebuild_excludes_candidate 与 ::test_stale_accepted_semantic_is_not_indexed（一条命令两个 nodeid） |
| C10 | D-004 | 同词多语义重建保留 nodes[]（node_id/semantic_id 绑定） | 正向 | synthetic | 否 | tests/test_semantic_index.py::test_rebuild_keeps_two_semantics_for_the_same_term |
| C11 | D-004 | 索引严格按 target_commit 隔离，不跨版本召回 | 边界 | synthetic | 否 | tests/test_semantic_index.py::test_search_never_returns_another_target_commit |
| C12 | D-003 | 单节点单快照"唯一当前记录"存储层保障：同 semantic_id 重放幂等 upsert | 边界 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_node_semantic_same_id_replay_is_idempotent_current_record |
| C13 | D-005 | edge/node_semantic.evidence_refs 闭合性（引用不存在即拒） | 负向 | protocol | 否 | tests/test_handlers.py::test_edge_and_semantic_evidence_refs_are_closed |
| C14 | D-005 | evidence 必填/evidence_type 枚举/行范围 start>end/snippet_hash 不匹配拒绝 | 负向/边界 | protocol | 是 | tests/test_m1_phase0_contracts.py::test_validate_evidence_rejects_missing_fields_bad_type_bad_range_and_hash_mismatch |
| C15 | D-005 | evidence_get 返回 source_revision/位置/哈希摘要 | 正向 | protocol | 否 | tests/blackbox/test_code_graph_evidence_e2e.py::test_evidence_get_returns_revision_and_location |
| C16 | D-006 | 未知工具 UNKNOWN_TOOL；参数非法走统一错误出口 | 负向 | protocol | 否 | tests/test_protocol.py::test_unknown_tool_returns_error_result 与 ::test_invalid_node_batch_get_arguments_return_error_result（一条命令两个 nodeid） |
| C17 | D-006/D-007 | execution_context 含全部契约键且 query_trace_id 为 32 位 hex | 正向/边界 | protocol | 是 | tests/test_m1_execution_envelope.py::test_query_response_envelope_has_all_contract_fields |
| C18 | D-006 | mcp.v2 信封 v2 黑盒（请求绑定仓库/快照/配置/调用链） | 正向 | protocol | 否 | tests/blackbox/test_mcp_protocol_envelope_v2_e2e.py（整文件） |
| C19 | D-007 | 查询响应携带 execution_context 且与数据同快照 | 正向 | protocol | 否 | tests/test_execution_context.py::test_query_result_contains_execution_context |
| C20 | D-007 | truncated 与 degraded 两字段独立返回、互不隐含 | 正向/边界 | protocol | 是 | tests/test_m1_execution_envelope.py::test_truncated_and_degraded_are_independent_fields |
| C21 | D-008(1/8) SNAPSHOT_NOT_PUBLISHED | staging/missing 不可读；传输层保留 domain_code/retryable/details/execution_context | 负向+结构断言 | protocol/synthetic | 否 | tests/test_fastmcp_errors.py::test_fastmcp_snapshot_error_preserves_domain_fields；tests/test_execution_context.py::test_query_requires_published_snapshot；tests/test_snapshot_schema.py::test_resolvers_require_published_snapshot_and_bind_context |
| C22 | D-008(2/8) SNAPSHOT_STALE | 失效快照/关键依赖读取时抛结构化 SNAPSHOT_STALE | 负向 | synthetic | **是（预期首轮 RED）** | tests/test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read |
| C23 | D-008(3/8) CONTEXT_REQUIRED | 缺 repository_id/target_commit 的读上下文 → CONTEXT_REQUIRED（handlers/graph_reads.py:14）；黑盒歧义场景佐证 | 负向 | protocol + real_project佐证 | **是（单测半）** | tests/test_m1_domain_errors.py::test_context_required_raised_for_missing_read_context；佐证：tests/blackbox/test_query_intent_refinement_e2e.py（整文件） |
| C24 | D-008(4/8) TRAVERSAL_BUDGET_EXCEEDED | 遍历预算不足以开始/完成时结构化返回该码 | 负向 | synthetic | **是（预期首轮 RED，含偏差裁决点）** | tests/test_m1_domain_errors.py::test_traversal_budget_exceeded_code_is_structured |
| C25 | D-008(5/8) ARTIFACT_CONFLICT | 同 C06 nodeid（逐码映射复用同一执行） | 负向/恢复 | synthetic | 否 | = C06 |
| C26 | D-008(6/8) EVIDENCE_REQUIRED | evidence_get 缺 ids → EVIDENCE_REQUIRED（handlers/graph_reads.py:78）；黑盒证据过期佐证 | 负向 | protocol + real_project佐证 | **是（单测半）** | tests/test_m1_domain_errors.py::test_evidence_required_raised_when_no_ids_given；佐证：tests/blackbox/test_stale_event_evidence_verify_e2e.py（整文件） |
| C27 | D-008(7/8) CAS_VERSION_MISMATCH | 序列化五要素 + retryable=True；CAS 失败不改 active | 结构断言+恢复 | protocol/synthetic | 否 | tests/test_error_contract.py::test_domain_error_serialization_has_stable_transport_and_domain_fields；tests/test_publish_cas.py::test_publish_cas_failure_does_not_change_active_snapshot |
| C28 | D-008(8/8) SEMANTIC_EXPANSION_INCOMPLETE | 第二轮扩词未完成以该码进入 degradation_reasons/degraded 响应，禁止伪装完整结论 | 负向 | synthetic | **是（预期首轮 RED）** | tests/test_m1_domain_errors.py::test_semantic_expansion_incomplete_surfaces_as_degradation_reason |
| C29 | D-008(汇总) | 八码均在 DOMAIN_ERROR_CODES 注册且 retryable 标志符合设计（仅 CAS_VERSION_MISMATCH=True）；serialize 五要素齐备 | 正向(契约表) | static+protocol | 是 | tests/test_m1_domain_errors.py::test_all_eight_mvp_codes_registered_with_design_retryable_flags |
| C30 | D-009 | 状态机表：None→staging；staging→published/rejected；published→superseded；superseded/rejected 终态；其余转换拒绝 | 正向/负向 | protocol(static) | 是 | tests/test_m1_phase0_contracts.py::test_snapshot_state_machine_transition_table |
| C31 | D-009 | CAS 失败保 active（发布原子性入口） | 恢复 | synthetic | 否 | = C27 第二个 nodeid |
| C32 | D-009 | completed ≠ published：staging 快照 resolve_read_snapshot 拒绝 | 负向 | synthetic | 否 | = C21 第三个 nodeid |
| C33 | D-010 | Phase0 合成 fixture 版本绑定事实/证据 + Phase5 无传输时 blocked | 正向/负向 | synthetic | 否 | tests/test_phase_acceptance_fixture.py::test_fixture_has_version_bound_facts_and_evidence 与 ::test_phase_five_is_blocked_without_transport（一条命令两个 nodeid） |
| C34 | D-010 | external_transport=True 时 phase5=passed 分支 | 边界 | synthetic | 是 | tests/test_m1_phase0_contracts.py::test_phase_fixture_transport_enabled_marks_phase_five_passed |
| C35 | D-057 | Integration payload 明文凭据值被拒（api_key/secret/password/token/access_key 等敏感键持有非引用值） | 负向 | protocol | **是（预期首轮 RED：src 无校验）** | tests/test_m1_integration_payload_security.py::test_integration_payload_rejects_plaintext_credential_values |
| C36 | D-057 | 受控配置引用形态（endpoint_config_ref/auth_config_ref 等 `config:<path>#<section>` 引用）通过校验 | 正向 | protocol | **是（预期首轮 RED）** | tests/test_m1_integration_payload_security.py::test_integration_payload_accepts_controlled_config_refs |

## 3. 用例明细（命令 / 断言要点 / 失败分类方法）

通用约定：
- 所有命令 cwd = `E:\AiDoc\project\code-context-storage-mcp`；超时 600s/套件。
- "断言要点"列出最小充分断言集；executing agent 可加严不得放宽。
- 失败分类方法统一见 §6；各用例仅补充其特有的失败判读。

### D-001 node schema（§8.1 L1360-1444）

- **C01** `python -m pytest tests/test_entities.py::test_node_record_round_trips_json_fields -v`
  - 断言要点：NodeRecord.from_record(node.to_record()) == node；evidence_refs 还原为 tuple `("ev-1",)`。
  - 失败判读：entities.Record 序列化回归 → 可控缺陷。
- **C02** `python -m pytest tests/test_m1_phase0_contracts.py::test_validate_node_accepts_all_six_kinds_with_minimal_payload -v`
  - 断言要点：对 Contract{contract_kind,protocol,operation}/Trigger{trigger_kind}/Behavior{declaring_type,parameter_types,return_type}/Data{data_kind}/State{state_kind,values}/Integration{integration_kind,protocol} 六组最小 payload，validate_node 全部不抛异常（validators.py PAYLOAD_REQUIRED 与 contracts.py 一致）。
  - 失败判读：PAYLOAD_REQUIRED 表漂移 → 可控缺陷（改 contracts.py/validators.py）。
- **C03** `python -m pytest tests/test_m1_phase0_contracts.py::test_validate_node_rejects_invalid_kind_missing_payload_and_unsigned_method -v`
  - 断言要点：kind="Widget" 抛 ValidationError("invalid node kind")；Behavior payload 缺 return_type 抛 "payload missing for Behavior"；sub_kind="method" 且 signature=None 抛 "signature required for method node"；start_line>end_line 抛 "invalid node range"。
  - 失败判读：任一分支缺失 → 可控缺陷。

### D-002 edge schema 与关系矩阵（§8.2 L1445-1476）

- **C04** `python -m pytest tests/test_m1_phase0_contracts.py::test_validate_edge_accepts_legal_pairs_and_enforces_common_fields -v`
  - 断言要点：合法对如 Behavior--calls-->Behavior、Contract--triggers-->Behavior 通过；缺必填字段（edge_type/semantics/is_heuristic/status/stale）逐一抛 ValidationError；semantics 缺 summary/interaction_role/impact 任一拒绝；calls 类边缺 call_sites 拒绝；evidence_level=ai_inferred 而 is_heuristic=False 或无 evidence_refs 拒绝；stale=True 无 stale_reason 拒绝。
  - 失败判读：validate_edge 分支缺失 → 可控缺陷。
- **C05** `python -m pytest tests/test_m1_phase0_contracts.py::test_edge_matrix_blank_cell_denies_by_default -v`
  - 断言要点：至少覆盖空白格组合 Integration→Behavior（calls）、State→Data（reads）、Data→Behavior（calls）：validate_edge 抛 ValidationError 且 code=="relation_matrix_violation"（validators.py:128，EDGE_MATRIX.get(pair,set()) 默认空集即空白默认拒绝）。同时抽一个合法对照证明非全拒。
  - 失败判读：若空白格未拒绝或 code 不符 → 可控缺陷。注意与 C06 的 stale 参考矩阵（store.validate_reference_matrix）相区分，两者互补。
- **C06** `python -m pytest tests/test_g2_propagation_reference_matrix.py::test_g3_invalid_matrix_rolls_back_and_event_is_not_mutable -v`
  - 断言要点：matrix 缺层时 code=="ARTIFACT_CONFLICT"、details.reason=="REFERENCE_MATRIX_INVALID"、details.commit_guarantee=="none"；事件投影为 None（回滚）；节点 stale 未被置位。
  - 失败判读：传播原子性回归 → 可控缺陷（属 M1/M5 交界，本模块只锁定触发与回滚语义）。

### D-003 node_semantic（§8.3 L1478-1541）

- **C07** `python -m pytest tests/test_handlers.py::test_semantic_confirmation_is_candidate_only_and_cas -v`
  - 断言要点：仅 candidate 可 confirm；expected_version 不匹配抛冲突（version_conflict, retryable=True）；confirmed_by 必填。
  - 失败判读：确认流 CAS 回归 → 可控缺陷。
- **C08** `python -m pytest tests/test_m1_phase0_contracts.py::test_validate_semantic_rejects_non_candidate_non_ai_source_and_malformed_business_terms -v`
  - 断言要点：status="accepted" 入参抛 "only ai_inferred candidate semantics are accepted"；semantic_source="static_analysis" 同样拒绝；business_terms=[] 或元素缺 term/normalized_term/match_type/evidence_refs 抛对应消息；node_id 不在 node_ids 抛 not_found。
  - 失败判读：写入侧枚举/来源校验缺口 → 可控缺陷。
- **C12** `python -m pytest tests/test_m1_phase0_contracts.py::test_node_semantic_same_id_replay_is_idempotent_current_record -v`
  - 断言要点：经 store.atomic_semantics 以相同 semantic_id 重放两条内容一致记录后，node_semantic 表中该 semantic_id 恰好一行（_insert ON CONFLICT(semantic_id) DO UPDATE 幂等，store.py:44-52），且 SemanticIndex.rebuild 后 search 对该词返回该 semantic_id 恰一次。
  - 观察项（非门槛）：D-003 "单节点单快照唯一当前记录"在 DB 层无 UNIQUE(node_id,snapshot) 约束（migrations/005_semantic_lifecycle.sql 仅普通索引）；若 executing agent 验证发现同节点两个不同 semantic_id 均以 status=candidate/accepted 并存且同时可被默认索引召回，则记为可控缺陷，修复方向：部分唯一索引 `(repository_id,target_commit,snapshot_id,node_id) WHERE status!='stale'` 或写入路径旧记录置 stale——是否实施由执行轮次按 §6 判定并在 execution-handoff 记录。
  - 失败判读：重放产生两行或索引重复召回 → 可控缺陷。

### D-004 semantic_fts 派生索引（§8.4 L1543-1585；M1/M5 共有，本模块锁结构与失效重建）

- **C09** `python -m pytest "tests/test_semantic_index.py::test_default_semantic_rebuild_excludes_candidate" "tests/test_semantic_index.py::test_stale_accepted_semantic_is_not_indexed" -v`
  - 断言要点：candidate 不计入 indexed_semantics 且 search 不返回；stale=1 的 accepted 语义 rebuild 结果 indexed_semantics==0（失效节点不作默认结果）。
  - 失败判读：失效过滤回归 → 可控缺陷。
- **C10** `python -m pytest tests/test_semantic_index.py::test_rebuild_keeps_two_semantics_for_the_same_term -v`
  - 断言要点：同词两语义 rebuild 后 indexed_entries==2，search 返回 {s-1,s-2}（normalized_term -> nodes[] 结构成立）。
- **C11** `python -m pytest tests/test_semantic_index.py::test_search_never_returns_another_target_commit -v`
  - 断言要点：commit-a 检索只返回 s-a，不泄漏 commit-b 记录。

### D-005 evidence（§8.5 L1587-1635）

- **C13** `python -m pytest tests/test_handlers.py::test_edge_and_semantic_evidence_refs_are_closed -v`
  - 断言要点：evidence_refs 引用不在已提交证据集内时抛 ValidationError（not_found/version 上下文不符亦拒）。
- **C14** `python -m pytest tests/test_m1_phase0_contracts.py::test_validate_evidence_rejects_missing_fields_bad_type_bad_range_and_hash_mismatch -v`
  - 断言要点：缺 evidence_id/repository_id/evidence_type/source_revision/extractor 任一拒绝；evidence_type 不在 {source_range,call_site,config_range,doc_range} 拒绝；repository_id/target_commit 与 ctx 不符抛 version_mismatch；file_path/start_line/end_line 缺失拒绝；call_site 缺 from/to 拒绝；start_line>end_line 拒绝；snippet 与 snippet_hash 不一致（sha256 校验，validators.py:89-92）拒绝。
  - 失败判读：validate_evidence 分支缺失 → 可控缺陷。
- **C15** `python -m pytest tests/blackbox/test_code_graph_evidence_e2e.py::test_evidence_get_returns_revision_and_location -v`
  - 断言要点：evidence_get 返回源码位置、source_revision、哈希/摘要字段。

### D-006 统一操作信封（§4.4 L550-566）

- **C16** `python -m pytest "tests/test_protocol.py::test_unknown_tool_returns_error_result" "tests/test_protocol.py::test_invalid_node_batch_get_arguments_return_error_result" -v`
  - 断言要点：未知工具 fastmcp 抛 NotFoundError（映射 -32601 Method not found）；node_batch_get 空参抛 ToolError 且信息含工具名（统一错误出口生效，errors.serialize_domain_error）。
- **C17** `python -m pytest tests/test_m1_execution_envelope.py::test_query_response_envelope_has_all_contract_fields -v`
  - 断言要点：build_execution_context(...).as_dict() 键集合 == {repository_id, source_revision, snapshot_id, config_version, tool_version, query_trace_id, degraded, degradation_reasons}；query_trace_id 匹配 r"[0-9a-f]{32}"；query_response 输出顶层同时含 execution_context 与四个独立状态字段（contracts.RESPONSE_STATUS_FIELDS）。
  - 失败判读：信封字段缺失/改名 → 可控缺陷（execution_context.py）。
- **C18** `python -m pytest tests/blackbox/test_mcp_protocol_envelope_v2_e2e.py -v`
  - 断言要点：信封 v2（schema_version=mcp.v2）在黑盒 client 上往返；错误响应保留 domain 字段与 execution_context（与 test_fastmcp_errors.py:18 的 schema_version 断言一致）。
- **C19** `python -m pytest tests/test_execution_context.py::test_query_result_contains_execution_context -v`
  - 断言要点：dispatch 返回的 execution_context.repository_id/source_revision/snapshot_id 与请求绑定（省略式读经由 active published 解析到 snapshot-1，即"读省略 snapshot_id 读 active published"的最小可复核形态）。

### D-007 查询响应上下文与截断/降级独立性（§4.4 L568-586）

- **C20** `python -m pytest tests/test_m1_execution_envelope.py::test_truncated_and_degraded_are_independent_fields -v`
  - 断言要点：query_response(payload, exec, truncated=True) 时 degraded=False 且 truncation_reasons==[]、degradation_reasons==[]；degraded=True,degradation_reasons=["x"] 时 truncated=False；二者可同时为 True 且各自列表独立携带（execution_context.py:44-55）。
  - 失败判读：字段耦合/丢失 → 可控缺陷。

### D-008 八个 MVP 错误码（§4.4 L587-598；SPLIT-NEEDED S-1 → 逐码 C21..C29）

结构断言基线（适用每个触达码的用例）：错误经统一出口后 data 至少含 domain_code/retryable/details/execution_context 四键（errors.py:42-52）；domain_code ∈ DOMAIN_ERROR_CODES。

- **C21 SNAPSHOT_NOT_PUBLISHED**（既有三例，一条串行命令）
  `python -m pytest tests/test_fastmcp_errors.py::test_fastmcp_snapshot_error_preserves_domain_fields tests/test_execution_context.py::test_query_requires_published_snapshot tests/test_snapshot_schema.py::test_resolvers_require_published_snapshot_and_bind_context -v`
  - 断言要点：transport 层 error.code=="SNAPSHOT_NOT_PUBLISHED"、retryable is False、details.repository_id 保留、execution_context.schema_version=="mcp.v2"；resolver 层 staging 与 missing 均拒（missing 为 SNAPSHOT_NOT_FOUND，属扩展码，不与本码冲突）。
- **C22 SNAPSHOT_STALE**（新增，预期首轮 RED）
  `python -m pytest tests/test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read -v`
  - 断言要点：构造快照 catalog 行 status="superseded"（或依赖对象 stale 标记）后经读路径访问，抛 ValidationError 且 code=="SNAPSHOT_STALE"、retryable False、details 含 snapshot_id；serialize 后 transport code==-32602。
  - 实现前置（修复方向，允许改 src/code_context_storage_mcp/**）：在读解析处（建议 services/query_service.py:34 分支旁或 handlers/graph_reads.py 上下文解析）增加失效判定：snapshot_catalog.status in {"superseded"} 或所引关键依赖整体 stale 时 raise DomainError(code="SNAPSHOT_STALE")。注意不得破坏 M2 的 superseded 只读追溯语义（D-058 属 M2，此处仅要求显式码存在且可触发）。
  - 失败判读：首轮失败 = 可控缺陷（无 raise 点，01-module-review Finding 1.1）；修复后仍失败才升级排查。
- **C23 CONTEXT_REQUIRED**
  `python -m pytest tests/test_m1_domain_errors.py::test_context_required_raised_for_missing_read_context -v`
  - 断言要点：ToolRouter(store).dispatch("node_batch_get", {"node_ids": []}) 抛 ValidationError 且 code=="CONTEXT_REQUIRED"（handlers/graph_reads.py:14）。
  - 佐证命令（可选，real_project）：`python -m pytest tests/blackbox/test_query_intent_refinement_e2e.py -v`（歧义 context 场景触发同码）。
- **C24 TRAVERSAL_BUDGET_EXCEEDED**（新增，预期首轮 RED；含偏差裁决点）
  `python -m pytest tests/test_m1_domain_errors.py::test_traversal_budget_exceeded_code_is_structured -v`
  - 断言要点：遍历预算参数非法（max_nodes=0/max_edges=0）或预算耗尽且无任何可返回结果时，响应为结构化错误 code=="TRAVERSAL_BUDGET_EXCEEDED"（而非裸 ValueError/静默空结果）。
  - 现状与裁决：当前实现以 truncated=true + truncation_reasons 承载超预算语义（01-module-review D-026 注记；contracts.GRAPH_TRUNCATION_REASONS 含 node_budget_exceeded 等），DOMAIN_ERROR_CODES 中该码注册但全仓无 raise 点。两种可接受终态：
    1. 方案 A（推荐）：在 traverse/graph_context 入口对"预算不足以致无法开始"（validate_traversal_policy 已拒 0 值，则取"耗尽且零结果"路径）抛出该码，用例转 GREEN；
    2. 方案 B：维持 truncated 替代语义，将"码已注册但由 truncated 承载"作为显式设计偏差写入 execution-handoff（影响：调用方无法据码编程处理；解除条件：人工确认偏差或补实现）。方案 B 不得静默选择。
  - 失败判读：首轮失败 = 可控缺陷/待裁决偏差，禁止跳过。
- **C25 ARTIFACT_CONFLICT**：执行体 = C06 同一 nodeid（不重复计费），逐码映射在此登记。
- **C26 EVIDENCE_REQUIRED**
  `python -m pytest tests/test_m1_domain_errors.py::test_evidence_required_raised_when_no_ids_given -v`
  - 断言要点：publish 过的上下文中 dispatch("evidence_get", {"repository_id":..., "target_commit":...})（无 evidence_ids/node_ids/edge_ids 任一）抛 code=="EVIDENCE_REQUIRED"（handlers/graph_reads.py:78）。
  - 佐证命令（可选）：`python -m pytest tests/blackbox/test_stale_event_evidence_verify_e2e.py -v`。
- **C27 CAS_VERSION_MISMATCH**
  `python -m pytest tests/test_error_contract.py::test_domain_error_serialization_has_stable_transport_and_domain_fields tests/test_publish_cas.py::test_publish_cas_failure_does_not_change_active_snapshot -v`
  - 断言要点：transport error.code==-32602 且 data.domain_code=="CAS_VERSION_MISMATCH"、retryable True、details 双 parent id 齐；CAS 冲突后 active 指针不变（恢复语义，兼 D-009/C31）。
- **C28 SEMANTIC_EXPANSION_INCOMPLETE**（新增，预期首轮 RED）
  `python -m pytest tests/test_m1_domain_errors.py::test_semantic_expansion_incomplete_surfaces_as_degradation_reason -v`
  - 断言要点：第二轮扩词步骤注入失败（monkeypatch 语义提供器抛错）后查询响应满足 degraded==True 且 "SEMANTIC_EXPANSION_INCOMPLETE" ∈ degradation_reasons，结果标记候选性质，不得伪装完整结论（§4.4 L598）。
  - 实现前置（修复方向）：query 编排（services/query_service.py 二轮扩词 except 分支）将失败原因码写入 degradation_reasons（现仅有 SEMANTIC_PROVIDER_UNAVAILABLE 形态，blackbox query_intent_refinement 可作参照）。
  - 失败判读：首轮失败 = 可控缺陷（Finding 1.1）。
- **C29 注册表与 retryable 契约**（新增，static+protocol）
  `python -m pytest tests/test_m1_domain_errors.py::test_all_eight_mvp_codes_registered_with_design_retryable_flags -v`
  - 断言要点：{"SNAPSHOT_NOT_PUBLISHED","SNAPSHOT_STALE","CONTEXT_REQUIRED","TRAVERSAL_BUDGET_EXCEEDED","ARTIFACT_CONFLICT","EVIDENCE_REQUIRED","CAS_VERSION_MISMATCH","SEMANTIC_EXPANSION_INCOMPLETE"} ⊆ DOMAIN_ERROR_CODES；除 CAS_VERSION_MISMATCH 外 retryable 全为 False（contracts.py:30-39）；serialize_domain_error 对任一码输出含 domain_code/retryable/details/execution_context 四键。
  - 失败判读：注册表漂移 → 可控缺陷（contracts.py/errors.py）。

### D-009 快照状态机（§9.1 L1639-1643）

- **C30**（新增）`python -m pytest tests/test_m1_phase0_contracts.py::test_snapshot_state_machine_transition_table -v`
  - 断言要点：直接调用 validators.validate_snapshot_transition——None→staging 通过；staging→published、staging→rejected 通过；published→superseded 通过；superseded→任意 拒绝；rejected→任意 拒绝；published→rejected 拒绝；未知 current 拒绝（code=="INVALID_STATE"）。
  - 静态观察项（记录于 execution-handoff，不构成本模块失败）：该函数全仓无生产调用方（transitions 由 SQL 直接 UPDATE 完成：store.py:637/682 superseded、handlers/sync.py:308 rejected）。C30 锁定契约表本身，供后继模块引用。
- **C31** = C27 第二 nodeid（CAS 失败保 active）。
- **C32** = C21 第三 nodeid（completed run 的 staging 快照不可读 ⇒ completed≠published 可执行验收）。

### D-010 Phase0 验收基线（§10 L1677）

- **C33** `python -m pytest "tests/test_phase_acceptance_fixture.py::test_fixture_has_version_bound_facts_and_evidence" "tests/test_phase_acceptance_fixture.py::test_phase_five_is_blocked_without_transport" -v`
  - 断言要点：fixture.context 版本绑定（40 位 commit）；accepted/candidate 映射状态正确；全部 evidence 绑定同一 target_commit；phase5 无传输 blocked 且 reason/next_action 固定文案。
- **C34**（新增边界）`python -m pytest tests/test_m1_phase0_contracts.py::test_phase_fixture_transport_enabled_marks_phase_five_passed -v`
  - 断言要点：phase_statuses(external_transport=True)[-1] == {"phase":5,"status":"passed","reason":None,"next_action":"publish"}。

### D-057 Integration payload 敏感配置只存受控引用（§8.1 L1395；NO TEST FOUND 整条，实现缺失）

- **C35**（新增负向，预期首轮 RED）`python -m pytest tests/test_m1_integration_payload_security.py::test_integration_payload_rejects_plaintext_credential_values -v`
  - 断言要点：kind="Integration" 最小合法 payload 之上附加敏感键明文值（用例至少覆盖 api_key、secret、password、token、access_key 各一例，值为形如 "sk-live-..."/"user:pass" 的非引用字符串），validate_node 抛 ValidationError；建议新码 "CREDENTIAL_PLAINTEXT_FORBIDDEN"（须同步注册进 DOMAIN_ERROR_CODES，retryable=False）或复用 SCHEMA_INVALID——二选一，用例与实现保持同一码。
  - 实现前置（修复方向，允许改 src/code_context_storage_mcp/**）：validators.validate_node 增加 Integration 分支检查——payload 允许键限白名单（integration_kind/protocol/client_type/operation/topic/endpoint_config_ref/auth_config_ref/timeout_config_ref/retry_config_ref/binding_config_ref 及命名空间键）；凡命中敏感键名族（*_key/*secret*/password/token/credential*）且值不匹配受控引用形态（如 ^[A-Za-z0-9_.:/\-#]+$ 且含 '#' 段的 config 引用，或来自白名单 *_config_ref 键）即拒绝。地址类 endpoint_config_ref 只允许引用形态，不允许 host:port+credential 组合明文。
- **C36**（新增正向，预期首轮 RED）`python -m pytest tests/test_m1_integration_payload_security.py::test_integration_payload_accepts_controlled_config_refs -v`
  - 断言要点：auth_config_ref="config:application.yml#spring.security"、endpoint_config_ref="config:prod.yaml#inventory.endpoint" 等引用形态通过 validate_node；命名空间扩展键（如 "x-custom.ref"）不被误伤。
  - Gate 对应：02-dependency-graph.md M1 门槛 "D-057 凭据拒绝**或显式 blocked 记录**"。若 executing agent 判定实现改动越界，按 §7 blocked 格式记录，此时 C35/C36 状态记 blocked（非 failed），M1 其余用例仍须全绿方可 passed。

## 4. 执行顺序与套件级命令

串行执行（02-dependency-graph.md：最大并发=1），顺序即下表；每步失败即进入 §6 循环，修复后从该步续跑。

| 步 | 命令（cwd=repo root） | 超时 | 覆盖 |
|---|---|---|---|
| 1 | `python -m pytest tests/test_m1_phase0_contracts.py tests/test_m1_execution_envelope.py tests/test_m1_domain_errors.py tests/test_m1_integration_payload_security.py -v` | 600s | 全部新增用例（C22/C24/C28/C35/C36 预期 RED → 修复循环） |
| 2 | `python -m pytest tests/test_entities.py tests/test_protocol.py tests/test_error_contract.py tests/test_execution_context.py tests/test_fastmcp_errors.py tests/test_snapshot_schema.py tests/test_phase_acceptance_fixture.py tests/test_handlers.py tests/test_semantic_index.py tests/test_publish_cas.py -v` | 600s | 既有单元/合同层用例（C01,C07,C09,C10,C11,C13,C16,C19,C21,C27/C31,C32,C33） |
| 3 | `python -m pytest tests/test_g2_propagation_reference_matrix.py -v` | 600s | C06/C25 |
| 4 | `python -m pytest tests/blackbox/test_code_graph_evidence_e2e.py tests/blackbox/test_mcp_protocol_envelope_v2_e2e.py tests/blackbox/test_query_intent_refinement_e2e.py tests/blackbox/test_stale_event_evidence_verify_e2e.py -v` | 600s | C15,C18 及 C23/C26 的 real_project 佐证 |

清理要求：
- 所有新增用例一律使用 pytest `tmp_path` fixture，禁止在 repo root、src/、docs/ 下落任何临时文件/数据库；Store 一律 try/finally close（沿用现有测试风格）。
- 失败证据仅写入 `docs/superpowers/design-verification/modules/M1/evidence/<case>.log`（这是计划指定的证据区，属允许写范围）；除此之外不得新建工作区文件。
- 执行结束不得遗留 `.worktrees/` 新条目、artifacts/ 增量、或对 migrations/ 的未记录改动；如修复需要新迁移文件，必须在 execution-handoff 登记。
- 真实项目运行期视为只读：禁止为通过测试篡改 `.git`、docs/design、既有数据库内容（00-inventory Scope 约束）。

## 5. 失败循环规则（review -> fix -> verify -> review）

1. 某 case 首次失败：原样保存该 case 的完整 pytest 输出至 `modules/M1/evidence/<case>.log`（含命令行、退出码、断言差异），不得只存摘录。
2. 分类（二选一，写入 execution-handoff）：
   - **可控缺陷**：缺陷位于允许修改范围（src/code_context_storage_mcp/**、tests/**、验证工作区）。处置 = 按 §3 各用例"实现前置/修复方向"实施修复（修复本身由后续 executing agent 执行，本计划仅描述），然后重跑该 case 所在步骤直至绿。预期首轮可控缺陷清单：C22、C24、C28、C35、C36（另有 C12 的条件性观察项）。
   - **外部阻塞**：失败源于允许范围之外的依赖（环境缺 Python/fastmcp、文件锁、权限、read_only 路径约束冲突等）。处置 = 按 §6 blocked 格式记录并停止该线，不得绕过 read_only 边界"修环境"。
3. 每轮修复必须附带：改动文件清单 + 修改动机 + 对应 case ID；修复引入的新行为若与其他模块相关（尤其 M2 的 publish/superseded 语义、M5 的 stale 链），在 handoff 中标注影响面。
4. 禁止的"修复"：删除或弱化断言使其空转；跳过用例（xfail/skip）除非在该 case 条目中有明确偏差裁决支持并记录；修改 docs/design 使实现"符合"设计。
5. 循环终止条件：该 case 连续两次修复后仍以同因失败 → 升级为需人工决策项（暂停点），在 handoff 记录已尝试动作与假设。

## 6. 完成门槛与 blocked 判定

**M1 passed 条件（全部满足）：**
1. §4 四步全部退出码 0；36 个 case 中最终状态为 passed 的数量 = 36 −（显式 blocked 数）。
2. 无未解释遗漏：每个设计 ID（D-001..D-010、D-057）在映射表中至少有一个非 blocked 的 passed case 支撑；SPLIT-NEEDED 的 D-008 逐码 C21..C29 全部有结论（passed 或带偏差记录的显式决议，见 C24 方案 B）。
3. D-057 达成两选一：C35+C36 passed（凭据拒绝生效）；或按 blocked 记录（见下）。
4. evidence/ 目录含全部曾失败 case 的 .log；execution-handoff.md 记录：基线脏状态说明（00-inventory identity 注记的 13 个已修改文件，避免误判验证引入）、每轮修复清单、观察项（C30 无调用方、C12 唯一性约束、C24 偏差裁决）。
5. 清理核查：`git status --porcelain` 相对验证开始时的差异仅包含 handoff 登记过的文件；无临时库/日志残留在 src/、tests/ 之外。

**blocked 判定（须同时具备四要素，缺一不算有效 blocked）：**
- 复现证据：evidence/<case>.log 中的原始失败输出；
- 已尝试动作：至少一轮 §5 可控缺陷修复尝试的具体改动与结果；
- 影响：阻塞哪些 case/设计 ID、对后继模块（M2..M7 全部依赖 M1）的传播面；
- 解除条件：可操作的外部动作（如"批准在 validators.py 新增 CREDENTIAL_PLAINTEXT_FORBIDDEN 码"、"人工裁决 C24 采用方案 B"）。

**何时整模块标 blocked：** D-009/D-001/D-002 等根契约用例（C03/C05/C30/C32）任一无法在允许范围内修复，或外部阻塞涉及 read_only_paths 内文件。此时依 02-dependency-graph.md 失败传播规则，M2..M7 与 E2E 一并 blocked，不得带病放行。

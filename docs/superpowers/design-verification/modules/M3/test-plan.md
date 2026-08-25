# M3 Test Plan

- task: PLAN-M3（M3 代码图查询 Tool 与遍历 测试计划；writing-plans 角色，只读分析 + 本文件唯一写入）
- status: planned
- date: 2026-08-25
- repo root（下文所有相对路径的根）: `E:\AiDoc\project\code-context-storage-mcp`
- cwd（全部 pytest 命令的工作目录）: `E:\AiDoc\project\code-context-storage-mcp`
- test_runner: `python -m pytest`（pytest 9.0.3；pyproject.toml 已设 `--import-mode=importlib`、`pythonpath=["src","tests"]`）
- 覆盖设计 ID: D-023..D-030, D-050(编排部分), D-061（共 10 条）
- 前置文档: 00-design-inventory.md (rev2)、01-module-review.md (passed)、02-dependency-graph.md（M3 完成门槛）
- M2 移交: M2 passed（execution-handoff.md confirmed），D-058 superseded 修复、D-055 快照隔离、D-056 重试分类均通过
- 用例总数: 42（其中复跑既有用例 21、新增用例 21；新增中针对 NO TEST FOUND 子项的用例 3）

## 0. 结论速览

| 设计 ID | 既有证据 | 新增用例 | NO TEST FOUND 处理 |
|---|---|---|---|
| D-023 search_nodes 文本规范化+语义召回 | C01, C02, C03 | C04 | — |
| D-024 get_nodes/get_edges 批量读取 | C05, C06 | C07 | — |
| D-025 traverse_graph 受限策略 | C08, C09, C10 | C11, C12, C13, C14, C15, C16 | D-061 不落库负向断言纳入 C16 |
| D-026 遍历截断复现 | C17, C18 | C19, C20 | — |
| D-027 find_paths 路径查找 | C21, C22 | C23 | — |
| D-028 analyze_impact 三方向 | C24 部分 | C25, C26, C27 | **NO TEST FOUND 方向参数**：三方向各一条 |
| D-029 evidence_get 证据读取 | C28, C29 | — | — |
| D-030 code_context_get 三类引用 | C30, C31 | C32, C33 | — |
| D-050 Query Skill 编排 term_plan | C34, C35 | C36 | traversal_policy 受限模板负向 |
| D-061 不落库负向断言 | 无 | C37, C38 | **NO TEST FOUND 整条**：新增双 case |

图例：类别 = 正向 / 负向 / 边界 / 恢复 / 隔离；证据类 = protocol（协议级，in-memory client 或纯函数）/ synthetic（合成 fixture，仅证状态机与原子性）/ real_project（Blackbox MCP client，含 stdio 子进程）。

## 1. 新增测试文件（由 executing agent 创建，均位于 tests/ 下）

| 文件 | 承载用例 | 说明 |
|---|---|---|
| `tests/test_m3_traverse_policy.py` | C11..C16, C37, C38 | D-025 受限策略逐参数验证 + D-061 不落库负向断言 |
| `tests/test_m3_impact_direction.py` | C25, C26, C27 | D-028 analyze_impact 三方向专项 |
| `tests/test_m3_code_context_refs.py` | C32, C33, C36 | D-030 三类引用标注 + D-050 traversal_policy 受限模板负向 |

允许修改范围（修复循环内）：`src/code_context_storage_mcp/**`、`tests/**`、验证工作区临时目录。禁止修改：`.git/`、`docs/design/`、以及真实项目运行期数据库/Git 状态（00-design-inventory read_only_paths）。

## 2. 设计 ID -> 用例映射总表

| Case | 设计 ID | 子项 | 类别 | 证据类 | 新增? | 命令目标（pytest nodeid / 文件） |
|---|---|---|---|---|---|---|
| C01 | D-023 | search_nodes 合同：normalized_terms/match_reasons/score 完整返回 | 正向 | protocol | 否 | tests/test_query_analysis_tools.py::test_search_nodes_returns_stable_aggregated_contract |
| C02 | D-023 | search_nodes query_text 空格分词归一化 | 正向 | protocol | 否 | tests/test_query_analysis_tools.py::test_search_nodes_returns_stable_aggregated_contract |
| C03 | D-023 | semantic_term_search 快照隔离+来源标注 | 正向 | protocol | 否 | tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source |
| C04 | D-023 | search_nodes business_context 过滤：指定 concept_id 时仅返回范围内匹配 | 边界 | protocol | 是 | tests/test_m3_code_context_refs.py::test_search_nodes_filters_by_concept_context |
| C05 | D-024 | get_nodes 批量读取+missing_node_ids 返回 | 正向 | protocol | 否 | tests/test_query_read_tools.py::test_get_edges_filters_and_preserves_commit_isolation（get_edges 部分） |
| C06 | D-024 | get_edges 按 from_node_ids/edge_types 过滤+commit 隔离 | 正向 | protocol | 否 | tests/test_query_read_tools.py::test_get_edges_filters_and_preserves_commit_isolation |
| C07 | D-024 | get_nodes/get_edges 查询未发布快照抛 SNAPSHOT_NOT_PUBLISHED | 负向 | protocol | 否 | tests/test_query_read_tools.py::test_query_reads_report_missing_objects_and_validation_errors |
| C08 | D-025 | graph_context_get 方向/深度/预算组合：depth=2 返回层级正确 | 正向 | protocol | 否 | tests/test_graph_context_contract.py::test_graph_context_returns_design_aligned_subgraph |
| C09 | D-025 | graph_context_get node_budget 截断+entry 节点保留+无悬空边 | 边界 | protocol | 否 | tests/test_graph_context_contract.py::test_graph_context_keeps_entry_nodes_and_never_returns_dangling_edges |
| C10 | D-025 | graph_context_get 不存在 start_node 报 missing+无跨版本回退 | 负向 | protocol | 否 | tests/test_graph_context_contract.py::test_graph_context_reports_missing_entry_without_cross_version_fallback |
| C11 | D-025 | traverse_graph direction="in" 仅返回入边邻居 | 正向 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_direction_in_only_returns_incoming_neighbors |
| C12 | D-025 | traverse_graph allowed_edge_types 限制：仅返回指定类型边+邻居 | 正向 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_allowed_edge_types_filtering |
| C13 | D-025 | traverse_graph stop_node_kinds 命中时停止扩展该分支 | 正向 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_stop_node_kinds_halts_expansion |
| C14 | D-025 | traverse_graph max_nodes 超预算 truncated=true + truncation_reasons 含 node_budget_exceeded | 边界 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_max_nodes_budget_truncation |
| C15 | D-025 | traverse_graph max_edges 超预算 truncated=true + truncation_reasons 含 edge_budget_exceeded | 边界 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_max_edges_budget_truncation |
| C16 | D-025/D-061 | traverse_graph 执行后 store 无新增 node/edge（临时子图不落库负向断言） | 隔离 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_temporary_subgraph_does_not_persist |
| C17 | D-026 | graph_context_get depth=0 + node_budget=1 触发截断 | 边界 | protocol | 否 | tests/blackbox/test_query_traceability_contracts_e2e.py::test_truncation_and_degradation_are_not_inferred_from_empty_results |
| C18 | D-026 | query budget 参数：max_nodes/max_edges/max_depth 截断后返回 truncated+truncation_reasons | 边界 | real_project | 否 | tests/blackbox/test_query_mapping_graph_e2e.py::test_query_budget_is_explicit |
| C19 | D-026 | truncate 后返回已收集结果（非空）：小预算触发后 nodes 非空 | 正向 | protocol | 是 | tests/test_m3_traverse_policy.py::test_truncation_returns_collected_results_not_empty |
| C20 | D-026 | 多截断原因可并存：node_budget_exceeded + max_depth_reached 同时出现 | 边界 | protocol | 是 | tests/test_m3_traverse_policy.py::test_multiple_truncation_reasons_coexist |
| C21 | D-027 | find_paths 正常路径：start→target 有序节点+边+路径长度 | 正向 | protocol | 否 | tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads（find_paths 部分） |
| C22 | D-027 | find_paths 不存在路径返回空 paths | 边界 | protocol | 否 | tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_empty_and_unknown_ids_do_not_fabricate |
| C23 | D-027 | find_paths 限制 allowed_edge_types 后仅返回受限类型路径 | 正向 | protocol | 是 | tests/test_m3_traverse_policy.py::test_find_paths_respects_allowed_edge_types |
| C24 | D-028 | analyze_impact direction="out" 返回 callees（不返回 callers） | 正向 | protocol | 否 | tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads（analyze_impact 部分） |
| C25 | D-028 | analyze_impact direction="in" 仅返回 callers（不返回 callees） | 正向 | protocol | 是 | tests/test_m3_impact_direction.py::test_analyze_impact_direction_in_returns_callers_only |
| C26 | D-028 | analyze_impact direction="both" 同时返回 callers+callees | 正向 | protocol | 是 | tests/test_m3_impact_direction.py::test_analyze_impact_direction_both_returns_callers_and_callees |
| C27 | D-028 | analyze_impact direction="both" 区分 calls→callers/callees、reads/writes→data_dependencies、calls_external→external_dependencies | 正向 | protocol | 是 | tests/test_m3_impact_direction.py::test_analyze_impact_classifies_edge_types_correctly |
| C28 | D-029 | evidence_get 按 evidence_ids 批量读取 | 正向 | real_project | 否 | tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_success_has_snapshot_context（evidence_get 行） |
| C29 | D-029 | evidence_get 未包含 snippet（include_snippet=False 默认） | 负向 | protocol | 否 | tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_empty_and_unknown_ids_do_not_fabricate |
| C30 | D-030 | code_context_get 返回 temporary_graph.nodes/edges 非空 | 正向 | protocol | 否 | tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads（code_context_get 部分） |
| C31 | D-030 | graph_context_get 返回 node_semantics+evidence（include 参数生效） | 正向 | protocol | 否 | tests/test_graph_context_contract.py::test_graph_context_returns_design_aligned_subgraph |
| C32 | D-030 | code_context_get 有 accepted mapping 时 confirmed_business_refs 非空+candidate_structure 为空 | 正向 | protocol | 是 | tests/test_m3_code_context_refs.py::test_code_context_get_confirmed_refs_populated |
| C33 | D-030 | code_context_get 无 mapping 时 confirmed_business_refs=[]+candidate_structure=[]+temporary_graph 有遍历结果 | 边界 | protocol | 是 | tests/test_m3_code_context_refs.py::test_code_context_get_no_mappings_returns_empty_refs |
| C34 | D-050 | query 两轮召回：term_refinement round==2 | 正向 | real_project | 否 | tests/blackbox/test_query_intent_refinement_e2e.py::test_normalize_nfkcs_and_two_round_terms |
| C35 | D-050 | query provider 不可用时 degraded=True+SEMANTIC_PROVIDER_UNAVAILABLE | 正向 | real_project | 否 | tests/blackbox/test_query_intent_refinement_e2e.py::test_provider_failure_is_explicitly_degraded |
| C36 | D-050 | traversal_policy 非法方向值被拒绝（AI 只能从受限模板选取） | 负向 | protocol | 是 | tests/test_m3_code_context_refs.py::test_traversal_policy_rejects_invalid_direction_template |
| C37 | D-061 | traverse_graph 执行后 node 表无新增行（store node count 不变） | 隔离 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_does_not_add_nodes_to_store |
| C38 | D-061 | traverse_graph 执行后 edge 表无新增行（store edge count 不变） | 隔离 | protocol | 是 | tests/test_m3_traverse_policy.py::test_traverse_does_not_add_edges_to_store |

## 3. 用例明细（命令 / 断言要点 / 失败分类方法）

通用约定：
- 所有命令 cwd = `E:\AiDoc\project\code-context-storage-mcp`；超时 600s/套件。
- "断言要点"列出最小充分断言集；executing agent 可加严不得放宽。
- 失败分类方法统一见 §6；各用例仅补充其特有的失败判读。

### D-023 search_nodes 文本规范化+语义召回（§4.1 L153-249）

- **C01** `python -m pytest tests/test_query_analysis_tools.py::test_search_nodes_returns_stable_aggregated_contract -v`
  - 断言要点：normalized_terms 去重排序；matches[0].score == len(matched_terms)；match_reasons 含 term+match_type；execution_context 存在。
- **C02** `python -m pytest tests/test_query_analysis_tools.py::test_search_nodes_returns_stable_aggregated_contract -v`
  - 断言要点：query_text="timeout starts" 归一化为 ["timeout", "starts"]。
- **C03** `python -m pytest tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source -v`
  - 断言要点：COMMIT_A 返回 timeout-handler-a；COMMIT_B 返回空；semantic_status/semantic_source 正确。
- **C04**（新增）`python -m pytest tests/test_m3_code_context_refs.py::test_search_nodes_filters_by_concept_context -v`
  - 断言要点：seed 两个 concept 下的节点；search_nodes 传 filters.concept_id=concept-1 时仅返回 concept-1 的匹配节点；不传 concept_id 时两个概念的节点都返回。
  - 失败判读：business_context 过滤回归 → 可控缺陷。

### D-024 get_nodes/get_edges 批量读取（§4.1 L129-130）

- **C05** `python -m pytest tests/test_query_read_tools.py::test_get_edges_filters_and_preserves_commit_isolation -v`
  - 断言要点：get_edges 按 from_node_ids 过滤正确；missing_edge_ids 返回未找到 ID。
- **C06** `python -m pytest tests/test_query_read_tools.py::test_get_edges_filters_and_preserves_commit_isolation -v`
  - 断言要点：edge_types=["calls"] 过滤仅返回 calls 边；不同 commit 下查询隔离。
- **C07** `python -m pytest tests/test_query_read_tools.py::test_query_reads_report_missing_objects_and_validation_errors -v`
  - 断言要点：未发布快照查询抛 ValidationError(code="SNAPSHOT_NOT_PUBLISHED")。

### D-025 traverse_graph 受限策略（§4.1 L131 + L251-313）

- **C08** `python -m pytest tests/test_graph_context_contract.py::test_graph_context_returns_design_aligned_subgraph -v`
  - 断言要点：depth=2 时 nodes depth=[0,1,2]；truncation_reason="max_depth_reached"；edge 的 from/to 均在 nodes 内。
- **C09** `python -m pytest tests/test_graph_context_contract.py::test_graph_context_keeps_entry_nodes_and_never_returns_dangling_edges -v`
  - 断言要点：node_budget=2 时 entry 节点保留；truncated=True；truncation_reason ∈ {node_budget_exceeded, edge_budget_exceeded}；所有 edge 端点在 nodes 内。
- **C10** `python -m pytest tests/test_graph_context_contract.py::test_graph_context_reports_missing_entry_without_cross_version_fallback -v`
  - 断言要点：missing_start_node_ids 含不存在 ID；跨版本节点不出现在结果中。
- **C11**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_direction_in_only_returns_incoming_neighbors -v`
  - 断言要点：traverse_graph(direction="in", start_node_ids=["close-order"]) 仅返回直接指向 close-order 的节点（timeout-handler）；不返回 close-order 调用的节点（order-row）。
  - 失败判读：direction=in 实现缺失 → 可控缺陷。
- **C12**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_allowed_edge_types_filtering -v`
  - 断言要点：allowed_edge_types=["consumes"] 时仅遍历 consumes 边；不遍历 calls/writes 边；返回 nodes 数 ≤ 无限制时的 nodes 数。
  - 失败判读：edge_types 过滤逻辑缺失 → 可控缺陷。
- **C13**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_stop_node_kinds_halts_expansion -v`
  - 断言要点：seed 含 sub_kind="entity" 的 Data 节点；stop_node_kinds=["entity"] 时遍历到 entity 节点后不再扩展其邻居；truncation_reasons 含 "stop_sub_kind_reached"。
  - 失败判读：stop 逻辑缺失 → 可控缺陷。
- **C14**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_max_nodes_budget_truncation -v`
  - 断言要点：max_nodes=2 + seed 有 1 节点 + 连通 3 节点以上；返回 nodes ≤ 2；truncated=True；truncation_reasons 含 "node_budget_exceeded"；返回的 nodes 非空（已收集结果不丢弃）。
  - 失败判读：预算计数缺失 → 可控缺陷。
- **C15**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_max_edges_budget_truncation -v`
  - 断言要点：max_edges=1 + 连通图有多条边；返回 edges ≤ 1；truncated=True；truncation_reasons 含 "edge_budget_exceeded"；返回的 edges 非空。
  - 失败判读：边预算计数缺失 → 可控缺陷。
- **C16**（新增，D-061 合并）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_temporary_subgraph_does_not_persist -v`
  - 断言要点：执行前记录 store node/edge count；执行 traverse_graph 后 count 不变；traverse_graph 返回的 nodes/edges 非空（验证是临时子图而非空结果）。
  - 失败判读：traverse_graph 写入 store → 可控缺陷（store.graph 方法回归）。

### D-026 遍历截断复现（§4.1 L309-316 + §9.3 L1653）

- **C17** `python -m pytest tests/blackbox/test_query_traceability_contracts_e2e.py::test_truncation_and_degradation_are_not_inferred_from_empty_results -v`
  - 断言要点：depth=0 + node_budget=1 时 truncated 为 bool；degraded 为 bool；不从空结果推断 truncation。
- **C18** `python -m pytest tests/blackbox/test_query_mapping_graph_e2e.py::test_query_budget_is_explicit -v`
  - 断言要点：max_nodes=1/max_edges=1/max_depth=1 时 truncated 为 bool；truncation_reasons 为 list；degraded 为 bool。
- **C19**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_truncation_returns_collected_results_not_empty -v`
  - 断言要点：seed 5 节点连通图 + node_budget=3 + direction="out" + depth=2；返回 nodes 长度 ≥ 1 且 ≤ 3；truncated=True；nodes 非空证明不静默丢弃。
  - 失败判读：截断后结果丢失 → 可控缺陷。
- **C20**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_multiple_truncation_reasons_coexist -v`
  - 断言要点：max_nodes=2 + max_edges=1 + depth=2 在连通图上；truncation_reasons 为 list 且长度 ≥ 1；truncation_reason（单值）为 reasons 中的首选。
  - 失败判读：多原因合并逻辑缺失 → 可控缺陷。

### D-027 find_paths 路径查找（§4.1 L132 + L151）

- **C21** `python -m pytest tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads -v`
  - 断言要点：paths[0].node_ids == ["timeout-trigger", "timeout-handler", "close-order", "order-row"]。
- **C22** `python -m pytest tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_empty_and_unknown_ids_do_not_fabricate -v`
  - 断言要点：find_paths(from_node_id="unknown", to_node_id="unknown") 返回 paths=[]。
- **C23**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_find_paths_respects_allowed_edge_types -v`
  - 断言要点：allowed_edge_types=["consumes"] 时 find_paths 仅包含 consumes 边的路径；不包含 calls/writes 边；若无符合的边类型则 paths=[]。
  - 失败判读：find_paths 未使用 allowed_edge_types → 可控缺陷。

### D-028 analyze_impact 三方向（§4.1 L133 + L151；SPLIT-NEEDED）

- **C24** `python -m pytest tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads -v`
  - 断言要点：direction="out" 时 "close-order" ∈ impact["callees"]。
- **C25**（新增）`python -m pytest tests/test_m3_impact_direction.py::test_analyze_impact_direction_in_returns_callers_only -v`
  - 断言要点：direction="in" + start_node_ids=["close-order"]；callers 包含 timeout-handler（edge-handler-close 指向 close-order）；callees 为空（不收集出边）。
  - 失败判读：direction=in 未正确反向遍历 → 可控缺陷。
- **C26**（新增）`python -m pytest tests/test_m3_impact_direction.py::test_analyze_impact_direction_both_returns_callers_and_callees -v`
  - 断言要点：direction="both" + start_node_ids=["timeout-handler"]；callers 包含 timeout-trigger（in）；callees 包含 close-order（out）；data_dependencies 根据 edge_type 正确分类。
  - 失败判读：direction=both 未合并双向 → 可控缺陷。
- **C27**（新增）`python -m pytest tests/test_m3_impact_direction.py::test_analyze_impact_classifies_edge_types_correctly -v`
  - 断言要点：seed 含多种 edge_type（calls/writes/calls_external）；direction="out" 时：
    - calls → callees
    - writes → data_dependencies
    - calls_external → external_dependencies
    - 各 bucket 不交叉。
  - 失败判读：classify_impact 分桶逻辑回归 → 可控缺陷。

### D-029 evidence_get 证据读取（§4.1 L134）

- **C28** `python -m pytest tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_success_has_snapshot_context -v`
  - 断言要点：evidence_get 返回 execution_context 含 repository_id/snapshot_id/query_trace_id。
- **C29** `python -m pytest tests/blackbox/test_mcp_code_tools_contract_e2e.py::test_code_tool_empty_and_unknown_ids_do_not_fabricate -v`
  - 断言要点：evidence_get(evidence_ids=["unknown"]) 返回空列表或 error。

### D-030 code_context_get 三类引用（§4.1 L135 + L139-149）

- **C30** `python -m pytest tests/test_query_analysis_tools.py::test_paths_impact_and_code_context_are_layered_reads -v`
  - 断言要点：code_context_get 返回 temporary_graph.nodes 非空。
- **C31** `python -m pytest tests/test_graph_context_contract.py::test_graph_context_returns_design_aligned_subgraph -v`
  - 断言要点：include=["node_semantics", "evidence"] 时 node_semantics 非空、evidence 非空。
- **C32**（新增）`python -m pytest tests/test_m3_code_context_refs.py::test_code_context_get_confirmed_refs_populated -v`
  - 断言要点：seed 含 accepted status 的 biz_mapping；code_context_get 传 context_id 对应 mapping；confirmed_business_refs 列表非空且含 mapping_id；candidate_structure 为空（无 candidate status）。
  - 失败判读：confirmed_business_refs 过滤缺失 → 可控缺陷。
- **C33**（新增）`python -m pytest tests/test_m3_code_context_refs.py::test_code_context_get_no_mappings_returns_empty_refs -v`
  - 断言要点：不传 context_id 或无匹配 mapping 时；confirmed_business_refs=[]；candidate_structure=[]；temporary_graph 有遍历结果（非空）。
  - 失败判读：空 mapping 分支异常 → 可控缺陷。

### D-050 Query Skill 编排 term_plan（§3.3 L92-96）

- **C34** `python -m pytest tests/blackbox/test_query_intent_refinement_e2e.py::test_normalize_nfkcs_and_two_round_terms -v`
  - 断言要点：query="支付　超时"（全角空格）归一化后 term_refinement round==2；normalized_terms 非空。
- **C35** `python -m pytest tests/blackbox/test_query_intent_refinement_e2e.py::test_provider_failure_is_explicitly_degraded -v`
  - 断言要点：options.semantic_provider="timeout" 时 degraded=True；"SEMANTIC_PROVIDER_UNAVAILABLE" ∈ degradation_reasons。
- **C36**（新增）`python -m pytest tests/test_m3_code_context_refs.py::test_traversal_policy_rejects_invalid_direction_template -v`
  - 断言要点：traversal_policy={"direction": "sideways"} 被 validate_traversal_policy 拒绝（ValidationError）；证明 AI 只能从受限模板（out/in/both）选取。
  - 失败判读：方向枚举校验缺失 → 可控缺陷。

### D-061 traverse_graph 临时子图不落库（§4.1 L272 + §10 L1679；O-7 新增，NO TEST FOUND 整条）

- **C37**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_does_not_add_nodes_to_store -v`
  - 断言要点：seed_graph 后记录 node 表行数 N；执行 traverse_graph(start_node_ids=["timeout-trigger"], direction="out", depth=2)；断言 node 表行数 == N。
  - 失败判读：traverse_graph 写入 node → 可控缺陷。
- **C38**（新增）`python -m pytest tests/test_m3_traverse_policy.py::test_traverse_does_not_add_edges_to_store -v`
  - 断言要点：seed_graph 后记录 edge 表行数 M；执行 traverse_graph(start_node_ids=["timeout-trigger"], direction="out", depth=2)；断言 edge 表行数 == M。
  - 失败判读：traverse_graph 写入 edge → 可控缺陷。

## 4. 执行顺序与套件级命令

串行执行（02-dependency-graph.md：最大并发=1），顺序即下表；每步失败即进入 §6 循环，修复后从该步续跑。

| 步 | 命令（cwd=repo root） | 超时 | 覆盖 |
|---|---|---|---|
| 1 | `python -m pytest tests/test_m3_traverse_policy.py tests/test_m3_impact_direction.py tests/test_m3_code_context_refs.py -v` | 600s | 全部新增用例（C04/C11..C16/C19/C20/C23/C25..C27/C32/C33/C36/C37/C38） |
| 2 | `python -m pytest tests/test_query_analysis_tools.py tests/test_graph_context_contract.py tests/test_query_read_tools.py -v` | 600s | 既有单元/合同层用例（C01..C03/C05..C10/C21/C24/C30/C31） |
| 3 | `python -m pytest tests/blackbox/test_mcp_code_tools_contract_e2e.py tests/blackbox/test_query_mapping_graph_e2e.py tests/blackbox/test_query_traceability_contracts_e2e.py tests/blackbox/test_query_intent_refinement_e2e.py -v` | 600s | 既有黑盒用例（C17/C18/C22/C28/C29/C34/C35） |

清理要求：
- 所有新增用例一律使用 pytest `tmp_path` fixture，禁止在 repo root、src/、docs/ 下落任何临时文件/数据库；Store 一律 try/finally close（沿用现有测试风格）。
- 失败证据仅写入 `docs/superpowers/design-verification/modules/M3/evidence/<case>.log`（这是计划指定的证据区，属允许写范围）；除此之外不得新建工作区文件。
- 执行结束不得遗留 `.worktrees/` 新条目、artifacts/ 增量、或对 migrations/ 的未记录改动；如修复需要新迁移文件，必须在 execution-handoff 登记。
- 真实项目运行期视为只读：禁止为通过测试篡改 `.git`、docs/design、既有数据库内容（00-inventory Scope 约束）。

## 5. 失败循环规则（review -> fix -> verify -> review）

1. 某 case 首次失败：原样保存该 case 的完整 pytest 输出至 `modules/M3/evidence/<case>.log`（含命令行、退出码、断言差异），不得只存摘录。
2. 分类（二选一，写入 execution-handoff）：
   - **可控缺陷**：缺陷位于允许修改范围（src/code_context_storage_mcp/**、tests/**、验证工作区）。处置 = 按 §3 各用例"实现前置/修复方向"实施修复（修复本身由后续 executing agent 执行，本计划仅描述），然后重跑该 case 所在步骤直至绿。预期首轮可控缺陷候选：C11（direction=in 缺失）、C13（stop_node_kinds 未实现）、C16/C37/C38（traverse_graph 写入 store 回归）。
   - **外部阻塞**：失败源于允许范围之外的依赖（环境缺 Python/fastmcp、文件锁、权限、read_only 路径约束冲突等）。处置 = 按 §6 blocked 格式记录并停止该线，不得绕过 read_only 边界"修环境"。
3. 每轮修复必须附带：改动文件清单 + 修改动机 + 对应 case ID；修复引入的新行为若与其他模块相关（尤其 M1 的 traversal_policy 契约、M5 的 store.graph 边界），在 handoff 中标注影响面。
4. 禁止的"修复"：删除或弱化断言使其空转；跳过用例（xfail/skip）除非在该 case 条目中有明确偏差裁决支持并记录；修改 docs/design 使实现"符合"设计。
5. 循环终止条件：该 case 连续两次修复后仍以同因失败 → 升级为需人工决策项（暂停点），在 handoff 记录已尝试动作与假设。

## 6. 完成门槛与 blocked 判定

**M3 passed 条件（全部满足，同 02-dependency-graph.md gate 条件逐条对照）：**

1. **traverse 受限策略全绿**：D-025 的 C08/C09/C10/C11/C12/C13/C14/C15 全部 passed；direction/allowed_edge_types/stop_node_kinds/max_nodes/max_edges 参数逐一验证生效。
2. **截断复现全绿**：D-026 的 C17/C18/C19/C20 全部 passed；截断返回已收集结果 + truncated=true + truncation_reasons 非空。
3. **影响分析三方向全绿**：D-028 的 C24/C25/C26/C27 全部 passed；incoming/outgoing/both 各至少一条。
4. **code_context_get 三类引用全绿**：D-030 的 C30/C31/C32/C33 全部 passed；confirmed/candidate/temporary 三类标注正确。
5. **不落库负向断言全绿**：D-061 的 C16/C37/C38 全部 passed；traverse_graph 执行后 store 无新增 node/edge。
6. **Query Skill 编排全绿**：D-050 的 C34/C35/C36 全部 passed；两轮召回 + degraded 标记 + 受限策略模板验证。
7. §4 三步全部退出码 0；42 个 case 中最终状态为 passed 的数量 = 42 −（显式 blocked 数）。
8. 无未解释遗漏：每个设计 ID（D-023..D-030, D-050, D-061）在映射表中至少有一个非 blocked 的 passed case 支撑。
9. evidence/ 目录含全部曾失败 case 的 .log；execution-handoff.md 记录：每轮修复清单、M2 移交确认、观察项。
10. 清理核查：`git status --porcelain` 相对验证开始时的差异仅包含 handoff 登记过的文件；无临时库/日志残留在 src/、tests/ 之外。

**blocked 判定（须同时具备四要素，缺一不算有效 blocked）：**
- 复现证据：evidence/<case>.log 中的原始失败输出；
- 已尝试动作：至少一轮 §5 可控缺陷修复尝试的具体改动与结果；
- 影响：阻塞哪些 case/设计 ID、对后继模块（M4/M5/M7 依赖 M3 的读路径/traverse/graph_context）的传播面；
- 解除条件：可操作的外部动作（如"批准 store.graph 方法增加 direction=in 分支"、"人工裁决 stop_node_kinds 语义为 sub_kind 过滤"）。

**何时整模块标 blocked：** D-025/D-026/D-028/D-030/D-061 等核心 gate 用例（C08/C11/C16/C19/C25/C32/C37）任一无法在允许范围内修复，或外部阻塞涉及 read_only_paths 内文件。此时依 02-dependency-graph.md 失败传播规则，M4/M5/M7 与 E2E 一并 blocked，不得带病放行。

## 7. M2 移交项确认

| 移交项 | M3 计划处理 |
|---|---|
| D-061 (traverse_graph 临时子图不落库负向断言) | C16+C37+C38 三 case 显式验证：node count 不变 + edge count 不变 + traverse 结果非空（是临时子图非空查询）。NO TEST FOUND 整条，新增三 case。 |
| D-050 (Query Skill 编排 traversal_policy 仅从受限模板选取) | C36 验证非法方向值被 validate_traversal_policy 拒绝；C34+C35 验证两轮召回与 degraded 标记。需关注是否需补充"traversal_policy 模板白名单"的显式负向断言（当前以方向枚举校验间接保证）。 |
| D-025 受限策略逐参数验证 | C11..C15 新增五 case，覆盖 direction/allowed_edge_types/stop_node_kinds/max_nodes/max_edges 五个参数。既有 C08..C10 覆盖 depth/entry 保留/missing 节点。 |

## 8. 需重点关注场景

1. **D-061 不落库负向断言（C16/C37/C38）**：NO TEST FOUND 整条，M1 移交重点。store.graph 方法当前实现为纯查询（store.py:867-918），无写入路径，但需显式断言防回归。executing agent 应同时检查 graph_context_get（D-025 的 get_graph_context handler）是否也调用 store.graph 且不落库。

2. **D-028 analyze_impact 三方向（C25/C26/C27）**：NO TEST FOUND 方向参数。classify_impact（query_analysis.py:25-39）支持 out/in/both，但现有测试仅覆盖 out。需构造含 in 边（edge-to_node_id ∈ starts）的 fixture 验证反向收集。

3. **D-025 stop_node_kinds（C13）**：store.py:882-884 的 stop_sub_kinds 逻辑以 sub_kind 字段判断。需 seed 含不同 sub_kind 的节点（如 entity/method/event），验证停在正确节点。

4. **D-050 traversal_policy 受限模板（C36）**：validate_traversal_policy（validators.py:26-35）硬编码 direction ∈ {out,in/both}。C36 验证非法值被拒；但"AI 只能从受限策略模板选取"的设计语义属 Skill 层编排（M7），M3 仅验证 validator 校验。若需更严格验证（如模板白名单列表），应在 M7 补充。

5. **既有用例复跑兼容性**：步骤 2 复跑 test_query_analysis_tools.py + test_graph_context_contract.py + test_query_read_tools.py。这三个文件依赖 seed_graph 共享 fixture，executing agent 需确认 fixture 在新测试文件中可复用（已通过 import 引用 tests.test_graph_context_contract.seed_graph）。

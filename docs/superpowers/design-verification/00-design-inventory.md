# Design Inventory

`status`: in_progress

## Scope
- design: `E:\AiDoc\project\code-context-storage-mcp\docs\design\2026-08-20-code-context-knowledge-base-mvp-design.md`
  - revision: 文件无版本头；以内容 SHA256 标识（见 identity）
- implementation: `E:\AiDoc\project\code-context-storage-mcp`（`src/code_context_storage_mcp/`，Python 3.11+，fastmcp==3.4.7）
- real_project: `E:\AiDoc\project\code-context-storage-mcp`（被验证目标系统即本仓库；验证运行期视为只读——禁止为通过测试而篡改其源码行为、数据库或 Git 状态；缺陷修复仅按修复计划在允许写范围内进行并全程记录）
- verification_root: `E:\AiDoc\project\code-context-storage-mcp\docs\superpowers\design-verification\`
- read_only_paths: `E:\AiDoc\project\code-context-storage-mcp\src\`（执行/回归期间）、`.git/`、`docs/design/`（设计文档本身）
- test_runner: `python -m pytest`（pytest 9.0.3，Python 3.13.12；`pyproject.toml`: testpaths=`tests`,`docs/skills`; addopts=`--import-mode=importlib`）
- git_or_content_identity:
  - HEAD commit: `8ac28a0f7c1503fbff3bdc035969164f269241f6`
  - 工作区状态: 非 clean（13 个已修改跟踪文件 + 多个未跟踪文件，含 `.worktrees/`、`artifacts/`、新增迁移与测试）。identity 以 HEAD SHA + 验证开始时间戳 `2026-08-25T00:00+08:00` 联合标识；验证期间的任何代码变更必须由子 agent 记录到 execution-handoff。

## Module map（设计 -> 可独立验证模块）

| Module | 名称 | 设计来源 | 主要实现位置 |
|---|---|---|---|
| M1 | 协议与数据契约（Phase 0） | §8.1–8.5, §4.4, §9.1, §10 Phase0 | `contracts.py`, `entities.py`, `validators.py`, `errors.py`, `execution_context.py`, `test_snapshot_schema.py`, `test_protocol.py`, `test_error_contract.py`, `tests/fixtures/phase_0_4_fixture.py` |
| M2 | 存储与发布控制面 | §6.6, §6.7, §9.1, §9.2, §9.3(恢复), §4.3(ingest/publish/detect_conflicts/check_coverage/job-status/evidence_verify) | `store.py`, `publication/*`, `services/idempotency.py`, `handlers/sync.py`, migrations |
| M3 | 代码图查询 Tool 与遍历 | §4.1, §7, §9.3 | `handlers/graph_reads.py`, `handlers/code_facts.py`, `services/query_service.py`, `semantic_query_service.py`, `query_analysis.py`, `query_context.py`, `services/semantic_index.py` |
| M4 | 业务目录、映射与场景消歧 | §4.2, §5, §6.1–6.5 | `handlers/business_records.py`, `services/module07_service.py`, business_fts 相关 |
| M5 | 增量更新与 stale 传播恢复 | §9.4, §6.8, §4.3(update), §3.2 Sync 控制面语义 | `services/sync_service.py`, `services/semantic_index.py`, `stale_events` |
| M6 | 确认、审计、评测与发布门禁 | §9.5, §6.9(confirm 部分), §3.6 Evaluation Skill 语义 | `evaluation/*`, `services/query_trace_service.py`, confirmation_audit |
| M7 | Skill 控制面与 Admin 边界 | §3.1–3.5, §3.7, §4.3(push) | `services/skill_runner_service.py`, `admin_boundary.py`, `push_service.py`, `tests/blackbox/test_skill_*` |

全量 E2E（跨模块链路 + MVP 完成标准）不属于单一模块，进入 Stage 5（05-full-e2e-case-inventory）。

## Design items

| ID | Source heading/lines | Requirement（可验证要点） | Module | Evidence class | Acceptance evidence |
|---|---|---|---|---|---|
| D-001 | §8.1 L1360-1444 | node 表六类顶层节点（Contract/Trigger/Behavior/Data/State/Integration）+ sub_kind；payload 按 kind 的最小字段 schema 校验，禁存业务结论 | M1 | protocol | node schema 测试断言 payload 校验与拒绝非法 kind 字段 |
| D-002 | §8.2 L1445-1476 | edge 公共字段（edge_type/relation_key/tags/call_sites/semantics/evidence_level/confidence/is_heuristic/status/stale）；关系约束矩阵空白默认拒绝 | M1 | protocol | 关系矩阵拒绝用例 + 合法边类型用例 |
| D-003 | §8.3 L1478-1541 | node_semantic：单节点单快照唯一当前记录；business_terms 结构；semantic_source 枚举；candidate/accepted/rejected/stale 状态机 | M1 | protocol | 状态转换与唯一性断言 |
| D-004 | §8.4 L1543-1585 | semantic_fts 为派生倒排索引 normalized_term->nodes[]（含 node_id/semantic_id/match_type）；失效时重建整个 nodes[]，不保留失效节点作默认结果 | M1/M5 | synthetic | 索引重建后失效节点不再召回的用例 |
| D-005 | §8.5 L1587-1635 | evidence 独立表；node/edge/node_semantic/biz_mapping 仅存 evidence_refs；每对象至少一条证据；evidence_id/source_revision/snippet_hash 必填 | M1 | protocol | 证据引用存在性校验用例 |
| D-006 | §4.4 L550-566 | 统一操作信封 request_id/operation_id/repository_id/snapshot_id/expected_parent_snapshot_id/config_version/tool_version；读省略 snapshot_id 时读 active published 快照 | M1 | protocol | 信封字段校验 + 默认快照解析用例 |
| D-007 | §4.4 L568-586 | 查询响应必返 execution_context（repository_id/snapshot_id/source_revision/config_version/tool_version/query_trace_id/degraded/degradation_reasons），与数据同快照；truncated 与 degraded 独立返回 | M1 | protocol | execution_context 存在性与同快照一致性断言 |
| D-008 | §4.4 L587-598 | 8 个 MVP 错误码（SNAPSHOT_NOT_PUBLISHED/SNAPSHOT_STALE/CONTEXT_REQUIRED/TRAVERSAL_BUDGET_EXCEEDED/ARTIFACT_CONFLICT/EVIDENCE_REQUIRED/CAS_VERSION_MISMATCH/SEMANTIC_EXPANSION_INCOMPLETE）结构化返回 code/message/retryable/details | M1 | protocol | 每个错误码至少一条触发用例 |
| D-009 | §9.1 L1639-1643 | 快照状态机 staging->published->superseded / staging->rejected；analysis_runs.completed ≠ published；查询只能读 published 快照 | M1/M2 | synthetic | 状态机非法转换拒绝用例 |
| D-010 | §10 Phase0 L1677 | 固定 node/edge/evidence schema 下，staging、manifest、快照状态机和错误码可通过合成 fixture 验证 | M1 | synthetic | phase acceptance fixture 全绿 |
| D-011 | §4.3 L541 | ingest 导入 Bootstrap/Sync 产出的节点、边和 evidence 工件 | M2 | synthetic | 工件导入成功 + 非法工件拒绝用例 |
| D-012 | §4.3 L542 | update 计算 A/M/D/R 变更并返回受影响文件和依赖闭包 | M2/M5 | synthetic | 变更闭包计算正确性用例 |
| D-013 | §4.3 L543 | detect_conflicts 检测节点、边、映射和版本冲突，返回待决策项；有冲突保持 staging 不允许发布 | M2 | synthetic | 冲突注入 -> ARTIFACT_CONFLICT/发布阻断 |
| D-014 | §4.3 L544 | check_coverage 检查解析覆盖率、关系覆盖率和证据覆盖率 | M2 | synthetic | 覆盖率不足阻断发布用例 |
| D-015 | §4.3 L545 + §6.7 L1304 | publish 校验通过后原子发布；接收 manifest_id + expected_parent_snapshot_id；CAS 失败不得改变 active 指针 | M2 | synthetic | 并发发布 CAS 用例（test_publish_cas） |
| D-016 | §4.3 L546 | job/status 查询构建、更新、评测和发布任务状态 | M2 | synthetic | 任务状态查询断言 |
| D-017 | §4.3 L547 | evidence_verify 校验证据与当前源码/索引版本 | M2 | synthetic | 证据过期 -> SNAPSHOT_STALE/失败标记 |
| D-018 | §4.3 L548 | push 将已生成知识增量同步到 GitLab/飞书 Wiki/RAGFlow | M7 | protocol | push 服务协议级测试（外部系统不可达时的降级） |
| D-019 | §6.6 L1242-1286 | analysis_runs 元数据表：run_type/base_commit/target_commit/progress；同一 target_commit 重试更新原记录；增量以 last success target_commit 为 base_commit | M2 | synthetic | analysis_runs 生命周期用例 |
| D-020 | §6.7 L1288-1304 | artifact_manifest 完整性边界：schema/稳定ID/节点归属/边矩阵/引用节点/证据存在性/重复/哈希校验；不满足只能保留 staging 或 rejected | M2 | synthetic | manifest 校验拒绝分支用例 |
| D-021 | §9.2 L1645-1649 | 写入校验必填字段/枚举/归属/哈希；Bootstrap、Sync、ingest、publish、confirm 使用 operation_id 幂等；重复调用不产生第二次状态变更 | M2 | protocol | 幂等重放 + 并发幂等用例（test_idempotency*） |
| D-022 | §9.3 L1655 | 长任务恢复从已验证 manifest/staging checkpoint 继续；不完整工件不得提升为可消费快照 | M2 | synthetic | checkpoint 恢复 E2E（test_failure_checkpoint_recovery_e2e） |
| D-023 | §4.1 L153-249 | search_nodes：文本规范化->业务词匹配->semantic_fts 召回->合并去重->回读 node/node_semantic；score=命中词数；match_reasons 标注命中来源；business_context 限定范围 | M3 | real_project | search_nodes 合同测试 + blackbox 用例 |
| D-024 | §4.1 L129-130 | get_nodes 批量读取节点/payload/node_semantic/业务词/证据引用；get_edges 按 ID/起终点/关系类型读取边 | M3 | protocol | 读 Tool 合同用例 |
| D-025 | §4.1 L131 + L251-313 | traverse_graph 按 traversal_policy（direction/max_depth/allowed_edge_types/stop_node_kinds/max_nodes/max_edges）确定性遍历；policy 属单次查询参数不入 biz_mapping；临时子图默认不落库 | M3 | real_project | 受限遍历参数生效用例 |
| D-026 | §4.1 L309-316 + §9.3 L1653 | 遍历超预算返回已收集结果 + truncated=true + truncation_reason，不静默丢弃分支 | M3 | real_project | 预算截断复现用例 |
| D-027 | §4.1 L132 + L151 | find_paths 在受限边类型/深度/路径数量内查找节点间代码路径，返回有序节点边+证据 | M3 | real_project | 路径查找合同用例 |
| D-028 | §4.1 L133 + L151 | analyze_impact 支持 incoming/outgoing/both 方向分析调用方、数据依赖和影响范围 | M3 | real_project | 三方向影响分析用例 |
| D-029 | §4.1 L134 | evidence_get 按证据 ID/节点 ID/边 ID 批量读取源码位置、版本、哈希和摘要 | M3 | protocol | 证据读取合同用例 |
| D-030 | §4.1 L135 + L139-149 | code_context_get 聚合入口：区分已确认映射引用、临时遍历关系、未确认候选关系；内部调用受约束遍历 | M3 | real_project | 聚合返回三类引用标注用例 |
| D-031 | §4.2 L423-426 + L464-535 | list_scopes/list_domains/list_concepts/list_contexts 只读目录逐层缩小范围；目录 Tool 不直接查代码图 | M4 | protocol | 四级目录查询合同用例 |
| D-032 | §4.2 L427-428 | dict_write 受控 CRUD / dict_read 按层级读取并附映射摘要 | M4 | protocol | dict CRUD 合同用例 |
| D-033 | §4.2 L429 + §6.5 | business_mapping_search 只从 business_fts 召回候选，命中后必须经 business_mapping_get 回读正式映射 | M4 | real_project | 召回->回读链路用例 |
| D-034 | §4.2 L430 + L456 | business_mapping_get 聚合完整 biz_mapping：步骤、节点、边、证据详情、状态、目录信息 | M4 | real_project | 聚合完整性断言 |
| D-035 | §4.2 L431 + L458 | business_mapping_expand 限制最大展开深度/数量，只展开 accepted 映射，返回去重+截断信息，不改原映射不保存遍历规则 | M4 | real_project | 展开限制与幂等用例 |
| D-036 | §4.2 L432 | business_mapping_reverse 按 node_id/edge_id 反查业务映射、步骤、场景和证据 | M4 | real_project | 反查正确性用例 |
| D-037 | §4.2 L433 + L460 | search_paths 是对已确认 biz_mapping.steps[] 的结构化读取，不替代 business_mapping_get，不执行新图遍历 | M4 | real_project | 已确认路径读取用例 |
| D-038 | §4.2 L435 + L462 + §9.2 | confirm 受控状态变更：operation_id/decision/expected_version/evidence_refs/确认主体；CAS 失败返 CAS_VERSION_MISMATCH 不覆盖他人确认 | M4/M6 | real_project | confirm CAS 冲突用例 |
| D-039 | §5.1 L606-614 | 三层业务概念 scope/domain/concept；concept.type 与 document_type 一致（flow/capability/rule/integration） | M4 | protocol | 目录层级与 type 一致性用例 |
| D-040 | §5.2 L616-620 | entry_rules 锚定代码（rule 格式 `{repo}|{path}`；package_starts_with/class_name_equals/method_name_equals）；代码更新后重新匹配而非改概念 | M4/M5 | synthetic | entry 规则匹配与重匹配用例 |
| D-041 | §5.3 L622-624 + 错误码表 | context 消歧：先返回候选 context 列表；未确认多 context 时 CONTEXT_REQUIRED；确认后才允许后续查询 | M4 | real_project | 歧义触发 CONTEXT_REQUIRED 用例 |
| D-042 | §6.4 L734-1188 | biz_mapping 字段四组 + steps[] 数据契约（step_id/order/step_type/depends_on/meaning/node_ids 必填）+ state_changes/data_changes/side_effects/trigger/preconditions 固定结构 + 四类 document_type 约束 + nodes/edges 派生索引由 steps 汇总 | M4 | protocol | biz_mapping 契约测试（test_business_mapping_contract） |
| D-043 | §6.5 L1190-1240 | business_fts 倒排索引由已确认 dict/biz_mapping 生成；不得自行创建概念或推断 context；dict/映射变化时相关项重建或标 stale | M4/M5 | synthetic | 索引生成与 stale 重建用例 |
| D-044 | §6.8 L1306-1318 | stale_events 不可变审计链：Sync 先创建 stale 事件再标记受影响对象；受影响映射重新分析+证据校验+人工确认前不得恢复 accepted | M5 | real_project | stale 事件链与恢复前置条件用例 |
| D-045 | §9.4 L1657-1661 | A/M/D/R 更新标记受影响 node/edge stale=true + reason；node_semantic/semantic_fts/business_fts/biz_mapping 同步 stale；恢复需在新快照重定位对象和证据后再确认 | M5 | real_project | 增量变更 -> stale 传播 E2E（blackbox/stale 系列） |
| D-046 | §9.4 L1659 + §8.4 | 语义变更/接受状态变化/节点失效时必须重建受影响词项 semantic_fts.nodes[]；业务目录或映射变化时重建 business_fts 项 | M5 | synthetic | 索引重建触发用例（g2 propagation matrix） |
| D-047 | §9.5 L1663-1667 | Evaluation 黑盒固定 golden set/快照/tool_version/config_version；输出准确率/召回率/新鲜度/延迟/token 成本；评测不修改被测快照；样本不足报告标记未验证 | M6 | real_project | evaluation runner E2E（blackbox/evaluation_runs） |
| D-048 | §6.9 L1322-1330 | confirmation_audit/query_trace/evaluation_runs 元数据表；审计追踪不反向修改事实内容 | M6 | protocol | 审计记录写入与只读性用例 |
| D-049 | §3.1-3.2 L74-90 | Bootstrap/Sync Skill 控制面编排：只经 MCP tool 调用（ingest/update/detect_conflicts/check_coverage/publish/job_status），不直接写存储不直接操作 Git | M7 | real_project | skill control plane blackbox 用例 |
| D-050 | §3.3 L92-96 | Query Skill 编排：term_plan 两轮召回->expanded_term_plan->traversal_policy 选择->traverse_graph；AI 只能从受限策略模板选择；降级需 degraded 标记 | M3/M7 | real_project | query intent refinement blackbox 用例 |
| D-051 | §3.4-3.5 L98-106 | Mining/Knowledge Generate Skill：Mining 产候选提交人工确认，确认前不作可信映射；Generate 经 MCP 返回内容，落盘归 Admin/CI | M7 | real_project | mining/knowledge_generate blackbox 用例 |
| D-052 | §3.7 L114-118 | Admin Skill：快照列表/切换/清理、stale 重确认、FTS 重建、健康检查、JSON/CSV 导出；不直接写数据库 | M7 | real_project | admin operations blackbox 用例 |
| D-053 | §7 L1332-1346 | 核心运行链路端到端：识别概念别名->候选场景->确认->绑定快照的 document_id/context_id->范围内查询->汇总语义与证据->校验版本哈希->可追溯返回；无法唯一定位时显式歧义 | 全部 | real_project | full E2E（Stage 5） |
| D-054 | §10 L1684 | MVP 完成标准：固定 commit 构建 published 快照；按已确认 context 返回可验证路径；无映射时返回候选性质受限搜索；变更后 stale 结论不默认使用；确认/查询/评测可追溯快照配置证据 | 全部 | real_project | full E2E（Stage 5） |
| D-055 | §9.1 L1643（复检 O-1 新增） | 单快照查询隔离：查询固定一个 execution_context.snapshot_id，禁止跨快照拼接；任务失败/取消/CAS 失败沿用上一 active published 快照 | M2 | synthetic | publish_atomicity + consistency gates 用例显式化 |
| D-056 | §9.3 L1655（复检 O-2 新增） | 错误分类重试策略：临时 Git/存储/模型故障预算内重试并记录 analysis_runs/query_trace；schema/证据/权限/冲突/快照/CAS 错误不得盲目重试 | M2/M6 | synthetic | 重试分类用例（当前 NO TEST FOUND） |
| D-057 | §8.1 L1395（复检 O-3 新增） | Integration payload 敏感配置只存受控配置引用，禁止明文凭据复制 | M1 | protocol | payload 凭据拒绝校验用例（当前实现与测试均缺失） |
| D-058 | §9.1/§9.4 L1641/L1661（复检 O-4 新增） | superseded/rejected 快照只用于追溯，不得静默作为当前结论；旧快照只读 | M2 | synthetic | superseded 快照读取过滤用例 |
| D-059 | §6.9 L1327（复检 O-5 新增） | query_trace 默认不保存完整源码片段 | M6 | protocol | trace 内容字段断言 |
| D-060 | §10 L1680-1682（复检 O-6 新增） | Phase1–3 阶段门禁独立验收，尤其 Phase 3 旧快照继续可读 | M2 | real_project | 增量发布后旧快照可读 E2E |
| D-061 | §4.1 L272 + §10 L1679（复检 O-7 新增） | traverse_graph 临时子图默认不落库的负向持久化断言（补强 D-025） | M3 | real_project | 遍历后存储无新增节点断言 |

## Inventory revision note
- rev2 (2026-08-25): 依据 CV-001 覆盖复检（01-module-review.md, status=passed）新增 D-055..D-061。SPLIT-NEEDED 四条（D-008/D-028/D-040/D-042）保持原 ID，其模块测试计划中必须拆分为独立子用例逐项验收。
- 模糊点 A-1..A-5 与非目标检查 V-1..V-3 结论见 01-module-review.md Findings。A-4（Skill 触发词/建议目录）标记为文档约定，不纳入代码验证分母；A-5（document_id/node_scope 术语漂移）在模块计划中以实现参数 mapping_id/context_id 为准并记录差异。

## Environment and boundaries
- command: `python -m pytest <args>`（cwd=`E:\AiDoc\project\code-context-storage-mcp`；超时建议 600s/套件）
- External dependencies: 无网络外部依赖（fastmcp 以 in-memory client 运行；push 外部目标 GitLab/飞书/RAGFlow 在 MVP 中为协议级模拟，属 protocol 证据）
- Credentials source: 无（仓库内无密钥；Integration payload 规范要求只存配置引用）
- Synthetic fixture policy: `tests/fixtures/phase_0_4_fixture.py`、`tests/fixtures/sync_publish_fixture.py` 提供合成 fixture；synthetic 证据仅证明协议/状态机行为，不作为真实项目 E2E 证据
- Known blockers and unblock conditions: 无已知 blocker。注意工作区非 clean（见 identity），验证前子 agent 必须先记录基线测试结果，避免把既有脏状态误判为验证引入。

# Dependency Graph

`status`: complete
- 前置: 00-design-inventory.md (rev2, D-001..D-061)、01-module-review.md (passed)
- 约束: 最大并发 = 1。任何时刻只有一个子 agent 运行；后继模块在前置模块达到 `passed` 或 `complete` 前不得启动。

## 模块依赖与拓扑

```text
M1 协议与数据契约 ──┬──> M2 存储与发布控制面 ──┬──> M3 代码图查询 Tool ──┐
                    │                          │                        ├──> M5 增量更新与 stale ──┐
                    │                          └──> M4 业务目录与映射 ──┤                          ├──> 全量 E2E (Stage 5)
                    └──────────────────────────────> M6 评测审计门禁 ───┴──────────────────────────┤
                                                   (依赖 M1; M4/M5 的 confirm/stale 输入)          │
                                                   M7 Skill 控制面 <── 依赖 M2..M6 的 tool 面 ─────┘
```

## 模块条目

| Module | 设计 ID | 前置模块 | 前置理由 | 完成门槛（gate） | 主要测试资产 |
|---|---|---|---|---|---|
| M1 协议与数据契约 | D-001..D-010, D-057 | 无 | 提供全部 schema/错误码/信封基元，其余模块的断言都引用其契约 | phase acceptance fixture + schema/错误码用例全绿；D-057 凭据拒绝或显式 blocked 记录 | tests/test_snapshot_schema.py, test_entities.py, test_protocol.py, test_error_contract.py, test_execution_context.py, test_phase_acceptance_fixture.py |
| M2 存储与发布控制面 | D-011..D-022, D-055, D-056, D-058, D-060 | M1 | 发布校验复用 M1 的 manifest/schema/错误码 | ingest->publish CAS、幂等、checkpoint 恢复、superseded 只读全绿 | test_publish_cas.py, test_idempotency*.py, blackbox/test_publish_*.py, test_failure_checkpoint_recovery_e2e.py 等 |
| M3 代码图查询 Tool | D-023..D-030, D-061, D-050(编排部分) | M2 | 查询只能读 published 快照（M2 提供 active 指针） | search_nodes/traverse/find_paths/analyze_impact/code_context_get 合同+blackbox 全绿；截断与不落库负向断言通过 | test_query_analysis_tools.py, test_graph_context_contract.py, blackbox/test_mcp_code_tools_contract_e2e.py 等 |
| M4 业务目录与映射 | D-031..D-043, D-040(schema 部分) | M3 | business_mapping 聚合引用 node/edge 事实，需 M3 的读路径先验证 | 目录四级导航、映射 CRUD/CAS、消歧 CONTEXT_REQUIRED、business_fts 召回全绿；SPLIT 子项（trigger 结构/related_mappings/document_type 四类）逐项有结论 | test_business_*_contract.py, blackbox/test_business_catalog_mapping_e2e.py 等 |
| M5 增量更新与 stale | D-044..D-046, D-040(重匹配部分) | M4 | stale 影响对象含 biz_mapping/business_fts，需 M4 先建立映射语义 | A/M/D/R -> stale_events -> 对象标记 -> FTS 重建 -> 恢复确认链全绿；entry_rules 重匹配子项补测 | test_sync_*.py, blackbox/test_sync_stale_e2e.py, test_incremental_stale_recovery_e2e.py, g2 系列 |
| M6 评测审计门禁 | D-038(confirm CAS 部分), D-047..D-049(评测部分), D-059 | M1（M4/M5 的 confirm 与 stale 作为输入数据） | evaluation 黑盒调用 search/query/confirm；audit 记录 confirm 行为 | golden set 固定、五指标计算、trace 不含完整源码片段、confirm CAS 用例全绿 | test_evaluation_*.py, blackbox/test_evaluation_runs_e2e.py, test_query_trace_readback_e2e.py |
| M7 Skill 控制面与 Admin | D-018, D-049, D-051, D-052 | M2..M6 | 七个 Skill 控制面只经 MCP tool 编排，需底层 tool 面全部可用 | skill bootstrap/sync/mining/knowledge/admin blackbox 全绿；push 协议级模拟通过 | blackbox/test_skill_*.py, test_admin_operations_e2e.py, test_mining_e2e.py, test_knowledge_*.py |

环依赖: 无。M6 名义上消费 M4/M5 数据，但其黑盒用例自带 fixture 构建输入，执行顺序上排在 M5 后仅为降低 fixture 重复构建风险，非硬依赖。

## 并行候选记录（仍按串行执行）
- {M3, M4} 在 M2 通过后理论上可并行——但本流程强制串行：先 M3 后 M4。
- {M6} 可与 M5 并行——同样强制串行。

## 串行调度表

| 序 | Agent 任务 | 类型 | 前置 handoff |
|---|---|---|---|
| 1 | M1 writing-plans -> executing-plans | plan+execute | 02-dependency-graph.md |
| 2 | M2 同上 | plan+execute | modules/M1/execution-handoff.md=passed |
| 3 | M3 同上 | plan+execute | modules/M2/execution-handoff.md=passed |
| 4 | M4 同上 | plan+execute | modules/M3/execution-handoff.md=passed |
| 5 | M5 同上 | plan+execute | modules/M4/execution-handoff.md=passed |
| 6 | M6 同上 | plan+execute | modules/M5/execution-handoff.md=passed |
| 7 | M7 同上 | plan+execute | modules/M6/execution-handoff.md=passed |
| 8 | Full E2E inventory + per-case 执行 | execute | modules/M7/execution-handoff.md=passed |

## 失败影响传播
- M1 失败 -> 全部后继 blocked（schema 是共同根）。
- M2 失败 -> M3..M7、E2E blocked。
- M3/M4 失败 -> M5 blocked；M6 若仅涉 confirm CAS 也受影响。
- 任一模块失败必须走逐 case 修复循环（writing-plans -> executing-plans -> retest），不允许带病放行。

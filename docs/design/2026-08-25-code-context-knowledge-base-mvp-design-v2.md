# 技术方案 - 代码上下文知识库 MVP（实现对齐版）

> **基于需求**：由旧设计、已实现代码、迁移脚本与测试反向归纳；该文是后续实现的设计基线，不覆盖 [旧设计](2026-08-20-code-context-knowledge-base-mvp-design.md)。
> **设计日期**：2026-08-25
> **迭代**：MVP-v2
> **涉及工程**：`code-context-storage-mcp`
> **外域依赖**：本地 Git 工作区、SQLite、FastMCP stdio；可选外部知识发布目标。

## 1. 时间轴

| 阶段 | 产物/结论 | 负责人 |
|---|---|---|
| 已完成 | SQLite schema、FastMCP tools、单元/黑盒测试 | 项目实现 |
| 本次 | 设计文档按 UC/SUB 重构，并标明实现与规划边界 | 设计维护者 |
| 后续 | 对目标仓库做真实规模、性能与权限验收 | 项目团队 |

## 2. 背景

外部 AI 需要把自然语言问题定位到固定 Git revision 中可验证的代码节点、调用边和证据。全仓实时扫描成本高，关键词检索又无法消除同名业务场景歧义。MVP 因而预构建版本化代码图和业务映射，经 MCP 提供受控读写、查询、同步和发布能力。

范围是单仓库、固定源代码版本的本地知识库：保存代码事实、语义、证据、业务目录/映射与快照；对外仅开放 FastMCP stdio 工具。代码生成、代码执行、跨仓统一图谱、未经人工确认即作为事实的 AI 业务建模、运行时观测写入静态图均不在范围内。

## 3. 需求文档

- **需求来源**：[`README.md`](../../README.md)、[旧设计](2026-08-20-code-context-knowledge-base-mvp-design.md)、`docs/2026-08-20-code-context-knowledge-base-mvp-modules/`、`migrations/`、`src/` 与 `tests/`。
- **输入说明**：仓库没有独立 PRD 和 `code-mapping.md`。本次经授权从实现反向建立设计；以下“实现状态”均以源码和测试为证据，不把旧文档中无法验证的陈述视为已实现。

## 4. 相关人员

| 职责描述 | 人员职责 | 负责人 |
|---|---|---|
| 产品/知识范围 | 确认业务术语、场景和人工确认策略 | 待指定 |
| MCP 服务 | FastMCP、协议和路由 | 后端开发 |
| 存储与同步 | SQLite schema、快照、stale 恢复 | 后端开发 |
| 验证 | 单元、契约、真实 stdio 黑盒测试 | 测试验证 |

## 5. 术语定义

| 术语定义 | 术语解释 |
|---|---|
| `repository_id` / `target_commit` | 请求和数据隔离的仓库与源码版本边界 |
| 快照 | 同一提交的一组代码事实；状态为 `staging`、`published`、`superseded` 或 `rejected` |
| 代码事实 | `node`、`edge`、`node_semantic` 与 `evidence` 的版本化记录 |
| 业务映射 | `scope/domain/concept/context` 到代码节点、边和步骤的证据化关联 |
| stale | 受源码或依赖变更影响、不得作为默认可信结论的记录状态 |
| `operation_id` | 写入、同步、查询或发布的幂等操作标识 |

## 6. 需求分析

### 6.1 目标

1. 为固定仓库和提交构建、保存并原子发布可查询的代码知识快照。
2. 用已接受的业务 context/mapping 优先定位代码；无可信映射时返回显式候选或受预算约束的结构检索结果。
3. 所有查询响应绑定快照、源版本、配置/工具版本和追踪信息；所有写入可验证、可幂等、可恢复。
4. 源码增量变化必须传播为 stale，不能静默复用失效映射或证据。

### 6.2 业务流程

```plantuml
@startuml
actor "Skill / 外部 AI" as Client
participant "MCP 服务" as MCP
participant "业务服务" as Service
database "SQLite" as DB
Client -> MCP: ingest/update 或 query
MCP -> Service: 校验协议与上下文
Service -> DB: staging 写入或 published 快照读取
Service --> MCP: 带 execution_context 的结果
MCP --> Client: 结构化成功或错误 envelope
@enduml
```

### 6.3 关键用例

| 编号 | 用例名称 | 参与者 | 触发条件 | 业务目标 |
|---|---|---|---|---|
| UC-00 | 协议与路由 | MCP client | 调用任意 tool | 获得一致 envelope 与错误语义 |
| UC-01 | 导入代码事实 | Bootstrap Skill | 初次构建 | 建立 staging 代码快照 |
| UC-02 | 图检索 | Query Skill | 已知关键词或种子节点 | 返回版本绑定节点/边/证据 |
| UC-03 | 管理业务目录 | Mining Skill/人工 | 发现或维护概念 | 保存候选业务目录与 context |
| UC-04 | 维护业务映射 | 人工确认 | 候选映射待决 | 建立可追溯 accepted mapping |
| UC-05 | 发布快照 | Bootstrap Skill | 工件、冲突、覆盖率通过 | 原子切换 published 快照 |
| UC-06 | 增量同步 | Sync Skill | A/M/D/R 变更 | 建立新快照并传播 stale |
| UC-07 | 自然语言编排查询 | Query Skill | 输入业务问题 | 映射优先、图检索兜底 |
| UC-08 | Skill 控制平面 | 外部 AI | 触发已注册 Skill | 观察版本化事件与状态 |
| UC-09 | 证据校验与发布 | 管理者 | 请求校验/推送 | 验证证据并受控外发 |
| UC-10 | 知识草稿 | Knowledge Skill | accepted mapping 已存在 | 生成可审核知识草稿 |
| UC-11 | 离线评测 | Evaluation Skill | golden set 已固定 | 记录质量门禁结果 |
| UC-12 | 管理与可观测性 | 管理者 | 查看运行/快照 | 诊断状态但不绕过边界 |
| UC-13 | 失败恢复 | 操作发起者 | 失败、取消或 CAS 冲突 | 保持旧 published 快照可读 |

## 7. 系统设计

### 7.0 跨 SUB 契约

所有公开 tool 经 `fastmcp_server.py -> router.py -> handlers/services -> store.py` 调用。读请求必须提供或解析为同一 `repository_id`、`target_commit`、`snapshot_id` 上下文；写请求以 `operation_id`/`idempotency_key` 去重。`mcp.v2` 请求和成功响应携带 `request_id`、schema/tool version 与执行上下文；失败使用结构化错误码，禁止以空成功响应隐藏异常。

### 7.1 UC-00（SUB-00）：MCP 协议与路由

#### 7.1.1 服务交互时序图

```plantuml
@startuml
actor Client
participant FastMCP
participant ToolRouter
participant Handler
Client -> FastMCP: tool(arguments, request_id, schema_version)
FastMCP -> FastMCP: 校验 mcp.v2 元数据
FastMCP -> ToolRouter: dispatch(name, arguments)
ToolRouter -> Handler: handle(arguments)
Handler --> ToolRouter: payload / DomainError
ToolRouter --> FastMCP: result
FastMCP --> Client: success/error envelope
@enduml
```

#### 7.1.2 接口定义

`tools/list` 是唯一的运行时能力清单；`tool_definitions.py` 提供输入 schema。兼容别名仅路由到 canonical handler。必填公共上下文由 tool 区分：代码事实和同步写入使用 `context.repository_id/target_commit`，查询工具使用顶层版本参数。

#### 7.1.3 实现方案

`fastmcp_server.py` 注册 definitions，验证 `request_id`、`schema_version` 和 `tool_version`；`router.py` 将 tool 分派至 `CodeFactsHandler`、`BusinessRecordsHandler`、`GraphReadsHandler` 或 `SyncService`。未知 tool、版本不支持、上下文不匹配必须返回错误，非目标是暴露 SQLite 或允许客户端绕过 handler。

### 7.2 UC-01（SUB-01）：代码事实导入

#### 7.2.1 服务交互时序图

```plantuml
@startuml
actor Bootstrap
participant MCP
participant SyncService
participant Scanner
database SQLite
Bootstrap -> MCP: ingest(context, operation_id, repository_path, scope)
MCP -> SyncService: ingest
SyncService -> Scanner: 扫描文件并生成工件
SyncService -> SQLite: 创建 run、manifest、staging snapshot
SyncService --> MCP: run_id, manifest_id, staging snapshot_id
@enduml
```

#### 7.2.2 接口定义

`ingest` 必填 `context.repository_id`、`operation_id`、`repository_path`、`scope`、`config_version`；目标提交未显式指定时由仓库状态解析。代码事实批量接口包括 `code_facts_validate/commit`、`edge_validate/batch_upsert` 和 `node_semantic_validate/batch_upsert`，均校验仓库、版本、证据和幂等键。

#### 7.2.3 实现方案

`SyncService.ingest` 创建 `analysis_runs`、工件 manifest 和 staging snapshot；解析器产生的结构性业务映射初始为 `candidate`，`confidence=0`，不得作为可信结论。节点、边、语义、证据校验规则位于 `validators.py`。非目标是以解析器推断直接替代人工确认。

### 7.3 UC-02（SUB-02）：版本化图检索

#### 7.3.1 服务交互时序图

```plantuml
@startuml
actor QuerySkill
participant MCP
participant GraphReadsHandler
database SQLite
QuerySkill -> MCP: search_nodes / traverse_graph
MCP -> GraphReadsHandler: resolve published execution context
GraphReadsHandler -> SQLite: 读取同一 snapshot 的 node/edge/evidence
GraphReadsHandler --> MCP: items, truncated/degraded, execution_context
@enduml
```

#### 7.3.2 接口定义

`search_nodes` 以 `repository_id`、`target_commit` 和 terms/query_text 查询；`traverse_graph`、`find_paths`、`analyze_impact`、`code_context_get` 接收种子节点和 traversal policy。深度上限 10，节点/边预算分别不超过 1000/2000；`snapshot_id` 可显式指定，历史快照不得回退 active。

#### 7.3.3 实现方案

`GraphReadsHandler` 与 `QueryService` 先解析 published snapshot，再调用 `Store.search_nodes/query_edges/traverse`。超预算返回已收集结果并设置 `truncated` 与原因；供应者或语义扩展不可用时设置 `degraded` 与原因。非目标是查询期间补图、跨快照拼接或把空结果伪装成降级。

### 7.4 UC-03（SUB-03）：业务目录与上下文

#### 7.4.1 服务交互时序图

```plantuml
@startuml
actor MiningSkill
participant MCP
participant BusinessRecordsHandler
database SQLite
MiningSkill -> MCP: directory/context batch upsert
MCP -> BusinessRecordsHandler: 校验候选及 evidence_refs
BusinessRecordsHandler -> SQLite: 保存 scope/domain/concept/context
BusinessRecordsHandler --> MCP: 版本化候选记录
@enduml
```

#### 7.4.2 接口定义

写入使用 `business_directory_batch_upsert`、`business_contexts_batch_upsert` 或 `dict_write`；读取使用 `business_directory_get`、`business_context_list`、`list_scopes/domains/concepts/contexts`。目录记录必须有来源、证据、状态和项目版本，候选默认 `candidate`。

#### 7.4.3 实现方案

存储使用 `dict_scopes`、`dict_domains`、`dict_concepts` 与 context 记录，层级为 `scope -> domain -> concept -> context`。`validators.py` 要求 AI 推断记录带 `ai_inferred`、`candidate` 和有效证据。非目标是由任意自然语言直接写入 accepted 目录。

### 7.5 UC-04（SUB-04）：业务映射与人工确认

#### 7.5.1 服务交互时序图

```plantuml
@startuml
actor Reviewer
participant MCP
participant BusinessRecordsHandler
database SQLite
Reviewer -> MCP: business_mapping_confirm(expected_version, evidence_refs)
MCP -> BusinessRecordsHandler: 校验状态、证据、CAS
BusinessRecordsHandler -> SQLite: 更新 mapping 与 audit
BusinessRecordsHandler --> MCP: accepted/rejected/stale mapping
@enduml
```

#### 7.5.2 接口定义

`business_mappings_validate/batch_upsert` 保存候选，`business_mapping_search/get/expand/reverse/list` 查询，`business_mapping_confirm` 或 `confirm` 以 `mapping_id`、`expected_version`、`status`、`actor`、`evidence_refs` 确认。`search_paths(context_id)` 仅默认读取 `accepted` 映射。

#### 7.5.3 实现方案

映射包括 scope/domain/concept/context、触发条件、前置条件、步骤、状态/数据/副作用、节点、边和 evidence refs；`Store` 维护确认审计。CAS 失败返回可重试 `CAS_VERSION_MISMATCH`，确认状态只能依赖当前快照中有效证据。非目标是将 candidate 纳入默认业务结论。

### 7.6 UC-05（SUB-05）：快照发布

#### 7.6.1 服务交互时序图

```plantuml
@startuml
actor Bootstrap
participant MCP
participant SyncService
database SQLite
Bootstrap -> MCP: detect_conflicts/check_coverage
MCP -> SyncService: 执行发布前门禁
Bootstrap -> MCP: publish(operation_id, run_id, manifest_id, expected_parent_snapshot_id)
MCP -> SyncService: publish
SyncService -> SQLite: CAS: staging -> published; previous -> superseded
SyncService --> MCP: published snapshot 或结构化拒绝
@enduml
```

#### 7.6.2 接口定义

`detect_conflicts`、`check_coverage` 和 `publish` 均使用 operation context；`publish` 额外需要 `run_id`、`manifest_id` 和可选 `expected_parent_snapshot_id`。`snapshot_catalog` 支持按 `staging/published/superseded/rejected` 分页读取。

#### 7.6.3 实现方案

`Store.publish_snapshot_cas` 与 `publish_snapshot` 执行事务内状态切换。只允许 `None -> staging -> published|rejected` 和 `published -> superseded`，错误父快照不得改变 active。非目标是发布半成品、无 manifest 发布或直接覆盖历史快照。

### 7.7 UC-06（SUB-06）：增量同步与 stale 传播

#### 7.7.1 服务交互时序图

```plantuml
@startuml
actor SyncSkill
participant MCP
participant SyncService
database SQLite
SyncSkill -> MCP: update(A/M/D/R changes)
MCP -> SyncService: 归一化变更和影响闭包
SyncService -> SQLite: 记录 stale_events、标记受影响对象 stale
SyncService --> MCP: staging run 与影响结果
@enduml
```

#### 7.7.2 接口定义

`update` 必填基线提交、目标提交、changes、scope、config version 和 operation id。`stale_event`、`stale_event_read` 查询传播结果，`job/job_cancel/job_resume/status` 用于检查点恢复与状态读取。

#### 7.7.3 实现方案

`SyncService.impact_closure` 对 A/M/D/R 文件变更收集节点、边、语义、倒排索引和业务映射影响集，写入 `stale_events`；恢复需在新快照重新定位并以 `confirm_recovery` 关联替换证据。失败、取消和发布失败都保持旧 published 快照可读。非目标是清除 stale 标记后即宣称恢复。

### 7.8 UC-07（SUB-07）：查询编排与追踪

#### 7.8.1 服务交互时序图

```plantuml
@startuml
actor QuerySkill
participant MCP
participant QueryAnalysis
participant GraphService
database SQLite
QuerySkill -> MCP: query(snapshot_id, source_revision, query)
MCP -> QueryAnalysis: 解析意图与 context
QueryAnalysis -> SQLite: accepted mapping 优先
QueryAnalysis -> GraphService: 无映射时受限检索
GraphService -> SQLite: 写 query trace
MCP --> QuerySkill: 结果、候选性质、trace_id
@enduml
```

#### 7.8.2 接口定义

`query` 必填 `operation_id`、`repository_id`、`snapshot_id`、`source_revision` 和 query；可选 `context_id`、`mapping_id` 和 options。`query_trace_read(query_trace_id)` 回读有序追踪，且拒绝仓库或快照不匹配。

#### 7.8.3 实现方案

查询先读取 accepted business mapping；没有可信映射时做两轮术语/语义候选召回和预算受限图遍历。响应始终包含 execution context；候选、截断、降级须显式字段表达。非目标是自动补写目录/映射，或将候选检索表述为业务事实。

### 7.9 UC-08（SUB-08）：Skill 控制平面

#### 7.9.1 服务交互时序图

```plantuml
@startuml
actor ExternalAI
participant MCP
participant SkillRunner
participant SyncService
ExternalAI -> MCP: skill_trigger(name, payload, operation_id)
MCP -> SkillRunner: 解析已注册 skill
SkillRunner -> SyncService: 调用公开 ingest/update/query 边界
SkillRunner --> MCP: 顺序事件与版本信息
@enduml
```

#### 7.9.2 接口定义

`skill_trigger`、`skill_status`、`skill_events` 面向运行时 registry 中注册的 skill。事件必须可按 operation 查询，含 skill/version/phase；不可用 skill 返回显式分类错误。

#### 7.9.3 实现方案

`SkillRunnerService` 根据 `docs/skills/runtime-registry.yaml` 路由 Bootstrap、Sync、Query 等控制流，并仅调用公开工具边界。非目标是 Skill 直接访问数据库、跨路由冒充其他 Skill 或吞掉配置缺失。

### 7.10 UC-09（SUB-09）：证据验证与受控外发

#### 7.10.1 服务交互时序图

```plantuml
@startuml
actor Operator
participant MCP
participant CodeFactsHandler
participant PublicationService
database SQLite
Operator -> MCP: evidence_verify
MCP -> CodeFactsHandler: 校验位置、revision、hash
Operator -> MCP: push(dry_run/permission_scope)
MCP -> PublicationService: 受控投递
PublicationService --> MCP: retryable 状态与外部请求标识
@enduml
```

#### 7.10.2 接口定义

`evidence_verify` 以 context、evidence id/范围/hash 校验当前证据；`push` 必填仓库、快照、源版本、目标、operation id 和 `dry_run`，实际投递还要求 actor 与 permission scope。

#### 7.10.3 实现方案

证据包含相对路径、行范围、source revision、snippet hash 和提取器；推送记录 `publication_run`，可重试错误由 publication adapter 返回。非目标是未经授权的真实外发或把敏感凭证写入 payload/log。

### 7.11 UC-10（SUB-10）：知识草稿生成与审核

#### 7.11.1 服务交互时序图

```plantuml
@startuml
actor KnowledgeSkill
participant MCP
participant Module07Service
database SQLite
KnowledgeSkill -> MCP: knowledge_generate(mapping_ids)
MCP -> Module07Service: 校验 accepted mapping/snapshot
Module07Service -> SQLite: 保存 draft
KnowledgeSkill -> MCP: knowledge_confirm/reject
MCP --> KnowledgeSkill: 审核与审计结果
@enduml
```

#### 7.11.2 接口定义

`knowledge_generate` 需要仓库、快照、源版本、mapping ids 和 operation id；`knowledge_confirm/reject` 需要 knowledge id、actor、operation id，确认还需权限和证据。`knowledge_command_status` 暴露受配置约束的命令可用性。

#### 7.11.3 实现方案

只允许从 accepted 且版本一致的 mapping 生成 draft，审核操作幂等并记录 actor/evidence。外部生成命令需要显式安全配置，shell 语法被拒绝。非目标是生成后自动发布为事实或绕过映射审计。

### 7.12 UC-11（SUB-11）：评测与发布门禁

#### 7.12.1 服务交互时序图

```plantuml
@startuml
actor EvaluationSkill
participant MCP
participant EvaluationRunner
database SQLite
EvaluationSkill -> MCP: evaluation_golden_set / evaluation_run
MCP -> EvaluationRunner: 固定 snapshot、版本和阈值
EvaluationRunner -> SQLite: 保存 metrics、失败样本与结果
EvaluationRunner --> MCP: passed/failed/invalid
@enduml
```

#### 7.12.2 接口定义

`evaluation_golden_set` 注册用例，`evaluation_run` 必填 repository、snapshot、source revision、golden set/version、thresholds、tool/config version、operation id；`evaluation_get` 回读结果。

#### 7.12.3 实现方案

`evaluation.runner` 固定目标提交并计算准确率、召回率、新鲜度、延迟、token 成本等指标；未提供有效响应或阈值不通过即为失败，不得用空数据宣称达标。非目标是评测期间修改被测快照。

### 7.13 UC-12（SUB-12）：管理与可观测性

#### 7.13.1 服务交互时序图

```plantuml
@startuml
actor Admin
participant MCP
participant AdminBoundary
database SQLite
Admin -> MCP: snapshot_catalog / health / export
MCP -> AdminBoundary: 检查实现状态与权限
AdminBoundary -> SQLite: 只读状态或受限操作
AdminBoundary --> MCP: 已实现结果或 UNSUPPORTED
@enduml
```

#### 7.13.2 接口定义

快照与 stale 读取已形成公开工具；`health`、`export`、`snapshot_switch`、`snapshot_cleanup`、`index_rebuild` 等以运行时 tool catalog 为准，未完成能力必须返回 `UNSUPPORTED`，不得伪装为成功。

#### 7.13.3 实现方案

`admin_boundary.py` 提供统一未支持结果；可观测性来自 snapshot catalog、analysis run、query trace、stale event、confirmation audit 和 evaluation run。非目标是管理员绕过 published-only 查询约束或直接操作 SQLite。

### 7.14 UC-13（SUB-13）：失败、取消与 CAS 恢复

#### 7.14.1 服务交互时序图

```plantuml
@startuml
actor Operator
participant MCP
participant SyncService
database SQLite
Operator -> MCP: job_cancel/job_resume 或重放 operation_id
MCP -> SyncService: 读取 checkpoint / 幂等记录
SyncService -> SQLite: 更新 run，不改 active published snapshot
SyncService --> MCP: resumed/cancelled/failed 或 replay result
@enduml
```

#### 7.14.2 接口定义

`job`、`status`、`job_cancel`、`job_resume` 以 operation/run context 查询或改变执行状态；所有重放必须保持请求 payload 一致，否则返回冲突。发布和确认的版本冲突是可分类错误，而非盲目重试信号。

#### 7.14.3 实现方案

`analysis_runs` 保存 checkpoint，`sync_operations` 保存幂等状态。可重试的暂时性 Git/存储/模型故障在预算内重试；schema、权限、证据、快照、CAS 冲突需要调用方回读并决定。非目标是失败后将 staging 提升为 published 或删除最后可恢复快照。

## 8. 数据存储设计

### 8.1 存储架构

SQLite 是唯一持久化底座。核心表来自 `migrations/001_initial.sql` 至 `013_semantic_index_snapshot_key.sql`：代码图表 `node/edge/evidence/node_semantic/semantic_fts`，业务表 `dict_*`、`biz_mapping/business_fts`，控制面表 `analysis_runs/snapshot_catalog/artifact_manifest/stale_events`，以及审计、追踪、评测和发布表。每一条可查询事实都绑定仓库、版本和快照。

### 8.2 MySQL

不适用。MVP 实现使用 SQLite；不得把本节解读为允许不带迁移的其他关系库替换。

### 8.3 核心数据约束

- `node`、`edge`、`node_semantic` 和 `evidence` 必须具有 repository/source revision、状态和证据引用；`edge` 受允许关系矩阵约束。
- `biz_mapping` 必须具备目录层级、context、步骤、节点、边、触发、变更和 `evidence_refs`；`stale` 必填失效原因。
- `snapshot_catalog` 使用 `staging -> published -> superseded` 或 `staging -> rejected` 状态机；published 查询不可混用其他快照。
- `analysis_runs` 的状态为 `pending/running/completed/failed/cancelled`，完成不等于发布。

## 9. 中间件设计

### 9.1 缓存（Redis）

无。查询一致性由 SQLite 快照边界保证；引入缓存前必须定义 key、TTL、失效传播和快照版本隔离。

### 9.2 消息队列

无。MVP 的 ingest/update/job 在本地进程内同步编排；若后续异步化，消息必须带 operation id、repository、target commit、snapshot 与幂等语义。

## 10. 数据安全设计

| 业务场景 | 字段/接口 | 存储加密 | 敏感日志脱敏 |
|---|---|---|---|
| MCP 调用 | `target`、配置、外部请求 | 本地数据库由部署环境保护 | 过滤 key/secret/token/credential/password 类字段 |
| 代码证据 | path、snippet、hash | 不额外加密；受工作区权限保护 | 默认不回传完整片段，按 `include_snippet` 控制 |
| 外部发布 | `push` target、actor、permission scope | 凭证不得进入 SQLite payload | 仅记录外部 request id 和分类错误 |

## 11. 资损防控设计

| 资损用例 | 资损场景 | 防控设计 |
|---|---|---|
| 错误发布 | 错父快照覆盖 active | expected parent snapshot CAS；失败不改变 active |
| 失效结论复用 | 源码变化后仍返回旧 mapping | stale 传播、默认排除 stale、恢复需新证据 |
| 重放写入 | 客户端重试产生重复对象 | operation id/idempotency key 与 payload 冲突检查 |
| 未授权外发 | push 导致数据泄露 | dry run、actor/permission scope 与结构化拒绝 |

## 12. 稳定性设计

### 12.1 技术风险

| 用例 | 入口 QPS | 下游依赖 | 强弱依赖 | 业务风险 |
|---|---:|---|---|---|
| 构建/同步 | 待真实仓库评估 | Git、SQLite、解析器 | 强依赖 | 不完整工件或版本不一致 |
| 查询 | 待真实仓库评估 | SQLite、可选语义提供者 | SQLite 强、语义弱 | 大图遍历超预算或降级 |
| 发布 | 低频 | SQLite CAS | 强依赖 | 快照错误切换 |

### 12.2 性能测试

目前无真实目标仓库的性能承诺。性能验收应在固定仓库规模、提交、查询集和预算下测量 ingest/update 时间、SQLite 大小、查询延迟、截断率和内存；不得从 unit fixture 推导生产指标。

### 12.3 兼容性

公开 tool schema 通过 `schema_version/tool_version` 协商；兼容别名只做路由。数据库升级必须按 migration 顺序执行；历史查询必须显式 snapshot，禁止静默回退 active。

### 12.4 发布三板斧

**可灰度**：以 repository、scope、config version 和 staging snapshot 逐步启用。

**可监控**：观测 analysis run、manifest、coverage/conflict、snapshot catalog、query trace、stale event、confirmation audit、evaluation run。

**可回滚**：发布 CAS 失败、工件失败或取消时继续读取前一个 published 快照；被 superseded/rejected 的历史不可作为默认结果。

## 附录：非功能需求设计

### 幂等性

写入、同步、发布、确认和生成操作使用 `operation_id` 或 `idempotency_key`。同 ID 同 payload 返回重放结果；同 ID 异 payload 返回冲突，不产生第二次状态变更。

### 容错恢复

`analysis_runs` 记录 checkpoint。临时失败可在操作预算内恢复；失败、取消和发布 CAS 失败均不得污染当前 active published 快照。

### 事务边界

批量事实写入、发布状态转换和确认 CAS 在 Store 的 SQLite 事务内完成。跨外部发布没有分布式事务，以请求幂等、状态持久化和可重试分类处理。

### 并发控制

发布、业务确认和恢复使用 `expected_parent_snapshot_id` 或 `expected_version`；冲突返回 `CAS_VERSION_MISMATCH`/`CAS_CONFLICT`，调用方回读后决定。

### 限流

MVP 未实现服务端限流。图查询以 depth、node budget、edge budget、max paths 形成资源边界；线上多租户化前必须补充认证、配额与限流。

### 超时处理

stdio 调用和外部命令应由调用方/配置提供超时；查询预算耗尽返回截断，不可将超时结果当完整路径。

### 失败重试

仅对明确 retryable 的暂时性故障重试。schema、权限、证据、快照上下文和 CAS 错误必须停止并返回结构化原因。

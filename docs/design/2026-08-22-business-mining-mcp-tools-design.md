# 技术方案：Business Mining Storage MCP Tools

> 设计日期：2026-08-22  
> 状态：已实现，待评审  
> 范围：仅定义 Business Mining Skill 使用的 Storage MCP 工具及其 SQLite 持久化边界。
> 实现基线：`E:\AiDoc\project\code-context-storage-mcp` 的 `master` 分支；业务迁移见 `migrations/002_business_mining.sql`。

## 1. 概览

### 1.1 目标

Business Mining 需要在固定的 `repository_id + target_commit` 范围内，读取 Code Mining 已持久化的代码事实，并将 AI 推断出的业务目录、业务上下文、业务映射和覆盖率报告以可校验、可恢复、可幂等重放的方式写入存储层。

本设计的目标是提供一组**面向存储对象和确定性校验**的 MCP 工具，使 Skill 无须也不得直接访问 SQLite：

1. 读取同一源码版本的 Node、Edge、Node Semantic 和 Evidence 子图；
2. 校验业务候选和业务映射对物理事实的引用；
3. 原子写入 Scope、Domain、Concept、Context、Mapping、Mapping Step 与 Coverage；
4. 保证任一写入可使用 `idempotency_key` 安全重放；
5. 将版本不一致、证据缺失、目录引用缺失和映射结构错误阻断在存储边界。

### 1.2 范围边界

**在范围内**：9 个 MCP 工具、7 张业务表、版本隔离、引用校验、事务、幂等和业务记录查询所需的物理图读取。

**不在范围内**：

- MCP 不调度子 Agent，不拆 Module 或 Task，不创建或更新 Manifest；
- MCP 不读取 Git 源码，不执行 `git show`，不写入过程日志和中间文档；
- MCP 不创建 Code Mining 负责的 `node`、`edge`、`evidence`，也不改写 `node.payload`；
- MCP 不批准 `candidate` 业务结论，不生成 `accepted` 业务结论；
- MVP 不创建 `business_fts`；
- 源码是否真的通过不可变 Git 快照读取，属于 Business Mining 本地工件校验，不由 MCP 伪造证明。

### 1.3 设计决策

采用“**读取工具 + 校验工具 + 批量事务写入工具**”的细粒度 MCP 契约。Skill 先生成可审计的 JSON 工件，再调用校验工具，最后调用同样会重复关键校验的写入工具。这样可以在失败后仅重放安全的写入请求，也能单独定位业务分析错误和存储错误。

## 2. 架构

### 2.1 总体结构

```mermaid
flowchart LR
    CM[Code Mining 持久化物理事实] --> G[(SQLite: Node / Edge / Evidence / Node Semantic)]
    BM[Business Mining Skill]
    BM --> P[source-read-plan.json\nsource-investigation/*.json\nprocess-log.md]
    BM --> R[graph_context_get / batch get]
    R --> G
    BM --> V[业务候选或映射校验]
    V --> G
    BM --> W[目录、Context、Mapping、Coverage 写入]
    W --> B[(SQLite: Business Tables)]
    BM --> C[business-coverage.json/.md]
```

Skill 本地工件保存分析过程、源码读取计划和缺口；SQLite 保存可查询、带版本范围的物理事实与业务候选。二者不能互相替代。

### 2.2 关键调用流程

```mermaid
sequenceDiagram
    participant S as Business Mining Skill
    participant M as Storage MCP
    participant D as SQLite

    S->>S: 基于 Module 覆盖边界建立任务和源码读取计划
    S->>M: graph_context_get / node_batch_get / evidence_batch_get
    M->>D: 以 repository_id + target_commit 查询
    D-->>M: 物理事实子图
    M-->>S: Node、Edge、Semantic、Evidence、truncated
    S->>S: 读取固定提交源码，生成调查和业务候选工件
    S->>M: business_candidates_validate
    M->>D: 校验 Evidence 和版本范围
    M-->>S: valid / unresolved
    S->>M: business_directory_batch_upsert
    M->>D: 单事务写 Scope、Domain、Concept
    S->>M: business_contexts_batch_upsert
    M->>D: 校验 Concept 后写 Context
    S->>M: business_mappings_validate
    M->>D: 校验目录、物理引用、步骤与派生索引
    S->>M: business_mappings_batch_upsert
    M->>D: 单事务写 Mapping 并替换其 Steps
    S->>M: business_coverage_record
    M->>D: 写覆盖率 JSON
```

### 2.3 边界与版本原则

- 每次调用必须携带 `repository_id` 与完整 `target_commit`；所有读取和引用校验只在此二元范围内进行。
- Module 是 Business Mining 的任务与覆盖率边界，但不是 MCP 业务目录的层级，也不是业务 Context 的边界。
- `source_read_refs` 在 Mapping Step 写入时必须非空，用于关联 Skill 本地产物；它仅证明存在引用，不能证明 `git show` 实际被执行。
- Business Mining 写入的 AI 结果固定为 `status=candidate`、`source=ai_inferred`。审核工作由后续 Review 能力承担。

## 3. 组件和接口

### 3.1 工具分组

| 分组 | 工具 | 写库 | 责任 |
| --- | --- | --- | --- |
| 物理事实读取 | `graph_context_get`、`node_batch_get`、`evidence_batch_get` | 否 | 在固定版本范围读取分析所需上下文 |
| 候选与映射校验 | `business_candidates_validate`、`business_mappings_validate` | 否 | 预检查引用、版本范围和结构完整性 |
| 业务目录写入 | `business_directory_batch_upsert`、`business_contexts_batch_upsert` | 是 | 持久化 Scope、Domain、Concept、Context |
| 映射与覆盖率写入 | `business_mappings_batch_upsert`、`business_coverage_record` | 是 | 持久化 Mapping/Step 和最终覆盖率 |

所有工具的 `context` 至少包含 `repository_id` 与 `target_commit`。批量写入工具均可接收 `idempotency_key`；同键且同内容重放返回既有结果及 `idempotent_replay=true`，不得重复写入。

### 3.2 物理事实读取工具

#### `graph_context_get`

**责任**：从起始 Node 出发，在固定版本内返回确定性的受预算约束子图，供业务路径、上下游依赖和跨模块影响分析使用。

**输入**：`repository_id`、`target_commit`、`start_node_ids`；可选 `direction`、`depth`、`node_budget`、`edge_budget`、`edge_types` 与 `include`。`include` 可要求附带 `node_semantics` 和 `evidence`。

**输出**：`nodes[]`、`edges[]`、按需返回的 `node_semantics[]`、`evidence[]`，以及 `truncated`。当预算不足时返回已确定的部分结果并令 `truncated=true`，不把截断误报为完整子图。

**服务端流程**：校验版本范围和种子 Node -> 按方向、深度和稳定排序遍历 Edge -> 按预算截断 -> 组装指定附属对象 -> 返回。

**失败条件**：范围字段缺失、种子 Node 不属于该版本、预算非法。未知的单个种子不得被静默改为其他版本的同名 Node。

#### `node_batch_get`

**责任**：按 ID 精确获取 Node，适合补齐子图之外的已知 Node。

**输入**：`repository_id`、`target_commit`、`node_ids[]`。

**输出**：`nodes[]` 与 `missing_node_ids[]`。

**服务端流程**：校验范围 -> 在同一版本批量读取 -> 区分找到与缺失 ID -> 返回，不写库。

#### `evidence_batch_get`

**责任**：按 ID 精确获取证据，以便 Skill 将业务解释锚定到源码或配置事实。

**输入**：`repository_id`、`target_commit`、`evidence_ids[]`。

**输出**：`evidence[]` 与 `missing_evidence_ids[]`。

**服务端流程**：校验范围 -> 批量读取 -> 返回缺失项，不写库。

### 3.3 校验工具

#### `business_candidates_validate`

**责任**：在目录写入前校验 Business Scope、Domain、Concept、Context 候选的版本范围与 `evidence_refs`，但不做持久化。

**输入**：`context` 与候选数组。每条候选需要携带业务标识、名称/摘要、`evidence_refs`、`status=candidate`、`source=ai_inferred`，并具备其所属层级的关联 ID。

**输出**：`valid`、逐候选的校验结果以及 `unresolved`。`unresolved` 需精确列出缺失 Evidence、跨提交引用或层级引用缺口。

**服务端流程**：校验候选版本 -> 批量验证 Evidence 存在且归属当前版本 -> 强制验证 `status=candidate` 和 `source=ai_inferred` -> 汇总错误。该工具不创建业务目录。

#### `business_mappings_validate`

**责任**：在写入前对完整 `biz_mapping` 做深度结构校验。

**输入**：`context` 和 `mappings[]`。每条 Mapping 应包含目录引用、`document_type`、业务内容字段、顶层 `nodes`/`edges`/`evidence_refs`，以及有序 `steps[]`。

**输出**：`valid`、`mapping_ids`、逐 Mapping 错误与 `unresolved`。

**服务端流程**：

1. 校验 `document_type` 属于 `flow`、`capability`、`rule`、`integration`；
2. 读取同版本 Scope、Domain、Concept、Context，验证 `Scope -> Domain -> Concept -> Context` 父子链归属一致；
3. 验证每个 Node、Edge、Evidence 都存在且属于当前版本；
4. 验证 Step 的 `step_order` 连续且唯一、`depends_on` 指向同一 Mapping 的既有 Step；
5. 验证每个 Step 的 `source_read_refs` 非空；
6. 验证顶层 Node/Edge 索引是 Steps 中引用的派生汇总，防止映射摘要与步骤脱节；
7. 验证 Mapping 的 `status=candidate` 与 `source=ai_inferred`。

该校验不会读取源码，也不判断 AI 解释是否真实执行过 `git show`；该职责由 Skill 的 `validate_artifacts.py` 对 `source-read-plan.json`、调查工件和命令记录完成。

### 3.4 业务写入工具

#### `business_directory_batch_upsert`

**责任**：在一个事务中写入或更新 `business_scope`、`business_domain`、`business_concept`。

**输入**：`context`、`scopes[]`、`domains[]`、`concepts[]`、可选 `idempotency_key`。

**输出**：已写入的 Scope/Domain/Concept ID 与 `idempotent_replay`。

**服务端流程**：重复目录候选校验 -> 校验 Scope -> Domain -> Concept 的父子归属和版本一致性 -> 在单一事务中 upsert 三层目录 -> 记录幂等结果。任何一层失败，事务回滚。

#### `business_contexts_batch_upsert`

**责任**：写入引用既有 Concept 的 `business_context`。

**输入**：`context`、`contexts[]`、可选 `idempotency_key`。Context 含 `context_id`、`concept_id`、名称、摘要、`trigger_node_ids`、Evidence 和候选状态/来源。

**输出**：已写入的 Context ID 与 `idempotent_replay`。

**服务端流程**：读取同版本 Concept 和 Node -> 验证 Concept 归属、Evidence 与全部 `trigger_node_ids` 的存在性 -> 单事务 upsert Context。

#### `business_mappings_batch_upsert`

**责任**：持久化完整业务 Mapping 与其有序步骤。

**输入**：`context`、完整 `mappings[]`、可选 `idempotency_key`。

**输出**：Mapping ID、写入状态与 `idempotent_replay`。

**服务端流程**：执行与 `business_mappings_validate` 相同的关键校验 -> 单事务 upsert `biz_mapping` -> 删除该 Mapping 旧的 `biz_mapping_step` -> 按 `step_order` 写入新 Steps -> 提交。替换步骤保证重分析后没有遗留步骤。

#### `business_coverage_record`

**责任**：持久化某次 Business Mining 运行的最终覆盖率 JSON，不负责计算覆盖率。

**输入**：`context`、具有 `coverage_id`、`run_id`、`status` 和完整报告内容的 `coverage`，可选 `idempotency_key`。

**输出**：`coverage_id`、`recorded` 与 `idempotent_replay`。

**服务端流程**：校验版本范围、必要标识和报告 JSON 可序列化性 -> upsert `business_coverage` -> 返回结果。

## 4. 数据模型

### 4.1 业务目录与映射关系

```mermaid
erDiagram
    BUSINESS_SCOPE ||--o{ BUSINESS_DOMAIN : contains
    BUSINESS_DOMAIN ||--o{ BUSINESS_CONCEPT : contains
    BUSINESS_CONCEPT ||--o{ BUSINESS_CONTEXT : defines
    BUSINESS_SCOPE ||--o{ BIZ_MAPPING : scopes
    BUSINESS_DOMAIN ||--o{ BIZ_MAPPING : classifies
    BUSINESS_CONCEPT ||--o{ BIZ_MAPPING : describes
    BUSINESS_CONTEXT ||--o{ BIZ_MAPPING : contextualizes
    BIZ_MAPPING ||--o{ BIZ_MAPPING_STEP : has
```

| 表 | 主键 | 关键内容 | 写入工具 |
| --- | --- | --- | --- |
| `business_scope` | `scope_id` | 仓库/提交范围内的业务范围、摘要、Evidence、候选状态 | `business_directory_batch_upsert` |
| `business_domain` | `domain_id` | 从属 Scope 的业务域 | `business_directory_batch_upsert` |
| `business_concept` | `concept_id` | 从属 Domain 的业务概念与归一化名称 | `business_directory_batch_upsert` |
| `business_context` | `context_id` | 从属 Concept 的业务上下文、触发 Node、Evidence | `business_contexts_batch_upsert` |
| `biz_mapping` | `mapping_id` | 业务文档正文、目录引用、汇总 Node/Edge/Evidence、状态 | `business_mappings_batch_upsert` |
| `biz_mapping_step` | `(mapping_id, step_id)` | 有序步骤、物理引用、依赖、源码读取工件引用 | `business_mappings_batch_upsert` |
| `business_coverage` | `coverage_id` | 运行级覆盖率报告 JSON | `business_coverage_record` |

所有业务表都存储 `repository_id` 和 `target_commit`。外键表达目录/映射结构，应用层额外校验外键对象与请求的版本范围一致，避免仅凭全局主键穿透至不同提交。

### 4.2 Mapping 与 Step

`biz_mapping` 保存业务映射的整体结论：`document_type`、标题、需求、摘要、前置条件、触发、状态变化、数据变化、副作用、汇总 Node/Edge 和 Evidence。

`biz_mapping_step` 保存可追溯的有序步骤：

- `step_order` 对一个 Mapping 唯一；
- `node_ids_json`、`edge_ids_json` 与 `evidence_refs_json` 指向物理事实；
- `depends_on_json` 表达步骤依赖；
- `source_read_refs_json` 指向 Skill 产生的源码调查工件；
- 写入 Mapping 时替换旧 Steps，避免历史分析残留。

### 4.3 可执行 SQLite 迁移

业务 Schema 的唯一可执行来源是项目中的 [002_business_mining.sql](E:\AiDoc\project\code-context-storage-mcp\migrations\002_business_mining.sql)。以下 SQL 与该迁移保持一致；部署时由 `Store` 按迁移顺序执行，不能把设计文档中的代码块当作第二个迁移来源。

```sql
CREATE TABLE IF NOT EXISTS business_scope (
  scope_id TEXT PRIMARY KEY, repository_id TEXT NOT NULL, target_commit TEXT NOT NULL,
  name TEXT NOT NULL, summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_domain (
  domain_id TEXT PRIMARY KEY, scope_id TEXT NOT NULL REFERENCES business_scope(scope_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_concept (
  concept_id TEXT PRIMARY KEY, domain_id TEXT NOT NULL REFERENCES business_domain(domain_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  normalized_name TEXT NOT NULL, summary TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_context (
  context_id TEXT PRIMARY KEY, concept_id TEXT NOT NULL REFERENCES business_concept(concept_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, name TEXT NOT NULL,
  summary TEXT NOT NULL, trigger_node_ids_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL,
  status TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS biz_mapping (
  mapping_id TEXT PRIMARY KEY, biz_id TEXT NOT NULL,
  scope_id TEXT NOT NULL REFERENCES business_scope(scope_id),
  domain_id TEXT NOT NULL REFERENCES business_domain(domain_id),
  concept_id TEXT NOT NULL REFERENCES business_concept(concept_id),
  context_id TEXT NOT NULL REFERENCES business_context(context_id),
  repository_id TEXT NOT NULL, target_commit TEXT NOT NULL, document_type TEXT NOT NULL,
  title TEXT NOT NULL, requirement TEXT NOT NULL, summary TEXT NOT NULL,
  preconditions_json TEXT NOT NULL, trigger_json TEXT NOT NULL, state_changes_json TEXT NOT NULL,
  data_changes_json TEXT NOT NULL, side_effects_json TEXT NOT NULL, nodes_json TEXT NOT NULL,
  edges_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, status TEXT NOT NULL,
  source TEXT NOT NULL, confidence REAL, confirmed_by TEXT, created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, stale_reason TEXT
);
CREATE TABLE IF NOT EXISTS biz_mapping_step (
  mapping_id TEXT NOT NULL REFERENCES biz_mapping(mapping_id) ON DELETE CASCADE,
  step_id TEXT NOT NULL, step_order INTEGER NOT NULL, step_type TEXT NOT NULL,
  summary TEXT NOT NULL, node_ids_json TEXT NOT NULL, edge_ids_json TEXT NOT NULL,
  depends_on_json TEXT NOT NULL, evidence_refs_json TEXT NOT NULL, source_read_refs_json TEXT NOT NULL,
  PRIMARY KEY(mapping_id, step_id), UNIQUE(mapping_id, step_order)
);
CREATE TABLE IF NOT EXISTS business_coverage (
  coverage_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL, report_json TEXT NOT NULL, status TEXT NOT NULL, recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS biz_mapping_context_idx ON biz_mapping(context_id, repository_id, target_commit);
CREATE INDEX IF NOT EXISTS biz_mapping_step_mapping_idx ON biz_mapping_step(mapping_id, step_order);
```

### 4.4 SQLite 图能力

SQLite 以关系模型表达物理图：`node` 是顶点，`edge.from_node_id` 和 `edge.to_node_id` 是关系。`graph_context_get` 可用递归 CTE 或等价的确定性查询实现有界遍历。Business Mining 表不是第二套代码图，不复制 Node/Edge 内容，只保存稳定 ID 引用及业务解释。

## 5. 错误处理与恢复

| 情况 | 工具行为 | Skill 行为 | 是否自动重试 |
| --- | --- | --- | --- |
| 请求缺少仓库或提交范围 | 返回结构校验错误 | 标记本次工件错误并修复 | 否 |
| Node/Edge/Evidence 缺失或跨提交 | 返回 `unresolved` 或校验错误 | 写入 `unresolved_physical_fact_gaps`，回交 Code Mining | 否 |
| Scope/Domain/Concept/Context 不存在或层级冲突 | 拒绝写入 | 修正目录工件后重校验 | 否 |
| 非法文档类型、步骤顺序/依赖错误、索引非派生 | 拒绝 Mapping | 修正 Mapping 工件后重校验 | 否 |
| 空 `source_read_refs` | 拒绝 Mapping | 生成调查工件并重新引用 | 否 |
| SQLite 锁或短暂 MCP I/O 故障 | 返回可重试错误 | 使用相同 `idempotency_key` 重放 | 是，最多 5 次 |
| 同一幂等键已成功执行 | 返回既有结果 | 不重复修改本地状态 | 不需要 |

错误响应至少应有 `ok`、`code`、`message`、`retryable`、`details`。Skill 根据 `retryable` 决定重试，不能把业务校验错误当成基础设施失败反复提交。

## 6. 测试策略

1. **工具单元测试**：直接调用服务端 `handle()`，覆盖每个工具的成功、字段缺失、版本不一致、缺失引用和幂等重放。
2. **Store 与事务测试**：覆盖目录批量写入回滚、Context 外键约束、Mapping 更新时旧 Step 删除、新 Step 的顺序唯一性，以及 Coverage upsert。
3. **JSON-RPC 端到端测试**：以子进程启动 MCP server，覆盖读取物理子图 -> 校验 -> 写入目录/Context/Mapping -> 记录 Coverage 的完整链路。
4. **Skill 工件校验测试**：覆盖未读源码、非 `git show` 命令、悬空 `source_read_refs`、调查工件缺失和 Mapping 顶层索引不从步骤派生等场景。该组不由 MCP 替代。
5. **版本隔离测试**：同一稳定名称在不同 `target_commit` 中存在时，读取、Evidence 引用和业务写入均不得混合。

## 7. 方案对比

| 方案 | 优点 | 缺点 | 结论 |
| --- | --- | --- | --- |
| A. Skill 直接访问 SQLite | 初期调用少 | 破坏存储边界；Schema、事务、重试逻辑散落 Skill；难以审计 | 不采用 |
| B. 读取 + 校验 + 批量事务 MCP 工具 | 职责清晰；可独立验证；失败可恢复；支持幂等；不耦合 Skill 与 SQLite | 工具数量多于单一提交接口 | 采用 |
| C. 单一 `business_mining_commit` 巨型工具 | 单次调用看似简单 | 把业务推断流程塞进存储层；难以定位失败，预校验与局部重试能力差 | 不采用 |

选择 B 的原因是 Business Mining 的分析过程需要留下本地、可审计的交接文档，而 Storage MCP 只应验证并存储可确定的对象。工具边界按对象划分，既不把 MCP 变成调度器，也不会让 Skill 侵入数据库实现。

## 8. 约束与验收

以下条件同时满足，视为该工具设计完成：

1. Business Mining 不打开 SQLite 文件，所有数据访问均经列出的 MCP 工具；
2. 每个物理事实、业务目录和 Mapping 都受 `repository_id + target_commit` 隔离；
3. 缺失物理事实不能被虚构为业务结论，必须返回或记录为 `unresolved_physical_fact_gaps`；
4. 任何 AI 写入的业务记录均为 `candidate + ai_inferred`；
5. Mapping 写入前后都校验目录、Node、Edge、Evidence、步骤顺序、依赖、派生索引和非空 `source_read_refs`；
6. 目录、Context、Mapping 与 Coverage 写入均支持幂等重放；
7. 业务步骤可追溯到 Evidence 和 Skill 本地源码调查工件；
8. MCP 不承担源码读取真实性、任务调度、Manifest 更新、业务审批或全文索引维护。

## 9. 实施约束

本设计已对应当前项目中的业务工具契约、SQLite 迁移和 MCP server 实现。后续实现或变更必须同时更新：工具契约文档、请求/响应 schema、服务端校验、迁移、端到端测试和 Business Mining 的本地工件校验；不得只新增工具名而缺失可验证的持久化语义。业务表结构一律以项目内迁移文件为唯一执行来源。

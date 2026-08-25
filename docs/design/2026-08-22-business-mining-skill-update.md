# Business Mining Skill 修改说明

## 1. 修改目标

本次修改使 Business Mining Skill 满足以下四项要求：

1. 输出能够完整填充业务层 `biz_mapping` 表，而不是只保存 Node/Edge 引用。
2. Business Mining 必须读取不可变版本的相关源代码，以形成完整业务语义；但不重复执行 Code Mining 的 Node/Edge 发现。
3. Business Mining 按 Module 组织执行和状态管理，同时允许一个业务概念跨多个 Module。
4. Module 内部支持按业务候选、Context 和子图拆分 Task；Task 不按文件机械切分，并限制子 Agent 数量。
5. 三个上游/下游 Skill 的全部运行工件统一写入仓库 `docs/code-context/`，Business Mining 同时消费 Code Mining 的落盘工件和 MCP 物理事实。

## 1.1 统一输出位置

所有分析输出统一放到：

```text
<repository_path>/docs/code-context/<repository_id>/<target_commit>/
```

目录归属为：

```text
bootstrap/       Bootstrap 的 global-manifest、Node Rules、覆盖率
code-mining/     Code Mining 的模块/Task Manifest、逐文件分析、过程日志、覆盖率
business-mining/ Business Mining 的业务候选、目录、Context、biz_mapping、过程日志、覆盖率
```

完整目录、写入所有权和跨 Skill 交接规则以 [2026-08-22-code-context-skill-output-contract.md](2026-08-22-code-context-skill-output-contract.md) 为准。

Business Mining 的输入不能只从 MCP 读取 `node`、`edge`、`evidence`、`node_semantic`。它还必须读取 `code-mining/` 下的 Module Manifest、Task Manifest、逐文件决策账本、Edge/Semantic 分析结果、过程日志与覆盖率报告，以获得完成状态、失败原因和已知缺口。

## 2. 边界调整

### 2.1 Code Mining 保持不变

Code Mining 负责：

```text
源码文件
  -> node
  -> edge
  -> evidence
  -> node_semantic(candidate)
```

Business Mining 不得创建新的物理 Node 或 Edge。如果业务分析过程中发现遗漏的代码事实，必须记录为 `unresolved`，由后续 Code Mining 补充。

### 2.2 Business Mining 新职责

Business Mining 负责：

```text
node/edge/evidence/node_semantic
  -> business_scope
  -> domain
  -> concept
  -> context
  -> biz_mapping
```

它必须读取源码来确认业务前置条件、分支、状态变化和副作用，但源码读取只能服务于业务解释、业务映射和证据补充。

### 2.3 版本要求

所有代码事实和源码读取必须使用同一个 `repository_id` 和完整 `target_commit`。源代码只能通过以下形式读取：

```text
git show <target_commit>:<repository-relative-path>
```

禁止读取可变工作树文件作为正式业务证据。

## 3. `biz_mapping` 输出结构修改

将当前简化的 `mappings.json` 扩展为完整业务映射候选，必须包含：

```text
mapping_id
biz_id
scope_id
domain_id
concept_id
context_id
document_type
title
requirement
summary
preconditions
trigger
steps
state_changes
data_changes
side_effects
nodes
edges
evidence_refs
status
source
confidence
confirmed_by
created_at
updated_at
stale_reason
```

### 3.1 字段约束

| 字段 | 修改要求 |
|---|---|
| `document_type` | 只能是 `flow`、`capability`、`rule`、`integration` |
| `scope_id`、`domain_id`、`concept_id`、`context_id` | 必须引用已生成的业务目录对象 |
| `preconditions` | 保存业务前置条件及其 Node/Evidence 引用 |
| `trigger` | 保存触发类型、入口节点、路由/Topic 和 Evidence |
| `steps` | 作为业务流程的主要事实来源，保存顺序、依赖、业务含义和 Node/Edge 引用 |
| `state_changes` | 保存状态变化及对应状态 Node、Evidence |
| `data_changes` | 保存数据读取、写入、转换和持久化影响 |
| `side_effects` | 保存外部调用、消息发布、库存释放等副作用 |
| `nodes`、`edges` | 只能作为从 `steps[]` 汇总的派生索引，不单独维护业务流程 |
| `evidence_refs` | 所有业务结论至少引用一条 Evidence |
| `status` | AI 生成结果统一为 `candidate`，不得直接写入 `accepted` |
| `source` | AI 生成结果为 `ai_inferred` |
| `stale_reason` | 只有 `status=stale` 时必填 |

### 3.2 模板修改

修改：

```text
project/ai/business-mining/templates/mappings.json
```

增加完整 `biz_mapping` 示例和字段占位。同步修改：

```text
scripts/validate_artifacts.py
```

校验：

- 业务目录引用闭包。
- `steps[]` 不为空。
- `steps[].node_ids` 和 `steps[].edge_ids` 引用存在。
- `nodes`、`edges` 与 `steps[]` 汇总一致。
- `preconditions`、`trigger`、`state_changes`、`data_changes`、`side_effects` 的 Evidence 引用有效。
- `candidate` 只能使用 `source=ai_inferred`。
- 所有记录属于同一 `repository_id` 和 `target_commit`。

## 4. 源代码读取流程修改

Business Mining 必须读取源码。Code Mining 的 Node、Edge、Evidence 和候选语义用于定位业务分析范围和避免遗漏，但不能替代 Business Mining 对源码的业务语义审查。

### 4.1 强制读取范围

每个 Business Task 开始时，必须根据其候选概念、Context 和关联子图生成 `source-read-plan.json`。计划至少覆盖：

1. 入口 Trigger、Contract 和入口 Behavior 所在完整源文件。
2. 每个候选 `biz_mapping.steps[]` 中 Node 所在完整源文件。
3. 关系调用点、条件分支、异常分支所在源文件。
4. 状态变化、数据读取/写入/转换所在源文件。
5. Integration 调用、消息发布、外部副作用所在源文件。
6. 用来区分相似 Context 的调用者或配置绑定所在源文件。

跨 Module Task 必须覆盖所有输入 Module 中命中的上述文件。Task 在其 `source-read-plan.json` 的每个文件都完成读取、记录和关联前，不得生成 `completed` 状态。

### 4.2 强制读取流程

```text
读取 Code Mining Manifest、事实和候选子图
  -> 生成 source-read-plan.json
  -> 逐个读取计划中的完整不可变源文件
  -> 记录源码观察事实和 Evidence
  -> 生成业务候选、Concept、Context、步骤和 biz_mapping
  -> 校验每个业务步骤均关联已读取的源码和 Evidence
```

源码只允许通过以下方式读取：

```text
git show <target_commit>:<repository-relative-path>
```

不能以当前工作树、局部复制片段或 Node Semantic 摘要替代完整源码读取。

### 4.3 源码读取不是 Code Mining 重跑

强制读取源码不改变职责边界：

- Business Mining 不重新枚举语言语法对象。
- Business Mining 不创建新的物理 Node 或 Edge。
- Business Mining 不覆盖 `node.payload`、Edge 或 Evidence 的代码事实。
- 发现缺失 Node/Edge 时，记录为 `unresolved` 并回交 Code Mining。
- Business Mining 只从已读取的源码中提取支撑 `biz_mapping` 的业务解释、前置条件、步骤、状态变化、数据变化和副作用。

### 4.4 禁止行为

Business Mining 不得：

- 使用源码直接创建 Node。
- 使用源码直接创建 Edge。
- 覆盖 Code Mining 已保存的 `node.payload`。
- 把业务推断写入物理 Node。
- 以当前工作树内容替代目标 commit。

### 4.5 过程文档

每个计划内源码文件的读取都必须写入：

```text
process-log.md
source-investigation/<investigation_id>.json
source-read-plan.json
```

记录：

```text
repository_id
target_commit
module_id
file_path
reason
line_ranges
observed_facts
evidence_refs
affected_concept_ids
affected_context_ids
read_status
read_at
```

## 5. Module 级执行模型

Business Mining 按 Bootstrap/Code Mining 已确定的 Module 组织运行状态，但不把 Module 当作业务边界。

### 5.1 目录结构

```text
business-mining/<run_id>/
├── run-manifest.json
├── module-manifests/
│   ├── <module_id>.json
│   └── ...
├── tasks/
├── candidates/
├── concepts/
├── contexts/
├── paths/
├── mappings/
├── source-investigation/
├── process-log.md
└── coverage-report.json
```

### 5.2 Module Manifest

Business Mining 为每个参与分析的 Module 创建自己的状态文件：

```json
{
  "run_id": "business-run-001",
  "module_id": "order-module",
  "repository_id": "order-service",
  "target_commit": "abc123",
  "status": "running",
  "task_ids": ["task-order-close"],
  "stages": {
    "inventory": "completed",
    "candidate_discovery": "completed",
    "concept_clustering": "running",
    "context_detection": "pending",
    "path_analysis": "pending",
    "mapping_generation": "pending",
    "validation": "pending",
    "persistence": "pending"
  },
  "failure_reason": null
}
```

### 5.3 跨 Module 业务分析

一个业务 Context 可以引用多个 Module：

```text
payment-module
  -> payment timeout publisher

order-module
  -> timeout consumer
  -> close order behavior

inventory-module
  -> release inventory integration
```

跨 Module 分析必须：

- 使用同一个 `repository_id` 和 `target_commit`。
- 在 Task Manifest 中列出所有输入 Module。
- 在业务映射中保存跨 Module 的 Node、Edge 和 Evidence 引用。
- 将尚未完成的 Module 记录为 `unresolved`，不能推测补齐。

## 6. Task 和 Agent 拆分规则

Business Mining 的 Task 不按源码文件拆分，而按业务分析范围拆分。

### 6.1 推荐拆分单位

```text
业务候选集合
业务概念集合
业务 Context
入口 Trigger 集合
关联 Node/Edge 子图
跨 Module 业务流程
```

示例：

```text
task-order-timeout-close
  inputs:
    - order-module
    - payment-module
    - inventory-module
  scope:
    - concept: order_close
    - context: payment_timeout
```

### 6.2 允许拆分的条件

满足以下任一条件可以拆分 Task：

1. 候选业务概念之间没有共享入口、状态或关键路径。
2. 业务 Context 之间证据集合和代码子图明显独立。
3. 一个 Task 的 Node/Edge 数量超过配置预算。
4. 一个 Task 跨越过多 Module，导致上下文无法稳定交接。
5. 当前 Task 的失败可以独立重试而不影响其他 Task。

### 6.3 不允许拆分的条件

以下情况不应拆分：

1. 两个候选共享同一入口且需要共同判断 Context。
2. 两个步骤之间存在关键状态或数据依赖。
3. 拆分后会让同一条业务路径分别由多个 Agent 独立推断。
4. 拆分会导致相同 `biz_mapping` 被多个 Agent 同时写入。

### 6.4 Agent 限制

默认配置：

```json
{
  "max_active_agents": 1,
  "max_retries": 5
}
```

同一时刻只运行一个 Business Mining 子 Agent。每个 Agent 必须读取：

```text
Task Manifest
process-log.md
前置阶段产物
相关 Module Manifest
```

Agent 结果必须写入结构化文件，不能只通过对话交接。

## 7. 修改后的完整流程

```text
读取 Code Mining 模块结果
  -> 创建 Business Run Manifest
  -> 为参与模块创建 Business Module Manifest
  -> 建立 node/edge/evidence 事实清单
  -> 生成 source-read-plan
  -> 读取业务子图涉及的完整不可变源码
  -> 生成业务候选
  -> 聚类 scope/domain/concept
  -> 拆分 context
  -> 创建业务 Task
  -> 串行执行 Task Agent
  -> 分析跨模块业务路径
  -> 生成完整 biz_mapping
  -> 校验字段、引用和 Evidence 闭包
  -> 通过 MCP 写入业务层
  -> 生成 coverage-report
  -> 更新 Module/Task/Run 状态
```

## 8. 完成标准

本次修改完成后，Business Mining Skill 必须满足：

1. 生成的业务映射可以完整填充 `biz_mapping` 表。
2. 每个 Business Task 均已读取 `source-read-plan.json` 中的完整不可变源码，并且每个 `biz_mapping.steps[]` 都能回溯到已读取源码和 Evidence。
3. Module 是执行和覆盖率单位，但业务 Context 可以跨 Module。
4. Task 按业务子图拆分，单 Agent 串行执行，失败最多重试 5 次。
5. 所有中间结果有结构化文件和过程日志。
6. `business_fts` 只由后续 accepted 业务映射发布流程生成，Business Mining 不直接维护倒排索引。

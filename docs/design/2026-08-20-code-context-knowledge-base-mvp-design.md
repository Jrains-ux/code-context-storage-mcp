# 代码上下文知识库 MVP 设计

## 1. 设计目标

大型代码库中，外部 AI 需要从自然语言业务问题定位到具体代码。实时扫描效率低，关键词搜索缺少业务语义，纯图遍历又无法区分同一概念在不同业务场景下的实现路径。

本设计通过预构建、可查询、可更新的代码知识库，提供“业务概念/场景 → 代码节点与路径 → 可验证证据”的定位链路。以“关单”为例，用户主动关单、超时自动关单、管理员强制关单分别绑定不同节点集合和路径，查询结果不会混杂。

MVP 面向单个代码仓库和有限语言范围，支持索引构建、业务语义映射、上下文查询、证据校验和版本发布。不包含代码生成、代码执行、跨仓库统一图谱和未经审核的自动业务建模。

## 2. 总体架构

系统由 Skill 层、MCP 层、业务层和存储层组成，调用方向保持单向：

```text
人 / 外部 AI
    -> Skill 层：解析意图、补齐参数、组织结果
    -> MCP 层：提供结构化 tool，校验调用上下文
    -> 业务层：索引编排、业务语义路由、证据校验、版本发布
    -> 存储层：持久化节点、边、业务映射、证据和索引快照
```

人和外部 AI 只与 Skill 交互。Skill 不直接访问存储；MCP tool 不暴露存储细节，而是调用业务层能力。业务层负责将业务语义约束转换为节点、边和路径查询范围。

系统不是单一的查询服务，而是由三类控制面共同驱动同一套版本化知识底座：

```text
                         人 / 外部 AI
                              |
                    +---------v----------+
                    |      Skill 层      |
                    | Bootstrap / Sync   |
                    | Query / Mining     |
                    | Generate / Eval    |
                    | Admin              |
                    +---------+----------+
                              |
                    +---------v----------+
                    |      MCP 层        |
                    | ingest / update    |
                    | search / query     |
                    | mapping / evidence|
                    | publish / evaluate |
                    +---------+----------+
                              |
              +---------------v----------------+
              |          业务层                |
              | 概念、domain、context、entry   |
              | mapping、path annotation       |
              | 路由、冲突、覆盖率、发布规则   |
              +---------------+----------------+
                              |
       +----------------------+----------------------+
       |                                             |
+------v-------+                             +-------v--------+
| 代码图存储   |                             | 业务语义存储  |
| node / edge  |                             | dict / mapping |
| evidence     |                             | annotations    |
| snapshots    |                             | route tokens   |
+------+-------+                             +-------+--------+
       |                                             |
       +----------------------+----------------------+
                              v
                    业务倒排索引 business_fts
                    业务词 -> biz_id -> node_scope
```

Bootstrap 和 Sync 是构建侧控制面，负责把源码变成可发布快照；Query 是消费侧控制面，负责倒排召回、业务场景消歧和图查询；Mining、Knowledge Generate、Evaluation 和 Admin 分别负责语义沉淀、知识产出、质量验证和运维管理。所有控制面只能通过 MCP tool 操作业务层，业务层再读写代码图存储、业务语义存储和倒排索引。

## 3. Skill 层

Skill 是人和外部 AI 的唯一交互入口，不直接读写任何存储。

### 3.1 Bootstrap Skill

触发词为“构建代码图谱”“初始化索引”“抽取代码图谱”，建议目录为 `.claude/skills/code-graph-bootstrap/`。Bootstrap Skill 负责首次构建的控制面编排：校验源码 revision 和 scope，按文件或模块分配抽取任务，汇集节点、边和 evidence 工件，导入后处理冲突和覆盖率，最终发布快照。

```text
读取源码 -> 生成 manifest -> 校验 revision/scope
  -> 多 Agent 按模块抽取 -> 汇集工件 -> ingest
  -> detect_conflicts -> check_coverage -> publish
```

它调用 `ingest`、`detect_conflicts`、`check_coverage`、`publish`、`job/status`。它不直接写存储、不执行查询遍历，也不处理增量更新。

### 3.2 Sync Skill

触发词为“同步代码图谱”“增量更新图谱”“刷新索引”，建议目录为 `.claude/skills/code-graph-sync/`。Sync Skill 负责增量同步控制面：由 Git hook、CI 或定时扫描触发，获取 A/M/D/R 文件变更，重新进行受影响文件的语义分析，审核依赖闭包和 stale 映射，再处理冲突、覆盖率并发布新快照。

它调用 `update`、`detect_conflicts`、`check_coverage`、`publish`、`job/status`。首次构建由 Bootstrap Skill 处理；Sync Skill 不直接操作 Git。

### 3.3 Query Skill

触发词为“查询代码图谱”“搜索代码”“分析调用链”，建议目录为 `.claude/skills/code-graph-query/`。它负责解析业务问题、识别概念和 context、处理歧义，先查询已确认的 `search_paths`，必要时调用 `search_nodes` 和 `traverse_graph` 获取候选代码关系，再解释结果并返回证据。查询“关单”时，如果存在用户主动关单、超时自动关单、管理员强制关单三个 context，Skill 应先返回候选 context，待调用方确认后继续查询。

查询先拆分自然语言问题，再生成并排序 `term_plan`，执行第一轮 `search_nodes` 词法召回；基于首轮结果扩展同义词、别名和相关概念，生成 `expanded_term_plan` 后再次召回。随后按意图选择 `traversal_policy` 的方向、边类型、深度和预算，调用 `traverse_graph` 扩展候选关系；存在已确认业务映射时优先调用 `search_paths`。AI 只能从受限策略模板中选择并调整遍历参数；图遍历由 MCP 确定性执行。AI 不可用时由 Skill 决定是否降级；查询期间不得动态补图或绕过 MCP 访问存储。

### 3.4 Mining Skill

负责从代码、注释、接口定义和文档中发现业务概念，建立 `business_scope -> domain -> concept` 三层聚类，生成 entry 规则，枚举调用路径，比较不同 context 的路径差异，生成 `dict` 和扩展后的 `biz_mapping` 候选，并提交人工确认。

Mining Skill 不直接写数据库，不替代 Query Skill，不替代人工确认；推断结果在确认前不得作为可信业务映射。

### 3.5 Knowledge Generate Skill

负责基于已确认的 dict、业务映射和代码图生成可消费的业务知识和技术知识文档。MVP 只负责生成内容并通过 MCP 返回，文件落盘和外部发布由 Admin Skill 或 CI/CD 完成。

### 3.6 Evaluation Skill

触发词为“评测代码图谱”“运行回归评测”“检查图谱质量”，建议目录为 `.claude/skills/code-graph-eval/`。它维护 golden set，将样本查询与代码版本和 `tool_version` 固定绑定，以黑盒方式调用 `search`、`query` 和 `confirm`。

评测计算准确率、召回率、新鲜度、延迟和 token 成本，并与上一版本或 baseline 比较，输出回归报告和阈值告警。它不进入 MCP 内部实现，也不修改评测样本。

### 3.7 Admin Skill

触发词为“管理代码图谱”“清理图谱”“重建索引”“快照列表”，建议目录为 `.claude/skills/code-graph-admin/`。它通过 MCP 执行快照列表、切换与历史清理，处理 stale 映射的重新确认或清理，重建业务倒排索引，执行 FTS 可用性、图连通性、存储大小和节点/边统计健康检查，并按节点类型、文件或边类型导出 JSON/CSV。

Admin Skill 不直接写数据库，也不负责业务语义理解。

## 4. MCP 层与 Tool

MCP Server 是 Skill 与业务层之间的协议边界，负责参数校验、仓库和 Git 分析结果范围约束、`document_id` 与 `context_id` 校验，以及统一错误返回。MCP tool 不暴露底层存储细节。图遍历规则属于单次查询参数，不写入 `biz_mapping`。

### 4.1 代码检索与图遍历 Tool

| Tool | 作用 |
| --- | --- |
| `search_nodes` | 按名称、限定名称、业务词、标签或 entry 规则检索候选节点；只负责召回，不负责图展开 |
| `get_nodes` | 批量读取节点、`payload`、`node_semantic`、业务词和证据引用 |
| `get_edges` | 按边 ID、起点、终点或关系类型读取边、调用位置、关系语义和证据 |
| `traverse_graph` | 从 `start_node_ids` 按本次查询的 `traversal_policy` 遍历代码图，返回带深度、静态信息、局部业务语义和证据引用的节点与边，以及整体语义汇总和截断信息 |
| `find_paths` | 在受限边类型、深度和路径数量范围内查找节点之间的代码路径 |
| `analyze_impact` | 从指定节点反向或双向分析调用方、数据依赖、外部依赖和潜在影响范围 |
| `evidence_get` | 按证据 ID、节点 ID 或边 ID 批量读取源码位置、版本、哈希和摘要 |
| `code_context_get` | 聚合读取入口节点及其代码图、节点语义、边语义、证据和业务引用，返回完整代码上下文事实 |

代码层 Tool 以 `node`、`edge`、`node_semantic` 和 `evidence` 为事实来源。业务层提供的 `scope_id`、`domain_id`、`concept_id`、`context_id` 或 `mapping_id` 只用于限定查询范围和标记业务归属，不改变代码图事实。Tool 层可以执行确定性的批量关联、去重和聚合，但不生成代码中不存在的业务结论；最终的场景解释和自然语言组织由 Query Skill 完成。

推荐的代码上下文获取顺序为：

```text
业务层确定 concept/context
  -> search_nodes 召回入口候选
  -> code_context_get 聚合入口、关系、语义和证据
  -> find_paths 或 analyze_impact 按问题补充路径/影响范围
  -> evidence_get 深挖指定源码证据
```

`code_context_get` 是面向查询的聚合入口，不是新的事实存储。它内部按 `start_node_ids` 调用受约束图遍历，并批量读取节点、边、`node_semantic`、`edge.semantics` 和证据；返回结果应区分已确认业务映射中的引用、临时遍历关系和未确认候选关系。

`find_paths` 用于回答“从哪个入口如何到达目标节点”，返回有序节点和边、路径长度、异步或外部调用标记及证据。`analyze_impact` 用于回答“谁依赖该节点以及修改可能影响什么”，支持 `incoming`、`outgoing` 或 `both` 方向。两者都使用单次查询的遍历策略，不把查询规则写入业务映射。

#### `search_nodes` 输入、流程和输出

`search_nodes` 的职责是根据输入的业务问题、业务词、符号或 `entry_rules` 召回可能相关的代码节点。它不负责沿 `edge` 展开，也不负责生成完整业务流程。

输入示例：

```json
{
  "repository_id": "order-service",
  "query": "帮我看看订单支付超时后怎么自动关单",
  "business_context": {
    "scope_id": "order",
    "domain_id": "order.lifecycle",
    "concept_id": "order.lifecycle.timeout_close",
    "context_id": "unpaid-order-timeout",
    "mapping_id": "mapping-order-timeout-close"
  },
  "entry_rules": [],
  "filters": {
    "node_kinds": ["Trigger", "Behavior", "Data", "Integration"],
    "file_paths": [],
    "languages": ["java"]
  },
  "limit": 20
}
```

`business_context` 为可选范围约束。存在已确认概念、场景或映射时，`search_nodes` 应优先在其关联的节点范围内召回，并在结果中标记命中的映射和步骤；未提供时按业务词或符号在全仓库召回。`entry_rules` 为空表示不额外限制入口；`filters` 和 `limit` 用于限制候选范围和返回数量。

处理流程固定为：

```text
1. 文本规范化
   -> 去除语气词、标点和多余空白
   -> 订单支付超时后怎么自动关单
   -> 订单支付超时 自动关单

2. 业务词匹配
   预先构造业务词典：订单支付超时、自动关单、释放库存、超时关单
   -> 匹配结果：订单支付超时、自动关单

3. 查询 semantic_fts
   订单支付超时 -> nodes[]
   自动关单     -> nodes[]

4. 合并并按 node_id 去重

5. 回读 node
   补充节点类型、名称、限定名、文件位置和语言等静态信息

6. 回读 node_semantic
   补充 summary、命中的 business_terms、semantic_id 和 evidence_refs

7. 计算简单匹配分
   score = 同一个 node 命中的不同业务词数量

8. 返回候选节点
```

`score` 只是命中词数量，不表示置信度；`match_reasons` 只说明命中来源，不进行复杂推理。例如同时命中“订单支付超时”和“自动关单”的节点，`score` 为 `2`；只命中其中一个词的节点，`score` 为 `1`。

输出示例：

```json
{
  "query": "订单支付超时后怎么自动关单",
  "normalized_terms": ["订单支付超时", "自动关单"],
  "nodes": [
    {
      "node_id": "order-timeout-consumer-on-message",
      "kind": "Trigger",
      "name": "onMessage",
      "qualified_name": "com.example.order.OrderTimeoutConsumer#onMessage",
      "file_path": "src/order/OrderTimeoutConsumer.java",
      "start_line": 28,
      "end_line": 42,
      "summary": "接收订单超时消息并启动自动关单处理",
      "score": 2,
      "matched_terms": ["订单支付超时", "自动关单"],
      "match_reasons": ["semantic_fts", "business_term"],
      "semantic_ids": ["sem-timeout-consumer"],
      "business_refs": [
        {
          "mapping_id": "mapping-order-timeout-close",
          "context_id": "unpaid-order-timeout",
          "step_ids": ["receive_timeout_message"]
        }
      ],
      "evidence_refs": ["ev-timeout-consumer"]
    }
  ],
  "total": 1,
  "truncated": false
}
```

查询链路为：`query -> 规范化和业务词匹配 -> semantic_fts -> node_id -> node / node_semantic -> 候选节点`。`search_nodes` 返回的是组合后的候选节点，不是 `semantic_fts` 的原始记录；候选节点可作为 `traverse_graph.start_node_ids` 的输入。

`traverse_graph` 的输入示例：

```json
{
  "business_context": {
    "mapping_id": "mapping-order-timeout-close",
    "context_id": "unpaid-order-timeout"
  },
  "start_node_ids": ["order-timeout-consumer-on-message"],
  "include": ["node_payload", "node_semantic", "edge_semantics", "evidence"],
  "traversal_policy": {
    "direction": "outgoing",
    "max_depth": 4,
    "allowed_edge_types": ["calls", "writes", "publishes"],
    "stop_node_kinds": ["framework", "common_utility"],
    "max_nodes": 100,
    "max_edges": 200
  }
}
```

`traversal_policy` 由 Query Skill 或调用方根据用户问题从受限策略模板中选择和调整；MCP 只校验其字段和取值，并按参数确定性执行遍历。它不属于持久化业务映射；`traverse_graph` 返回的是本次查询的临时子图，默认不落库。

#### `traverse_graph` 处理流程与输出

`traverse_graph` 的目标不是只返回节点和边的 ID，而是返回足以让 Query Skill 或 AI 组织业务语义的临时子图。它负责收集代码事实、节点和边的局部语义及证据；最终自然语言表达由查询层完成，AI 不得猜测返回结果之外的业务事实。

处理步骤固定为：

```text
1. 校验输入
   检查 repository_id、start_node_ids 和 traversal_policy；
   校验起点存在，以及边类型、节点类型和遍历预算合法。

2. 加载起点
   读取起点 node 的静态信息和 node_semantic；起点 depth = 0。

3. 初始化遍历队列
   queue = start_node_ids；visited_nodes = start_node_ids；visited_edges = []。

4. 获取下一层边
   根据 direction 和 allowed_edge_types 查询可继续遍历的边。

5. 应用停止条件
   超过 max_depth、命中 stop_node_kinds、达到 max_nodes/max_edges，
   或节点/边已经访问过时，停止对应分支。

6. 加载新节点和边
   节点读取 kind、名称、限定名、文件位置、summary、business_terms、payload 中的业务事实和 evidence_refs；
   边读取 edge_type、起点/终点、调用位置、关系语义和 evidence_refs。

7. 加入下一轮队列
   将未访问且允许继续扩展的节点加入队列，重复步骤 4～6，直到队列为空或达到预算。

8. 汇总局部语义
   从节点和边汇总触发方式、状态变化、数据变化、外部调用、消息发布和业务副作用。

9. 标记结果状态
   记录 truncated、truncation_reason 以及每个节点的 depth。

10. 返回临时子图
    返回 nodes、edges、entry_node_ids、semantic_summary 和证据引用。
```

节点返回示例：

```json
{
  "node_id": "order-service-close-if-unpaid",
  "kind": "Behavior",
  "name": "closeIfUnpaid",
  "qualified_name": "com.example.order.OrderService#closeIfUnpaid",
  "file_path": "src/order/OrderService.java",
  "start_line": 52,
  "end_line": 86,
  "depth": 1,
  "summary": "校验订单是否超时且仍未支付，满足条件后执行关单",
  "business_terms": ["超时关单"],
  "payload": {
    "conditions": ["status == PENDING_PAYMENT", "elapsed_minutes >= 30"],
    "state_changes": ["Order.status: PENDING_PAYMENT -> CLOSED"]
  },
  "evidence_refs": ["ev-close-if-unpaid"]
}
```

边返回示例：

```json
{
  "edge_id": "edge-close-calls-inventory",
  "from_node_id": "order-service-close-if-unpaid",
  "to_node_id": "inventory-service-release-reservation",
  "edge_type": "calls",
  "call_site": {
    "file_path": "src/order/OrderService.java",
    "start_line": 74,
    "end_line": 74
  },
  "meaning": "关闭订单后释放预占库存",
  "semantics": {
    "condition": "订单关单成功",
    "effect": "释放订单预占库存"
  },
  "evidence_refs": ["ev-release-inventory-call"]
}
```

完整输出示例：

```json
{
  "entry_node_ids": ["order-timeout-consumer-on-message"],
  "nodes": [
    {
      "node_id": "order-timeout-consumer-on-message",
      "kind": "Trigger",
      "qualified_name": "com.example.order.OrderTimeoutConsumer#onMessage",
      "depth": 0,
      "summary": "接收订单超时消息并启动自动关单处理",
      "evidence_refs": ["ev-timeout-consumer"]
    },
    {
      "node_id": "order-service-close-if-unpaid",
      "kind": "Behavior",
      "qualified_name": "com.example.order.OrderService#closeIfUnpaid",
      "depth": 1,
      "summary": "校验订单是否仍待支付且已超过支付时限，然后执行关单",
      "evidence_refs": ["ev-close-if-unpaid"]
    },
    {
      "node_id": "inventory-service-release-reservation",
      "kind": "Integration",
      "qualified_name": "com.example.inventory.InventoryService#releaseReservation",
      "depth": 2,
      "summary": "释放订单预占库存",
      "evidence_refs": ["ev-release-inventory"]
    }
  ],
  "edges": [
    {
      "edge_id": "edge-consumer-calls-close",
      "from_node_id": "order-timeout-consumer-on-message",
      "to_node_id": "order-service-close-if-unpaid",
      "edge_type": "calls",
      "meaning": "超时消息触发自动关单处理",
      "evidence_refs": ["ev-consumer-calls-close"]
    },
    {
      "edge_id": "edge-close-calls-inventory",
      "from_node_id": "order-service-close-if-unpaid",
      "to_node_id": "inventory-service-release-reservation",
      "edge_type": "calls",
      "meaning": "关单成功后释放预占库存",
      "evidence_refs": ["ev-release-inventory-call"]
    }
  ],
  "semantic_summary": {
    "observed_triggers": ["order-timeout 消息"],
    "state_changes": ["Order.status: PENDING_PAYMENT -> CLOSED"],
    "data_changes": ["更新订单关闭状态"],
    "side_effects": ["释放预占库存", "发布 OrderClosed 事件"]
  },
  "truncated": false,
  "truncation_reason": null
}
```

### 4.2 业务概念与映射 Tool

| Tool | 作用 |
| --- | --- |
| `list_scopes` | 查询当前仓库可用的全部业务 scope |
| `list_domains` | 根据 `scope_id` 查询该 scope 下的全部 domain |
| `list_concepts` | 根据 `domain_id` 查询该 domain 下的全部 concept |
| `list_contexts` | 根据 `concept_id` 查询该概念下已定义的业务场景，用于场景消歧 |
| `dict_write` | 对 scope、domain、concept 执行受控 CRUD |
| `dict_read` | 按业务层级读取目录，并查找关联的业务映射摘要 |
| `business_mapping_search` | 按业务词、别名、目录和场景从 `business_fts` 召回已确认映射候选 |
| `business_mapping_get` | 按 `mapping_id` 聚合读取完整 `biz_mapping` 及其步骤、节点、边和证据 |
| `business_mapping_expand` | 受限展开映射引用的能力、规则、集成或子流程 |
| `business_mapping_reverse` | 按 `node_id` 或 `edge_id` 反查业务映射、步骤、场景和证据 |
| `search_paths` | 读取已确认业务映射中的业务步骤、代码范围和证据 |
| `evidence_get` | 按证据 ID 批量读取文件位置、源码版本、哈希和摘要 |
| `confirm` | 人工确认、修改或拒绝 Mining/Generate 产生的候选结果 |

目录 Tool 是只读查询，供 Skill 按业务层级逐步缩小范围；它们不直接查询代码图，也不生成业务映射。业务映射读取 Tool 可以对多个底层表执行确定性的关联和聚合，但不负责解释完整业务语义。调用顺序为：

```text
list_scopes()
  -> 选择 scope_id
list_domains(scope_id)
  -> 选择 domain_id
list_concepts(domain_id)
  -> 选择 concept_id
list_contexts(concept_id)
  -> 确认 context_id（存在歧义时由 Skill 请求确认）
business_mapping_search(query, concept_id, context_id)
  -> 返回候选 mapping_id
business_mapping_get(mapping_id)
  -> 返回完整业务映射及关联节点、边和证据
business_mapping_expand(mapping_id)
  -> 按需返回关联能力、规则和集成
```

`business_mapping_get` 是完整事实聚合入口。它根据 `biz_mapping.steps[]` 批量读取 `node_ids`、`edge_ids` 和 `evidence_refs`，返回业务文档、步骤、代码节点、代码边、证据详情、映射状态以及关联的目录信息。Tool 层只做确定性的关联、去重和结构化组装；业务场景理解、路径解释、结果排序和自然语言表达由 Query Skill 完成。

`business_mapping_expand` 必须限制最大展开深度和映射数量，只展开 `accepted` 映射，并返回去重结果和截断信息；它不改变原有 `biz_mapping`，也不保存图遍历规则。需要临时代码关系时，仍由 Query Skill 调用 `traverse_graph`。

`business_mapping_search` 只负责从 `business_fts` 召回候选映射，不直接生成业务结论；命中后必须通过 `business_mapping_get` 回读正式映射。`search_paths` 是对已确认 `biz_mapping.steps[]` 的结构化读取，不替代 `business_mapping_get`，也不执行新的图遍历。

`confirm` 是对候选 `node_semantic` 或 `biz_mapping` 的受控状态变更。它必须携带 `operation_id`、目标对象类型和 ID、`decision=accepted/rejected`、`expected_version`、`evidence_refs`、确认主体及可选原因；响应返回新版本、审计引用和当前快照。服务端必须校验对象仍属于响应快照、证据有效且确认主体具备权限。CAS 不匹配时返回 `CAS_VERSION_MISMATCH`，不得覆盖他人的确认结果。

`list_scopes` 输入示例：

```json
{"repository_id": "order-service"}
```

输出示例：

```json
{
  "scopes": [
    {
      "scope_id": "order",
      "business_scope": "订单",
      "display_name": "订单业务",
      "description": "订单创建、支付、关闭和取消"
    }
  ]
}
```

`list_domains` 输入示例：

```json
{
  "repository_id": "order-service",
  "scope_id": "order"
}
```

输出示例：

```json
{
  "scope_id": "order",
  "domains": [
    {
      "domain_id": "order.lifecycle",
      "display_name": "订单生命周期",
      "description": "订单创建、支付、关闭和取消"
    }
  ]
}
```

`list_concepts` 输入示例：

```json
{
  "repository_id": "order-service",
  "domain_id": "order.lifecycle"
}
```

输出示例：

```json
{
  "domain_id": "order.lifecycle",
  "concepts": [
    {
      "concept_id": "order.lifecycle.timeout_close",
      "display_name": "订单超时关闭",
      "type": "flow",
      "aliases": ["超时关单", "自动关单", "订单支付超时"],
      "status": "active"
    }
  ]
}
```

目录 Tool 只返回候选业务目录。Skill 先通过 `list_contexts` 和 `business_mapping_search` 识别并确认具体 `context_id`，再调用 `business_mapping_get` 获取完整业务映射；需要读取已组织的业务路径时调用 `search_paths`。如果没有已确认映射，则转为 `search_nodes` 召回候选节点，再由 `traverse_graph` 临时扩展代码图，并明确标记为候选结果。

### 4.3 索引与分发 Tool

| Tool                 | 作用                                                |
| -------------------- | --------------------------------------------------- |
| `ingest`           | 导入 Bootstrap/Sync 产出的节点、边和 evidence 工件  |
| `update`           | 计算源码 A/M/D/R 变更并返回受影响文件和依赖闭包     |
| `detect_conflicts` | 检测节点、边、映射和版本冲突，返回待决策项          |
| `check_coverage`   | 检查解析覆盖率、关系覆盖率和证据覆盖率              |
| `publish`          | 校验通过后发布一致的索引快照                        |
| `job/status`       | 查询构建、更新、评测和发布任务状态                  |
| `evidence_verify`  | 校验证据与当前源码/索引版本                         |
| `push`             | 将已生成知识增量同步到 GitLab、飞书 Wiki 或 RAGFlow |

### 4.4 统一操作协议、错误语义与可重放性

所有会读取或改变知识库状态的 MCP Tool 都必须使用统一操作信封。它不替代每个 Tool 的业务参数，只负责把一次操作绑定到明确的仓库、快照、配置和调用链。MVP 不要求将所有调用持久化，但必须在响应中返回足以重放和审计的执行上下文。

```json
{
  "request_id": "req-20260823-001",
  "operation_id": "op-20260823-001",
  "repository_id": "order-service",
  "snapshot_id": "snap-8b17de2-v1",
  "expected_parent_snapshot_id": "snap-4f2a9c1-v3",
  "config_version": "index-config-v1",
  "tool_version": "code-graph-mcp-v1"
}
```

`request_id` 用于关联一次调用链；`operation_id` 用于 Bootstrap、Sync、`ingest`、`publish` 和 `confirm` 的幂等重放。同一 `repository_id + operation_id` 必须返回同一最终结果，或明确返回仍在运行的任务状态。`snapshot_id` 在读操作中可省略，省略时读取当前 active 已发布快照；写操作必须显式携带目标版本或由服务端创建并在响应中返回。`expected_parent_snapshot_id` 只用于发布时的比较并交换（CAS），防止并发发布覆盖当前 active 快照。

所有查询响应必须返回以下 `execution_context`，并且该上下文与 `nodes`、`edges`、`paths`、`business_refs` 和 `evidence_refs` 使用同一已发布快照：

```json
{
  "execution_context": {
    "repository_id": "order-service",
    "snapshot_id": "snap-8b17de2-v1",
    "source_revision": "git:8b17de2",
    "config_version": "index-config-v1",
    "tool_version": "code-graph-mcp-v1",
    "query_trace_id": "qt-20260823-001",
    "degraded": false,
    "degradation_reasons": []
  }
}
```

`truncated` 表示结果达到节点、边、深度或路径预算；`degraded` 表示查询未执行完整的预期控制面步骤，例如 AI 不可用、第二轮扩词未完成或请求显式降级。两者必须同时独立返回，不能用空结果或低分候选隐式表示。降级结果仍可返回代码事实，但必须标记为候选，不能升级为已确认业务结论。

MCP 对所有 Tool 使用结构化错误：`code`、`message`、`retryable`、`details` 和 `execution_context`。MVP 至少定义以下错误码：

| 错误码 | 含义 | 调用方处理 |
| --- | --- | --- |
| `SNAPSHOT_NOT_PUBLISHED` | 请求快照不存在、未完成或不是 active/published | 读取已发布快照或等待任务完成 |
| `SNAPSHOT_STALE` | 指定快照或其关键依赖已失效 | 返回 stale 状态，不将其作为当前结论 |
| `CONTEXT_REQUIRED` | 概念对应多个 context，尚未确认 | 调用 `list_contexts` 并请求确认 |
| `TRAVERSAL_BUDGET_EXCEEDED` | 遍历预算不足以完成请求 | 返回已收集子图和 `truncated=true`，由调用方缩小范围 |
| `ARTIFACT_CONFLICT` | 工件存在身份、关系、版本或证据冲突 | 保持 staging，不允许发布 |
| `EVIDENCE_REQUIRED` | 确认或发布缺少有效证据 | 补充证据后重试 |
| `CAS_VERSION_MISMATCH` | 发布或确认时预期版本不匹配 | 回读当前状态后由调用方重新决策 |
| `SEMANTIC_EXPANSION_INCOMPLETE` | 第二轮扩词或语义步骤未完成 | 允许返回降级候选，禁止伪装为完整业务结论 |

## 5. 业务层

业务层位于 Skill 和存储层之间，负责把自然语言业务语义转换成受约束的代码查询。其核心对象是业务概念、业务场景、entry 规则和业务映射。业务层不重新定义 `node`/`edge` 的结构事实，而是为其增加业务概念、场景和已确认映射上下文。

### 5.1 三层业务概念

业务概念按以下层级组织：

| 层级               | 含义           | 示例                 |
| ------------------ | -------------- | -------------------- |
| `business_scope` | 顶层业务域     | 订单逆向、交易、营销 |
| `domain`         | 领域           | 退货、退款、换货     |
| `concept`        | 可查询业务概念 | 普通退货、金额计算   |

`concept.type` 与 `biz_mapping.document_type` 保持一致，支持 `flow`、`capability`、`rule` 和 `integration`：`flow` 表示具有状态流转的业务流程，`capability` 表示可被多个流程复用的能力模块，`rule` 表示独立的业务规则或约束，`integration` 表示与外部系统或基础设施交互的业务能力。

### 5.2 entry 与路径语义

概念通过 `entry_rules` 锚定代码，而不是永久维护易失的 `node_id` 列表。规则格式为 `{repository_name}|{path}`，MVP 支持 `package_starts_with`、`class_name_equals` 和 `method_name_equals`。`search_nodes` 根据规则在当前代码图中重新匹配，产生候选节点；代码更新后只需重新执行匹配，不需要修改业务概念本身。

已确认的业务含义通过 `biz_mapping.steps[]` 组织，并在步骤中引用 `node_ids`、`edge_ids` 以及状态变化和外部影响。例如某一步引用 `closeOrder -> refund`，可说明“触发退款，金额为订单金额，要求幂等”；引用 `closeOrder -> releaseInventory`，可说明“仅超时关单触发释放库存”。临时需要查看更多上下游关系时，由 `traverse_graph` 按本次查询的 `traversal_policy` 扩展，不修改 `biz_mapping`。

### 5.3 context 消歧

查询先返回一个概念对应的 `context` 列表；调用方确认后，业务层返回已确认的 `mapping_id`、`context_id` 和 `concept_id`。后续 `search_paths` 使用这些标识读取对应的 `biz_mapping`，避免场景丢失或跨业务场景拼接结果。若没有已确认映射，则先由 `search_nodes` 召回候选节点，再由 `traverse_graph` 执行临时图遍历。

## 6. 业务层存储

业务层存储与代码图存储逻辑隔离，但通过稳定 `node_id`/`edge_id` 建立引用关系。MVP 按表分别说明如下。

### 6.1 `dict_scopes`

保存顶层业务范围，回答“这项业务属于哪个大业务域”。核心字段：`scope_id`、`business_scope`、`name`、`display_name`、`status`。例如 `order` 表示订单业务范围。该表只保存业务目录，不保存代码节点、调用路径或完整业务语义。

#### `dict_scopes` 字段说明

| 字段               | 类型   | 必填 | 说明                        |
| ------------------ | ------ | ---- | --------------------------- |
| `scope_id`       | string | 是   | 业务范围稳定标识            |
| `business_scope` | string | 是   | 业务范围编码                |
| `name`           | string | 是   | 内部名称                    |
| `display_name`   | string | 是   | 面向用户和 AI 的显示名称    |
| `description`    | string | 否   | 业务范围定义                |
| `status`         | enum   | 是   | `active` / `deprecated` |

示例：

```json
{
  "scope_id": "order",
  "business_scope": "order",
  "name": "order",
  "display_name": "订单业务",
  "description": "订单创建、支付、关闭、退款和履约"
}
```

### 6.2 `dict_domains`

保存业务范围下的领域，回答“这个概念属于哪个业务子域”。核心字段：`domain_id`、`scope_id`、`domain`、`name`、`display_name`、`status`。`scope_id` 建立与 `dict_scopes` 的父子关系，例如 `order.lifecycle` 属于 `order`。

#### `dict_domains` 字段说明

| 字段                        | 类型   | 必填 | 说明                        |
| --------------------------- | ------ | ---- | --------------------------- |
| `domain_id`               | string | 是   | 领域稳定标识                |
| `scope_id`                | string | 是   | 所属业务范围                |
| `domain`                  | string | 是   | 领域编码                    |
| `name` / `display_name` | string | 是   | 内部名称和显示名称          |
| `description`             | string | 否   | 领域定义                    |
| `status`                  | enum   | 是   | `active` / `deprecated` |

示例：

```json
{
  "domain_id": "order.lifecycle",
  "scope_id": "order",
  "domain": "lifecycle",
  "name": "order_lifecycle",
  "display_name": "订单生命周期",
  "description": "订单创建、支付、关闭和取消",
  "status": "active"
}
```

### 6.3 `dict_concepts`

保存可被查询和映射的具体业务概念。核心字段：`concept_id`、`domain_id`、`concept`、`name`、`display_name`、`type`、`aliases`、`entry_rules`、`status`。`type` 与 `biz_mapping.document_type` 保持一致，取 `flow`、`capability`、`rule` 或 `integration`；`entry_rules` 用于从代码图匹配入口。该表描述“业务上有什么概念”，不直接保存最终代码定位结果或图遍历规则。

#### `dict_concepts` 字段说明

| 字段                        | 类型     | 必填 | 说明                                                   |
| --------------------------- | -------- | ---- | ------------------------------------------------------ |
| `concept_id`              | string   | 是   | 概念稳定标识                                           |
| `domain_id`               | string   | 是   | 所属领域                                               |
| `concept`                 | string   | 是   | 概念编码                                               |
| `name` / `display_name` | string   | 是   | 内部名称和显示名称                                     |
| `type`                    | enum     | 是   | `flow` / `capability` / `rule` / `integration` |
| `aliases`                 | string[] | 否   | 同义词和检索词                                         |
| `entry_rules`             | object[] | 否   | 代码入口匹配规则                                       |
| `status`                  | enum     | 是   | `active` / `deprecated`                            |

示例

entry_types匹配规则示例`package_start_with`包路径前缀匹配`repo|com.xxx.returns.normal.*class_name_equals`全限定类名精确匹配`repo|com.xxx.ReturnControllermethod_name_equals`全限定类名#方法名精确匹配`repo|com.xxx.Class#method`

**规则格式**：`{仓库名}|{路径}`，仓库名对应项目配置中的仓库映射。

```json
{
  "concept_id": "order.lifecycle.timeout_close",
  "domain_id": "order.lifecycle",
  "concept": "timeout_close",
  "name": "order_timeout_close",
  "display_name": "订单超时关闭",
  "type": "flow",
  "aliases": [
    "超时关单",
    "自动关单",
    "订单支付超时"
  ],
  "entry_rules": [
    {
      "rule_type": "class_method",
      "package_starts_with": "com.example.order",
      "class_name_equals": "OrderTimeoutConsumer",
      "method_name_equals": "onMessage"
    }
  ],
  "status": "active"
}
```

### 6.4 `biz_mapping`

`biz_mapping` 是业务层核心表，保存一份业务需求对应的完整业务语义和代码定位结果。字段分为四组：标识与层级（`mapping_id`、`biz_id`、`scope_id`/`domain_id`/`concept_id`、`context_id`）；语义文档（`document_type`、`title`、`requirement`、`summary`、`preconditions`、`trigger`、`steps`、`state_changes`、`data_changes`、`side_effects`）；代码引用（按需物化的 `nodes`、`edges`）；证据和生命周期（`evidence_refs`、`status`、`confirmed_by`、`created_at`、`updated_at`、`stale_reason`）。

`document_type` 取 `flow`、`capability`、`rule` 或 `integration`，用于区分业务文档类型。`steps` 是业务流程的主要组织结构，保存 `step_type`、顺序、依赖关系、业务含义以及节点/边引用；`nodes` 和 `edges` 是可选的派生代码引用索引。图展开由 `traverse_graph` 在查询时执行，不保存到业务映射中。`status` 至少支持 `candidate`、`accepted`、`stale` 和 `rejected`；只有 `accepted` 的记录才能作为默认业务结论返回。
不同 `document_type` 共享同一套字段，但语义重点不同。`capability` 不要求独立业务触发器，重点描述可复用能力的输入、输出、前置条件、保证、实现步骤和副作用；同一能力可以被多个 `flow` 文档引用。

该表支持 `append`、`upsert`、`remove`、`get` 和 `reverse`；`reverse` 可按 `node_id` 或 `edge_id` 反查业务映射。代码变化后重新匹配步骤中的 `node_ids`/`edge_ids`，受影响的业务映射标记为 `stale`，待重新确认。

#### `biz_mapping` 字段说明

| 字段                                          | 类型     | 必填       | 说明                                                                                         |
| --------------------------------------------- | -------- | ---------- | -------------------------------------------------------------------------------------------- |
| `mapping_id`                                | string   | 是         | 映射文档稳定标识                                                                             |
| `biz_id`                                    | string   | 是         | 业务概念/场景标识                                                                            |
| `scope_id` / `domain_id` / `concept_id` | string   | 是         | 业务目录层级引用                                                                             |
| `context_id`                                | string   | 是         | 业务场景标识                                                                                 |
| `title` / `requirement` / `summary`     | string   | 是         | 标题、原始需求和业务摘要                                                                     |
| `document_type`                             | enum     | 是         | `flow` / `capability` / `rule` / `integration`                                       |
| `preconditions`                           | object[] | 否         | 前置条件；优先写入对应 `step`，仅流程级共同条件写在文档顶层                                 |
| `trigger`                                 | object   | 按类型     | 触发方式；`flow` 通常必填，其他 `document_type` 按需填写                                    |
| `steps`                                     | object[] | 是         | 有序步骤，固定包含 `step_id`、`step_type`、`order`、`meaning`、`node_ids`；可包含依赖、边、条件和影响 |
| `state_changes` / `data_changes`          | object[] | 否         | 状态转换和数据变化                                                                           |
| `side_effects`                              | object[] | 否         | 通知、库存和外部调用等副作用                                                                 |
| `nodes` / `edges`                         | object[] | 否（派生） | 由 `steps[].node_ids` / `edge_ids` 汇总生成的关联代码索引，用于快速获取完整代码范围和反查；不独立维护 |
| `evidence_refs`                             | string[] | 是         | 业务语义和代码定位证据                                                                       |
| `status`                                    | enum     | 是         | `candidate` / `accepted` / `stale` / `rejected`                                      |
| `confirmed_by`                              | string   | 接受后必填 | 确认人或确认主体                                                                             |
| `created_at` / `updated_at`               | datetime | 是         | 创建和更新时间                                                                               |
| `stale_reason`                              | string   | 失效时必填 | 失效原因                                                                                     |

`steps` 是业务路径和流程组织结构，不额外区分 `path` 类型。每个步骤可以引用一个或多个节点和边，也可以通过 `depends_on` 表达分支和汇聚。需要临时扩展代码关系时，由 Query Skill 调用 `traverse_graph`，不改变已确认业务映射。

#### `steps[]` 数据契约

`steps[]` 是 `biz_mapping` 的业务组织主体：一个对象代表一条业务步骤，关联该步骤涉及的代码节点、关系边，以及该步骤的业务说明、条件和影响。`steps` 是唯一的业务过程事实来源；顶层的 `nodes`、`edges`、`state_changes`、`data_changes`、`side_effects` 若保留，只能由步骤内容汇总生成，用于反查或筛选，不应独立维护。

顶层 `nodes`、`edges` 的派生结构如下。它们不是 `biz_mapping` 的必要持久化字段；当存储或查询引擎能够高效遍历 `steps[]` 时，可以在接口响应中动态汇总。需要物化以加速获取完整代码范围或反向检索时，每个对象至少保存标识和来源步骤。

```json
{
  "nodes": [
    {
      "node_id": "order-service-close-if-unpaid",
      "step_ids": ["validate_close_condition", "close_order"]
    },
    {
      "node_id": "order-repository-mark-closed",
      "step_ids": ["close_order"]
    }
  ],
  "edges": [
    {
      "edge_id": "edge-close-if-unpaid-to-mark-closed",
      "step_ids": ["close_order"]
    }
  ]
}
```

每个步骤使用以下固定结构：

```json
{
  "step_id": "close_order",
  "order": 3,
  "step_type": "state_change",
  "depends_on": ["validate_close_condition"],
  "meaning": "将满足条件的订单更新为已关闭",
  "node_ids": [
    "order-service-close-if-unpaid",
    "order-repository-mark-closed"
  ],
  "edge_ids": [
    "edge-close-if-unpaid-to-mark-closed"
  ],
  "preconditions": [
    {
      "condition_type": "state",
      "subject": "Order.status",
      "operator": "equals",
      "expected_value": "PENDING_PAYMENT",
      "description": "订单仍处于待支付状态",
      "node_id": "order-service-close-if-unpaid"
    }
  ],
  "state_changes": [
    {
      "entity_type": "Order",
      "field": "status",
      "from": "PENDING_PAYMENT",
      "to": "CLOSED",
      "node_id": "order-repository-mark-closed"
    }
  ],
  "related_mappings": [
    {
      "mapping_id": "mapping-order-close-rule",
      "relation_type": "guarded_by_rule",
      "meaning": "受自动关单规则约束"
    }
  ]
}
```

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `step_id` | string | 是 | 映射内部的稳定步骤标识，供 `depends_on` 和顶层汇总项引用 |
| `order` | integer | 是 | 主路径展示顺序；分支步骤可相同，实际依赖关系由 `depends_on` 表达 |
| `step_type` | enum | 是 | `trigger` / `decision` / `action` / `state_change` / `data_change` / `integration` / `side_effect` |
| `depends_on` | string[] | 否 | 当前步骤依赖的 `step_id`，用于表达分支、汇聚或异步前后关系 |
| `meaning` | string | 是 | 面向业务的步骤含义 |
| `node_ids` | string[] | 是 | 实现该步骤的代码节点；至少一个 |
| `edge_ids` | string[] | 否 | 说明节点间调用、读写、发布等关系的代码边 |
| `preconditions` | object[] | 否 | 仅属于该步骤的前置条件，结构见后文条件契约 |
| `state_changes` / `data_changes` / `side_effects` | object[] | 否 | 该步骤产生的状态变化、数据变化和外部影响，结构见后文对应契约 |
| `related_mappings` | object[] | 否 | 本步骤复用的能力、规则或子流程映射 |

#### `state_changes`、`data_changes` 与 `side_effects` 数据契约

这三个字段都使用对象数组。`state_changes` 描述业务实体的状态如何变化，例如订单从 `PENDING_PAYMENT` 变为 `CLOSED`；`data_changes` 描述数据被创建、读取、更新、删除或转换了什么，例如写入关单记录；`side_effects` 描述流程对外部系统或基础设施产生的可观察影响，例如释放库存、发布消息或发送通知。

它们应优先作为对应 `steps[]` 的属性保存；只有需要跨步骤汇总或按影响类型独立查询时，才在 `biz_mapping` 顶层保存汇总数组。顶层汇总项必须通过 `step_id` 指回具体步骤，必要时通过 `node_id` 指回实现代码节点。

`state_changes` 的固定结构如下：

```json
[
  {
    "entity_type": "Order",
    "entity_id_source": "orderId",
    "field": "status",
    "from": "PENDING_PAYMENT",
    "to": "CLOSED",
    "condition": "订单未支付且超时",
    "step_id": "close_order",
    "node_id": "order-repository-mark-closed"
  }
]
```

其中 `entity_type` 和 `field` 必填；`entity_id_source`、`from`、`to`、`condition` 按实际情况填写。创建新实体时 `from` 可以为空。

`data_changes` 的固定结构如下：

```json
[
  {
    "operation": "create",
    "data_type": "OrderCloseRecord",
    "target": "order_close_record",
    "purpose": "记录自动关单审计信息",
    "step_id": "close_order",
    "node_id": "order-close-record-repository-save"
  }
]
```

`operation` 必须取 `create`、`read`、`update`、`delete` 或 `transform`；`data_type`、`target` 和 `purpose` 必填；更新或转换时可填写 `before` 与 `after`。

`side_effects` 的固定结构如下：

```json
[
  {
    "effect_type": "event_publish",
    "target_system": "OrderEventBus",
    "operation": "OrderClosed",
    "purpose": "通知下游订单已关闭",
    "step_id": "release_and_notify",
    "node_id": "order-event-publisher-publish-closed"
  }
]
```

`effect_type` 必须取 `event_publish`、`external_call`、`inventory_release`、`notification`、`cache_invalidate` 或 `compensation`；`operation` 和 `purpose` 必填，`target_system` 按是否存在外部目标填写。

#### `trigger` 与 `preconditions` 数据契约

`trigger` 表示“什么事件使这份业务流程开始执行”。它是一个固定结构的对象；通过 `trigger_type` 区分 HTTP、消息、事件、定时任务、内部调用和人工操作。`source` 按触发类型填写请求路径、Topic、事件名、Cron 表达式或调用来源；`entry_node_id` 在已定位代码入口时填写；`description` 用业务语言说明触发语义。

```json
{
  "trigger_type": "message",
  "source": "order-timeout",
  "entry_node_id": "order-timeout-consumer-on-message",
  "description": "收到订单超时消息后启动自动关单流程"
}
```

`trigger_type` 允许值为 `http`、`message`、`event`、`schedule`、`internal_call` 和 `manual`。例如 HTTP 触发的 `source` 可以是 `POST /orders/{orderId}/cancel`；定时任务的 `source` 可以是 `0 */5 * * * ?`。`flow` 通常必须填写 `trigger`；`capability`、`rule` 和 `integration` 没有独立入口时可以不填。

`preconditions` 表示“流程或步骤已被触发后，继续执行前必须成立的条件”。它必须是固定结构的对象数组，以支持一个流程同时具有状态、时间、权限等多个条件。字段含义如下：`condition_type` 表示条件类别，取 `state`、`time`、`exists`、`permission`、`amount` 或 `custom`；`subject` 是被判断的业务对象、字段或派生指标；`operator` 是比较操作；`expected_value` 是期望值，在 `exists` 等不需要比较值的操作中可省略；`description` 是面向业务的解释；`node_id` 可选，用于定位实际执行该判断的代码节点。

```json
[
  {
    "condition_type": "state",
    "subject": "Order.status",
    "operator": "equals",
    "expected_value": "PENDING_PAYMENT",
    "description": "订单仍处于待支付状态",
    "node_id": "order-service-close-if-unpaid"
  },
  {
    "condition_type": "time",
    "subject": "payment_elapsed_minutes",
    "operator": "greater_than_or_equal",
    "expected_value": 30,
    "description": "订单未支付时间不少于 30 分钟",
    "node_id": "order-service-close-if-unpaid"
  }
]
```

条件应优先放在实际执行判断的 `step.preconditions` 中；只有该条件对整条流程都成立、且不属于某一个特定步骤时，才放在顶层 `preconditions`。例如“订单仍处于待支付状态”属于“判断是否允许关单”步骤，而不是流程中每个步骤的公共前提。

业务文档之间的复用和组合关系应优先放在对应步骤的 `related_mappings` 中，不替代 `nodes`/`edges`。这样可以明确哪一步使用了哪个能力、规则或子流程。

```json
[
  {
    "mapping_id": "mapping-inventory-release",
    "relation_type": "uses_capability",
    "meaning": "复用库存释放能力"
  },
  {
    "mapping_id": "mapping-order-close-rule",
    "relation_type": "guarded_by_rule",
    "meaning": "受自动关单规则约束"
  }
]
```

#### `capability` 类型约束

当 `document_type=capability` 时，建议按以下规则解释字段：

| 字段                                                           | `capability` 规则                                                   |
| -------------------------------------------------------------- | --------------------------------------------------------------------- |
| `context_id`                                                 | 可选；能力通常跨多个业务场景复用，场景专属能力才填写                  |
| `preconditions`                                              | 建议必填，描述输入约束、状态要求和幂等前提                            |
| `trigger`                                                    | 非必填；能力通常由其他流程或服务调用                                  |
| `steps`                                                      | 建议填写，描述能力内部行为、数据处理和外部调用；不要求从 trigger 开始 |
| `state_changes`                                              | 描述能力直接造成的状态变化                                            |
| `data_changes`                                               | 描述输入、输出、读写和转换的数据                                      |
| `side_effects`                                               | 描述通知、外部调用、重试和补偿等影响                                  |
| `nodes` / `edges`                                          | 必填，引用能力实现涉及的物理节点和边                                  |
| `related_mappings`                                           | 不作为文档级字段；具体复用关系放在对应`step.related_mappings` 中    |

#### `rule` 类型约束

当 `document_type=rule` 时，文档描述业务判断、约束或决策条件，不要求形成完整执行流程。它通常被 `flow` 的某个决策步骤引用，用于说明“什么条件下允许、禁止或决定什么行为”。

| 字段                                                           | `rule` 规则                                                       |
| -------------------------------------------------------------- | ------------------------------------------------------------------- |
| `context_id`                                                 | 通常必填，表示规则适用的业务场景                                    |
| `preconditions`                                              | 通常必填，描述规则输入条件和前置约束                                |
| `trigger`                                                    | 可选，表示规则被评估的时机或调用位置                                |
| `steps`                                                      | 可选；需要解释多段判断逻辑时填写，`step_type` 通常为 `decision` |
| `state_changes`                                              | 通常为空；规则本身不执行状态变更                                    |
| `data_changes`                                               | 可选，描述规则读取的数据或计算出的中间结果                          |
| `side_effects`                                               | 通常为空；规则不应直接产生业务副作用                                |
| `nodes` / `edges`                                          | 必填，引用实现判断逻辑的代码节点和边                                |
| `evidence_refs`                                              | 必填，证明规则来源、条件和实现位置                                  |

规则的核心内容可以结构化表达为：

```json
{
  "inputs": [
    {"name": "order.status", "source": "Order.status", "type": "OrderStatus"},
    {"name": "payment_elapsed_minutes", "source": "Order.created_at", "type": "integer"}
  ],
  "conditions": [
    {"field": "order.status", "operator": "equals", "value": "PENDING"},
    {"field": "payment_elapsed_minutes", "operator": ">=", "value": 30}
  ],
  "decision": {
    "on_match": "ALLOW_CLOSE",
    "on_mismatch": "REJECT_CLOSE"
  }
}
```

在 `flow` 中引用规则时，引用放在实际执行判断的步骤内：

```json
{
  "step_id": "step-02",
  "step_type": "decision",
  "meaning": "判断是否允许关单",
  "related_mappings": [
    {
      "mapping_id": "mapping-order-close-rule",
      "relation_type": "guarded_by_rule"
    }
  ]
}
```

能力的输入、输出和保证可以放在 `summary` 或 `preconditions` 的结构化内容中：

```json
{
  "inputs": [
    {"name": "order_id", "type": "string", "required": true}
  ],
  "outputs": [
    {"name": "release_result", "type": "ReleaseResult"}
  ],
  "guarantees": [
    "同一订单重复调用不会重复释放库存"
  ]
}
```

#### `flow` 类型约束

当 `document_type=flow` 时，文档描述一条具有明确触发条件、执行步骤和业务结果的完整流程。`flow` 的步骤是业务组织结构，节点和边是步骤对应的物理代码引用。

| 字段                                                           | `flow` 规则                                                                                                       |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `context_id`                                                 | 通常必填，用于区分同一概念下的不同流程场景                                                                          |
| `preconditions`                                              | 建议必填，描述流程开始前必须满足的业务条件                                                                          |
| `trigger`                                                    | 必填，描述 HTTP、MQ、Job、Event 或内部调用等触发来源                                                                |
| `steps`                                                      | 必填，至少包含触发或入口步骤；每步包含`step_type`、`order`、`depends_on`、`meaning`、`nodes` 和 `edges` |
| `state_changes`                                              | 存在状态流转时必填，描述状态的前后值和条件                                                                          |
| `data_changes`                                               | 流程产生数据读写或转换时填写                                                                                        |
| `side_effects`                                               | 存在通知、库存、外部调用或补偿时填写                                                                                |
| `nodes` / `edges`                                          | 必填，覆盖流程步骤涉及的物理节点和边，不要求包含整个仓库或完整调用图                                                |
| `related_mappings`                                           | 不作为文档级字段；具体复用关系放在对应`step.related_mappings` 中                                                  |

#### `integration` 类型约束

当 `document_type=integration` 时，文档描述业务与外部系统或基础设施之间的一次集成交互。它重点说明调用对象、协议契约、请求/响应、可靠性策略和失败处理，不要求描述完整业务流程。

| 字段                                                           | `integration` 规则                                                                               |
| -------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `context_id`                                                 | 可选；只有集成行为限定在特定业务场景时才填写                                                       |
| `preconditions`                                              | 可选，描述调用前的业务或技术条件                                                                   |
| `trigger`                                                    | 可选，描述由内部方法、事件、消息或任务触发的方式                                                   |
| `steps`                                                      | 建议填写，至少包含请求、响应、重试或降级步骤；`step_type` 通常为 `integration` 或 `decision` |
| `state_changes`                                              | 描述集成结果导致的本地状态变化，存在时填写                                                         |
| `data_changes`                                               | 描述请求、响应以及本地数据读写或转换                                                               |
| `side_effects`                                               | 建议填写，描述外部系统影响、通知、重试和补偿行为                                                   |
| `nodes` / `edges`                                          | 必填，至少引用一个`Integration` 节点和一条跨边界关系                                             |
| `evidence_refs`                                              | 必填，证明外部契约和代码实现位置                                                                   |

集成文档建议保存以下结构化内容：

```json
{
  "external_system": "InventoryService",
  "protocol": "RPC",
  "operation": "release",
  "request_schema": {"order_id": "string"},
  "response_schema": {"success": "boolean"},
  "reliability": {
    "timeout_ms": 3000,
    "max_retry_attempts": 2,
    "idempotent": true,
    "fallback": "publish_compensation_event"
  }
}
```

`integration` 可以被 `flow` 的具体步骤引用：

```json
{
  "step_id": "step-05",
  "step_type": "integration",
  "meaning": "释放订单锁定的库存",
  "related_mappings": [
    {
      "mapping_id": "mapping-inventory-release-rpc",
      "relation_type": "uses_integration"
    }
  ]
}
```

`flow` 示例：

```json
{
  "document_type": "flow",
  "context_id": "timeout",
  "title": "订单超时自动关单",
  "trigger": {
    "kind": "MQ",
    "topic": "order.timeout"
  },
  "steps": [
    {
      "step_id": "step-01",
      "step_type": "trigger",
      "order": 1,
      "depends_on": [],
      "meaning": "接收订单超时消息",
      "nodes": [{"node_id": "node-timeout-consumer", "role": "trigger"}],
      "edges": []
    },
    {
      "step_id": "step-02",
      "step_type": "behavior",
      "order": 2,
      "depends_on": ["step-01"],
      "meaning": "关闭订单并更新状态",
      "nodes": [{"node_id": "node-close-order", "role": "behavior"}],
      "edges": [{"edge_id": "edge-close-status"}]
      ,"related_mappings": [
        {
          "mapping_id": "mapping-order-close-rule",
          "relation_type": "guarded_by_rule",
          "meaning": "受自动关单规则约束"
        }
      ]
    }
  ],
  "state_changes": [
    {"entity": "Order", "from": "PENDING", "to": "CLOSED"}
  ],
  "nodes": [
    {"node_id": "node-timeout-consumer"},
    {"node_id": "node-close-order"}
  ],
  "edges": [
    {"edge_id": "edge-close-status"}
  ]
}
```

#### JSON 字段结构示例


`evidence_refs` 保存证据对象的稳定引用；证据详情仍存放在 EvidenceStore，不在 `biz_mapping` 中复制源码内容：

```json
[
  {
    "evidence_id": "ev-001",
    "ref_type": "node",
    "ref_id": "node-close-order",
    "file_path": "src/order/OrderService.java",
    "line_range": "80-105",
    "source_revision": "commit-a"
  }
]
```

#### `nodes` 与 `edges` 派生索引

`nodes` 和 `edges` 由 `steps[].node_ids`、`steps[].edge_ids` 汇总生成，用于根据业务映射快速获取完整代码范围或执行反查。每个派生节点对象至少包含 `node_id` 和 `step_ids`；每个派生边对象至少包含 `edge_id` 和 `step_ids`。图遍历不依赖这些索引，由 `traverse_graph` 在单次查询中接收 `start_node_ids` 与 `traversal_policy` 后执行。

### 6.5 业务映射倒排索引 `business_fts`

为避免每次业务查询都遍历 `dict` 与全部 `biz_mapping`，存储层维护“业务词 -> 已确认业务映射”的倒排索引。它只负责从查询词、别名和场景召回候选 `biz_mapping`，不复制代码节点、代码边、图路径或证据；命中后回读 `biz_mapping.steps[]`，由业务映射返回已组织好的业务结果和对应代码范围。

```text
“超时自动关单”
  -> concept: 关单
  -> context: 超时自动关单
  -> biz_mappings: [mapping-order-timeout-close]
  -> 回读 mapping-order-timeout-close.steps[]
  -> 获得已确认的业务步骤、node_ids、edge_ids 与证据引用
```

逻辑集合 `business_fts` 至少保存：`term`、`normalized_term`、`repository_id`、`scope_id`、`domain_id`、`concept_id`、`context_id`、`biz_mappings` 和 `status`。`term` 覆盖概念名称、别名、场景名称及经确认的检索标签；`normalized_term` 用于大小写、空白和同义表述归一化。`biz_mappings` 是一个聚合数组，每个对象至少包含 `mapping_id`，可附带 `biz_id` 和 `document_type` 以减少回读前的筛选成本。

倒排索引由已确认的 `dict` 与 `biz_mapping` 生成。它不得自行创建业务概念或推断 context；查询命中后必须回读正式业务映射，返回其中的步骤、代码引用与证据。`dict` 或映射变化时，相关索引项必须重建或标记 `stale`；未确认或过期索引项不得作为默认可信结果返回。

#### `business_fts` 字段说明

| 字段                                          | 类型         | 必填 | 说明                     |
| --------------------------------------------- | ------------ | ---- | ------------------------ |
| `term` / `normalized_term`                | string       | 是   | 原始检索词和归一化检索词 |
| `repository_id`                             | string       | 是   | 所属代码仓库             |
| `scope_id` / `domain_id` / `concept_id` | string       | 是   | 业务目录定位             |
| `context_id` | string | 是 | 业务场景定位 |
| `biz_mappings` | object[] | 是 | 此词项命中的已确认业务映射；每项至少包含 `mapping_id`，可附带 `biz_id`、`document_type` |
| `status` / `stale`                        | enum/boolean | 是   | 索引项状态和是否失效     |

示例：

```json
{
  "term": "超时关单",
  "normalized_term": "订单超时关闭",
  "repository_id": "order-service",
  "scope_id": "order",
  "domain_id": "order.lifecycle",
  "concept_id": "order.lifecycle.timeout_close",
  "context_id": "unpaid-order-timeout",
  "biz_mappings": [
    {
      "mapping_id": "mapping-order-timeout-close",
      "biz_id": "order.timeout_close",
      "document_type": "flow"
    }
  ],
  "status": "accepted"
}
```

倒排索引只负责快速召回，不创建业务事实；命中后必须回读 `biz_mapping`。

### 6.6 系统分析任务表 `analysis_runs`

`analysis_runs` 是系统控制层的元数据表，不属于四张代码知识库核心表。它记录一次 Bootstrap 或 Sync 分析任务的 Git 版本边界、执行进度和结果状态。任务进度和恢复依据统一由此表管理；可消费版本、active 指针、`source_revision` 和 `index_revision` 由 `snapshot_catalog` 管理。四张核心代码表只保存其所属快照内的事实，不保存任务标识。

MVP 不单独生成 `run_id`；同一仓库的 `target_commit` 作为一次分析任务的业务标识。对同一 `target_commit` 的重试直接更新原任务记录，不并行保留多份任务结果。

一次增量分析使用上一次成功任务的 `target_commit` 作为本次 `base_commit`：

```text
上一次成功任务：target_commit = git:4f2a9c1
本次目标版本：  target_commit = git:8b17de2

git diff git:4f2a9c1 git:8b17de2
  -> 解析变更文件和受影响节点
  -> 更新 node / edge / node_semantic / semantic_fts
```

#### `analysis_runs` 字段说明

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `repository_id` | string | 是 | 所属代码仓库 |
| `run_type` | enum | 是 | `bootstrap` / `incremental` |
| `base_commit` | string | 增量时必填 | Git diff 的起点；全量构建可为空 |
| `target_commit` | string | 是 | 本次分析目标 Git commit，例如 `git:8b17de2` |
| `status` | enum | 是 | `pending` / `running` / `completed` / `failed` / `cancelled` |
| `progress` | object | 是 | 文件、节点、边和语义索引的处理进度 |
| `error_message` | string | 否 | 失败或取消原因 |
| `created_at` / `started_at` / `completed_at` | datetime | 是/否/否 | 任务创建、开始和结束时间 |

`progress` 可以保存总量与已处理量，例如：

```json
{
  "files_total": 1200,
  "files_changed": 18,
  "files_processed": 18,
  "nodes_processed": 126,
  "edges_processed": 240,
  "semantic_processed": 126,
  "fts_rebuilt": 42
}
```

分析任务执行期间，结果不作为默认业务查询结果；任务完成后才将当前结果切换为新版本。任务失败或取消时，保留任务记录用于诊断，继续使用上一次 `completed` 任务的结果。

### 6.7 快照目录与 staging 工件 `snapshot_catalog` / `artifact_manifest`

`analysis_runs` 负责分析过程，`snapshot_catalog` 负责可消费版本，二者不能混用。一次 Bootstrap 或 Sync 先创建 staging 快照和工件清单；只有同一清单中的 node、edge、node_semantic、semantic_fts、业务索引和 evidence 均通过校验，才可通过原子切换成为 active published 快照。查询只能读取 `published` 快照，禁止拼接不同快照的对象。

`artifact_manifest` 是 staging 的完整性边界，至少保存：`manifest_id`、`repository_id`、`analysis_target_commit`、`scope`、`parser_version`、`config_version`、工件批次、每类工件数量、`payload_hash`、覆盖率、截断信息、校验错误和状态。工件导入时必须校验 schema、稳定 ID、节点归属、边矩阵、引用节点、证据存在性、重复记录和哈希；存在冲突、缺证、未解析范围或覆盖率不满足发布策略时，只能保留 staging 或 rejected 状态。

| `snapshot_catalog` 字段 | 说明 |
| --- | --- |
| `snapshot_id` | 稳定快照标识；作为当前设计中 `index_revision` 的可读实现标识 |
| `repository_id` / `source_revision` / `config_version` | 仓库、固定 Git commit 和解析/索引/模型配置版本 |
| `parent_snapshot_id` | 父已发布快照；首次构建为空 |
| `manifest_id` / `artifact_hashes` | 对应工件清单及 node、edge、semantic、FTS、evidence 的完整性哈希 |
| `coverage` / `truncation` | 解析、关系、证据覆盖与未完成原因 |
| `status` | `staging` / `published` / `rejected` / `superseded` |
| `created_at` / `published_at` | 创建和发布时刻 |

`publish` 必须接收 `manifest_id`、`expected_parent_snapshot_id` 和发布策略。服务端先确认目标 staging 的分析任务已完成、所有工件同版本、必填校验通过、无未解决冲突，并验证 active 指针仍等于 `expected_parent_snapshot_id`；通过后在单个事务中创建/更新目录、切换 active 指针并标记目标为 `published`。任何校验或 CAS 失败都不得改变 active 指针。

### 6.8 失效事件 `stale_events`

对象上的 `stale` / `stale_reason` 是当前可用性状态；`stale_events` 是不可变审计链，记录状态为什么变化。Sync 识别 A/M/D/R 变更后，先创建 stale 事件，再把受影响 node、edge、node_semantic、semantic_fts 或 biz_mapping 标记失效。受影响业务映射在重新分析、证据校验和人工确认完成前不得恢复为 `accepted`。

| 字段 | 说明 |
| --- | --- |
| `stale_event_id` | 稳定事件标识 |
| `repository_id` / `object_type` / `object_id` | 受影响对象定位 |
| `dependency_type` | `source_file` / `node` / `edge` / `semantic` / `mapping` / `config` |
| `old_snapshot_id` / `new_snapshot_id` | 失效前后快照边界 |
| `reason` / `changed_paths` | 失效原因和 A/M/D/R 源文件范围 |
| `replacement_refs` | 可替代节点、边、证据或映射；未确认时为空 |
| `status` / `created_at` / `resolved_at` | `open` / `resolved` / `dismissed` 与生命周期时间 |

### 6.9 审计、查询追踪与评测运行元数据

以下记录属于控制面元数据，不是代码图或业务事实来源：

| 集合 | 最小字段 | 作用 |
| --- | --- | --- |
| `confirmation_audit` | `audit_id`、操作主体、对象类型/ID、决策、`expected_version`、结果版本、证据、原因、快照、时间 | 追溯确认、拒绝及并发冲突处理 |
| `query_trace` | `query_trace_id`、请求哈希、term plan、遍历策略、快照、命中摘要、截断/降级、耗时、token 成本、时间 | 复现查询并定位召回、策略或成本问题；默认不保存完整源码片段 |
| `evaluation_runs` | `evaluation_run_id`、golden set 版本、快照、`tool_version`、配置版本、指标、失败样本、阈值结果、报告引用 | 以黑盒方式比较准确率、召回率、新鲜度、延迟和成本 |

审计和追踪记录不得反向修改 `node`、`edge`、`node_semantic`、`semantic_fts` 或 `biz_mapping` 的事实内容；它们仅提供可追溯性、诊断和评测依据。

## 7. 核心运行链路

```text
自然语言业务问题
  -> 识别业务概念和别名
  -> 返回可用业务场景与候选范围
  -> 用户/AI 确认场景
  -> 返回绑定快照、场景和 node_scope 的 document_id/context_id
  -> 在 node_scope 内查询节点、边和路径
  -> 汇总 purpose、semantics、匹配原因和 evidence
  -> 校验源码版本与证据哈希
  -> 返回可追溯结果
```

若概念或场景无法唯一确定，系统必须显式返回歧义；若没有可信映射，可返回结构搜索候选，但必须标记为候选而非业务结论。后续查询必须使用已确认 `biz_mapping` 的 `document_id`、`context_id` 和 `node_scope`，不得跨业务场景拼接结果。

## 8. 代码图逻辑存储模型

MVP 的代码知识库物理层保留四张核心表：`node`、`edge`、`node_semantic` 和 `semantic_fts`；系统控制层另有 `analysis_runs` 表。`node` 与 `edge` 保存可由代码解析验证的事实；`node_semantic` 保存对节点的业务解释；`semantic_fts` 是从已接受节点语义物化生成的倒排索引，用于从自然语言业务词反向召回节点。`analysis_runs` 负责 Git commit、分析进度和任务状态，四张核心表只保存当前结果。完整业务流程、场景和人工确认结果仍由上层 `biz_mapping` 管理，不与代码知识库表混淆。

```text
自然语言问题
  -> semantic_fts：术语 -> 候选节点
  -> node_semantic：命中原因、业务摘要与证据
  -> node / edge：受约束地扩展代码关系
  -> evidence：返回可验证的代码位置与版本
```

### 8.1 node

`node` 保存代码事实，不保存 AI 推断或人工确认的完整业务结论。MVP 保留六类顶层节点：`Contract`、`Trigger`、`Behavior`、`Data`、`State`、`Integration`；方法、接口、实体、枚举、MQ、RPC 等通过 `sub_kind` 表达。

| 类型 | 含义 | 典型对象 |
| --- | --- | --- |
| `Contract` | 对外或跨模块暴露的契约 | REST API、RPC 接口、Service Interface、事件契约 |
| `Trigger` | 触发业务流程执行的入口 | HTTP 请求、MQ 消息、定时任务、领域事件、Job |
| `Behavior` | 执行决策和动作的代码行为 | 方法、Service、Domain Service、Use Case、Handler |
| `Data` | 被读取、写入、转换或持久化的数据 | Entity、DTO、VO、数据库表、缓存对象、消息体 |
| `State` | 业务对象或流程所处的状态及状态转换 | OrderStatus、状态机、状态转换规则 |
| `Integration` | 与外部系统或基础设施的交互 | RPC Client、HTTP Client、MQ Producer、支付/库存适配器 |

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `node_id` | string | 是 | 稳定节点标识 |
| `repository_id` | string | 是 | 所属仓库 |
| `kind` / `sub_kind` | enum/string | 是/否 | 顶层节点类型及细分类型 |
| `name` / `qualified_name` | string | 是 | 简称和源码限定名称 |
| `signature` | string | 条件必填 | 方法、构造器或重载对象必填 |
| `file_path`、`start_line`、`end_line` | string/integer | 是 | 相对路径和源码范围 |
| `language` | string | 是 | 源码语言 |
| `payload` | object | 条件必填 | 按 `kind` 校验的类型专属静态事实；各类型 schema 见下表 |
| `evidence_refs` | string[] | 是 | EvidenceStore 引用 |
| `status` / `stale` / `stale_reason` | enum/boolean/string | 是/是/否 | 节点状态及失效信息 |

`payload` 不是自由 JSON。其字段随 `kind` 改变，写入时必须按对应 schema 校验；未列出的扩展字段应使用命名空间。`payload` 只能保存从源码、注解、接口定义或受版本控制配置中直接提取的事实，不能写入 AI 归纳的业务职责、业务前置条件、推测的调用目的或运行期观测数据；此类内容分别归入 `node_semantic`、`edge.semantics` 或独立运行观测系统。

| `kind` | `payload` 最小字段 | 可选字段 | 说明 |
| --- | --- | --- | --- |
| `Contract` | `contract_kind`、`protocol`、`operation` | `request_schema_ref`、`response_schema_ref`、`event_schema_ref`、`version` | 描述 REST/RPC/事件/Service Interface 等契约及其静态输入输出 schema 引用 |
| `Trigger` | `trigger_kind` | `http_method`、`route`、`topic`、`consumer_group`、`schedule`、`event_type`、`binding_config_ref` | 描述 HTTP、MQ、Job、定时任务或领域事件的绑定方式；不同 `trigger_kind` 决定应出现的字段 |
| `Behavior` | `declaring_type`、`parameter_types`、`return_type` | `annotations`、`modifiers`、`declared_exceptions`、`transaction_annotation` | 描述方法、Handler 或 Use Case 的声明事实；“订单关闭核心逻辑”等业务结论不在此处保存 |
| `Data` | `data_kind` | `fields`、`table_name`、`column_mappings`、`serialization_format`、`cache_key_pattern`、`schema_ref` | 描述实体、DTO、表、缓存对象或消息体的结构和持久化/序列化映射 |
| `State` | `state_kind`、`values` | `initial_values`、`terminal_values`、`declared_transition_refs`、`state_machine_ref` | 描述枚举、状态机定义或显式声明的状态值；由代码路径推断出的实际转移关系属于 `node_semantic` 或 `edge` |
| `Integration` | `integration_kind`、`protocol` | `client_type`、`operation`、`endpoint_config_ref`、`topic`、`timeout_config_ref`、`retry_config_ref`、`auth_config_ref` | 描述 RPC/HTTP Client、MQ Producer 或适配器的静态接入配置。地址、密钥等敏感配置只保存受控配置引用，禁止复制明文凭据 |

`payload` 示例的最小形态如下：

```json
{
  "kind": "Trigger",
  "sub_kind": "kafka_consumer",
  "payload": {
    "trigger_kind": "MQ",
    "topic": "order.timeout",
    "consumer_group": "order-service",
    "binding_config_ref": "config:application.yml#spring.kafka"
  }
}
```

例如，`OrderService#closeIfUnpaid` 是 `Behavior` 节点；它的类名、方法签名、源码位置和被解析出的调用关系属于 `node`，而“订单超时关闭核心行为”属于 `node_semantic`。
```json
{
  "node_id": "order-service-close-if-unpaid",
  "repository_id": "order-service",

  "kind": "Behavior",
  "sub_kind": "service_method",

  "name": "closeIfUnpaid",
  "qualified_name": "com.example.order.service.OrderService#closeIfUnpaid",
  "signature": "void closeIfUnpaid(Long orderId)",

  "file_path": "src/main/java/com/example/order/service/OrderService.java",
  "start_line": 12,
  "end_line": 21,
  "language": "java",

  "payload": {
    "annotations": ["@Transactional"],
    "declaring_class": "OrderService",
    "parameter_types": ["Long"],
    "return_type": "void"
  },

  "evidence_refs": [
    "ev-order-service-close-if-unpaid"
  ],

  "status": "active",
  "stale": false
}
```
### 8.2 edge

公共字段：

| 字段                  | 类型     | 必填       | 说明                                                    |
| --------------------- | -------- | ---------- | ------------------------------------------------------- |
| `edge_id`           | string   | 是         | canonical 关系标识                                      |
| `from_node_id`      | string   | 是         | 起点节点                                                |
| `to_node_id`        | string   | 是         | 终点节点                                                |
| `edge_type`         | enum     | 是         | 关系类型，不能把所有关系归并为`calls`                 |
| `relation_key`      | string   | 否         | 区分同一对节点上的不同条件、字段、dispatch key          |
| `tags`              | string[] | 否         | 跨层、动态、异步、越级等关系标签                        |
| `call_sites`        | object[] | 条件必填   | 调用、入口、路由、读写等关系发生位置                    |
| `semantics`         | object   | 是         | 关系作用、影响和交互语义                                |
| `evidence_level`    | enum     | 是         | `static_analysis/ai_inferred/human_confirmed`         |
| `confidence`        | number   | 否         | 技术解析置信度                                          |
| `is_heuristic`      | boolean  | 是         | 是否为启发式或推断关系                                  |
| `evidence_refs`     | string[] | 是         | EvidenceStore 中的证据引用                              |
| `status`            | enum     | 是         | `active/deprecated/rejected`                          |
| `stale`             | boolean  | 是         | 是否已因源码或依赖变化失效                              |
| `stale_reason`      | string   | 否         | 失效原因                                                |

关系约束矩阵（空白单元格默认拒绝）：

| 起点\\ 终点     | `Contract`   | `Trigger` | `Behavior`                                        | `Data`                    | `State`    | `Integration`              |
| --------------- | -------------- | ----------- | --------------------------------------------------- | --------------------------- | ------------ | ---------------------------- |
| `Contract`    | -              | -           | `triggers`                                        | -                           | -            | -                            |
| `Trigger`     | -              | -           | `consumes`                                        | -                           | -            | -                            |
| `Behavior`    | `intercepts` | -           | `calls/dispatches/implements/overrides/registers` | `reads/writes/transforms` | `uses`     | `calls_external/publishes` |
| `Data`        | -              | -           | -                                                   | `relates/composes`        | `typed_as` | -                            |
| `State`       | -              | -           | -                                                   | -                           | `contains` | -                            |
| `Integration` | -              | -           | -                                                   | -                           | -            | -                            |

### 8.3 node_semantic

`node_semantic` 保存单个节点的业务语义解释，是代码事实和业务查询之间的桥梁。它可以由静态规则、AI 推断或人工确认产生；每条记录必须声明来源、证据和状态。一个节点在同一源码版本和索引快照中最多有一条当前语义记录；代码或语义变更后创建新记录，旧记录的 `status` 更新为 `stale`。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `semantic_id` / `node_id` | string | 是 | 语义记录标识及其所属节点 |
| `summary` | string | 是 | 面向查询的简短业务解释 |
| `business_terms` | object[] | 是 | 业务词、归一化词、可选 `concept_id`、词项匹配类型与证据 |
| `semantic_source` | enum | 是 | `static_analysis` / `ai_inferred` / `human_confirmed` |
| `evidence_refs` | string[] | 是 | 支持语义解释的证据引用 |
| `status` | enum | 是 | `candidate` / `accepted` / `rejected` / `stale` |
| `stale_reason` | string | 条件必填 | 仅 `status=stale` 时记录失效原因 |

`node_semantic` 只负责解释“为什么某个业务词会命中这个节点”，不负责保存完整流程的前置条件、输入输出、状态变化或副作用；这些内容应由 `node`、`edge`、路径扩展结果或上层 `biz_mapping` 表达。示例：`OrderService#closeIfUnpaid` 的语义可为“关闭仍处于待支付状态的订单”，`business_terms` 包含“订单超时关闭”“超时关单”“自动关单”。AI 生成的记录初始为 `candidate`；只有 `accepted` 且版本一致的记录才能进入默认倒排索引查询结果。

```json
{
  "semantic_id": "sem-order-service-close-if-unpaid-v1",
  "node_id": "order-service-close-if-unpaid",
  "repository_id": "order-service",

  "summary": "关闭仍处于待支付状态的订单，并在关闭成功后触发库存释放",

  "business_terms": [
    {
      "term": "订单超时关闭",
      "normalized_term": "订单超时关闭",
      "concept_id": "order.lifecycle.timeout_close",
      "match_type": "exact",
      "evidence_refs": [
        "ev-order-service-close-if-unpaid"
      ]
    },
    {
      "term": "超时关单",
      "normalized_term": "订单超时关闭",
      "concept_id": "order.lifecycle.timeout_close",
      "match_type": "alias",
      "evidence_refs": [
        "ev-order-service-close-if-unpaid"
      ]
    },
    {
      "term": "自动关单",
      "normalized_term": "订单超时关闭",
      "concept_id": "order.lifecycle.timeout_close",
      "match_type": "alias",
      "evidence_refs": [
        "ev-order-service-close-if-unpaid"
      ]
    }
  ],

  "semantic_source": "ai_inferred",
  "evidence_refs": [
    "ev-order-service-close-if-unpaid",
    "ev-order-status-pending-closed",
    "ev-inventory-client-release"
  ],

  "status": "accepted"
}
```

### 8.4 semantic_fts

`semantic_fts` 是 `node_semantic` 的派生倒排索引，不是独立维护的业务事实来源。一条记录代表一个业务词项在一个仓库、一个索引快照中的候选节点集合，即 `normalized_term -> nodes[]`。每个 `nodes[]` 元素都绑定其 `node_id`、`semantic_id` 和 `match_type`，使查询可直接按词项得到候选节点及命中依据。`node_semantic`、节点或版本失效时，必须重建受影响词项的整个 `nodes[]`；索引记录不允许保留失效节点作为默认查询结果。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `term` / `normalized_term` | string | 是 | 原始词项和归一化词项 |
| `repository_id` | string | 是 | 所属仓库 |
| `concept_id` | string | 否 | 已确认时关联的业务概念 |
| `nodes` | object[] | 是 | 候选节点集合；每项含 `node_id`、`semantic_id` 和 `match_type`（`exact` / `alias` / `expanded_term`） |
| `status` | enum | 是 | `accepted` / `stale`；只有 `accepted` 可作为默认查询结果 |
| `stale_reason` | string | 条件必填 | 仅 `status=stale` 时记录失效原因 |

例如，查询“超时关单”时，按 `normalized_term=订单超时关闭` 读取一条索引记录，即可得到 `OrderTimeoutConsumer#onMessage`、`OrderService#closeIfUnpaid` 等候选节点及其精确匹配或别名匹配依据。查询层随后读取每个节点条目关联的 `node_semantic` 解释命中原因，再以选定节点为种子，按允许的 `edge_type`、深度和停止条件扩展代码图；倒排索引本身不返回最终业务路径。

```json
{
  "term": "超时关单",
  "normalized_term": "订单超时关闭",
  "repository_id": "order-service",
  "concept_id": "order.lifecycle.timeout_close",

  "nodes": [
    {
      "node_id": "order-timeout-consumer-on-message",
      "semantic_id": "sem-timeout-consumer-v1",
      "match_type": "alias"
    },
    {
      "node_id": "order-service-close-if-unpaid",
      "semantic_id": "sem-close-if-unpaid-v1",
      "match_type": "alias"
    },
    {
      "node_id": "inventory-client-release",
      "semantic_id": "sem-inventory-release-v1",
      "match_type": "alias"
    }
  ],

  "status": "accepted"
}
```

### 8.5 证据模型

证据对象独立存储在 `evidence` 表中。`node`、`edge`、`node_semantic` 和 `biz_mapping` 只保存 `evidence_refs`，其中每个元素都是 `evidence.evidence_id`；`semantic_fts` 是派生索引，不单独维护证据引用。这样可以避免在多个对象中复制文件位置、代码片段和版本信息。

每个节点、边、节点语义和业务映射至少关联一条证据。证据包含稳定引用标识、相对文件路径、行范围、片段摘要或哈希，并通过 `source_revision` 追溯到具体 Git commit；必要时保存配置、注释、文档或分析任务来源。源码更新时创建新证据并保留旧证据；旧证据只能用于追溯，不能静默作为当前结论。

#### `evidence` 字段说明

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `evidence_id` | string | 是 | 稳定证据对象标识，例如 `ev:sha256:7f91...` |
| `repository_id` | string | 是 | 所属代码仓库 |
| `evidence_type` | enum | 是 | `source_range` / `call_site` / `config_range` / `doc_range` |
| `file_path` | string | 条件必填 | 源码、配置或文档的相对路径 |
| `start_line` / `end_line` | integer | 条件必填 | 证据所在行范围 |
| `from_node_id` / `to_node_id` | string | 条件必填 | `call_site` 等关系证据的起点和终点 |
| `source_revision` | string | 是 | 对应的 Git commit，例如 `git:4f2a9c1` |
| `snippet_hash` | string | 是 | 证据片段或定位内容的完整性哈希 |
| `snippet` | text | 否 | 可选的片段摘要；MVP 不要求复制完整源码 |
| `extractor` | string | 是 | 生成证据的解析器、配置或分析任务版本 |
| `created_at` | datetime | 是 | 证据创建时间 |

例如，节点语义中的引用：

```json
{
  "semantic_id": "sem-order-close-v1",
  "node_id": "order-service-close-if-unpaid",
  "evidence_refs": [
    "ev:sha256:7f91..."
  ]
}
```

对应的证据对象：

```json
{
  "evidence_id": "ev:sha256:7f91...",
  "repository_id": "order-service",
  "evidence_type": "source_range",
  "file_path": "src/main/java/com/example/order/OrderService.java",
  "start_line": 12,
  "end_line": 21,
  "source_revision": "git:4f2a9c1",
  "snippet_hash": "sha256:18ae...",
  "extractor": "java-ast-v1"
}
```

## 9. 版本、状态、一致性与恢复

### 9.1 版本边界与发布状态机

分析任务先生成 staging 工件，完成校验后才将 `analysis_runs.status` 更新为 `completed`，随后由 `publish` 原子切换 active 快照。快照状态为：`staging -> published -> superseded`；校验、冲突或人工拒绝分支为 `staging -> rejected`。`analysis_runs` 可为 `pending`、`running`、`completed`、`failed` 或 `cancelled`，但 `completed` 不等于已经发布，只有 `snapshot_catalog.status=published` 的快照可被默认查询读取。

查询必须固定在一次 `execution_context.snapshot_id` 内：`semantic_fts`、`business_fts`、node、edge、node_semantic、biz_mapping 和 evidence 只能来自该快照或其不可变历史证据。查询不得读取运行中的半成品、跨任务拼接结果，或在执行期间因 active 指针切换而混用新旧数据。任务失败、取消或发布 CAS 失败时，继续使用上一次 active `published` 快照。

### 9.2 写入校验、幂等与并发

写入时校验必填字段、枚举、节点归属、边矩阵、证据引用、工件哈希和快照版本一致性。Bootstrap、Sync、`ingest`、`publish` 和 `confirm` 使用 `operation_id` 幂等：同一操作的成功响应、失败响应或运行中状态必须可重复获得，重复调用不得生成第二次状态变更。发布和确认使用 `expected_parent_snapshot_id` 或 `expected_version` 进行 CAS；冲突返回 `CAS_VERSION_MISMATCH`，调用方必须回读后重试或放弃。

解析失败、无法确认的关系或 AI 推断结果必须保留来源、证据和候选状态，不得伪装成静态分析或人工确认事实。`candidate`、`accepted`、`stale`、`rejected` 的状态转换由 MCP 校验；只有版本一致、证据有效且已接受的语义和业务映射可进入默认索引结果。

### 9.3 查询截断、降级与错误恢复

图遍历超过节点、边、路径或深度预算时，返回确定性的已收集结果、`truncated=true` 和具体 `truncation_reason`，不得静默丢弃分支。AI 不可用、首轮查询只有调用方显式词项、第二轮语义扩展失败或策略模板不可用时，Query Skill 可按受限规则降级，响应必须返回 `degraded=true`、`degradation_reasons` 和候选性质。没有可信映射时允许返回结构搜索候选，但不得将其表达为业务结论。

对可重试的临时 Git、存储或模型故障，控制面可在操作预算内重试并记录到 `analysis_runs` 或 `query_trace`；schema、证据、权限、冲突、快照和 CAS 错误不得盲目重试。长任务恢复必须从已验证的 manifest/staging checkpoint 继续，不能把不完整工件直接提升为可消费快照。

### 9.4 stale 传播与恢复

更新任务识别新增、修改和删除对象，并创建 `stale_events`。受影响 node 和 edge 设置 `stale=true` 并记录 `stale_reason`；受影响 node_semantic、semantic_fts、business_fts 和 biz_mapping 的状态更新为 `stale`。节点语义变更、接受状态变化或节点失效时，必须重建受影响词项的 `semantic_fts.nodes[]`；业务目录或映射变化时，必须重建受影响 `business_fts` 项。

恢复不是简单清除 stale 标记。必须先在新快照中重新定位对象和证据，再校验映射步骤、完成需要的人工确认，并将替代引用写入相应 stale 事件后才可恢复为 `accepted`。旧证据、旧映射和 superseded 快照只用于追溯，不能静默作为当前结论。

### 9.5 评测与发布门禁

Evaluation Skill 以独立 MCP Client 黑盒调用公开 Tool。每个 `evaluation_runs` 必须固定 golden set、目标快照、`tool_version` 和 `config_version`，并保留准确率、召回率、新鲜度、延迟、token 成本、失败样本与阈值结果。评测数据或报告不修改被测快照。

发布前最低门禁为：目标 commit 和 scope 固定；manifest 完整；schema、引用、证据、哈希和边矩阵校验通过；无未解决冲突；覆盖率和截断情况符合声明的发布策略；active 快照 CAS 成功。真实仓库接入前，必须通过合成 fixture 验证构建、查询、场景消歧、stale、确认、回滚和降级语义。样本或基线不足时，报告必须标记为未验证，不能声称指标达标。

## 10. MVP 交付边界与实施门禁

首版聚焦一个代码仓库、有限语言范围和一套索引配置，完成构建/更新、staging、原子发布、业务查询、场景确认、路径查询、证据校验和 stale 恢复闭环。语言范围、仓库规模、映射维护入口、更新触发方式和目标时效属于后续设计输入；不在本文件中预先绑定具体技术选型。

实施按以下阶段推进，每阶段的 fixture 和黑盒验证通过后才能扩大范围：

| 阶段 | 范围 | 最低验收 |
| --- | --- | --- |
| Phase 0 | 协议与合成 fixture | 固定 node/edge/evidence schema；staging、manifest、快照状态机和错误码可验证 |
| Phase 1 | 最小可信查询链 | 已确认的 concept/context/mapping 优先返回；无映射时返回明确候选；每个响应绑定快照与证据 |
| Phase 2 | 受限图遍历与影响分析 | 方向、边类型、深度和预算生效；截断与降级语义可复现；临时子图不落库 |
| Phase 3 | 增量更新与 stale | A/M/D/R 变更标记受影响对象；旧快照继续可读；失效映射不会作为默认结论返回 |
| Phase 4 | 确认、审计和评测 | confirm CAS、审计记录、golden set 黑盒回归、失败样本和基础指标可用 |
| Phase 5 | 真实仓库接入 | 在目标仓库规模、语言和权限边界下完成覆盖、性能和运维门禁评估 |

MVP 完成标准：给定固定 Git commit，系统能够构建一份一致的 published 快照；按已确认的业务 `context` 返回可验证的代码路径；没有可信映射时返回标明候选性质的受限搜索结果；代码变更后受影响结论进入 stale 且不能默认使用；确认、查询和评测都能追溯到具体快照、配置和源码证据。

MVP 非目标：跨仓库统一图谱、自动接受 AI 业务建模、查询期间补图、将运行观测混入静态事实、复杂 RBAC 工作流、外部知识平台分发的可靠投递保证，以及未经真实仓库验证的性能或准确率承诺。

# Code Mining Storage MCP Tools 实际调用契约

本文档记录当前 `code-context-storage-mcp` 实现可调用的九个 MCP tool 的实际输入、输出和约束。文档以当前代码为准，调用入口是 MCP JSON-RPC 的 `tools/call`：

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"<tool>","arguments":{}}}
```

成功结果位于 `result.content[0].text` 中，文本内容是 JSON 字符串。参数校验或存储失败时，服务端返回 JSON-RPC `error`，字段为 `code`、`message`、`retryable` 和 `details`。

## 通用约定

写入类 tool 的 `context` 至少包含：

```json
{"repository_id":"order-service","target_commit":"<full-git-sha>"}
```

`target_commit` 必须和 Node、Edge、Semantic、Evidence 的版本上下文一致。写入类批处理可以提供 `idempotency_key`；同一个 key 再次调用时返回第一次提交结果，并设置 `idempotent_replay=true`。

Node 的 `payload` 按 `kind` 校验，不能写入业务推断。Evidence 引用必须能够闭包到本次提交的 evidence。`node_semantic` 当前只允许 `status=candidate` 与 `semantic_source=ai_inferred`。

## 1. code_facts_validate

作用：只校验单个文件产生的 Node 和 Evidence，不写数据库。

输入：

```json
{
  "context":{"repository_id":"order-service","target_commit":"abc123","module_id":"order"},
  "nodes":[{
    "node_id":"n-close",
    "repository_id":"order-service",
    "kind":"Behavior",
    "sub_kind":"service_method",
    "name":"closeIfUnpaid",
    "qualified_name":"com.example.OrderService#closeIfUnpaid",
    "signature":"void closeIfUnpaid(Long)",
    "file_path":"src/main/java/OrderService.java",
    "start_line":12,"end_line":21,"language":"java",
    "payload":{"declaring_type":"OrderService","parameter_types":["Long"],"return_type":"void"},
    "evidence_refs":["ev-close"],"target_commit":"abc123"
  }],
  "evidence":[{
    "evidence_id":"ev-close","repository_id":"order-service",
    "evidence_type":"ast_declaration","file_path":"src/main/java/OrderService.java",
    "start_line":12,"end_line":21,"source_revision":"abc123","extractor":"java-ai-analysis"
  }]
}
```

输出：

```json
{"valid":true,"node_count":1,"evidence_count":1,"errors":[],"warnings":[]}
```

失败时返回 `validation_error`，例如缺少 `Behavior.payload.return_type` 或 `evidence_refs` 无对应 Evidence。

## 2. code_facts_commit

作用：校验并原子写入一个文件的 Node 和 Evidence。任一条失败，整个事务回滚；不写 Edge 或 Semantic。

输入：与 `code_facts_validate` 相同，增加：

```json
{"idempotency_key":"run-42:file-OrderService.java:facts:v1"}
```

输出：

```json
{
  "committed":true,
  "node_ids":["n-close"],
  "evidence_ids":["ev-close"],
  "idempotent_replay":false
}
```

同一 key 重试时返回相同 ID，并将 `idempotent_replay` 设为 `true`。

## 3. edge_validate

作用：校验 Edge，不写数据库。校验节点存在、版本一致、关系矩阵、AI 推断标记和证据引用。

输入：

```json
{
  "context":{"repository_id":"order-service","target_commit":"abc123"},
  "edges":[{
    "edge_id":"e-close-repository",
    "repository_id":"order-service",
    "from_node_id":"n-close","to_node_id":"n-order-repo",
    "edge_type":"reads","relation_key":"orderById",
    "tags":["cross_layer"],"call_sites":[{"file_path":"src/main/java/OrderService.java","start_line":15}],
    "semantics":{"summary":"读取订单数据"},
    "evidence_level":"ai_inferred","confidence":0.92,"is_heuristic":true,
    "evidence_refs":["ev-close"],"status":"active","stale":false,
    "target_commit":"abc123"
  }]
}
```

输出：

```json
{"valid":true,"accepted_edge_ids":["e-close-repository"],"rejected":[]}
```

起点/终点类型不允许该 `edge_type` 时返回 `relation_matrix_violation`，不会自动降级为 `calls`。

## 4. edge_batch_upsert

作用：批量校验并原子写入 Edge。批次中任一 Edge 失败，整批回滚。

输入：`edge_validate` 的输入增加：

```json
{"idempotency_key":"run-42:module-order:edges:v1"}
```

输出：

```json
{"committed":true,"edge_ids":["e-close-repository"],"rejected":[],"idempotent_replay":false}
```

## 5. node_semantic_validate

作用：校验 AI 生成的候选语义，不写数据库。

输入：

```json
{
  "context":{"repository_id":"order-service","target_commit":"abc123"},
  "semantics":[{
    "semantic_id":"sem-close",
    "node_id":"n-close","repository_id":"order-service",
    "summary":"检查订单未支付条件并执行关闭操作",
    "business_terms":[{"term":"订单关闭","normalized_term":"order_close","match_type":"exact"}],
    "semantic_source":"ai_inferred","evidence_refs":["ev-close"],
    "status":"candidate","target_commit":"abc123"
  }]
}
```

输出：

```json
{"valid":true,"accepted_semantic_ids":["sem-close"],"errors":[]}
```

`accepted`、`human_confirmed` 或其他 source 会被拒绝。`node_semantic_batch_upsert` 成功后由 Storage MCP 自动更新派生的 `semantic_fts`，Code Mining 不直接写入该表。

## 6. node_semantic_batch_upsert

作用：批量写入候选 Node Semantic，并保持同一 Node/Commit 只有当前一条语义记录。

输入：与 `node_semantic_validate` 相同，增加：

```json
{"idempotency_key":"run-42:file-OrderService.java:semantics:v1"}
```

输出：

```json
{"committed":true,"semantic_ids":["sem-close"],"idempotent_replay":false}
```

## 7. graph_context_get

作用：按确定性递归读取图上下文，不执行任意 SQL/Cypher，不修改数据库。

输入：

```json
{
  "repository_id":"order-service","target_commit":"abc123",
  "start_node_ids":["n-close"],"direction":"out","depth":2,
  "edge_types":["reads","calls"],"node_budget":100,"edge_budget":200,
  "include":["node_semantics","evidence"]
}
```

输出：

```json
{
  "nodes":[{"node_id":"n-close"}],
  "edges":[{"edge_id":"e-close-repository"}],
  "node_semantics":[{"semantic_id":"sem-close","status":"candidate"}],
  "evidence":[{"evidence_id":"ev-close"}],
  "truncated":false,"target_commit":"abc123"
}
```

达到节点或边预算时仍返回已收集结果，并设置 `truncated=true`。

## 8. node_batch_get

作用：在指定仓库和 Commit 下批量读取 Node，防止混入其他版本。

输入：

```json
{"repository_id":"order-service","target_commit":"abc123","node_ids":["n-close","missing-node"],"file_path":"src/main/java/OrderService.java"}
```

输出：

```json
{"nodes":[{"node_id":"n-close"}],"missing_node_ids":["missing-node"],"target_commit":"abc123"}
```

## 9. evidence_batch_get

作用：只读批量读取 Evidence 元数据。默认不返回源码片段。

输入：

```json
{"repository_id":"order-service","target_commit":"abc123","evidence_ids":["ev-close","missing-evidence"],"include_snippet":false}
```

输出：

```json
{
  "evidence":[{"evidence_id":"ev-close","file_path":"src/main/java/OrderService.java","start_line":12,"end_line":21,"extractor":"java-ai-analysis"}],
  "missing_evidence_ids":["missing-evidence"],"target_commit":"abc123"
}
```

只有 `include_snippet=true` 时才返回 `snippet`。Evidence 不允许通过任何 tool 修改或删除。

## 当前实现验证

```text
python -m pytest -q
4 passed
```

当前实现提交：

```text
2aea161 fix: include semantic and evidence graph context
baf7bdc feat: implement code mining storage MCP tools
```
# Layered-refactor compatibility baseline

The Storage MCP public surface is the Tool name plus its `inputSchema` and the JSON object encoded in the successful MCP text content. Internal Python module locations are not public. The refactor must preserve all listed Mining Tools and their request fields.

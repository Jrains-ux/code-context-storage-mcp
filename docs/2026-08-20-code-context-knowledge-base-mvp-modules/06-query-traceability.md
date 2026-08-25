# 06 查询主链路与结果可追溯性

## 原文范围

第 7 章，以及第 3.3 节、4.1-4.2 节中描述的查询流程。

## 主链路

自然语言问题 -> 业务概念/别名 -> context 列表 -> 调用方确认 -> `mapping_id/context_id/node_scope` -> 节点/边/路径查询 -> 语义与证据汇总 -> 源码版本/hash 校验 -> 可追溯结果。

## 必须验证

唯一 context 进入已确认 mapping；多个 context 显式歧义；无可信映射只能返回标明候选性质的受限结构搜索。结果不得跨场景拼接，不得把未发布或 stale 快照作为当前结论。节点、边、路径、业务引用和证据必须来自同一快照，并返回 query trace、source revision、config/tool version、截断和降级信息。

## 目录映射（仅按目录）

候选目录：`src/.../handlers`、`src/.../services`、`tests/blackbox`；Query Skill 文档候选目录：`docs/skills/code-graph-query`。

## E2E 重点

以“同一概念多个业务场景”和“没有可信映射”作为主场景，验证完整查询链路、确认后查询、候选标识、证据可回溯和快照一致性。

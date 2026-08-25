# 04 代码图、语义索引与证据

## 原文范围

第 4.1 节、第 8.1-8.5 节：`node`、`edge`、`node_semantic`、`semantic_fts` 和 evidence。

## 验证边界

代码事实与业务解释分离；节点类型覆盖 `Contract/Trigger/Behavior/Data/State/Integration`；边、限定名、位置、语义摘要、业务词和证据引用可查询。`semantic_fts` 由已接受语义生成，不能替代事实表。

验证 `search_nodes` 只召回、`traverse_graph` 按策略确定性遍历、`find_paths` 返回有序路径、`analyze_impact` 支持方向、`code_context_get` 聚合上下文、`evidence_get/evidence_verify` 核对源码位置、revision 和 hash。

## 目录映射（仅按目录）

候选目录：`src/.../services`、`migrations`、`tests/fixtures`；查询黑盒验证放在 `tests/blackbox`。

## E2E 重点

固定一组可预期的节点、边和证据，验证词法召回、节点去重、边类型/深度/预算限制、路径和影响分析、证据版本校验，以及事实、候选语义和已确认业务引用的区分。

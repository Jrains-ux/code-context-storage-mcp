# 03 业务目录、场景与映射

## 原文范围

第 5 章、第 6.1-6.5 节：`dict_scopes`、`dict_domains`、`dict_concepts`、`biz_mapping`、`business_fts`。

## 验证边界

验证 `scope -> domain -> concept -> context -> mapping` 层级、四种文档类型 `flow/capability/rule/integration`、entry rule 重匹配、步骤中的节点/边/证据引用、映射状态 `candidate/accepted/stale/rejected`、反查和业务倒排索引。

只有 `accepted` 映射可以作为默认业务结论。`business_fts` 只能召回，命中后必须回读正式映射；不能自行创建概念或 context。

## 目录映射（仅按目录）

候选目录：`src/.../services`、`migrations`；业务 Skill 资产候选目录：`docs/skills/business-mining`、`docs/skills/code-mining`。

## E2E 重点

验证目录逐级查询、多 context 消歧、映射确认/CAS 冲突、四种文档类型约束、accepted 才可查询、映射变更后 FTS 重建或 stale、按 node/edge 反查，以及 stale 映射禁止默认返回。

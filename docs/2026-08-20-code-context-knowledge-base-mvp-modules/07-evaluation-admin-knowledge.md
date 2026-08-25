# 07 评测、管理与知识产出

## 原文范围

第 3.4-3.7 节、第 4.3 节 `evidence_verify/push`，以及第 6.9 节 `evaluation_runs`、`query_trace`、`confirmation_audit`。

## 验证边界

- Mining 发现概念、domain、entry、路径差异和候选映射，但必须等待确认。
- Knowledge Generate 只生成内容，输出应引用已确认 dict、mapping、代码图和证据。
- Evaluation 绑定 golden set、snapshot、tool/config version，输出准确率、召回率、新鲜度、延迟、token 成本、失败样本和阈值结果。
- Admin 管理快照、stale、索引、健康检查和 JSON/CSV 导出；不得直接改变事实或绕过发布。
- 追踪与审计只提供可追溯性，不能反向修改知识事实。

## 目录映射（仅按目录）

候选目录：`src/.../evaluation`、`src/.../publication`、`docs/skills/code-graph-eval`、`docs/skills/code-graph-admin`、`docs/skills/code-graph-knowledge`、`docs/skills/code-mining`。

## E2E 重点

验证候选到确认的状态边界、评测版本绑定和回归门禁、Admin 的只读/受控变更边界、审计记录完整性，以及 `push` 失败/重试时不影响本地 published 快照。

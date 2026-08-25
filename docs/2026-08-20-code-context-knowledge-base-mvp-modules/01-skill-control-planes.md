# 01 Skill 控制面

## 原文范围

第 3.1-3.7 节：Bootstrap、Sync、Query、Mining、Knowledge Generate、Evaluation、Admin Skill。

## 验证边界

- Bootstrap：固定 revision/scope，生成 manifest，按模块抽取，调用 ingest、冲突检查、覆盖率检查并发布。
- Sync：识别 A/M/D/R，处理受影响文件和依赖闭包，传播 stale，重新校验后发布；不承担首次构建。
- Query：业务词规范化、context 消歧、两轮召回、受限遍历、优先读取已确认路径。
- Mining：只产出候选，必须经过人工确认才能成为可信映射。
- Knowledge Generate：基于已确认事实产出业务/技术知识。
- Evaluation：固定 golden set、代码版本和 tool version，以黑盒调用查询工具并产生回归指标。
- Admin：快照管理、stale 处理、索引重建、健康检查和导出。

## 目录映射（仅按目录）

候选目录：`project/code-context-storage-mcp/docs/skills` 及各 Skill 的 `tests` 子目录；E2E 脚本优先考虑 `tests/blackbox`。

## E2E 重点

Bootstrap 成功/失败/重试；Sync 的 A/M/D/R stale 传播；多 context 的显式确认；候选不能直接成为 accepted；Evaluation 绑定指定快照；Admin 不绕过发布规则。

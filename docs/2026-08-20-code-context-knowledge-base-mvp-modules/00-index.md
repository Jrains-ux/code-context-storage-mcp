# 代码上下文知识库 MVP：模块化验证拆分

来源设计文档：[2026-08-20-code-context-knowledge-base-mvp-design.md](../2026-08-20-code-context-knowledge-base-mvp-design.md)

本目录只做验证范围拆分，不代表实现已经存在。后续验证以黑盒 E2E 和测试脚本为主：通过 MCP/Skill 对外入口准备数据、执行操作、查询结果并检查状态、快照、证据和错误语义；不以直接调用内部函数或只检查数据库字段作为主要结论。

实现项目仅按目录建立候选映射，未读取其代码：

| 设计边界 | 候选目录 |
| --- | --- |
| Skill 文档与测试 | `project/code-context-storage-mcp/docs/skills` |
| MCP 入口 | `project/code-context-storage-mcp/src/.../handlers` |
| 业务能力 | `project/code-context-storage-mcp/src/.../services` |
| 发布与快照 | `project/code-context-storage-mcp/src/.../publication` |
| 评测 | `project/code-context-storage-mcp/src/.../evaluation` |
| 黑盒验证 | `project/code-context-storage-mcp/tests/blackbox` |
| 测试夹具 | `project/code-context-storage-mcp/tests/fixtures` |
| 数据库演进 | `project/code-context-storage-mcp/migrations` |

## 模块总表

| 编号 | 模块 | 原文范围 |
| --- | --- | --- |
| 01 | Skill 控制面 | 第 3 章 |
| 02 | MCP 工具与统一协议 | 第 4 章 |
| 03 | 业务目录、场景与映射 | 第 5 章、第 6.1-6.5 节 |
| 04 | 代码图、语义索引与证据 | 第 4.1 节、第 8 章 |
| 05 | Bootstrap、Sync 与导入发布 | 第 3.1-3.2 节、第 4.3 节、第 6.6-6.8 节 |
| 06 | 查询主链路与结果可追溯性 | 第 7 章、第 3.3-4.2 节相关流程 |
| 07 | 评测、管理与知识产出 | 第 3.4-3.7 节、第 4.3 节 `push` |
| 08 | 版本、一致性、恢复与 MVP 门禁 | 第 2 章、第 9-10 章 |

## 是否每个设计都要实现

MVP 完成标准中的能力必须实现并可通过黑盒验证。字段、状态、错误码、幂等、快照绑定和证据引用属于契约，也必须纳入验证。

第 10 章列出的跨仓库统一图谱、代码生成、代码执行、自动接受 AI 建模、查询期间补图、复杂 RBAC、外部平台可靠投递保证，以及未经真实仓库验证的性能或准确率承诺属于非目标。它们不要求实现，但验证报告必须明确标记为“非目标”，不能算缺陷。

建议顺序：05 基础快照 -> 03 业务映射 -> 04 代码查询 -> 06 查询主链路 -> 08 横切门禁 -> 01/07 控制面扩展。

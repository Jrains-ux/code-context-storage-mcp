# Code Graph Sync Skill 与 MCP Tool 对齐实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 在 `code-context-storage-mcp` 中提供 Sync 控制面 MCP Tool，并创建与其输入、输出、状态和错误契约一致的 `code-graph-sync` Skill。

**Architecture:** 复用现有代码事实、边、语义、图上下文和 Evidence Tool；新增 `SyncHandler` 及六个控制面 Tool，使用 SQLite 持久化同步任务和不可变快照。Skill 只负责触发路由、变更事件和语义分析编排，不执行 Git 或直接访问 SQLite。六个控制面 Tool 的公开入口统一经过 `TOOL_DEFINITIONS -> FastMCP -> ToolRouter -> SyncHandler -> Store`。

**Tech Stack:** Python 3.11、FastMCP 3.4.7、SQLite、pytest、stdio JSON-RPC。

---

### Task 1: 建立 Sync 控制面数据模型和公开 Tool 清单

**Files:**
- Create: `migrations/004_sync_control_plane.sql`
- Modify: `src/code_context_storage_mcp/contracts.py`
- Modify: `src/code_context_storage_mcp/tool_definitions.py`
- Test: `tests/test_sync_tools.py`

- [x] **Step 1: 写失败测试**

测试 `TOOLS` 包含 `update`、`detect_conflicts`、`check_coverage`、`publish`、`job`、`status`，并断言 `tools/list` 暴露必填 schema。

- [x] **Step 2: 运行 RED 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -q`

预期：失败，因为六个 Tool 尚未注册。

- [x] **Step 3: 实现最小契约和迁移**

增加同步任务、快照和变更文件表，所有记录包含 `repository_id`、`baseline_commit`、`target_commit`、状态、操作 ID 和时间字段；Tool schema 固定为：

```text
update(context, operation_id, baseline_commit, target_commit, changes, scope, config_version, idempotency_key?)
detect_conflicts(context, operation_id)
check_coverage(context, operation_id, threshold?)
publish(context, operation_id, idempotency_key?)
job(context, operation_id)
status(context, operation_id?)
```

控制面 Tool 的职责和最小成功返回：

| Tool | 责任 | 最小成功返回 |
| --- | --- | --- |
| `update` | 校验版本和 A/M/D/R 变更，创建或恢复同步任务；不执行 Git 和语义分析 | `operation_id`、版本上下文、`changed_files`、`status` |
| `detect_conflicts` | 检查版本内节点、边、语义、Evidence、业务映射冲突和 stale 映射 | `conflicts`、`stale_mappings`、`dependency_closure`、`status` |
| `check_coverage` | 根据受影响文件和依赖闭包计算覆盖率门禁 | `coverage`、`threshold`、`passed`、`truncated` |
| `publish` | 仅在冲突、闭包和覆盖率门禁通过时创建不可变快照 | `snapshot_id`、`rollback_snapshot_id`、`status` |
| `job` | 查询同步操作的任务执行状态 | `job_id`、`operation_id`、`status`、`error` |
| `status` | 查询任务或当前版本快照状态 | `operation_id`、版本上下文、`snapshot_id`、`status` |

所有成功和失败返回都必须保留 `operation_id`、版本上下文、`truncated`、错误枚举和可重试标记；`publish` 不重新执行 Bootstrap，也不直接接收源码分析结果。

- [x] **Step 4: 运行 GREEN 验证**

运行同一测试，确认六个 Tool 已出现在 `tools/list`，required 字段与 `TOOL_DEFINITIONS` 一致。

- [x] **Step 5: 记录计划状态**

在本计划对应步骤下记录实际迁移文件和 schema 验证结果。

### Task 2: 实现 `update` 和同步任务状态

**Files:**
- Create: `src/code_context_storage_mcp/handlers/sync.py`
- Modify: `src/code_context_storage_mcp/router.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Test: `tests/test_sync_tools.py`

- [x] **Step 1: 写失败测试**

覆盖：创建 `accepted/running` 任务、保存 A/M/D/R 变更、拒绝缺少版本上下文、拒绝 `baseline_commit == target_commit`、同幂等键同 payload 重放、同幂等键不同 payload 返回 `IDEMPOTENCY_CONFLICT`。

- [x] **Step 2: 运行 RED 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -k update -q`

预期：失败，因为 Router 没有 `update` 映射。

- [x] **Step 3: 实现最小逻辑**

`SyncHandler.update` 校验 `context`、版本和变更状态集合 `{added, modified, deleted, renamed}`，创建一次同步任务；不读取 Git，不分析源码，不写图节点。所有写入通过现有幂等机制或等价的任务级幂等逻辑完成。

- [x] **Step 4: 运行 GREEN 和相邻回归**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -k update tests/test_idempotency.py -q`

确认 update 测试和已有幂等测试同时通过。

### Task 3: 实现依赖闭包、冲突和覆盖率门禁

**Files:**
- Modify: `src/code_context_storage_mcp/handlers/sync.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Modify: `src/code_context_storage_mcp/validators.py`
- Test: `tests/test_sync_tools.py`

- [x] **Step 1: 写失败测试**

覆盖：`detect_conflicts` 返回冲突项和 stale 映射；`check_coverage` 返回节点、边、Evidence、语义和受影响文件覆盖率；图遍历截断时返回 `INCOMPLETE_CLOSURE` 或 `truncated=true`，不得通过门禁。

- [x] **Step 2: 运行 RED 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -k 'conflict or coverage or closure' -q`

预期：失败，因为控制面检查尚未实现。

- [x] **Step 3: 实现最小逻辑**

使用现有 `node`、`edge`、`node_semantic`、`evidence` 和业务映射的版本隔离查询；只读检查不得产生写库副作用。冲突、stale、缺失 Evidence、闭包截断和阈值不足均保持结构化返回。

- [x] **Step 4: 运行 GREEN 验证**

运行同一测试，确认通过和失败两类门禁结果都可观察，且 `repository_id + target_commit` 不会读取其他版本。

### Task 4: 实现 publish、job 和 status 状态流转

**Files:**
- Modify: `src/code_context_storage_mcp/handlers/sync.py`
- Modify: `src/code_context_storage_mcp/router.py`
- Modify: `src/code_context_storage_mcp/store.py`
- Test: `tests/test_sync_tools.py`

- [x] **Step 1: 写失败测试**

覆盖：门禁通过后允许发布 staging 快照；存在冲突、闭包不完整或覆盖率不足时拒绝发布；发布后返回 `snapshot_id` 和 rollback 信息；`job`、`status` 返回终态和任务详情。

- [x] **Step 2: 运行 RED 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -k 'publish or job or status' -q`

预期：失败，因为状态流转尚未实现。

- [x] **Step 3: 实现最小状态机**

实现 `accepted -> running -> ready_to_publish -> publishing -> published`，门禁失败进入 `blocked`，协议或持久化异常进入 `failed`；已发布快照不可原地修改。发布只更新控制面状态和快照元数据，不重建初始图谱。

- [x] **Step 4: 运行 GREEN 和状态回归**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_sync_tools.py -q`

确认状态、错误和回滚信息完整。

### Task 5: 创建目标 `code-graph-sync` Skill

**Files:**
- Create: `docs/skills/code-graph-sync/SKILL.md`
- Create: `docs/skills/code-graph-sync/function/workflow.md`
- Create: `docs/skills/code-graph-sync/references/mcp-tool-contract.md`
- Create: `docs/skills/code-graph-sync/references/result-contract.md`
- Create: `docs/skills/code-graph-sync/scripts/validate_skill_structure.py`
- Create: `docs/skills/code-graph-sync/tests/test_skill_contract.py`

- [x] **Step 1: 写失败契约测试**

验证 Skill 主文件、流程文件、两个契约文件和结构校验脚本存在；验证 Skill 只引用六个已注册控制面 Tool 和既有事实 Tool，不引用 SQLite、Store、Handler 或 Git 命令。

- [x] **Step 2: 运行 RED 验证**

运行：`python docs/skills/code-graph-sync/scripts/validate_skill_structure.py`

预期：失败，因为目录尚未创建。

- [x] **Step 3: 实现 Skill 文档和机械校验**

主文件只负责触发词、边界和路由；流程文件描述源码变更监听、update、语义重分析、依赖闭包、stale、冲突、覆盖率、publish、job/status；契约文件使用 MCP 实际字段名和错误枚举。明确 Bootstrap 分流和“不直接操作 Git”。

- [x] **Step 4: 运行 GREEN 验证**

运行：`python docs/skills/code-graph-sync/scripts/validate_skill_structure.py; $env:PYTHONPATH='src'; python -m pytest docs/skills/code-graph-sync/tests/test_skill_contract.py -q`

### Task 6: 真实 FastMCP 和 stdio 验证

**Files:**
- Modify: `tests/test_fastmcp_server.py`
- Create or modify: `tests/test_real_sync_mcp_tools.py`
- Modify: `README.md`

- [x] **Step 1: 写失败注册和真实调用测试**

测试 `tools/list` 六个新 Tool 的 schema；通过真实 stdio 依次调用 `update`、`detect_conflicts`、`check_coverage`、`publish`、`job`、`status`，验证成功响应和错误响应。

- [x] **Step 2: 运行 RED 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_fastmcp_server.py tests/test_real_sync_mcp_tools.py -q`

预期：新增测试在实现未接入或结果缺失处失败。

- [x] **Step 3: 接入 FastMCP 并补充边界文档**

确认 `TOOL_DEFINITIONS -> FastMCP FunctionTool -> ToolRouter -> SyncHandler -> Store` 链路完整，README 说明 Skill/MCP/SQLite 责任边界。

- [x] **Step 4: 运行真实 GREEN 验证**

运行：`$env:PYTHONPATH='src'; python -m pytest tests/test_fastmcp_server.py tests/test_real_sync_mcp_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q`

### Task 7: 完整回归和最终对齐审查

**Files:**
- Modify: `docs/superpowers/plans/2026-08-23-code-graph-sync-skill-tool-alignment.md`

- [x] **Step 1: 运行项目测试**

运行：`$env:PYTHONPATH='src'; python -m pytest -q`

- [x] **Step 2: 运行编译、结构和差异检查**

运行：`$env:PYTHONPATH='src'; python -m compileall -q src; python docs/skills/code-graph-sync/scripts/validate_skill_structure.py; git diff --check`

- [x] **Step 3: 执行 Tool 对齐核对**

逐项确认 Skill 引用的 Tool 已注册、required 字段与 schema 一致、消费字段由真实响应提供、读操作强制版本隔离、只读检查无写库副作用、candidate/stale/truncated 可见。

- [x] **Step 4: 更新计划完成状态**

在每个已完成步骤下记录命令和结果；任何失败必须先修复并重新运行，不能以部分通过结束。
- Execution record: isolated branch `codex/code-graph-sync-skill-tool-alignment`; full regression `63 passed`; compileall, Skill structure validation, and `git diff --check` passed.

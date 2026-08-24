# Knowledge Generate Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `docs/skills/code-graph-knowledge/` 创建只负责知识生成的双轨 Skill，复用当前 Storage MCP 的 7 个只读 Tool，输出带版本、状态和 Evidence 引用的业务/技术 Markdown 内容与结构化运行工件。

**Architecture:** Skill 负责路由、输入检查、Tool 白名单/schema 对齐、同 commit 编排、文档生成和状态解释；Storage MCP 负责确定性读取、版本隔离、参数校验和物理结果。业务轨与技术轨分别放在 `function/business.md` 和 `function/technical.md`，共享输出契约、Tool 契约和机械校验脚本；默认不调用任何写入 Tool。

**Tech Stack:** Markdown Skill 文件、Python 3.11 标准库校验脚本、pytest、现有 FastMCP 3.4.7 Storage MCP、stdio `tools/list`/`tools/call`。

---

## Scope and Non-Goals

本计划只覆盖 `code-graph-knowledge` Skill 的创建和验证。不会修改 `src/code_context_storage_mcp/`，不会新增 `knowledge-generate` MCP Tool，不会自动审批或默认调用 `business_mappings_batch_upsert`，不会实现 Admin 发布分发。

固定只读 Tool 白名单：`business_directory_get`、`business_context_list`、`business_mapping_list`、`semantic_term_search`、`node_batch_get`、`graph_context_get`、`evidence_batch_get`。

`business_mappings_batch_upsert` 只有在后续获得显式授权、补充 validate 前置和单独测试后才允许扩展；本计划不实现该扩展。

## File Map

| 文件 | 责任 |
|---|---|
| `docs/skills/code-graph-knowledge/SKILL.md` | 路由、共享前置条件、权限边界、状态和入口索引 |
| `docs/skills/code-graph-knowledge/function/business.md` | concept 级业务知识生成流程 |
| `docs/skills/code-graph-knowledge/function/technical.md` | domain 级技术知识生成流程 |
| `docs/skills/code-graph-knowledge/references/mcp-tool-contract.md` | 7 个 MCP Tool 的输入、返回、职责和边界 |
| `docs/skills/code-graph-knowledge/references/output-contract.md` | manifest、document、状态、Evidence 和失败字段 |
| `docs/skills/code-graph-knowledge/templates/` | 业务/技术 Markdown、run manifest、process log、coverage 模板 |
| `docs/skills/code-graph-knowledge/scripts/validate_skill_structure.py` | 文件结构、路由、白名单和禁止边界校验 |
| `docs/skills/code-graph-knowledge/scripts/validate_output.py` | manifest/document 字段、版本和状态校验 |
| `docs/skills/code-graph-knowledge/scripts/run_mcp_tool.py` | 仅通过 MCP stdio 调用白名单 Tool |
| `docs/skills/code-graph-knowledge/tests/` | 结构、输出、adapter 和真实 MCP 测试 |

所有新文件均位于 `docs/skills/code-graph-knowledge/`，模板只属于本 Skill，正文只通过相对路径引用模板。

## Task 1: Lock Shared Contract

**Files:** Create `SKILL.md`, `references/output-contract.md`, `references/mcp-tool-contract.md`, and `tests/test_skill_structure.py` under `docs/skills/code-graph-knowledge/`.

- [ ] **Step 1: Write the failing structure test.** 要求 required 文件存在、Skill 路由到两个 function、包含 7 个实际只读 Tool 和 `repository_id`、`target_commit`、`truncated`、`evidence_refs`；拒绝写入 Tool 与 SQLite/SQL 访问。测试先运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_skill_structure.py`，预期因文件缺失 FAIL。
- [ ] **Step 2: Verify the RED failure class.** 确认失败是 required 文件缺失而不是 pytest/import 环境错误；若是环境错误，先解决或记录 blocked。
- [ ] **Step 3: Implement `SKILL.md`.** 使用 `name: code-graph-knowledge`、`version: 1.0.0`、包含业务/技术生成触发词的 description；声明 7 个 Tool、完整 40 字符 `target_commit`、候选状态不可升级、不直接访问 SQLite/working-tree source、不发布文件，并路由到两个 function 文件。
- [ ] **Step 4: Implement `mcp-tool-contract.md`.** 逐项记录当前 schema：`business_directory_get` required `repository_id,target_commit`；`business_context_list` required `repository_id,target_commit`；`business_mapping_list` required `repository_id,target_commit,context_id`；`semantic_term_search` required `repository_id,target_commit,terms`；`node_batch_get` required `repository_id,target_commit,node_ids`；`graph_context_get` required `repository_id,target_commit,start_node_ids`；`evidence_batch_get` required `repository_id,target_commit,evidence_ids`。记录每项 optional 字段、返回字段、空结果语义、错误和版本边界。
- [ ] **Step 5: Implement `output-contract.md`.** 定义 `run_id`、`repository_id`、`target_commit`、`owner_skill`、`stage`、`status`、`confidence`、`documents`、`evidence_refs`、`failures`、`truncated`、`next_action`；document item 定义 `document_id`、`scope_id`、`relative_path`、`format`、`content`、`status`、`confidence`、`evidence_refs`。
- [ ] **Step 6: Run targeted and adjacent tests.** 运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_skill_structure.py` 和 `pytest -q docs/skills/code-graph-query/tests/test_query_skill_contract.py`，预期都 PASS。

## Task 2: Add Self-Contained Templates

**Files:** Create `templates/business/{overview,business_rules,tech_impl,test_cases}.md`、`templates/technical/{architecture,data_model,api_interface,service_dependency,performance,error_handling}.md`、`templates/{run-manifest.json,process-log.md,coverage-report.json}` and extend `tests/test_skill_structure.py`.

- [ ] **Step 1: Write failing template tests.** 要求业务 4 个、技术 6 个、运行工件 3 个模板存在；运行结构测试，预期因模板缺失 FAIL。
- [ ] **Step 2: Implement templates.** 每个 Markdown 模板包含 `document_id`、`repository_id`、`target_commit`、`scope_id`、`status`、`confidence`、`evidence_refs` 占位。`run-manifest.json` 包含 `run_id`、版本、`owner_skill`、`stage`、`status`、`attempts`、`documents`、`failures`、`truncated`、`next_action`。`process-log.md` 使用追加式 timestamp/run/stage/status/input/evidence/failure/next 字段；coverage JSON 记录 selected/produced/failed/omitted 和 Evidence 覆盖。
- [ ] **Step 3: Verify ownership and paths.** 运行结构测试与 `git diff --check`；确认模板没有绝对路径、其他 Skill 路径、SQLite 或用户目录引用。

## Task 3: Implement Two Workflows

**Files:** Create `function/business.md`、`function/technical.md`; modify `SKILL.md`; extend `tests/test_skill_structure.py`.

- [ ] **Step 1: Write failing route tests.** 断言业务顺序包含 `business_directory_get -> business_context_list -> business_mapping_list -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`；技术顺序包含 `business_directory_get -> semantic_term_search -> node_batch_get -> graph_context_get -> evidence_batch_get`；断言业务 4 个输出名和技术 6 个输出名。运行结构测试，预期因 function 不存在 FAIL。
- [ ] **Step 2: Implement business workflow.** 规定同 commit 读取目录/context/mapping、语义、节点、图和 Evidence；多个 Context 返回 `needs_user_selection`；无 Mapping 时技术实现可为 partial/candidate，业务规则不得声明 confirmed；每个 concept 生成 4 个文档；只从成功子结果聚合；失败/截断写入 manifest；不写文件；无 Evidence 的 claim 必须标记 `unverified`/`unresolved`。
- [ ] **Step 3: Implement technical workflow.** 规定读取 Code Mining manifest、coverage、node/edge/semantic/evidence；每个 domain 生成 6 个文档；目录/mapping 只提供业务上下文；跨模块路径保留节点、边、Evidence 和截断字段；Code Mining 未完成返回 `INPUT_ARTIFACT_INCOMPLETE`；只返回内容和 manifest。
- [ ] **Step 4: Run workflow and forbidden-boundary checks.** 运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_skill_structure.py`；再运行 `rg -n "code_facts_commit|edge_batch_upsert|node_semantic_batch_upsert|business_mappings_batch_upsert|sqlite3.connect|SELECT " docs/skills/code-graph-knowledge/SKILL.md docs/skills/code-graph-knowledge/function`，预期无禁止默认调用或直接存储访问。

## Task 4: Implement Mechanical Validators

**Files:** Create `scripts/validate_skill_structure.py`、`scripts/validate_output.py`、`tests/test_validate_output.py`.

- [ ] **Step 1: Write failing output tests.** 覆盖跨 commit document、confirmed claim 缺 Evidence、candidate 状态可见、manifest 缺 required 字段、partial 缺 truncation reason；使用 `tmp_path` JSON fixture，不访问 SQLite/MCP，运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_validate_output.py`，预期 FAIL。
- [ ] **Step 2: Implement structure validator.** 检查 required files、front matter、两个路由、7 个 Tool 白名单、禁止写入 Tool、禁止 `sqlite3`/SQL/Store/Handler/migration import、模板在当前 Skill 根目录；违规返回非零。固定命令：`python docs/skills/code-graph-knowledge/scripts/validate_skill_structure.py`。
- [ ] **Step 3: Implement output validator.** 拒绝缺 run/version/owner/stage/status、document 跨版本、completed 无 Evidence、partial 无 truncation 或失败、candidate/ai_inferred 被标为 confirmed、绝对或越界 `relative_path`；成功输出 `VALID` 返回 0，失败输出稳定错误码返回 1。
- [ ] **Step 4: Run validator checks.** 运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_validate_output.py` 和 structure validator；预期正例通过、负例返回 1 且错误码稳定。

## Task 5: Implement Read-Only MCP Adapter

**Files:** Create `scripts/run_mcp_tool.py`、`tests/test_mcp_tool_adapter.py`、`tests/test_real_mcp_tool_adapter.py`.

- [ ] **Step 1: Write adapter RED tests.** 测试拒绝未注册 Tool、缺少版本字段、透传 JSON-RPC result、保留 MCP error/retryable；替换 `subprocess.run`，不启动真实服务；预期 FAIL。
- [ ] **Step 2: Implement adapter.** 固定命令 `python docs/skills/code-graph-knowledge/scripts/run_mcp_tool.py --tool business_directory_get --params path/to/request.json --output path/to/result.json`；从 `KNOWLEDGE_GENERATE_MCP_COMMAND` 读取 JSON command array；缺失返回 `MCP_COMMAND_MISSING`；只接受 7 个 Tool；检查版本和 Tool-specific required 字段；通过 stdio 发送单个 `tools/call`；不输出数据库路径/traceback；临时进程错误 retryable，schema/权限/版本错误不可重试；默认拒绝 `business_mappings_batch_upsert`。
- [ ] **Step 3: Run unit adapter tests.** 运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_mcp_tool_adapter.py`，预期 PASS，包括写入 Tool 拒绝。
- [ ] **Step 4: Run real MCP tests.** 用现有 Storage MCP 启动方式先验证 `tools/list` 的 7 个 Tool 和 required schema，再逐个 `tools/call`；同一 repository/commit 验证版本一致；两个 commit fixture 验证隔离；graph/semantic 验证 truncation 字段。运行 `pytest -q docs/skills/code-graph-knowledge/tests/test_real_mcp_tool_adapter.py`。若 `KNOWLEDGE_GENERATE_MCP_COMMAND` 未配置，记录准确 blocker，禁止绕过 adapter 访问 SQLite。

## Task 6: End-to-End Verification and Handoff

**Files:** Modify Skill/function/contracts; test `docs/skills/code-graph-knowledge/tests/`.

- [ ] **Step 1: Add explicit stop rules.** 为缺少版本、多个 Context、缺 coverage、Tool 未注册、Evidence 缺失、预算截断、临时 MCP 故障、业务冲突分别写明 `status`、`code`、`retryable`、`next_action`。
- [ ] **Step 2: Run Skill-local suite.** `pytest -q docs/skills/code-graph-knowledge/tests`，预期全部 PASS。
- [ ] **Step 3: Run adjacent MCP regressions.** `pytest -q tests/test_fastmcp_server.py tests/test_query_read_tools.py tests/test_real_query_mcp_tools.py tests/test_real_business_mcp_tools.py`，预期全部 PASS；不修改 Storage MCP source。
- [ ] **Step 4: Run static checks.** `python -m compileall docs/skills/code-graph-knowledge/scripts`、`python docs/skills/code-graph-knowledge/scripts/validate_skill_structure.py`、`git diff --check`、`git status --short`；预期 compile/validator 返回 0，diff check 无输出。
- [ ] **Step 5: Final contract review.** 对照 `docs/superpowers/design/2026-08-23-code-graph-knowledge-skill-contract-v1.md` 和 `docs/superpowers/design/2026-08-23-code-graph-knowledge-skill-design-v2.md`，确认输入、7 个 Tool、两条流程、输出文档、状态机、失败处理、版本隔离、候选状态和不落盘边界都有文件与测试覆盖；缺项必须修复。
- [ ] **Step 6: Commit Skill-only change.** `git add docs/skills/code-graph-knowledge; git commit -m "feat: add code graph knowledge generation skill"`。预期提交只包含新 Skill、模板、脚本和测试，不提交无关 worktree 变更。

## Verification Matrix

| 要求 | 验证 |
|---|---|
| 7 Tool 注册/schema 一致 | real adapter `tools/list`/`tools/call` |
| 不新增 MCP Tool | 不修改 `src/code_context_storage_mcp/**` |
| commit 隔离 | adapter 双 commit 测试、output validator |
| 业务/技术双轨 | route tests、4+6 模板测试 |
| Evidence 可追溯 | confirmed claim negative test |
| candidate 不升级 | output validator negative fixture |
| 截断可见 | partial fixture、real graph/semantic assertions |
| 失败可恢复 | manifest/process-log、adapter error tests |
| 不直接访问 SQLite/源码 | structure validator、forbidden scan |
| 不直接发布 | Skill boundary、output contract、模板检查 |

## Self-Review

- 设计 v2 的 7 个只读 Tool、可选写入 Tool、输入输出、调用序列、错误重试、状态交接、MVP 和暂缓项均覆盖在 Task 1-6。
- 业务与技术是同一 Skill 的两个按需加载入口，不拆出新的 MCP 或 Skill。
- 字段统一使用 `repository_id`、`target_commit`、`status`、`confidence`、`evidence_refs`、`truncated`、`next_action`。
- 计划只在 `docs/skills/code-graph-knowledge/**` 创建 Skill 文件，不修改 Storage MCP 生产代码。
- 每个主要组件都有 RED、最小实现、定向验证、相邻回归和最终检查步骤。

# Code Graph Admin Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 创建一个只编排现有 MCP 运维 Tool 的 `code-graph-admin` Skill，并通过契约测试证明 Tool、字段、状态和边界一致。

**Architecture:** Skill 位于 `docs/skills/code-graph-admin/`，主文件负责路由和边界，function 文件负责流程，references 文件冻结真实 MCP 输入输出契约，Python 脚本和 pytest 测试负责机械校验。MCP 生产代码保持不变；所有读写都经由 FastMCP 注册 Tool。

**Tech Stack:** Markdown Skill、Python 3.11、pytest、FastMCP 3.4.7、PowerShell、git diff check。

---

### Task 1: 检查基线和现有 Skill 约定

**Files:**
- Read: `src/code_context_storage_mcp/tool_definitions.py`
- Read: `src/code_context_storage_mcp/handlers/sync.py`
- Read: `src/code_context_storage_mcp/handlers/graph_reads.py`
- Read: `docs/skills/code-graph-sync/SKILL.md`
- Test: `tests/test_fastmcp_server.py`, `tests/test_sync_tools.py`

- [x] **Step 1: Confirm current public Tool catalog**
  - Run: `rg -n "TOOLS|semantic_fts_rebuild|update|detect_conflicts|check_coverage|publish|job|status" src tests`
  - Confirmed: current catalog and schemas were read; no Admin-specific snapshot/export Tool is registered.
- [x] **Step 2: Confirm version and result fields**
  - Run: `Get-Content src/code_context_storage_mcp/handlers/sync.py -Encoding UTF8`
  - Confirmed: sync results preserve `repository_id`, `target_commit`, status, error, retryability, conflicts, stale mappings, coverage and snapshot fields.
- [x] **Step 3: Record baseline test command**
  - Run: `$env:PYTHONPATH='src'; python -m pytest tests/test_fastmcp_server.py tests/test_sync_tools.py -q`
  - Expected: existing MCP registration and sync tests pass before Skill-only changes.

### Task 2: Add failing Skill contract tests

**Files:**
- Create: `docs/skills/code-graph-admin/tests/test_skill_contract.py`

- [x] **Step 1: Define the exact allowed Tool set and required fields**
  - Assert the Skill references exactly `status`, `job`, `detect_conflicts`, `check_coverage`, and `semantic_fts_rebuild`.
  - Confirmed: tests import `TOOL_DEFINITIONS` and assert the five registered schemas and required fields.
- [x] **Step 2: Define negative boundary assertions**
  - Assert the Skill documents `unsupported` for snapshot deletion, snapshot switching, stale mapping mutation, health checks and export.
  - Confirmed: tests assert `unsupported` boundaries and SQLite/Git/unregistered Tool prohibition.
- [x] **Step 3: Run the test before implementation**
  - Run: `$env:PYTHONPATH='src'; python -m pytest docs/skills/code-graph-admin/tests/test_skill_contract.py -q`
  - Confirmed: expected RED result, 4 tests failed with `FileNotFoundError` before implementation.

### Task 3: Create the Skill structure and workflow

**Files:**
- Create: `docs/skills/code-graph-admin/SKILL.md`
- Create: `docs/skills/code-graph-admin/function/admin-workflow.md`

- [x] **Step 1: Write `SKILL.md` routing and boundaries**
  - Include YAML frontmatter, Chinese/English trigger description, at least three negative examples and two golden examples.
  - Confirmed: `SKILL.md` includes frontmatter, positive/negative examples, five-tool allowlist and version invariant.
- [x] **Step 2: Write the workflow**
  - Define routes for status, job, conflict inspection, coverage gates and explicit FTS rebuild.
  - Confirmed: workflow includes all requested branches and explicit unsupported responses.
- [x] **Step 3: Verify no invented Tool or field appears**
  - Run: `rg -n "snapshot_list|snapshot_delete|snapshot_switch|export|health|stale_confirm|sqlite|git|status|job|detect_conflicts|check_coverage|semantic_fts_rebuild" docs/skills/code-graph-admin`
  - Confirmed: only the five registered Tool names are in the allowlist; unsupported operations are marked explicitly.

### Task 4: Freeze Tool and result references

**Files:**
- Create: `docs/skills/code-graph-admin/references/mcp-tool-contract.md`
- Create: `docs/skills/code-graph-admin/references/result-contract.md`

- [x] **Step 1: Document exact schemas**
  - Record required inputs and relevant optional inputs exactly as exposed by `TOOL_DEFINITIONS`.
  - Confirmed: references record required/optional fields and operation-specific context rules.
- [x] **Step 2: Document exact outputs and uncertainty**
  - Record `status`, `snapshot_id`, `conflicts`, `stale_mappings`, `dependency_closure`, `coverage`, `passed`, index counters, `truncated`, `error` and `retryable` where applicable.
  - Confirmed: result contract preserves candidate, stale, missing Evidence and truncation semantics.
- [x] **Step 3: Validate references against source**
  - Run: `$env:PYTHONPATH='src'; python -m pytest docs/skills/code-graph-admin/tests/test_skill_contract.py -q`
  - Confirmed: Skill contract tests pass after implementation.

### Task 5: Add mechanical structure validation

**Files:**
- Create: `docs/skills/code-graph-admin/scripts/validate_skill_structure.py`

- [x] **Step 1: Implement deterministic checks**
  - Confirmed: validator checks required files, headings, frontmatter, allowlist, context fields and unsupported boundaries.
- [x] **Step 2: Run the validator**
  - Run: `python docs/skills/code-graph-admin/scripts/validate_skill_structure.py`
  - Confirmed: `code-graph-admin Skill structure and contract checks passed`.

### Task 6: Run targeted and adjacent verification

**Files:**
- Modify: `docs/skills/code-graph-admin/tests/test_skill_contract.py` only if verification identifies a contract mismatch.

- [x] **Step 1: Run Skill structure and contract tests**
  - Run: `python docs/skills/code-graph-admin/scripts/validate_skill_structure.py; $env:PYTHONPATH='src'; python -m pytest docs/skills/code-graph-admin/tests -q`
  - Confirmed: structure validator passed and contract tests pass.
- [x] **Step 2: Run MCP registration and sync regression tests**
  - Run: `$env:PYTHONPATH='src'; python -m pytest tests/test_fastmcp_server.py tests/test_sync_tools.py tests/test_real_query_mcp_tools.py -q`
  - Confirmed: 14 targeted MCP tests passed.
- [x] **Step 3: Run final static checks**
  - Run: `python -m compileall -q docs/skills/code-graph-admin/scripts; git diff --check`
  - Confirmed: Python compileall and `git diff --check` passed.
- [x] **Step 4: Inspect final diff and status**
  - Run: `git status --short; git diff -- docs/skills/code-graph-admin docs/superpowers/design/2026-08-23-code-graph-admin-skill-design-v2.md docs/superpowers/plans/2026-08-23-code-graph-admin-skill.md`
  - Confirmed: final inspection completed; unrelated existing worktree changes remain untouched.

### Task 7: Run skill-manager dual review and record results

**Files:**
- Create: `docs/skills/code-graph-admin/reviews/compliance-review.md`
- Create: `docs/skills/code-graph-admin/reviews/design-review.md`

- [x] **Step 1: Execute compliance review**
  - Confirmed: compliance report saved to `reviews/compliance-review.md`, score 10/10.
- [x] **Step 2: Execute design review**
  - Confirmed: design report saved to `reviews/design-review.md`, score 8/8 and conclusion `保留`.
- [x] **Step 3: Fix every blocking finding**
  - Confirmed: no blocking finding; the contract test was strengthened to import the real MCP Tool definitions.

### Task 8: Commit the completed artifact

**Files:**
- Add only: `docs/skills/code-graph-admin/`, `docs/superpowers/design/2026-08-23-code-graph-admin-skill-design-v2.md`, `docs/superpowers/plans/2026-08-23-code-graph-admin-skill.md`

- [x] **Step 1: Commit the approved files**
  - Run: `git add docs/skills/code-graph-admin docs/superpowers/design/2026-08-23-code-graph-admin-skill-design-v2.md docs/superpowers/plans/2026-08-23-code-graph-admin-skill.md; git commit -m "feat: add code graph admin skill"`
  - Confirmed: commit `e522d75` created. The index already contained unrelated `docs/skills/code-graph-knowledge/` changes, so those files were included in the commit; they were not modified or reverted by this task.

# Mining Skill Orchestration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立 `skillBootstrap -> Mining Skill -> Code Mining/Business Mining` 的分层编排链路，并使所有输入、输出、状态和日志严格符合 `skill-output-contract.md`。

**Architecture:** `code-graph-bootstrap` 只负责固定 `target_commit`、仓库 inventory、module 边界和可执行 Node Rules，并只写 `bootstrap/**`。新增的 `mining` Skill 负责读取 Bootstrap handoff、调度 Code Mining 和 Business Mining、维护完整运行状态，并只写 `mining/**`。Code Mining 和 Business Mining 保持事实抽取职责隔离，分别只写 `code-mining/**` 和 `business-mining/**`，后续阶段只读上游 artifacts。

**Tech Stack:** Markdown Skill contracts, JSON templates, Python 3 standard-library validators, PowerShell verification commands, existing MCP tool adapters and pytest tests.

---

## Scope and File Map

本次变更只涉及 Skill 契约、模板、校验脚本和文档测试，不修改 Storage MCP 的 server、router、handler 或 SQLite 实现。现有工作树中的 MCP 分层重构改动属于其他工作，不在本计划中处理。

将修改或新增以下文件：

- Modify: `docs/skill-output-contract.md`
  - 增加 `mining/**` 所有权和顶层编排状态契约。
  - 明确 Code Mining 根级/文件级 process log 的职责。
  - 明确 Business Mining 的 Task 级 `source-read-plan.json` 路径。
- Modify: `docs/skills/code-graph-bootstrap/SKILL.md`
  - 收窄 Scope、Routing 和 Gotchas，移除 Bootstrap 负责调度 Mining 的暗示。
- Modify: `docs/skills/code-graph-bootstrap/function/bootstrap.md`
  - 删除 dispatch/wait/aggregate Mining 步骤。
  - 将 `Mining Skill location` 从 Bootstrap 输入和前置条件中移除。
  - 将 Bootstrap 完成条件限制在 Bootstrap 自有 artifacts。
- Modify: `docs/skills/code-mining/SKILL.md`
  - 对齐根级和文件级 process log 的输出职责。
  - 明确 Mining Skill 是外部编排者，Code Mining 不调度 Business Mining。
- Modify: `docs/skills/code-mining/function/mine-module.md`
  - 固定 module/task/file artifact 路径和状态交接规则。
- Modify: `docs/skills/business-mining/SKILL.md`
  - 明确 Task 级 source-read-plan 路径和 Mining Skill 的启动前提。
- Modify: `docs/skills/business-mining/function/mine-business.md`
  - 将输入、流程、输出路径改为与新契约一致。
- Modify: `docs/skills/business-mining/templates/run-manifest.json`
  - 保留 Business Mining 自身阶段状态，不与顶层 Mining run 状态混用。
- Modify: `docs/skills/business-mining/templates/module-manifest.json`
  - 增加或统一 Task artifact 输入和失败状态字段，保持现有 schema 风格。
- Modify: `docs/skills/business-mining/templates/task-manifest.json`
  - 明确 `source-read-plan.json` 为 Task-owned artifact。
- Create: `docs/skills/mining/SKILL.md`
  - 定义顶层 Mining Skill 的 scope、输入、路由、状态机、权限和输出。
- Create: `docs/skills/mining/function/run-mining.md`
  - 定义 Bootstrap 校验、Code Mining 调度、Business Mining 调度、resume 和 closeout 流程。
- Create: `docs/skills/mining/templates/run-manifest.json`
  - 记录完整链路状态、module 状态、重试次数和阻塞原因。
- Create: `docs/skills/mining/templates/process-log.md`
  - 规定编排阶段的 append-only handoff 格式。
- Create: `docs/skills/mining/templates/coverage-report.json`
  - 记录 Bootstrap、Code Mining、Business Mining 的汇总覆盖率和未完成项。
- Create: `docs/skills/mining/scripts/validate_run_manifest.py`
  - 校验顶层 Mining run 的 commit 一致性、阶段依赖、状态转移和 artifact ownership。
- Create: `docs/skills/mining/scripts/validate_skill_structure.py`
  - 复用现有 Skill 目录的结构校验模式，校验 frontmatter、路由和必备资源。
- Create: `docs/skills/mining/tests/test_validate_run_manifest.py`
  - 覆盖合法运行、Code Mining 失败导致 Business Mining blocked、commit 不一致和越权路径。
- Create: `docs/skills/mining/tests/sample-run.json`
  - 提供 validator 的最小合法输入。

---

### Task 1: Lock the Cross-Skill Output Contract

**Files:**
- Modify: `docs/skill-output-contract.md`
- Test: `docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py`
- Test: `docs/skills/code-mining/scripts/validate_skill_structure.py`
- Test: `docs/skills/business-mining/scripts/validate_skill_structure.py`

- [ ] **Step 1: Inspect current ownership and path assertions**

Run:

```powershell
rg -n "bootstrap/|code-mining/|business-mining/|process-log|source-read-plan|owner_skill" docs/skill-output-contract.md docs/skills
```

Expected: all current output paths and the two ambiguous log/source-plan locations are listed before editing.

- [ ] **Step 2: Write the failing contract examples**

Add explicit examples to the contract review checklist or the new Mining validator fixtures showing that these states are invalid:

```text
Mining Skill writes bootstrap/global-manifest.json
Business Task writes one shared root source-read-plan.json for two tasks
Code Mining file process log replaces the required module/global completion report
```

Expected: the examples identify ownership violations rather than only documenting nominal paths.

- [ ] **Step 3: Add `mining/**` ownership and normalize paths**

Update the contract to define:

```text
mining/run-manifest.json
mining/process-log.md
mining/coverage-report.json|md
```

Also define:

```text
code-mining/process-log.md                  # run/module aggregation
code-mining/artifacts/<module>/<file>/...   # file-stage handoff
business-mining/tasks/<task>/source-read-plan.json
```

Expected: every artifact path has exactly one owning Skill and every Task-level source plan has a unique location.

- [ ] **Step 4: Validate existing Skill structures**

Run:

```powershell
python docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py
python docs/skills/code-mining/scripts/validate_skill_structure.py
python docs/skills/business-mining/scripts/validate_skill_structure.py
```

Expected: all three existing validators exit with code `0`. If a validator rejects the new contract wording, update only the relevant contract/schema assertion and rerun it.

- [ ] **Step 5: Record the contract handoff**

Record in the plan the final ownership table and the exact `target_commit` consistency rule that the Mining validator will enforce.

**Completion confirmation:** `skill-output-contract.md` is the single source of truth for all four Skill output roots, log levels, and Task source-plan paths.

---

### Task 2: Narrow Bootstrap to Bootstrap-Owned Work

**Files:**
- Modify: `docs/skills/code-graph-bootstrap/SKILL.md`
- Modify: `docs/skills/code-graph-bootstrap/function/bootstrap.md`
- Test: `docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py`
- Test: `docs/skills/code-graph-bootstrap/scripts/validate_manifests.py`

- [ ] **Step 1: Write the failing scope assertions**

Add review assertions or validator checks that Bootstrap documentation must not claim ownership of:

```text
Code Mining dispatch
Business Mining dispatch
waiting for Mining subagents
writing code-mining/** or business-mining/**
```

Expected: the current `bootstrap.md` fails because it contains the existing handoff/wait/aggregation procedure.

- [ ] **Step 2: Remove the Mining Skill input dependency**

Remove `Mining Skill location` from the Bootstrap input table and remove the precondition that requires Bootstrap to load Mining instructions. Bootstrap must depend only on repository identity, source revision, inclusion configuration, parser configuration, and its local templates/validators.

Expected: Bootstrap can produce a complete handoff without knowing the implementation path of downstream Mining Skills.

- [ ] **Step 3: Replace dispatch with Bootstrap closeout**

Replace the current dispatch and wait procedure with these exact responsibilities:

```text
Validate global-manifest.json.
Validate settings/node-rules.json when setting_up is requested.
Write bootstrap/coverage-report.json and bootstrap/coverage-report.md.
Return target_commit and the bootstrap directory as a read-only handoff.
```

Expected: Bootstrap writes only `bootstrap/**` and completes when its own inventory/module/rule checks pass.

- [ ] **Step 4: Update Bootstrap failure handling**

Keep failures for unresolved Git refs, ambiguous module ownership, invalid manifests, and invalid node rules. Remove failures whose only cause is downstream Mining availability; those belong to `Mining Skill`.

Expected: Bootstrap failure reasons describe only Bootstrap-owned work.

- [ ] **Step 5: Run targeted Bootstrap validation**

Run:

```powershell
python docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py
python docs/skills/code-graph-bootstrap/scripts/validate_manifests.py --run-directory docs/skills/code-graph-bootstrap/tests/valid-run
```

Expected: both commands exit `0`, and no Bootstrap document claims that it writes `code-mining/**` or `business-mining/**`.

- [ ] **Step 6: Record the Bootstrap-to-Mining handoff**

Document the handoff fields:

```json
{
  "repository_id": "...",
  "target_commit": "<full-sha>",
  "bootstrap_directory": ".../bootstrap",
  "global_manifest": ".../bootstrap/global-manifest.json",
  "node_rules": ".../bootstrap/settings/node-rules.json"
}
```

**Completion confirmation:** Bootstrap is an upstream producer only; it does not schedule, wait for, or aggregate downstream Mining work.

---

### Task 3: Add the Mining Orchestrator Skill

**Files:**
- Create: `docs/skills/mining/SKILL.md`
- Create: `docs/skills/mining/function/run-mining.md`
- Create: `docs/skills/mining/templates/run-manifest.json`
- Create: `docs/skills/mining/templates/process-log.md`
- Create: `docs/skills/mining/templates/coverage-report.json`
- Create: `docs/skills/mining/scripts/validate_run_manifest.py`
- Create: `docs/skills/mining/scripts/validate_skill_structure.py`
- Create: `docs/skills/mining/tests/sample-run.json`
- Create: `docs/skills/mining/tests/test_validate_run_manifest.py`

- [ ] **Step 1: Define the orchestrator input contract**

Document the required inputs:

```text
repository_path
repository_id
target_commit
bootstrap_directory
selected_modules
code_mining_config
business_mining_config
mode: full | code_only | business_only | resume
```

`business_only` must require existing completed Code Mining inputs. `resume` must reuse the same `run_id` and `target_commit`, never silently switch revisions.

Expected: the Skill can determine which downstream stage is legal before dispatch.

- [ ] **Step 2: Define the top-level state machine**

Use these states and dependencies:

```text
pending
bootstrap_validated
code_mining_running
code_mining_completed
business_mining_running
completed
failed
blocked
```

Required dependency rules:

```text
bootstrap_validated -> code_mining_running
code_mining_completed -> business_mining_running
all selected Code Mining modules completed -> business_mining_running
any failed required module -> business_mining blocked
any unresolved commit/artifact contract -> run failed
```

Expected: the state machine prevents Business Mining from starting after a partial Code Mining run.

- [ ] **Step 3: Implement the run manifest schema and validator**

The validator must enforce at least:

```python
required = {
    "run_id", "repository_id", "target_commit", "owner_skill",
    "mode", "status", "bootstrap", "code_mining", "business_mining"
}
```

It must reject:

```text
non-full target_commit values
unknown module status
business_mining=running when a required Code Mining module is not completed
artifact paths outside the owning Skill directory
resume records with a different target_commit
```

Expected: `test_validate_run_manifest.py` has one test per rejection rule and one valid-run test.

- [ ] **Step 4: Verify the first failing and then passing validator cases**

Run before implementation is complete:

```powershell
python -m pytest docs/skills/mining/tests/test_validate_run_manifest.py -q
```

Expected initial result: FAIL because the Mining validator and schema do not yet exist.

After implementing the validator, rerun the same command.

Expected final result: PASS for valid, blocked, commit-mismatch, and ownership-violation cases.

- [ ] **Step 5: Define the orchestration procedure**

`run-mining.md` must specify this sequence:

```text
1. Validate Bootstrap handoff and commit.
2. Create mining/run-manifest.json and mining/process-log.md.
3. Dispatch Code Mining for selected modules.
4. Validate Code Mining manifests, artifacts, and coverage.
5. Dispatch Business Mining only for completed selected modules.
6. Validate Business Mining artifacts and persistence responses.
7. Write mining/coverage-report.json|md.
8. Complete only when every required stage succeeds.
```

Expected: each stage writes a process-log entry before the next stage starts, and retry is limited to the failed stage with the configured maximum.

- [ ] **Step 6: Add structure validation and sample fixtures**

The structure validator must verify frontmatter, required files, operation routing, and all local references. The sample run must represent a completed full flow with at least two Code Mining modules and one Business Mining result that spans module IDs.

Run:

```powershell
python docs/skills/mining/scripts/validate_skill_structure.py
python docs/skills/mining/scripts/validate_run_manifest.py --run-manifest docs/skills/mining/tests/sample-run.json
```

Expected: both commands exit `0`.

**Completion confirmation:** A standalone Mining Skill exists with an explicit input contract, durable top-level state, downstream sequencing, retry behavior, and exclusive ownership of `mining/**`.

---

### Task 4: Align Code Mining and Business Mining Contracts

**Files:**
- Modify: `docs/skills/code-mining/SKILL.md`
- Modify: `docs/skills/code-mining/function/mine-module.md`
- Modify: `docs/skills/business-mining/SKILL.md`
- Modify: `docs/skills/business-mining/function/mine-business.md`
- Modify: `docs/skills/business-mining/templates/run-manifest.json`
- Modify: `docs/skills/business-mining/templates/module-manifest.json`
- Modify: `docs/skills/business-mining/templates/task-manifest.json`
- Test: `docs/skills/code-mining/tests/test_mcp_wrappers.py`
- Test: `docs/skills/business-mining/tests/test_validate_artifacts.py`
- Test: `docs/skills/business-mining/tests/test_real_mcp_tool_adapter.py`

- [ ] **Step 1: Define Code Mining log ownership**

Document the distinction:

```text
code-mining/process-log.md
  -> run/module aggregation and completion handoff

code-mining/artifacts/<module_id>/<file_id>/process-log.md
  -> file-level stage handoff
```

Expected: neither log replaces the other, and the module manifest points to the file-level logs used for completion.

- [ ] **Step 2: Remove downstream orchestration from Code Mining**

State that Code Mining may finish a module and return its status to Mining Skill, but never invokes Business Mining or writes `mining/**` and `business-mining/**`.

Expected: Code Mining remains a single-module worker Skill.

- [ ] **Step 3: Define Business Mining Task paths**

Normalize Business Mining paths to:

```text
business-mining/tasks/<task_id>/manifest.json
business-mining/tasks/<task_id>/source-read-plan.json
business-mining/source-investigation/<investigation_id>.json
```

Every mapping step must reference a completed investigation ID and Evidence ID. No Task may overwrite another Task's source plan.

- [ ] **Step 4: Separate Business Mining run state from Mining run state**

Keep `business-mining/run-manifest.json` limited to Business Mining stages. The top-level `mining/run-manifest.json` owns cross-Skill state. Add a field or documented reference linking the two manifests without duplicating authoritative status.

Expected: a Business Mining failure is represented in both places as a local failure and a top-level failed/blocked dependency, while the top-level manifest remains authoritative for the whole run.

- [ ] **Step 5: Validate documentation and artifact schemas**

Run:

```powershell
python docs/skills/code-mining/scripts/validate_skill_structure.py
python docs/skills/business-mining/scripts/validate_skill_structure.py
python docs/skills/business-mining/scripts/validate_artifacts.py --run-manifest docs/skills/business-mining/tests/sample-run.json --candidates docs/skills/business-mining/tests/sample-candidates.json --concepts docs/skills/business-mining/tests/sample-concepts.json --contexts docs/skills/business-mining/tests/sample-contexts.json --mappings docs/skills/business-mining/tests/sample-mappings.json
```

Expected: all commands exit `0`; any path assertion failure is fixed in the owning Skill contract, not by weakening the top-level output contract.

**Completion confirmation:** Code Mining and Business Mining remain independent workers with unambiguous artifact ownership and Task-level source traceability.

---

### Task 5: Add End-to-End Contract and Regression Verification

**Files:**
- Create: `docs/skills/mining/tests/test_contract_integration.py`
- Modify: `docs/skills/mining/tests/sample-run.json`
- Modify: `docs/skills/code-graph-bootstrap/reviews/design-review.md`
- Modify: `docs/skills/code-mining/reviews/design-review.md`
- Create: `docs/skills/mining/reviews/design-review.md`
- Create: `docs/skills/mining/reviews/compliance-review.md`

- [ ] **Step 1: Add the cross-Skill fixture graph**

Create a fixture with:

```text
one immutable target_commit
one Bootstrap handoff
two completed Code Mining modules
one Business Mining task spanning both modules
one failed Code Mining module case
```

Expected: the fixture can test both the successful flow and the blocked flow without using the live database.

- [ ] **Step 2: Test the successful orchestration contract**

Assert that:

```text
Bootstrap writes only bootstrap/**
Mining writes only mining/**
Code Mining writes only code-mining/**
Business Mining writes only business-mining/**
all artifacts use the same target_commit
Business Mining starts after all selected Code Mining modules complete
```

Expected: the integration test passes for the completed fixture.

- [ ] **Step 3: Test failure propagation and resume rules**

Assert that:

```text
failed required Code Mining module -> business_mining=blocked
commit mismatch -> run=failed before dispatch
resume with same commit -> allowed
resume with different commit -> rejected
Business Mining failure -> top-level run incomplete/failed
```

Expected: no invalid state can be represented as `completed`.

- [ ] **Step 4: Run all Skill validators and focused tests**

Run:

```powershell
python docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py
python docs/skills/code-mining/scripts/validate_skill_structure.py
python docs/skills/business-mining/scripts/validate_skill_structure.py
python docs/skills/mining/scripts/validate_skill_structure.py
python -m pytest docs/skills/code-mining/tests docs/skills/business-mining/tests docs/skills/mining/tests -q
```

Expected: all validators exit `0`, all focused tests pass, and no Skill test imports `Store`, handlers, migrations, or `sqlite3` directly.

- [ ] **Step 5: Run repository-wide contract scans**

Run:

```powershell
rg -n "code_context_storage_mcp\.(store|handlers)|sqlite3" docs/skills
rg -n "Mining Skill location|Hand off the total manifest|wait for every subagent|business-mining/|code-mining/" docs/skills/code-graph-bootstrap docs/skills/mining docs/skill-output-contract.md
```

Expected:

```text
The first scan has no forbidden Skill code imports; any allowed MCP boundary mention is documented explicitly.
The second scan shows Bootstrap only documenting bootstrap-owned output and Mining Skill documenting downstream orchestration.
```

- [ ] **Step 6: Complete design and compliance reviews**

Review each requirement against the final files:

```text
single immutable target_commit
one owner per output path
read-only upstream handoffs
Code Mining before Business Mining
Task-level source-read-plan
durable process logs
failure propagation and resume constraints
MCP-only Storage boundary
```

Record any remaining risk in the three review documents. Do not mark the implementation complete if any validator or focused test fails.

**Completion confirmation:** The full Skill chain is contract-valid, state-valid, and regression-tested without changing the Storage MCP implementation boundary.

---

## Final Verification Gate

Before claiming completion, run the following from `E:\AiDoc\project\code-context-storage-mcp`:

```powershell
python docs/skills/code-graph-bootstrap/scripts/validate_skill_structure.py
python docs/skills/code-mining/scripts/validate_skill_structure.py
python docs/skills/business-mining/scripts/validate_skill_structure.py
python docs/skills/mining/scripts/validate_skill_structure.py
python -m pytest docs/skills/code-mining/tests docs/skills/business-mining/tests docs/skills/mining/tests -q
```

Expected final state:

- Bootstrap no longer dispatches or waits for Mining.
- `Mining Skill` owns only `mining/**` and controls the cross-Skill lifecycle.
- Code Mining runs before Business Mining.
- A partial Code Mining run blocks dependent Business Mining.
- All artifacts are tied to one full immutable `target_commit`.
- Every Task-level source plan and investigation is uniquely addressable.
- Existing MCP adapter tests continue to pass.

No commit is required by this planning task. Commit granularity for implementation should follow the task boundaries above, with one focused commit after each completed Task and its verification.


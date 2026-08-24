# Storage MCP 分层重构交接文档

**交接时间：** 2026-08-23  
**仓库：** `E:\AiDoc\project\code-context-storage-mcp`  
**分支：** `master`  
**执行方式：** 用户已授权直接在 `master` 修改；不要创建 worktree。  
**主计划：** [2026-08-23-storage-mcp-layered-refactor.md](../superpowers/plans/2026-08-23-storage-mcp-layered-refactor.md)

## 1. 目标与边界

本工作不是更换 SQLite 或把 CodeGraphContext 整套图数据库索引器复制过来。目标是借鉴其 MCP 分层方式，把当前 Storage MCP 从一个过程式大文件重构为：

```text
Mining Skill
  -> Storage MCP JSON-RPC transport
    -> Tool definitions / router
      -> domain handlers
        -> services
          -> SQLite store
```

必须保留的公共兼容性边界：

- MCP Tool 名称、请求字段、成功结果对象不能改名或删除。
- Code Mining 与 Business Mining Skill 只能经由 `tools/call` 调 MCP，不能导入 `Store`、handler、migration 或 `sqlite3`。
- 读取与写入都以 `(repository_id, target_commit)` 为版本边界。
- 本次不改 Node、Edge、Evidence、Semantic、Business 的领域 schema 校验规则；继续复用 `validators.py`。
- 新增的内部模块不是公开 API。

完整 Tool 清单在 `src/code_context_storage_mcp/contracts.py` 的 `TOOLS` 中，共 16 个：

```text
code_facts_validate, code_facts_commit,
edge_validate, edge_batch_upsert,
node_semantic_validate, node_semantic_batch_upsert,
semantic_fts_rebuild, node_batch_get, evidence_batch_get, graph_context_get,
business_candidates_validate, business_directory_batch_upsert,
business_contexts_batch_upsert, business_mappings_validate,
business_mappings_batch_upsert, business_coverage_record
```

## 2. 已完成内容

### Commit `233125b` - 公共 Tool 契约锁定

- 在 `tests/test_tools.py` 新增 `test_tool_catalog_preserves_all_mining_tools`，断言全部 16 个 Tool 仍存在。
- 在 `docs/logs/code-mining-storage-tools-actual-contract.md` 增加 `Layered-refactor compatibility baseline`。
- 测试初始失败已记录：在设置 `PYTHONPATH=src` 后，因 `tool_definitions.py` 尚不存在而失败，证明测试有效。

### Commit `3e148c4` - Tool 定义注册表

- 新增 `src/code_context_storage_mcp/tool_definitions.py`。
- `TOOL_DEFINITIONS` 是当前 `name`、`description`、`inputSchema` 的唯一来源。
- `server.py` 的 `tools/list` 已改为直接返回 `list(TOOL_DEFINITIONS.values())`。
- 删除旧 `schema(name)` 条件链。
- `tests/test_tools.py` 不再从 `server` 导入 `schema`，改为检验 `TOOL_DEFINITIONS`。

已验证命令：

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_tools.py tests/test_real_mcp_tools.py tests/test_real_business_mcp_tools.py -q
```

结果：`7 passed in 0.41s`。

## 3. 当前工作树状态

执行交接前运行：

```powershell
git status --short
```

预期仅有：

```text
M docs/superpowers/plans/2026-08-23-storage-mcp-layered-refactor.md
?? docs/handoffs/2026-08-23-storage-mcp-layered-refactor-handoff.md
```

计划文件是未提交的，因为执行过程中补写了 Task 1 的完成记录。注意：计划的 **Task 2 四个复选框仍显示未完成**，但其代码、测试和提交实际已经完成。这是状态回写遗漏，不要重复创建 `tool_definitions.py` 或重新做 Tool Schema 抽取。建议在下一个提交前先将 Task 2 Step 1-4 标为完成，并记录 commit `3e148c4` 和 `7 passed`。

## 4. 下一步：Task 3 语义索引修复

这是下一个 Agent 应立即执行的任务。先阅读主计划的 `Task 3: Repair the Semantic Index Data Model First`，按测试驱动方式完成。

### 已确认的两个生产缺陷

1. **同词项覆盖**

`migrations/001_initial.sql`：

```sql
CREATE TABLE IF NOT EXISTS semantic_fts (
  normalized_term TEXT NOT NULL, repository_id TEXT NOT NULL, concept_id TEXT,
  nodes_json TEXT NOT NULL, status TEXT NOT NULL, stale_reason TEXT,
  target_commit TEXT NOT NULL, PRIMARY KEY(normalized_term, repository_id, target_commit)
);
```

`store.py` 的 `rebuild_fts()` 使用：

```python
INSERT OR REPLACE INTO semantic_fts VALUES (...)
```

因此同一 repository、commit、normalized term 下的第二个 Semantic 会替换第一个；一个术语不能关联多个节点。

2. **跨提交泄漏**

`store.py` 的现有读取为：

```python
def search(self, repository_id, term, limit=20):
    rows = self.db.execute(
        "SELECT nodes_json,target_commit FROM semantic_fts "
        "WHERE repository_id=? AND normalized_term LIKE ? LIMIT ?",
        (repository_id, '%' + term + '%', limit),
    )
```

它完全没有 `target_commit` 过滤，违反版本化读取边界。

### 推荐的实现形态

新增 `migrations/003_semantic_index_and_idempotency.sql`，至少创建：

```sql
CREATE TABLE IF NOT EXISTS semantic_term_index (
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  normalized_term TEXT NOT NULL,
  concept_id TEXT,
  node_id TEXT NOT NULL,
  semantic_id TEXT NOT NULL,
  semantic_status TEXT NOT NULL,
  semantic_source TEXT NOT NULL,
  PRIMARY KEY (repository_id, target_commit, normalized_term, concept_id, node_id, semantic_id)
);
CREATE INDEX IF NOT EXISTS semantic_term_index_lookup
  ON semantic_term_index(repository_id, target_commit, normalized_term, semantic_status);
```

新增 `services/semantic_index.py`，把重建和查询逻辑放在服务层；`Store` 只提供事务化读写行的 API。新索引必须逐条存储 `(term, concept_id, node_id, semantic_id)`，不能在一个 JSON 列里聚合后用术语作主键。

兼容策略：保留已有 `semantic_fts` 表，不删除、不重建已有数据库；但 `semantic_fts_rebuild` Tool 和新查询路径应改用 `semantic_term_index`。原 `Store.search()` 是内部 API，允许改签名为 `search(repository_id, target_commit, term, limit=20)`，所有调用方必须同步修改。

### 必须先写的失败测试

创建 `tests/test_semantic_index.py`，至少覆盖：

```python
def test_rebuild_keeps_two_semantics_for_the_same_term(store):
    # 同一 repo + commit，两个 node/semantic 的 normalized_term 均为 payment
    # rebuild 后 search(repo, commit, "payment") 返回 s-1 和 s-2

def test_search_never_returns_another_target_commit(store):
    # repo 的 commit-a 与 commit-b 均包含 payment
    # search(repo, "commit-a", "payment") 只返回 commit-a 的 semantic
```

先运行：

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_semantic_index.py -q
```

记录旧实现下的失败，再实现 migration/service/store 改动，随后运行：

```powershell
$env:PYTHONPATH = "src"
python -m pytest tests/test_semantic_index.py tests/test_store.py -q
```

完成后单独提交：

```powershell
git add migrations/003_semantic_index_and_idempotency.sql src/code_context_storage_mcp/services src/code_context_storage_mcp/store.py tests/test_semantic_index.py docs/superpowers/plans/2026-08-23-storage-mcp-layered-refactor.md
git commit -m "fix: preserve semantic index entries by commit"
```

## 5. 后续任务顺序，不能跳过

1. **Task 3：语义索引。** 先完成上述修复，防止后续 Handler 迁移把缺陷固化。
2. **Task 4：幂等性。** 当前 `Store.idem(key)` / `save_idem(key, result)` 只用裸 key；必须改为 `tool_name + repository_id + target_commit + client_key`，并对去除 `idempotency_key` 后的规范 JSON 参数计算 SHA-256。相同作用域、相同 key、不同参数必须抛出明确冲突，不可重放错误结果。
3. **Task 5：Handler/Router。** 创建 `handlers/code_facts.py`、`handlers/graph_reads.py`、`handlers/business_records.py` 和 `router.py`。把当前 `server.handle()` 的领域分支逐个移动；不要改变验证逻辑或结果形状。
4. **Task 6：协议层。** 创建 `errors.py` 和可单测的 `StorageMCPServer`。外层 JSON-RPC 错误码必须为数字：`-32600`、`-32601`、`-32602`、`-32603`；现有业务错误信息放入 `error.data.domain_code`、`retryable`、`details`。
5. **Task 7：Skill 兼容性。** 更新两个 MCP Tool contract、README；运行完整真实 MCP 和 Skill adapter 测试。Skill 不能绕过 MCP。

每个 Task 的具体文件、失败测试、实现骨架、验证命令和提交信息均已写在主计划中。严格按计划执行，并在每个步骤完成后立即更新对应复选框和确认行。

## 6. 当前实现地图

```text
src/code_context_storage_mcp/
  server.py              # 仍是过程式单体；Task 5/6 的重构目标
  tool_definitions.py    # 已完成：公开 Tool registry
  contracts.py           # Tool 名称与领域常量
  validators.py          # Node/Edge/Semantic/Business 字段规则，保持为权威来源
  store.py               # SQLite + migrations + 当前索引/幂等/图查询，待拆分
migrations/
  001_initial.sql        # node/edge/evidence/node_semantic/semantic_fts
  002_business_mining.sql
tests/
  test_tools.py
  test_store.py
  test_real_mcp_tools.py
  test_business_tools.py
  test_real_business_mcp_tools.py
docs/skills/
  code-mining/
  business-mining/
```

参考架构：`E:\AiDoc\project\other\CodeGraphContext`。

- `src/codegraphcontext/tool_definitions.py`：集中 Tool 定义。
- `src/codegraphcontext/server.py`：`MCPServer`、协议生命周期与路由。
- `src/codegraphcontext/tools/handlers/`：按 indexing/query/analysis/management/watcher 分组 Handler。

只借鉴分层，不要引入其 Tree-sitter、SCIP、图数据库、Watcher、JobManager 或多后端实现；当前项目仍是版本化知识库 Storage MCP。

## 7. 验证与完成门槛

所有实现完成前不得声明完成。遵守仓库 `AGENTS.md`：

```text
review -> fix -> run relevant verification -> review again
```

最终最低验证集：

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
python -m compileall -q src
rg -n "def schema|def handle\(|INSERT OR REPLACE INTO semantic_fts|def idem\(|def save_idem\(" src tests
rg -n "code_context_storage_mcp\.(store|handlers)|sqlite3" docs/skills
git status --short
```

期望：pytest 通过；编译通过；旧 Schema/Handler/索引/裸幂等实现不存在；Skill 不直接导入存储层；最后工作树干净。

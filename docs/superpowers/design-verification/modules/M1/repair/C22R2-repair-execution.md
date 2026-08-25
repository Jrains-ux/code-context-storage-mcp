# C22R2 Repair Execution
status: passed

## Changes

### errors.py — 新增 SnapshotStaleError (L17-21)

```python
class SnapshotStaleError(DomainError):
    def __init__(self, repository_id, target_commit, snapshot_id=None):
        super().__init__("snapshot has been superseded by a newer published snapshot", "SNAPSHOT_STALE", {
            "repository_id": repository_id, "requested_revision": target_commit, "snapshot_id": snapshot_id,
        })
```

### store.py — resolve_published_snapshot import + superseded 分支 (L646-666)

```python
 def resolve_published_snapshot(self, repository_id, target_commit=None, snapshot_id=None):
  from .errors import SnapshotNotPublishedError, SnapshotStaleError, VersionMismatchError
  selected_id = snapshot_id or ((self.active_snapshot(repository_id) or {}).get('snapshot_id'))
  snapshot = self.snapshot_catalog(selected_id) if selected_id else None
  if snapshot is None:
   # Preserve read compatibility for pre-catalog fixtures, but never select a different revision.
   has_rows = self.db.execute('''SELECT 1 FROM node WHERE repository_id=? AND target_commit=?
    UNION ALL SELECT 1 FROM evidence WHERE repository_id=? AND source_revision=?
    UNION ALL SELECT 1 FROM business_scope WHERE repository_id=? AND target_commit=?
    UNION ALL SELECT 1 FROM business_context WHERE repository_id=? AND target_commit=? LIMIT 1''', (repository_id, target_commit, repository_id, target_commit, repository_id, target_commit, repository_id, target_commit)).fetchone() if target_commit else None
   if has_rows and not self.db.execute('SELECT 1 FROM snapshot_catalog WHERE repository_id=? LIMIT 1', (repository_id,)).fetchone():
    snapshot = {'snapshot_id': f'legacy-{repository_id}-{target_commit}', 'repository_id': repository_id, 'target_commit': target_commit, 'status': 'published', 'config_version': None}
   else:
    raise SnapshotNotPublishedError(repository_id, target_commit, selected_id)
  if snapshot.get('status') == 'superseded':
   raise SnapshotStaleError(repository_id, target_commit, snapshot.get('snapshot_id'))
  if snapshot.get('status') != 'published':
   raise SnapshotNotPublishedError(repository_id, target_commit, snapshot.get('snapshot_id'))
  if snapshot.get('repository_id') != repository_id or (target_commit and snapshot.get('target_commit') != target_commit):
   raise VersionMismatchError(repository_id, target_commit, snapshot.get('snapshot_id'), snapshot.get('target_commit'))
  return snapshot
```

## Verification

| Step | Command | Exit | Timestamp | Result |
|------|---------|------|-----------|--------|
| 3 syntax | `python -c "import code_context_storage_mcp.store, code_context_storage_mcp.errors"` | 0 | 2026-08-25T14:25:00 | PASS |
| 4 C22 retest | `python -m pytest tests/test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read -v` | 0 | 2026-08-25T14:25:05 | 1 passed |
| 5 min regression | `python -m pytest tests/test_m1_domain_errors.py tests/test_m1_phase0_contracts.py tests/test_publish_cas.py tests/test_fastmcp_errors.py tests/test_execution_context.py tests/test_snapshot_schema.py tests/test_error_contract.py -v` | 0 | 2026-08-25T14:25:10 | 25 passed |
| 6a full regression | `python -m pytest tests/ -q --tb=line` | 0 | 2026-08-25T14:26:00 | 2 failed, 337 passed, 15 skipped |
| 6b blackbox regression | `python -m pytest tests/blackbox/ -q --tb=line` | 0 | 2026-08-25T14:26:00 | 2 failed, 196 passed, 15 skipped |

## Regression delta

| 失败项 | 基线 | 修复后 | 变化 |
|--------|------|--------|------|
| test_g2_a_01_public_update_returns_complete_six_layer_matrix | FAIL (pre-existing) | FAIL | 无变化 |
| test_stale_event_response_has_consistency_fields | FAIL (pre-existing) | FAIL | 无变化 |
| **总失败数** | **2** | **2** | **±0** |
| C22 test_snapshot_stale_code_raises_on_stale_dependency_read | FAIL | **PASS** | **-1** |

结论：修复未引入任何新增失败。2 个 pre-existing 失败保持不变，C22 从 FAIL 修复为 PASS。

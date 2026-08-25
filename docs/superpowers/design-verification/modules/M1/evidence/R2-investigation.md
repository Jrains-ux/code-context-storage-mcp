# R2 Investigation: M1 Test Failure Forensics

**Date:** 2026-08-25
**Task:** INVEST-M1-R2 — Read-only investigation of test failures after REPAIR-EXEC-M1-R1
**Status:** Complete — 3 failures found, all classified as PREEXISTING_DEFECT

---

## Summary

Three tests fail after REPAIR-EXEC-M1-R1. All three are tests written for
behavior not yet implemented in the codebase. **Zero regressions were introduced
by the repair.** No source or test modifications were made during this investigation.

| # | Test | Classification | Root Cause Module |
|---|------|---------------|-------------------|
| 1 | `test_snapshot_stale_code_raises_on_stale_dependency_read` | PREEXISTING_DEFECT | `store.py:646-664` |
| 2 | `test_g2_a_01_public_update_returns_complete_six_layer_matrix` | PREEXISTING_DEFECT | `store.py:455` |
| 3 | `test_stale_event_response_has_consistency_fields` | PREEXISTING_DEFECT | `store.py` + migration 012 |

---

## Failure 1: SNAPSHOT_STALE vs SNAPSHOT_NOT_PUBLISHED

**Test:** `tests/test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read`
**Evidence:** `R2-test_snapshot_stale_code_raises_on_stale_dependency_read.log`

### What the test expects
A snapshot in "superseded" status should raise `SnapshotStaleError` (code
`SNAPSHOT_STALE`) when accessed via `node_batch_get`.

### What actually happens
`Store.resolve_published_snapshot()` (store.py:646-664) raises
`SnapshotNotPublishedError` (code `SNAPSHOT_NOT_PUBLISHED`) because the
snapshot status is "superseded" — which is not "published". The code has
no path that distinguishes "superseded" from other non-published states.

### D-055 note
The `OR snapshot_id IS NULL` guard in `_snapshot_filter` and
`resolve_published_snapshot` is NOT the cause. The snapshot is found, but
the status check rejects it before the staleness check can run.

### Fix scope
`store.py` — `resolve_published_snapshot()`: add a superseded-specific
check before the publish-state check, or route superseded snapshots to
a dedicated error path.

---

## Failure 2: FTS Index Copy Fails in propagate_stale_atomic

**Test:** `tests/blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix`
**Evidence:** `R2-test_g2_a_01_public_update_returns_complete_six_layer_matrix.log`

### What the test expects
After an update triggers stale propagation, the `derived_index_results`
should show `indexed_entries >= 1` — meaning the semantic FTS was
successfully copied from the source snapshot to the staging snapshot.

### What actually happens
- `impact_closure` correctly identifies the affected semantic and FTS terms
- `propagate_stale_atomic` calls `semantic_term_rebuild(source_snapshot)`
  then queries `source_pairs` — returns empty
- Isolated Store-level tests confirm the rebuild works correctly
- The failure manifests only in the MCP e2e flow

### Root cause (narrowed)
`store.py:455` — `propagate_stale_atomic` passes `event['baseline_commit']`
to `semantic_term_rebuild` as the `target_commit` parameter. Within the
`with self.db:` transaction block, this causes the source_pairs query
(after rebuild) to return empty results. Direct isolated tests work
because they don't have the same transaction nesting.

### Fix scope
`store.py` — `propagate_stale_atomic()`: use source snapshot's
`target_commit` (fetched from `snapshot_catalog`) instead of
`event['baseline_commit']` for the rebuild call, or restructure the
rebuild+query sequence to avoid the transaction interaction.

---

## Failure 3: Missing Stale Event Consistency Fields

**Test:** `tests/blackbox/test_public_consistency_observability_e2e.py::test_stale_event_response_has_consistency_fields`
**Evidence:** `R2-test_stale_event_response_has_consistency_fields.log`

### What the test expects
The stale event response should contain fields: `old_snapshot_id`,
`new_snapshot_id`, `resolved_at`, `dismissed`.

### What actually happens
- The stale_event table (migration 012) has columns `source_snapshot_id`
  and `target_snapshot_id`, not `old_snapshot_id` / `new_snapshot_id`
- No `resolved_at` or `dismissed` columns exist
- The stale_event projection does not map these field names

### Fix scope
Two options:
1. **Add alias mapping** in `stale_event_projection`: map
   `source_snapshot_id` -> `old_snapshot_id`, `target_snapshot_id` ->
   `new_snapshot_id`, and add `resolved_at=None`, `dismissed=None`
2. **Add columns** via new migration: rename columns or add the
   expected fields to the schema

---

## Verification

All three tests are pre-existing defects where tests were written for
behavior not yet implemented. The repair (REPAIR-EXEC-M1-R1) did not
introduce any regressions. The existing passing tests (graph_context_get,
semantic_term_search, snapshot lifecycle) continue to pass.

Evidence files:
- `docs/superpowers/design-verification/modules/M1/evidence/R2-test_snapshot_stale_code_raises_on_stale_dependency_read.log`
- `docs/superpowers/design-verification/modules/M1/evidence/R2-test_g2_a_01_public_update_returns_complete_six_layer_matrix.log`
- `docs/superpowers/design-verification/modules/M1/evidence/R2-test_stale_event_response_has_consistency_fields.log`

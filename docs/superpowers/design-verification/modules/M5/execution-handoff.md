# M5 Module Test Execution Handoff

## Status: Phase 1 Complete — Pre-existing Failures Fixed

## Summary

| Metric | Value |
|--------|-------|
| Tests in suite | 426 (existing) |
| Pre-existing failures | 2 → **0 fixed** |
| Regression | **0** (411 passed, 15 skipped) |
| New M5 tests created | 0 (Phase 2 pending) |
| New migrations added | 1 (`014_m05_stale_event_consistency_fields.sql`) |

## Fixes Applied

### P1: `test_g2_a_01_public_update_returns_complete_six_layer_matrix`

**File:** `src/code_context_storage_mcp/handlers/sync.py:153,157`

**Root cause:** `propagation_results[-1]` used the last propagation result, but the first propagation already marked nodes stale. Subsequent propagations find `source_pairs=0` because `semantic_term_rebuild` filters `WHERE n.stale=0`.

**Fix:** Changed `propagation_results[-1]` → `propagation_results[0]`.

**Secondary fix:** `store.py:sync_operation_for_context` — guard `c['target_commit']` access with `'target_commit' in c`.

### P2: `test_stale_event_response_has_consistency_fields`

**File:** `migrations/014_m05_stale_event_consistency_fields.sql` + `store.py:create_stale_event`

**Root cause:** `stale_event` table and INSERT lacked `resolved_at`, `dismissed`, `status` fields.

**Fix:** Added migration + INSERT columns with defaults.

## Evidence

- `evidence/P1_test_g2_a_01.log`
- `evidence/P2_test_stale_event_response.log`

## Next Steps (Phase 2)

1. Create new M5 test files:
   - `tests/test_m5_d046_split.py` — D-046 cross-change split propagation
   - `tests/test_m5_d048_consistency.py` — D-048 consistency fields lifecycle
   - `tests/test_m5_d040_rematch.py` — D-040 semantic term rematch after rebuild
   - `tests/test_m5_d043_business_fts.py` — D-043 business FTS projection
   - Additional cases from test-plan.md

2. Run all 42 cases from `docs/superpowers/design-verification/modules/M5/test-plan.md`

3. Save failures to `evidence/<case>.log`

4. Update this handoff with final results

## Files Modified

| File | Change |
|------|--------|
| `handlers/sync.py` | `[-1]` → `[0]` for propagation_results |
| `store.py` | Guard `target_commit` access in `sync_operation_for_context` |
| `store.py` | Add `resolved_at`, `dismissed`, `status` to stale_event INSERT |
| `migrations/014_m05_stale_event_consistency_fields.sql` | New migration |

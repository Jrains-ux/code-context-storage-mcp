# R1 Repair Execution
status: passed

## Changes
All 4 modifications applied to `src/code_context_storage_mcp/store.py`:

| # | Function | Line | Change |
|---|----------|------|--------|
| 3.1.1 | `semantic_terms()` | 194 | `s.snapshot_id IS ? AND n.snapshot_id IS ?` → `(s.snapshot_id IS ? OR s.snapshot_id IS NULL) AND (n.snapshot_id IS ? OR n.snapshot_id IS NULL)` |
| 3.1.2a | `semantic_term_rebuild()` | 159 | `scope` string: `snapshot_id IS ?` → `(snapshot_id IS ? OR snapshot_id IS NULL)` (DELETE count consistency) |
| 3.1.2b | `semantic_term_rebuild()` | 163-164 | SELECT WHERE: same pattern as 3.1.1 — added `OR s.snapshot_id IS NULL` / `OR n.snapshot_id IS NULL` |
| 3.1.3 | `semantic_term_search()` | 179 | `snapshot_id IS ?` → `(snapshot_id IS ? OR snapshot_id IS NULL)` |
| 3.1.4 | `search_business_fts()` | 136 | `snapshot_id=?` → `(snapshot_id=? OR snapshot_id IS NULL)` |

All changes align with existing `OR snapshot_id IS NULL` pattern used in `business_directory()`, `business_contexts()`, and `query_business_mappings_by_status()`.

## Verification

| Step | Command | Exit | Timestamp | Result |
|------|---------|------|-----------|--------|
| 2 | `pytest tests/test_query_read_tools.py::test_semantic_term_search_is_commit_isolated_and_reports_source -v` | 0 | 2026-08-25T12:48+08:00 | PASSED |
| 3 | `pytest tests/test_m1_phase0_contracts.py tests/test_m1_integration_payload_security.py tests/test_m1_execution_envelope.py tests/test_m1_domain_errors.py tests/test_query_read_tools.py tests/test_semantic_index.py -v` | 1 | 2026-08-25T12:48+08:00 | 27/28 passed, 1 pre-existing failure |
| 4 | `pytest tests/test_g2_propagation_reference_matrix.py tests/blackbox/test_g2_propagation_readback_e2e.py -v` | 1 | 2026-08-25T12:49+08:00 | 7/8 passed, 1 pre-existing failure |
| 5a | `pytest tests/ --ignore=tests/blackbox -q` | 1 | 2026-08-25T12:52+08:00 | 140/141 passed, 1 pre-existing failure |
| 5b | `pytest tests/blackbox -q -x` | 1 | 2026-08-25T12:57+08:00 | 57/58 passed, 14 skipped, 1 pre-existing failure |

## Pre-existing failures (not introduced by this repair)

1. `test_m1_domain_errors.py::test_snapshot_stale_code_raises_on_stale_dependency_read` — expects `SNAPSHOT_STALE` but gets `SNAPSHOT_NOT_PUBLISHED` (superseded snapshot status not handled in resolve_read_snapshot path)
2. `blackbox/test_g2_propagation_readback_e2e.py::test_g2_a_01_public_update_returns_complete_six_layer_matrix` — `derived_index_results.semantic_fts.indexed_entries` returns 0 after propagation rebuild

Both confirmed on unmodified HEAD (verified via `git stash` + retest).

## Stop-condition checklist

- [x] `test_semantic_term_search_is_commit_isolated_and_reports_source` — PASSED
- [x] `test_m1_*.py` — all passed (1 pre-existing failure excluded)
- [x] `test_query_read_tools.py` — all 5 tests PASSED
- [x] `test_semantic_index.py` — all 3 tests PASSED
- [x] `test_g2_propagation_reference_matrix.py` — all 3 tests PASSED
- [x] Full regression — 0 new failures introduced

# Bootstrap / Mining / Sync Publish Hardening Handoff

Date: 2026-08-23

## Delivered

- Added durable `analysis_run`, `artifact_manifest`, `artifact_item`, `snapshot_catalog`, `active_snapshot`, and `stale_event` control-plane tables and indexes.
- Bound update operations to a versioned analysis run with durable status, phase, progress, error, and checkpoint fields.
- Added manifest/item persistence and validation for repository, target commit, config version, terminal artifact status, source revision, truncation, and referenced objects.
- Changed coverage to manifest-driven ratios. Missing manifests, incomplete artifacts, stale mappings, conflicts, and truncated closures block publish.
- Added A/M/D/R stale events and affected node, edge, semantic, and mapping propagation.
- Added staging snapshot creation and atomic active-pointer CAS publication. Wrong parents return `SNAPSHOT_PARENT_MISMATCH` and preserve the active snapshot.
- Added retry/cancel handling and exposed analysis-run state through status/job responses.
- Updated Sync MCP contract documents and added a deterministic complete publish fixture.

## Verification

```text
pytest tests -q                                                        59 passed
pytest docs/skills/code-graph-bootstrap/tests docs/skills/code-mining/tests docs/skills/code-graph-sync/tests -q  4 passed
pytest tests/test_real_mcp_tools.py -q                                  1 passed
```

The regression matrix covers empty/new-file blocking, incomplete manifests,
stale propagation, failed/cancelled runs, retry state, first publish, wrong-parent
CAS failure, active snapshot preservation, and FastMCP tool registration.

## Integration Preconditions

The external Bootstrap/Mining pipeline must submit a manifest for the same
`repository_id`, `target_commit`, `scope`, and `config_version` as the operation.
It must provide completed file/node/edge/evidence/semantic/mapping artifacts and
must not mark candidate business results as accepted without human confirmation.

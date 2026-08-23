# Sync Workflow

1. Validate `repository_id`, `baseline_commit`, `target_commit`, `operation_id`,
   `changes`, `scope`, and `config_version`. Reject equal baseline and target.
2. Call `update` with the externally produced A/M/D/R manifest. The update call
   creates or resumes a persistent operation and does not run Git or source analysis.
3. Use the existing fact and semantic MCP tools for validation and writes supplied
   by the analysis pipeline. Keep all writes in the same target revision.
4. Call `detect_conflicts`, then `check_coverage`. A conflict, stale mapping,
   missing Evidence, incomplete dependency closure, or failed threshold blocks publish.
5. Submit the completed manifest for the run, then call `publish` with its
   `manifest_id`, `run_id`, and expected active parent. It creates staging metadata
   and atomically switches the active pointer only after CAS and all manifest gates
   pass; it never rebuilds the initial graph itself.
6. Poll `job` or call `status` for the terminal result. Preserve `operation_id`,
   version context, `truncated`, error code, and retryable flag in the handoff.

If a call returns `truncated=true` or `INCOMPLETE_CLOSURE`, do not publish. Report
the limitation and resume with a larger bounded request or a new operation.

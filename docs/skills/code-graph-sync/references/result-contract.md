# Result Contract

Successful and failed control-plane results preserve `operation_id`,
`repository_id`, `target_commit`, `status`, `truncated`, `error`, and `retryable`
where the operation is known. `update` additionally returns `baseline_commit` and
`changed_files`. Conflict checks return `conflicts`, `stale_mappings`, and
`dependency_closure`. Coverage returns `coverage`, `threshold`, and `passed`.

Publish returns `snapshot_id` and `rollback_snapshot_id`. A snapshot is immutable;
rollback metadata is descriptive and does not mutate the published snapshot.
The first publish may use a null `expected_parent_snapshot_id`. Later publishes
must name the currently active snapshot. A successful publish changes exactly one
active pointer; staging and rejected snapshots are never default query results.

`job` and `status` expose the durable `analysis_run` state, `phase`, `progress`,
`checkpoint_id`, `error_code`, `details`, and `retryable` classification where
available. `completed` analysis is not equivalent to a published snapshot.

The Skill must expose candidate, stale, missing-Evidence, and truncated states as
structured output. It must never silently treat a partial closure or failed gate as
published.

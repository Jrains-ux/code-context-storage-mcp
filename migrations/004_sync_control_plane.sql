CREATE TABLE IF NOT EXISTS sync_operation (
  operation_id TEXT PRIMARY KEY,
  repository_id TEXT NOT NULL,
  baseline_commit TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  status TEXT NOT NULL,
  scope_json TEXT NOT NULL,
  config_version TEXT NOT NULL,
  changes_json TEXT NOT NULL,
  error_json TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (baseline_commit <> target_commit)
);

CREATE TABLE IF NOT EXISTS sync_changed_file (
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id) ON DELETE CASCADE,
  repository_id TEXT NOT NULL,
  baseline_commit TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  status TEXT NOT NULL,
  change_kind TEXT NOT NULL CHECK (change_kind IN ('added', 'modified', 'deleted', 'renamed')),
  file_path TEXT NOT NULL,
  previous_file_path TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (operation_id, file_path)
);

CREATE TABLE IF NOT EXISTS sync_snapshot (
  snapshot_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id),
  repository_id TEXT NOT NULL,
  baseline_commit TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  status TEXT NOT NULL,
  rollback_snapshot_id TEXT,
  metadata_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS sync_operation_version_idx
  ON sync_operation(repository_id, target_commit, status);
CREATE INDEX IF NOT EXISTS sync_changed_file_operation_idx
  ON sync_changed_file(operation_id);

CREATE TRIGGER IF NOT EXISTS sync_snapshot_immutable_update
BEFORE UPDATE ON sync_snapshot
BEGIN
  SELECT RAISE(ABORT, 'sync snapshot is immutable');
END;

CREATE TRIGGER IF NOT EXISTS sync_snapshot_immutable_delete
BEFORE DELETE ON sync_snapshot
BEGIN
  SELECT RAISE(ABORT, 'sync snapshot is immutable');
END;

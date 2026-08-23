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

CREATE TABLE IF NOT EXISTS analysis_run (
  run_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id),
  repository_id TEXT NOT NULL,
  baseline_commit TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  scope_json TEXT NOT NULL,
  config_version TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','running','completed','failed','cancelled')),
  phase TEXT NOT NULL,
  progress_json TEXT NOT NULL,
  error_json TEXT,
  checkpoint_id TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  started_at TEXT,
  completed_at TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (operation_id, target_commit)
);

CREATE TABLE IF NOT EXISTS artifact_manifest (
  manifest_id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES analysis_run(run_id),
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  scope_json TEXT NOT NULL,
  config_version TEXT NOT NULL,
  parser_version TEXT NOT NULL DEFAULT 'unknown',
  artifact_counts_json TEXT NOT NULL DEFAULT '{}',
  coverage_json TEXT NOT NULL DEFAULT '{}',
  validation_errors_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL CHECK (status IN ('staging','completed','rejected')),
  manifest_hash TEXT NOT NULL,
  truncation_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (run_id, target_commit)
);

CREATE TABLE IF NOT EXISTS artifact_item (
  manifest_id TEXT NOT NULL REFERENCES artifact_manifest(manifest_id) ON DELETE CASCADE,
  artifact_id TEXT NOT NULL,
  artifact_type TEXT NOT NULL CHECK (artifact_type IN ('file','node','edge','semantic','evidence','semantic_fts','business_fts','mapping')),
  object_id TEXT NOT NULL,
  file_path TEXT,
  content_hash TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending','completed','failed','unresolved')),
  error_json TEXT,
  source_revision TEXT NOT NULL,
  PRIMARY KEY (manifest_id, artifact_id),
  UNIQUE (manifest_id, artifact_type, object_id)
);

CREATE TABLE IF NOT EXISTS snapshot_catalog (
  snapshot_id TEXT PRIMARY KEY,
  manifest_id TEXT NOT NULL REFERENCES artifact_manifest(manifest_id),
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id),
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('staging','published','superseded','rejected')),
  parent_snapshot_id TEXT,
  artifact_hash TEXT NOT NULL,
  metadata_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TEXT
);

CREATE TABLE IF NOT EXISTS active_snapshot (
  repository_id TEXT PRIMARY KEY,
  snapshot_id TEXT NOT NULL REFERENCES snapshot_catalog(snapshot_id),
  version INTEGER NOT NULL,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sync_active_snapshot (
  repository_id TEXT PRIMARY KEY,
  snapshot_id TEXT,
  version INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stale_event (
  event_id TEXT PRIMARY KEY,
  operation_id TEXT NOT NULL REFERENCES sync_operation(operation_id),
  repository_id TEXT NOT NULL,
  baseline_commit TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  change_kind TEXT NOT NULL,
  file_path TEXT NOT NULL,
  previous_file_path TEXT,
  reason TEXT NOT NULL,
  affected_objects_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS artifact_item_status_idx ON artifact_item(manifest_id, artifact_type, status);
CREATE INDEX IF NOT EXISTS snapshot_catalog_version_idx ON snapshot_catalog(repository_id, target_commit, status);
CREATE INDEX IF NOT EXISTS stale_event_operation_idx ON stale_event(operation_id);

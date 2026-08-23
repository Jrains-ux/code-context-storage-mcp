ALTER TABLE biz_mapping ADD COLUMN version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE biz_mapping ADD COLUMN decision_status TEXT NOT NULL DEFAULT 'candidate';
ALTER TABLE biz_mapping ADD COLUMN confirmed_by TEXT;
ALTER TABLE biz_mapping ADD COLUMN confirmed_at TEXT;
ALTER TABLE biz_mapping ADD COLUMN decision_reason TEXT;
ALTER TABLE biz_mapping ADD COLUMN decision_evidence_refs_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE snapshot_catalog ADD COLUMN parent_snapshot_id TEXT;
ALTER TABLE snapshot_catalog ADD COLUMN status TEXT NOT NULL DEFAULT 'staging';
CREATE TABLE IF NOT EXISTS sync_active_snapshot (
  repository_id TEXT PRIMARY KEY,
  snapshot_id TEXT NOT NULL REFERENCES snapshot_catalog(snapshot_id),
  version INTEGER NOT NULL,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS biz_mapping_decision_idx ON biz_mapping(repository_id, target_commit, decision_status);
CREATE INDEX IF NOT EXISTS snapshot_lifecycle_idx ON snapshot_catalog(repository_id, status);

-- M03 G2/G3: canonical propagation metadata.
-- The Store migration loader applies each ADD COLUMN idempotently and leaves migration 007 untouched.;
ALTER TABLE stale_event ADD COLUMN source_snapshot_id TEXT;
ALTER TABLE stale_event ADD COLUMN target_snapshot_id TEXT;
ALTER TABLE stale_event ADD COLUMN dependency_type TEXT;
ALTER TABLE stale_event ADD COLUMN changed_paths_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE stale_event ADD COLUMN replacement_refs_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE stale_event ADD COLUMN event_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE stale_event ADD COLUMN fingerprint TEXT;
ALTER TABLE stale_event ADD COLUMN object_type TEXT;
ALTER TABLE stale_event ADD COLUMN object_id TEXT;
CREATE INDEX IF NOT EXISTS stale_event_fingerprint_idx ON stale_event(fingerprint);
CREATE INDEX IF NOT EXISTS node_snapshot_status_idx ON node(repository_id,target_commit,snapshot_id,stale,status);
CREATE INDEX IF NOT EXISTS semantic_snapshot_status_idx ON node_semantic(repository_id,target_commit,snapshot_id,stale,status);
CREATE INDEX IF NOT EXISTS mapping_snapshot_status_idx ON biz_mapping(repository_id,target_commit,snapshot_id,status,decision_status);

CREATE TABLE IF NOT EXISTS business_fts (
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  snapshot_id TEXT,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  normalized_token TEXT NOT NULL,
  rank REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL,
  aliases_json TEXT NOT NULL DEFAULT '[]',
  PRIMARY KEY(repository_id, target_commit, entity_type, entity_id, normalized_token)
);
CREATE INDEX IF NOT EXISTS business_fts_lookup_idx
  ON business_fts(repository_id, target_commit, normalized_token, status);

ALTER TABLE business_context ADD COLUMN snapshot_id TEXT;
ALTER TABLE biz_mapping ADD COLUMN snapshot_id TEXT;
ALTER TABLE biz_mapping ADD COLUMN stale_at TEXT;
ALTER TABLE biz_mapping ADD COLUMN replacement_refs_json TEXT NOT NULL DEFAULT '[]';
CREATE INDEX IF NOT EXISTS business_context_snapshot_idx ON business_context(snapshot_id, repository_id);

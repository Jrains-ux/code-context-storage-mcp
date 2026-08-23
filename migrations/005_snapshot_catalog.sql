CREATE TABLE IF NOT EXISTS repository_active_snapshot (
  repository_id TEXT PRIMARY KEY,
  active_snapshot_id TEXT UNIQUE REFERENCES snapshot_catalog(snapshot_id),
  version INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS snapshot_one_active_per_repository
  ON snapshot_catalog(repository_id) WHERE status = 'published';

CREATE INDEX IF NOT EXISTS snapshot_catalog_repository_status_idx
  ON snapshot_catalog(repository_id, status, created_at);

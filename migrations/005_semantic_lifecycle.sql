ALTER TABLE node_semantic ADD COLUMN stale INTEGER NOT NULL DEFAULT 0;
ALTER TABLE node_semantic ADD COLUMN confirmed_by TEXT;
ALTER TABLE node_semantic ADD COLUMN confirmed_at TEXT;
ALTER TABLE node_semantic ADD COLUMN version INTEGER NOT NULL DEFAULT 1;

CREATE INDEX IF NOT EXISTS node_semantic_active_idx
  ON node_semantic(repository_id, target_commit, status, stale, node_id);

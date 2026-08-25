-- Allow the same semantic term to exist in independent source and staging snapshots.
CREATE TABLE IF NOT EXISTS semantic_term_index_snapshot (
  repository_id TEXT NOT NULL,
  target_commit TEXT NOT NULL,
  snapshot_id TEXT,
  normalized_term TEXT NOT NULL,
  concept_id TEXT,
  node_id TEXT NOT NULL,
  semantic_id TEXT NOT NULL,
  semantic_status TEXT NOT NULL,
  semantic_source TEXT NOT NULL,
  PRIMARY KEY (repository_id, target_commit, snapshot_id, normalized_term, concept_id, node_id, semantic_id)
);
INSERT OR IGNORE INTO semantic_term_index_snapshot
  (repository_id,target_commit,snapshot_id,normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source)
  SELECT repository_id,target_commit,snapshot_id,normalized_term,concept_id,node_id,semantic_id,semantic_status,semantic_source
  FROM semantic_term_index;
DROP TABLE semantic_term_index;
ALTER TABLE semantic_term_index_snapshot RENAME TO semantic_term_index;
CREATE INDEX IF NOT EXISTS semantic_term_index_lookup
  ON semantic_term_index(repository_id, target_commit, snapshot_id, normalized_term, semantic_status);

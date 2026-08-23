ALTER TABLE node ADD COLUMN snapshot_id TEXT;
ALTER TABLE edge ADD COLUMN snapshot_id TEXT;
ALTER TABLE evidence ADD COLUMN snapshot_id TEXT;
ALTER TABLE node_semantic ADD COLUMN snapshot_id TEXT;
ALTER TABLE semantic_fts ADD COLUMN snapshot_id TEXT;
ALTER TABLE semantic_term_index ADD COLUMN snapshot_id TEXT;
ALTER TABLE business_scope ADD COLUMN snapshot_id TEXT;
ALTER TABLE business_domain ADD COLUMN snapshot_id TEXT;
ALTER TABLE business_concept ADD COLUMN snapshot_id TEXT;
ALTER TABLE business_context ADD COLUMN snapshot_id TEXT;
ALTER TABLE biz_mapping ADD COLUMN snapshot_id TEXT;
ALTER TABLE business_coverage ADD COLUMN snapshot_id TEXT;

CREATE INDEX IF NOT EXISTS node_snapshot_idx ON node(snapshot_id, repository_id);
CREATE INDEX IF NOT EXISTS edge_snapshot_idx ON edge(snapshot_id, repository_id);
CREATE INDEX IF NOT EXISTS evidence_snapshot_idx ON evidence(snapshot_id, repository_id);
CREATE INDEX IF NOT EXISTS semantic_snapshot_idx ON node_semantic(snapshot_id, repository_id);
CREATE INDEX IF NOT EXISTS mapping_snapshot_idx ON biz_mapping(snapshot_id, repository_id);
